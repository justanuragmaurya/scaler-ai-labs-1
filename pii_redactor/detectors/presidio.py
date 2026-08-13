from __future__ import annotations

import re
from functools import lru_cache

from pii_redactor.allowlist import is_allowlisted
from pii_redactor.detectors.ner import _looks_like_org, _looks_like_person_name
from pii_redactor.types import PiiSpan

_ENTITIES = (
    "PERSON",
    "ORGANIZATION",
    "LOCATION",
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "CREDIT_CARD",
    "IP_ADDRESS",
    "US_SSN",
    "DATE_TIME",
)

_SOCIAL_CTX_RE = re.compile(
    r"\b(?:social(?:\s+security)?(?:\s+number)?|social_number|ssn)\b",
    re.IGNORECASE,
)
_TIME_ONLY_RE = re.compile(r"^\s*\d{1,2}:\d{2}(?:\s*[ap]m)?\s*$", re.IGNORECASE)
_YEAR_ONLY_RE = re.compile(r"^\s*(?:19|20)\d{2}\s*$")
_DATE_HINT_RE = re.compile(
    r"(?:19|20)\d{2}|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|[/\-.]",
    re.IGNORECASE,
)


@lru_cache(maxsize=1)
def get_analyzer():
    from presidio_analyzer import AnalyzerEngine
    from presidio_analyzer.nlp_engine import NlpEngineProvider

    provider = NlpEngineProvider(
        nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": "en_core_web_lg"}],
        }
    )
    return AnalyzerEngine(nlp_engine=provider.create_engine(), supported_languages=["en"])


def detect_presidio(text: str) -> list[PiiSpan]:
    return detect_presidio_many([text])[0]


def detect_presidio_many(texts: list[str]) -> list[list[PiiSpan]]:
    if not texts:
        return []
    analyzer = get_analyzer()
    try:
        from tqdm import tqdm

        iterator = tqdm(texts, desc="Presidio", unit="para")
    except ImportError:
        iterator = texts

    out: list[list[PiiSpan]] = []
    for text in iterator:
        hits = analyzer.analyze(text=text, language="en", entities=list(_ENTITIES))
        out.append(_to_spans(text, hits))
    return out


def _to_spans(text: str, hits) -> list[PiiSpan]:
    spans: list[PiiSpan] = []
    for hit in hits:
        raw = text[hit.start : hit.end].strip()
        if not raw or is_allowlisted(raw):
            continue
        kind = _map_entity(text, hit.entity_type, hit.start, hit.end, raw)
        if not kind:
            continue
        spans.append(
            PiiSpan(hit.start, hit.end, text[hit.start : hit.end], kind, source="presidio", score=float(hit.score))
        )
    return spans


def _map_entity(text: str, entity: str, start: int, end: int, raw: str) -> str | None:
    if entity == "PERSON":
        return "name" if _looks_like_person_name(raw) else None
    if entity == "ORGANIZATION":
        if _looks_like_person_name(raw) and 2 <= len(raw.split()) <= 4:
            return "name"
        return "company" if _looks_like_org(raw) else None
    if entity == "LOCATION":
        return "address"
    if entity == "EMAIL_ADDRESS":
        return "email"
    if entity == "PHONE_NUMBER":
        window = text[max(0, start - 40) : start]
        if _SOCIAL_CTX_RE.search(window):
            return "ssn"
        return "phone"
    if entity == "US_SSN":
        return "ssn"
    if entity == "CREDIT_CARD":
        return "credit_card"
    if entity == "IP_ADDRESS":
        return "ip"
    if entity == "DATE_TIME":
        if _TIME_ONLY_RE.match(raw) or _YEAR_ONLY_RE.match(raw) or not _DATE_HINT_RE.search(raw):
            return None
        return "dob"
    return None
