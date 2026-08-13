from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from pii_redactor.detectors.pipeline import detect_corpus, detect_text
from pii_redactor.docx_io import redact_docx
from pii_redactor.faker_engine import DEFAULT_SEED, ReplacementEngine
from pii_redactor.types import RedactionResult


def redact_text(text: str, seed: int = DEFAULT_SEED, use_ner: bool = True) -> RedactionResult:
    spans = detect_text(text, use_ner=use_ner)
    engine = ReplacementEngine(seed=seed)
    return RedactionResult(
        redacted_text=engine.apply(text, spans),
        spans=spans,
        mapping=engine.mapping(),
        counts=dict(Counter(s.pii_type for s in spans)),
    )


def redact_document(
    src: str | Path,
    dst: str | Path,
    seed: int = DEFAULT_SEED,
    use_ner: bool = True,
    mapping_path: str | Path | None = None,
) -> RedactionResult:
    src, dst = Path(src), Path(dst)
    engine = ReplacementEngine(seed=seed)

    if src.suffix.lower() == ".docx":
        spans = redact_docx(
            src,
            dst,
            detect_corpus=lambda texts: detect_corpus(texts, use_ner=use_ner),
            engine=engine,
        )
        redacted_text = ""
    else:
        text = src.read_text(encoding="utf-8")
        spans = detect_corpus([text], use_ner=use_ner)[0]
        redacted_text = engine.apply(text, spans)
        dst.write_text(redacted_text, encoding="utf-8")

    result = RedactionResult(
        redacted_text=redacted_text,
        spans=spans,
        mapping=engine.mapping(),
        counts=dict(Counter(s.pii_type for s in spans)),
    )
    if mapping_path:
        write_mapping(mapping_path, result)
    return result


def write_mapping(path: str | Path, result: RedactionResult) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "counts": result.counts,
        "mapping": [e.as_dict() for e in result.mapping],
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
