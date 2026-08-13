from __future__ import annotations

import re
from collections.abc import Iterator

from pii_redactor.allowlist import is_allowlisted, is_allowlisted_domain
from pii_redactor.types import PiiSpan

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(
    r"""
    (?<!\w)
    (?:
        (?:\+|00)[\s\-]*(?:\(?\d[\s.\-()/]*){9,15}
      | \(\d{2,4}\)[\s\-]?\d{3,4}[\s\-]?\d{3,4}
      | \b\d{3}[\s.\-]\d{3}[\s.\-]\d{4}\b
      | \b[6-9]\d{4}[\s\-]?\d{5}\b
    )
    (?!\w)
    """,
    re.VERBOSE,
)
_SSN_RE = re.compile(r"\b(?!000|666|9\d{2})\d{3}[\s.\-](?!00)\d{2}[\s.\-](?!0000)\d{4}\b")
_SSN_CONTEXT_RE = re.compile(
    r"\b(?:ssn|social\s+security(?:\s+number)?|social\s+number|social_number)\b",
    re.IGNORECASE,
)
_SSN_NINE_RE = re.compile(r"\b\d{9}\b")
_SSN_LOOSE_RE = re.compile(r"\b\d{3}[\s.\-]\d{2,3}[\s.\-]\d{3,4}\b|\b\d{8,11}\b")
_CARD_RE = re.compile(r"(?<!\d)(?:\d[ \-]?){13,19}(?!\d)")
_IPV4_RE = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4]\d|1\d{2}|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d{2}|[1-9]?\d)\b"
)
_IPV6_RE = re.compile(
    r"\b(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}\b|\b(?:[0-9a-fA-F]{1,4}:){1,7}:\b"
)
_CIN_RE = re.compile(r"\b[UL][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}\b")
_PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
_DIN_RE = re.compile(r"\bDIN\s*[:\-]?\s*(\d{8})\b", re.IGNORECASE)
_PINCODE_RE = re.compile(r"\b[1-9]\d{5}\b")
_WEBSITE_RE = re.compile(
    r"""
    (?<![A-Za-z0-9./])
    (?:
        https?://[^\s<>"'\)\]]+
      | www\.[A-Za-z0-9][A-Za-z0-9.\-]*(?:\s*\.\s*)[A-Za-z]{2,}(?:/[^\s<>"'\)\]]*)?
    )
    """,
    re.VERBOSE | re.IGNORECASE,
)
_DOB_CONTEXT_RE = re.compile(
    r"\b(?:date\s+of\s+birth|d\.?o\.?b\.?|born(?:\s+on)?|birthday|birth\s+date|birthdate|birth_date)\b",
    re.IGNORECASE,
)
_DATE_RE = re.compile(
    r"""
    \b(?:
        (?:0?[1-9]|[12]\d|3[01])[/\-.](?:0?[1-9]|1[0-2])[/\-.](?:19|20)\d{2}
      | (?:19|20)\d{2}[/\-.](?:0?[1-9]|1[0-2])[/\-.](?:0?[1-9]|[12]\d|3[01])
      | (?:0?[1-9]|[12]\d|3[01])\s+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|
            Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|
            Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s*,?\s*(?:19|20)\d{2}
      | (?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|
            Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|
            Nov(?:ember)?|Dec(?:ember)?)\s+(?:0?[1-9]|[12]\d|3[01])
            (?:st|nd|rd|th)?,?\s*(?:19|20)\d{2}
    )\b
    """,
    re.VERBOSE | re.IGNORECASE,
)
_DOB_WINDOW = 48
_ADDRESS_HINT_RE = re.compile(
    r"""
    \b(?:
        road|rd\.?|street|st\.?|avenue|ave\.?|lane|ln\.?|marg|nagar|plot|survey|
        village|taluka|tehsil|district|pin\s*code|pincode|postal|zip|
        tower|floor|building|complex|centre|center|chambers|apartment|
        sector|phase|block|wing|house\s*no|h\.?\s*no
    )\b
    """,
    re.VERBOSE | re.IGNORECASE,
)
_COMPANY_RE = re.compile(
    r"""
    \b
    [A-Z][A-Za-z0-9&.'\-/]*(?:[\s]+[A-Z][A-Za-z0-9&.'\-/]*){0,6}
    \s+
    (?:Private\s+Limited|Pvt\.?\s*Ltd\.?|Limited|Ltd\.?|LLP|Inc\.?|LLC|Corporation|Corp\.?)
    \b
    """,
    re.VERBOSE,
)


def detect_regex(text: str) -> list[PiiSpan]:
    spans: list[PiiSpan] = []
    for fn in (
        _emails, _phones, _ssns, _cards, _ips, _dobs, _cins,
        _pans, _dins, _pincodes, _websites, _companies,
    ):
        spans.extend(fn(text))
    return spans


