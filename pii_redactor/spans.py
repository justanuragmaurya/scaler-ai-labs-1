from __future__ import annotations

from pii_redactor.types import PiiSpan, REGEX_TYPES

_ADDRESS_GAP = 3


def merge_spans(spans: list[PiiSpan]) -> list[PiiSpan]:
    if not spans:
        return []
    cleaned = [s for s in spans if s.end > s.start and s.text.strip()]
    cleaned.sort(key=lambda s: (s.start, -s.length, -s.score))

    chosen: list[PiiSpan] = []
    for span in cleaned:
        if not chosen or span.start >= chosen[-1].end:
            chosen.append(span)
            continue
        chosen[-1] = _prefer(chosen[-1], span)
    return _coalesce_addresses(chosen)


def _prefer(a: PiiSpan, b: PiiSpan) -> PiiSpan:
    a_regex = a.pii_type in REGEX_TYPES or a.source == "regex"
    b_regex = b.pii_type in REGEX_TYPES or b.source == "regex"
    if a_regex != b_regex:
        return a if a_regex else b
    if a.length != b.length:
        return a if a.length > b.length else b
    return a if a.score >= b.score else b


def _coalesce_addresses(spans: list[PiiSpan]) -> list[PiiSpan]:
    out: list[PiiSpan] = []
    for span in spans:
        prev = out[-1] if out else None
        if (
            prev
            and prev.pii_type == "address"
            and span.pii_type == "address"
            and span.start - prev.end <= _ADDRESS_GAP
        ):
            gap = span.start - prev.end
            out[-1] = PiiSpan(
                start=prev.start,
                end=span.end,
                text=prev.text + (" " * gap) + span.text,
                pii_type="address",
                source=prev.source if prev.source == span.source else "merged",
                score=max(prev.score, span.score),
            )
        else:
            out.append(span)
    return out
