from __future__ import annotations

import re
from functools import lru_cache

from pii_redactor.allowlist import is_allowlisted
from pii_redactor.types import PiiSpan

_ADDRESS_LABELS = {"GPE", "LOC", "FAC"}
_MIN_GAZETTEER_CHARS = 8
_STREET_RE = re.compile(
    r"""
    \b(?:
        \d{1,4}[A-Za-z]?[/\-]?\d{0,4}\s+[\w.'\-]+(?:\s+[\w.'\-]+){0,6}
        \s+(?:Road|Rd\.?|Street|St\.?|Avenue|Marg|Nagar|Lane|Plot|Village)
      | (?:Village|Taluka|Tehsil|District|Tower|Plot|Survey\s+No\.?)
        \s+[\w.'\-]+(?:\s+[\w.'\-]+){0,5}
    )\b
    """,
    re.VERBOSE | re.IGNORECASE,
)
_ORG_SUFFIX_RE = re.compile(
    r"\b(?:Limited|Ltd\.?|LLP|Inc\.?|LLC|Corporation|Corp\.?|Pvt\.?|Private|Bank|Trust|Partners)\b",
    re.IGNORECASE,
)
_ORG_STOP = frozenset(
    "the of and for to in on with a an or by from as at this that our your their".split()
)
_COUNTRY_RE = re.compile(
    r"^\s*(?:the\s+)?(?:united states(?: of america)?|united kingdom|republic of india|"
    r"india|usa|u\.s\.a\.?|u\.s\.|uk|eu|european union)\s*$",
    re.IGNORECASE,
)
_NAME_BAD = frozenset(
    {
        "account", "price", "facility", "process", "prospectus", "offer",
        "shares", "capital", "funds", "group", "investors", "investor",
        "management", "personnel", "mechanism", "wires", "proceeds",
        "fiscal", "fiscals", "limited", "ltd", "private", "committee",
        "board", "act", "regulations", "taluka", "village", "district",
        "road", "street", "herring", "bid", "allotment", "application",
        "revision", "building", "winding", "magnet", "forms", "portion",
        "sector", "brokers", "agency", "office", "banks", "circulars",
        "companies", "days", "newspaper", "marg", "report", "nagar",
    }
)


def _tokens(raw: str) -> list[str]:
    return [t.strip(".,;:\"'") for t in raw.replace("-", " ").split() if t.strip(".,;:\"'")]


def _looks_like_person_name(raw: str) -> bool:
    compact = raw.replace(".", "").replace(" ", "")
    if compact.isupper() and len(compact) <= 6:
        return False
    if re.search(r"\d", raw):
        return False
    tokens = _tokens(raw)
    if not tokens or len(tokens) > 4 or tokens[0].lower() in {"the", "a", "an"}:
        return False
    return not any(t.lower() in _NAME_BAD or t.lower() in _ORG_STOP for t in tokens)


def _looks_like_org(raw: str) -> bool:
    if len(raw) <= 3 and " " not in raw:
        return False
    if raw.lower() in {"private limited", "limited", "pvt ltd", "pvt. ltd."}:
        return False
    first = raw.split()[0].lower().strip(".,")
    if first in {"village", "plot", "floor", "survey", "bank", "group", "institutional", "foreign", "sebi"}:
        return False
    if _ORG_SUFFIX_RE.search(raw):
        return True
    tokens = [t for t in re.split(r"[\s,/]+", raw) if t]
    if not (2 <= len(tokens) <= 6) or len(raw) > 48:
        return False
    if any(t.lower() in _ORG_STOP for t in tokens) or any(re.search(r"\d", t) for t in tokens):
        return False
    alpha = [t for t in tokens if t[:1].isalpha()]
    return bool(alpha) and all(t[:1].isupper() for t in alpha)


@lru_cache(maxsize=1)
def get_nlp():
    import spacy

    nlp = spacy.load(
        "en_core_web_lg",
        disable=["parser", "tagger", "lemmatizer", "attribute_ruler", "morphologizer"],
    )
    nlp.max_length = 2_000_000
    return nlp


