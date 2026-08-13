from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.text.run import Run

from pii_redactor.faker_engine import ReplacementEngine
from pii_redactor.types import PiiSpan

DetectFn = Callable[[list[str]], list[list[PiiSpan]]]


def iter_paragraphs(doc: Document) -> Iterator[Paragraph]:
    yield from _paragraphs_in_container(doc)
    seen: set[int] = set()
    for section in doc.sections:
        for hf in (
            section.header,
            section.footer,
            section.first_page_header,
            section.first_page_footer,
            section.even_page_header,
            section.even_page_footer,
        ):
            ident = id(hf._element)
            if ident in seen:
                continue
            seen.add(ident)
            yield from _paragraphs_in_container(hf)


def _paragraphs_in_container(container) -> Iterator[Paragraph]:
    yield from container.paragraphs
    for table in container.tables:
        yield from _paragraphs_in_table(table)


def _paragraphs_in_table(table) -> Iterator[Paragraph]:
    seen: set[int] = set()
    for row in table.rows:
        for cell in row.cells:
            tc_id = id(cell._tc)
            if tc_id in seen:
                continue
            seen.add(tc_id)
            yield from cell.paragraphs
            for nested in cell.tables:
                yield from _paragraphs_in_table(nested)


def iter_runs(paragraph: Paragraph) -> list[Run]:
    return [Run(el, paragraph) for el in paragraph._element.iter(qn("w:r"))]


def paragraph_text(paragraph: Paragraph) -> str:
    return "".join(run.text or "" for run in iter_runs(paragraph))


def apply_replacements(paragraph: Paragraph, replacements: list[tuple[int, int, str]]) -> None:
    runs = iter_runs(paragraph)
    if not runs or not replacements:
        return
    texts = [run.text or "" for run in runs]
    lengths = [len(t) for t in texts]
    total = sum(lengths)

    filtered: list[tuple[int, int, str]] = []
    last_end = 0
    for start, end, new in sorted(replacements, key=lambda x: x[0]):
        if start < last_end or start < 0 or end > total or end <= start:
            continue
        filtered.append((start, end, new))
        last_end = end
    if not filtered:
        return

    new_texts = [""] * len(runs)

    def copy_range(start: int, end: int) -> None:
        acc = 0
        for i, (t, length) in enumerate(zip(texts, lengths)):
            ov_s = max(start, acc)
            ov_e = min(end, acc + length)
            if ov_s < ov_e:
                new_texts[i] += t[ov_s - acc : ov_e - acc]
            acc += length

    def locate(idx: int) -> int:
        acc = 0
        for i, length in enumerate(lengths):
            if idx < acc + length:
                return i
            acc += length
        return len(runs) - 1

    cursor = 0
    for start, end, new in filtered:
        copy_range(cursor, start)
        new_texts[locate(start)] += new
        cursor = end
    copy_range(cursor, total)
    for run, nt in zip(runs, new_texts):
        run.text = nt


def redact_docx(
    src: str | Path,
    dst: str | Path,
    detect_corpus: DetectFn,
    engine: ReplacementEngine,
) -> list[PiiSpan]:
    doc = Document(str(src))
    paragraphs = list(iter_paragraphs(doc))
    texts = [paragraph_text(p) for p in paragraphs]
    all_spans = detect_corpus(texts)

    collected: list[PiiSpan] = []
    for para, spans in zip(paragraphs, all_spans):
        if not spans:
            continue
        collected.extend(spans)
        apply_replacements(para, [(s.start, s.end, engine.fake_for(s)) for s in spans])

    _redact_hyperlink_targets(doc, engine)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(dst))
    return collected


def _iter_parts(doc: Document):
    yield doc.part
    for rel in doc.part.rels.values():
        reltype = getattr(rel, "reltype", "") or ""
        if any(k in reltype for k in ("header", "footer", "footnotes", "endnotes")):
            try:
                yield rel.target_part
            except (ValueError, AttributeError):
                continue


def _redact_hyperlink_targets(doc: Document, engine: ReplacementEngine) -> None:
    from pii_redactor.detectors.regex_rules import detect_regex
    from pii_redactor.spans import merge_spans

    for part in _iter_parts(doc):
        rels = getattr(part, "rels", None)
        if rels is None:
            continue
        for rel in list(rels.values()):
            target = getattr(rel, "target_ref", None)
            if not isinstance(target, str):
                continue
            low = target.lower()
            if not (low.startswith("mailto:") or low.startswith("http://") or low.startswith("https://")):
                continue
            payload = target.split(":", 1)[1] if low.startswith("mailto:") else target
            spans = merge_spans(detect_regex(payload))
            if not spans:
                continue
            new_payload = engine.apply(payload, spans)
            try:
                rel._target = f"mailto:{new_payload}" if low.startswith("mailto:") else new_payload
            except Exception:
                continue
