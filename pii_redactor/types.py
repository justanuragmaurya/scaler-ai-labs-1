from __future__ import annotations

from dataclasses import dataclass, field

REQUIRED_TYPES = (
    "name",
    "email",
    "phone",
    "company",
    "address",
    "ssn",
    "credit_card",
    "dob",
    "ip",
)

PII_TYPES = REQUIRED_TYPES + ("cin", "pan", "din", "pincode", "website")
REGEX_TYPES = frozenset(t for t in PII_TYPES if t not in {"name", "company", "address"})


@dataclass(frozen=True)
class PiiSpan:
    start: int
    end: int
    text: str
    pii_type: str
    source: str = "regex"
    score: float = 1.0

    def __post_init__(self) -> None:
        if self.start < 0 or self.end < self.start:
            raise ValueError(f"invalid span bounds: {self.start}:{self.end}")

    @property
    def length(self) -> int:
        return self.end - self.start


@dataclass
class MappingEntry:
    original: str
    fake: str
    pii_type: str
    count: int = 1

    def as_dict(self) -> dict[str, str | int]:
        return {
            "original": self.original,
            "fake": self.fake,
            "pii_type": self.pii_type,
            "count": self.count,
        }


@dataclass
class RedactionResult:
    redacted_text: str
    spans: list[PiiSpan]
    mapping: list[MappingEntry] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