def _span(match: re.Match[str], pii_type: str, group: int = 0) -> PiiSpan:
    return PiiSpan(match.start(group), match.end(group), match.group(group), pii_type, source="regex")


def _near(pos: int, windows: list[tuple[int, int]], radius: int) -> bool:
    return any(abs(pos - a) <= radius or abs(pos - b) <= radius for a, b in windows)


def _emails(text: str) -> Iterator[PiiSpan]:
    for m in _EMAIL_RE.finditer(text):
        yield _span(m, "email")


_SOCIAL_NEAR_RE = re.compile(
    r"\b(?:social(?:\s+security)?(?:\s+number)?|social_number|ssn)\b",
    re.IGNORECASE,
)


def _phones(text: str) -> Iterator[PiiSpan]:
    for m in _PHONE_RE.finditer(text):
        digits = re.sub(r"\D", "", m.group(0))
        if len(digits) < 10 or (len(digits) == 10 and digits.startswith("20")):
            continue
        window = text[max(0, m.start() - 40) : m.start()]
        if _SOCIAL_NEAR_RE.search(window):
            continue
        yield _span(m, "phone")


def _ssns(text: str) -> Iterator[PiiSpan]:
    for m in _SSN_RE.finditer(text):
        yield _span(m, "ssn")
    ctx = [(m.start(), m.end()) for m in _SSN_CONTEXT_RE.finditer(text)]
    if not ctx:
        return
    for m in _SSN_NINE_RE.finditer(text):
        if _near(m.start(), ctx, 48) or _near(m.end(), ctx, 48):
            yield _span(m, "ssn")
    for m in _SSN_LOOSE_RE.finditer(text):
        if _near(m.start(), ctx, 64) or _near(m.end(), ctx, 64):
            yield _span(m, "ssn")


def luhn_ok(number: str) -> bool:
    digits = [int(c) for c in number if c.isdigit()]
    if not (13 <= len(digits) <= 19):
        return False
    checksum = 0
    parity = len(digits) % 2
    for i, d in enumerate(digits):
        if i % 2 == parity:
            d *= 2
            if d > 9:
                d -= 9
        checksum += d
    return checksum % 10 == 0


def _cards(text: str) -> Iterator[PiiSpan]:
    for m in _CARD_RE.finditer(text):
        digits = re.sub(r"\D", "", m.group(0).strip())
        if luhn_ok(digits) and digits[0] in "3456":
            yield _span(m, "credit_card")


def _ips(text: str) -> Iterator[PiiSpan]:
    for m in _IPV4_RE.finditer(text):
        yield _span(m, "ip")
    for m in _IPV6_RE.finditer(text):
        yield _span(m, "ip")


def _dobs(text: str) -> Iterator[PiiSpan]:
    ctx = [(m.start(), m.end()) for m in _DOB_CONTEXT_RE.finditer(text)]
    if not ctx:
        return
    for m in _DATE_RE.finditer(text):
        if any(
            _near(m.start(), ctx, _DOB_WINDOW)
            or _near(m.end(), ctx, _DOB_WINDOW)
            or (a <= m.start() <= b + _DOB_WINDOW)
            for a, b in ctx
        ):
            yield _span(m, "dob")


def _cins(text: str) -> Iterator[PiiSpan]:
    for m in _CIN_RE.finditer(text):
        yield _span(m, "cin")


def _pans(text: str) -> Iterator[PiiSpan]:
    for m in _PAN_RE.finditer(text):
        if m.group(0)[3] in "PCHATFBLJG":
            yield _span(m, "pan")


def _dins(text: str) -> Iterator[PiiSpan]:
    for m in _DIN_RE.finditer(text):
        yield _span(m, "din", group=1)


def _pincodes(text: str) -> Iterator[PiiSpan]:
    for m in _PINCODE_RE.finditer(text):
        window = text[max(0, m.start() - 80) : m.end() + 40]
        if _ADDRESS_HINT_RE.search(window):
            yield _span(m, "pincode")


def _websites(text: str) -> Iterator[PiiSpan]:
    for m in _WEBSITE_RE.finditer(text):
        url = m.group(0).rstrip(".,;:)")
        host = re.sub(r"^https?://", "", url.lower()).split("/")[0].split(":")[0]
        if is_allowlisted_domain(host):
            continue
        end = m.start() + len(url)
        yield PiiSpan(m.start(), end, text[m.start():end], "website", source="regex")


def _companies(text: str) -> Iterator[PiiSpan]:
    for m in _COMPANY_RE.finditer(text):
        raw = m.group(0).strip()
        if not is_allowlisted(raw) and raw.lower() not in {"limited", "ltd", "llp", "inc", "llc"}:
            yield _span(m, "company")