def _gazetteer_worthy(raw: str) -> bool:
    return len(raw.split()) >= 2 and len(raw) >= _MIN_GAZETTEER_CHARS


def _push(bucket: list[PiiSpan], start: int, end: int, text: str, kind: str, source: str, score: float, collect: set[str] | None = None) -> None:
    bucket.append(PiiSpan(start, end, text, kind, source=source, score=score))
    if collect is not None and _gazetteer_worthy(text):
        collect.add(text)


def detect_ner_many(
    texts: list[str],
    batch_size: int = 32,
    shared_gazetteer: bool = True,
) -> list[list[PiiSpan]]:
    if not texts:
        return []
    per_doc: list[list[PiiSpan]] = [[] for _ in texts]
    names: set[str] = set()
    orgs: set[str] = set()

    try:
        from tqdm import tqdm
        iterator = tqdm(texts, desc="NER", unit="para")
    except ImportError:
        iterator = texts

    for i, doc in enumerate(get_nlp().pipe(iterator, batch_size=batch_size)):
        for ent in doc.ents:
            raw = ent.text.strip()
            if not raw or is_allowlisted(raw):
                continue
            label = ent.label_
            if label == "PERSON":
                if _looks_like_person_name(raw):
                    _push(per_doc[i], ent.start_char, ent.end_char, raw, "name", "ner", 0.85, names)
            elif label == "ORG":
                if (
                    _looks_like_person_name(raw)
                    and 2 <= len(raw.split()) <= 4
                    and not _ORG_SUFFIX_RE.search(raw)
                ):
                    _push(per_doc[i], ent.start_char, ent.end_char, raw, "name", "ner", 0.8, names)
                elif _looks_like_org(raw):
                    _push(per_doc[i], ent.start_char, ent.end_char, raw, "company", "ner", 0.8, orgs)
            elif label in _ADDRESS_LABELS:
                if _COUNTRY_RE.match(raw) or (label == "GPE" and len(raw.split()) == 1):
                    continue
                if any(t.lower() in _NAME_BAD for t in raw.split()):
                    continue
                _push(per_doc[i], ent.start_char, ent.end_char, raw, "address", "ner", 0.7)
        for m in _STREET_RE.finditer(texts[i]):
            _push(per_doc[i], m.start(), m.end(), m.group(0), "address", "ner", 0.75)

    surnames = {n.split()[-1].lower() for n in names if len(n.split()) >= 2}
    for i, spans in enumerate(per_doc):
        per_doc[i] = [
            s for s in spans
            if not (s.pii_type == "name" and len(s.text.split()) == 1 and s.text.lower() not in surnames)
        ]

    if shared_gazetteer:
        _apply_gazetteer(texts, per_doc, names, "name")
        _apply_gazetteer(texts, per_doc, orgs, "company")
    else:
        for i, text in enumerate(texts):
            local_names = {s.text for s in per_doc[i] if s.pii_type == "name" and _gazetteer_worthy(s.text)}
            local_orgs = {s.text for s in per_doc[i] if s.pii_type == "company" and _gazetteer_worthy(s.text)}
            _apply_gazetteer([text], [per_doc[i]], local_names, "name")
            _apply_gazetteer([text], [per_doc[i]], local_orgs, "company")
    return per_doc


def detect_ner(text: str) -> list[PiiSpan]:
    return detect_ner_many([text])[0]


def _apply_gazetteer(
    texts: list[str],
    per_doc: list[list[PiiSpan]],
    terms: set[str],
    pii_type: str,
) -> None:
    if not terms:
        return
    seen: set[str] = set()
    patterns: list[re.Pattern[str]] = []
    for term in sorted(terms, key=len, reverse=True):
        key = " ".join(term.split()).lower()
        if key in seen:
            continue
        seen.add(key)
        patterns.append(re.compile(r"\b" + re.escape(term) + r"\b", re.IGNORECASE))
    for i, text in enumerate(texts):
        for pat in patterns:
            for m in pat.finditer(text):
                raw = m.group(0)
                if not is_allowlisted(raw):
                    _push(per_doc[i], m.start(), m.end(), raw, pii_type, "gazetteer", 0.9)
