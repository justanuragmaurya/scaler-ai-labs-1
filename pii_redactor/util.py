from __future__ import annotations


def norm(text: str) -> str:
    return " ".join(text.lower().split())
