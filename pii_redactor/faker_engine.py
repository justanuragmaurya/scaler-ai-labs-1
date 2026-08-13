from __future__ import annotations

import re
from collections.abc import Iterable

from pii_redactor.types import MappingEntry, PiiSpan
from pii_redactor.util import norm

DEFAULT_SEED = 42

CANONICAL = {
    "name": "John Doe",
    "email": "john.doe@example.com",
    "phone": "+91 12345 67645",
    "company": "Example Company",
    "address": "Imaginary Place, Street",
    "ssn": "123-45-6789",
    "credit_card": "4111111111111111",
    "dob": "01 January 1990",
    "ip": "192.0.2.1",
    "cin": "U12345MH2000PLC123456",
    "pan": "ABCDE1234F",
    "din": "12345678",
    "pincode": "110001",
    "website": "www.example.com",
}


class ReplacementEngine:
    def __init__(self, seed: int = DEFAULT_SEED) -> None:
        self._by_norm: dict[str, MappingEntry] = {}

    def fake_for(self, span: PiiSpan) -> str:
        key = f"{span.pii_type}:{norm(span.text)}"
        existing = self._by_norm.get(key)
        if existing:
            existing.count += 1
            return existing.fake
        value = self._value(span)
        self._by_norm[key] = MappingEntry(span.text, value, span.pii_type)
        return value

    def apply(self, text: str, spans: Iterable[PiiSpan]) -> str:
        parts: list[str] = []
        cursor = 0
        for span in sorted(spans, key=lambda s: s.start):
            if span.start < cursor:
                continue
            parts.append(text[cursor : span.start])
            parts.append(self.fake_for(span))
            cursor = span.end
        parts.append(text[cursor:])
        return "".join(parts)

    def mapping(self) -> list[MappingEntry]:
        return list(self._by_norm.values())

    def _value(self, span: PiiSpan) -> str:
        kind, original = span.pii_type, span.text
        if kind == "name":
            name = CANONICAL["name"]
            return name.upper() if original.isupper() else name
        if kind == "phone":
            stripped = original.strip()
            if stripped.startswith("+91") or stripped.startswith("+ 91"):
                return CANONICAL["phone"]
            if stripped.startswith("+"):
                return CANONICAL["phone"]
            return "1234567645"
        if kind == "company":
            return self._company(original)
        if kind == "credit_card":
            n = CANONICAL["credit_card"]
            if " " in original:
                return " ".join(n[i : i + 4] for i in range(0, 16, 4))
            if "-" in original:
                return "-".join(n[i : i + 4] for i in range(0, 16, 4))
            return n
        if kind == "ip":
            return "2001:db8::1" if ":" in original else CANONICAL["ip"]
        if kind == "website":
            if original.lower().startswith("http"):
                return f"{original.split('://', 1)[0]}://www.example.com"
            return CANONICAL["website"]
        return CANONICAL.get(kind, "REDACTED")

    def _company(self, original: str) -> str:
        low = original.lower()
        name = CANONICAL["company"]
        if "private limited" in low or "pvt" in low:
            name += " Private Limited"
        elif re.search(r"\bltd\.?\b", low) or "limited" in low:
            name += " Limited"
        elif re.search(r"\bllp\b", low):
            name += " LLP"
        return name.upper() if original.isupper() else name
