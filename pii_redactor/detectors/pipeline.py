from __future__ import annotations

from pii_redactor.detectors.presidio import detect_presidio, detect_presidio_many
from pii_redactor.detectors.regex_rules import detect_regex
from pii_redactor.spans import merge_spans
from pii_redactor.types import PiiSpan


def detect_text(text: str, use_ner: bool = True) -> list[PiiSpan]:
    spans = detect_regex(text)
    if use_ner:
        spans.extend(detect_presidio(text))
    return merge_spans(spans)


def detect_corpus(
    texts: list[str],
    use_ner: bool = True,
    shared_gazetteer: bool = True,
) -> list[list[PiiSpan]]:
    regex_spans = [detect_regex(t) for t in texts]
    if not use_ner:
        return [merge_spans(r) for r in regex_spans]
    ml_spans = detect_presidio_many(texts)
    return [merge_spans(r + n) for r, n in zip(regex_spans, ml_spans)]
