from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from pii_redactor.detectors.pipeline import detect_corpus
from pii_redactor.types import PiiSpan, REQUIRED_TYPES

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "ai4privacy_sample.jsonl"
SYNTHETIC = Path(__file__).resolve().parent / "synthetic_gold.jsonl"

LABEL_MAP: dict[str, str] = {
    "GIVENNAME1": "name",
    "GIVENNAME2": "name",
    "GIVENNAME": "name",
    "FIRSTNAME": "name",
    "MIDDLENAME": "name",
    "LASTNAME1": "name",
    "LASTNAME2": "name",
    "LASTNAME3": "name",
    "LASTNAME": "name",
    "SURNAME": "name",
    "EMAIL": "email",
    "TEL": "phone",
    "TELEPHONE": "phone",
    "PHONENUMBER": "phone",
    "SOCIALNUMBER": "ssn",
    "SSN": "ssn",
    "CREDITCARDNUMBER": "credit_card",
    "CREDITCARD": "credit_card",
    "CARD": "credit_card",
    "BOD": "dob",
    "DATEOFBIRTH": "dob",
    "DOB": "dob",
    "IP": "ip",
    "IPV4": "ip",
    "IPV6": "ip",
    "STREET": "address",
    "BUILDING": "address",
    "CITY": "address",
    "POSTCODE": "address",
    "ZIPCODE": "address",
    "SECADDRESS": "address",
    "COMPANYNAME": "company",
    "ORGANIZATION": "company",
    "ORG": "company",
}

def _parse_mask(raw: Any) -> list[dict]:
    if raw is None:
        return []
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError:
            return []
    if isinstance(raw, list):
        return [x for x in raw if isinstance(x, dict)]
    return []


def gold_spans(text: str, mask: Any) -> list[PiiSpan]:
    out: list[PiiSpan] = []
    for item in _parse_mask(mask):
        label = str(item.get("label") or "").upper()
        pii_type = LABEL_MAP.get(label)
        if not pii_type:
            continue
        start = int(item.get("start", -1))
        end = int(item.get("end", -1))
        value = str(item.get("value") or "")
        if value and (start < 0 or end > len(text) or text[start:end] != value):
            idx = text.find(value)
            if idx < 0:
                continue
            start, end = idx, idx + len(value)
        if start < 0 or end <= start or end > len(text):
            continue
        piece = text[start:end]
        out.append(PiiSpan(start, end, piece, pii_type, source="gold"))
    return out


def overlap(a: PiiSpan, b: PiiSpan) -> bool:
    return a.start < b.end and b.start < a.end and a.pii_type == b.pii_type


def score_spans(
    gold: list[PiiSpan], pred: list[PiiSpan], exact: bool
) -> dict[str, dict[str, int]]:
    gold = [g for g in gold if g.pii_type in REQUIRED_TYPES]
    pred = [p for p in pred if p.pii_type in REQUIRED_TYPES]
    types = set(g.pii_type for g in gold) | set(p.pii_type for p in pred) | set(REQUIRED_TYPES)
    stats: dict[str, dict[str, int]] = {
        t: {"tp_pred": 0, "tp_gold": 0, "pred": 0, "gold": 0} for t in types
    }

    def matches(p: PiiSpan, g: PiiSpan) -> bool:
        if p.pii_type != g.pii_type:
            return False
        if exact:
            return p.start == g.start and p.end == g.end
        return overlap(p, g)

    for t in types:
        g_t = [g for g in gold if g.pii_type == t]
        p_t = [p for p in pred if p.pii_type == t]
        stats[t]["gold"] = len(g_t)
        stats[t]["pred"] = len(p_t)
        stats[t]["tp_pred"] = sum(any(matches(p, g) for g in g_t) for p in p_t)
        stats[t]["tp_gold"] = sum(any(matches(p, g) for p in p_t) for g in g_t)
    return stats


def prf(tp_pred: int, n_pred: int, tp_gold: int, n_gold: int) -> dict[str, float]:
    precision = tp_pred / n_pred if n_pred else 0.0
    recall = tp_gold / n_gold if n_gold else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def token_accuracy(text: str, gold: list[PiiSpan], pred: list[PiiSpan]) -> float:
    n = len(text)
    if n == 0:
        return 1.0

    def mask(spans: list[PiiSpan]) -> list[bool]:
        flags = [False] * n
        for s in spans:
            if s.pii_type not in REQUIRED_TYPES:
                continue
            for i in range(s.start, min(s.end, n)):
                flags[i] = True
        return flags

    return sum(a == b for a, b in zip(mask(gold), mask(pred))) / n


def load_synthetic() -> list[dict]:
    if not SYNTHETIC.exists():
        return []
    rows = []
    for line in SYNTHETIC.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


def load_ai4privacy(sample_size: int, seed: int) -> list[dict]:
    if CACHE.exists():
        cached = [json.loads(l) for l in CACHE.read_text(encoding="utf-8").splitlines() if l.strip()]
        if len(cached) >= sample_size:
            return cached[:sample_size]

    from datasets import load_dataset

    ds = load_dataset("ai4privacy/pii-masking-300k", split="train", streaming=True)
    rows: list[dict] = []
    for row in ds:
        lang = str(row.get("language") or row.get("locale") or "").lower()
        source = row.get("source_text") or row.get("unmasked_text") or ""
        if not source:
            continue
        if lang and not lang.startswith("en") and lang not in {"", "english", "eng"}:
            continue
        mask = row.get("privacy_mask")
        if not _parse_mask(mask):
            continue
        mapped = gold_spans(source, mask)
        if not mapped:
            continue
        rows.append({"source_text": source, "privacy_mask": _parse_mask(mask)})
        if len(rows) >= sample_size:
            break

    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with CACHE.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return rows[:sample_size]


def _merge_stats(chunks: list[dict[str, dict[str, int]]]) -> dict[str, dict[str, int]]:
    acc: dict[str, dict[str, int]] = defaultdict(lambda: {"tp_pred": 0, "tp_gold": 0, "pred": 0, "gold": 0})
    for chunk in chunks:
        for t, s in chunk.items():
            for k, v in s.items():
                acc[t][k] += v
    return dict(acc)


def _format_table(stats: dict[str, dict[str, int]], exclude: tuple[str, ...] = ()) -> list[dict]:
    rows = []
    tot = {"tp_pred": 0, "tp_gold": 0, "pred": 0, "gold": 0}
    tot_excl = {"tp_pred": 0, "tp_gold": 0, "pred": 0, "gold": 0}
    for t in REQUIRED_TYPES:
        s = stats.get(t, {"tp_pred": 0, "tp_gold": 0, "pred": 0, "gold": 0})
        for k in tot:
            tot[k] += s[k]
            if t not in exclude:
                tot_excl[k] += s[k]
        metrics = prf(s["tp_pred"], s["pred"], s["tp_gold"], s["gold"])
        rows.append({"type": t, "gold": s["gold"], "pred": s["pred"], **metrics})

    def _overall(name: str, t: dict[str, int]) -> dict:
        return {
            "type": name,
            "gold": t["gold"],
            "pred": t["pred"],
            **prf(t["tp_pred"], t["pred"], t["tp_gold"], t["gold"]),
        }

    rows.append(_overall("overall", tot))
    if exclude:
        rows.append(_overall("overall excl. " + ", ".join(exclude), tot_excl))
    return rows


def render_markdown(
    overlap_rows: list[dict],
    exact_rows: list[dict],
    accuracy: float,
    n_docs: int,
    extra_notes: str = "",
) -> str:
    def fmt(rows: list[dict]) -> str:
        lines = [
            "| Type | Gold | Pred | Precision | Recall | F1 |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for r in rows:
            lines.append(
                f"| {r['type']} | {r['gold']} | {r['pred']} | "
                f"{r['precision']:.3f} | {r['recall']:.3f} | {r['f1']:.3f} |"
            )
        return "\n".join(lines)

    overall = next(r for r in overlap_rows if r["type"].startswith("overall excl."))
    return f"""# Evaluation report

## Setup

Detectors were scored on {n_docs} English records sampled from
[`ai4privacy/pii-masking-300k`](https://huggingface.co/datasets/ai4privacy/pii-masking-300k),
plus a small synthetic gold set for PII types that dataset barely covers
(credit cards, company names, canonical US SSNs).

Gold labels that are not one of the nine assignment types (usernames, passwords,
ID cards, sex, titles, generic DATE/TIME, etc.) are dropped. A predicted span
that hits one of those dropped labels is still a false positive against our
types, which is the conservative choice.

## Metrics

- **Overlap match:** a predicted span counts if it overlaps a gold span of the
  same type. This is the headline number. Gold first/last names are separate
  spans; spaCy often emits one PERSON span covering both, so overlap is the
  fair comparison.
- **Exact match:** start and end offsets must agree. Boundary errors show up
  here and nowhere else.
- **Accuracy** is character-level: each character is PII or not. Entity-level
  accuracy is not defined (there is no countable set of non-entities).

Character-level accuracy (overlap gold vs predictions): **{accuracy:.3f}**

Headline overlap numbers below treat **company separately**: the public
dataset almost never labels organizations, so every spaCy ORG hit looks like
a false positive and would dominate the micro-average. Full overall is still
in the table.

Headline (overlap, excluding company) precision **{overall['precision']:.3f}**,
recall **{overall['recall']:.3f}**, F1 **{overall['f1']:.3f}**.

## Overlap match

{fmt(overlap_rows)}

## Exact match

{fmt(exact_rows)}

## Notes

- Email / phone / IP are regex-heavy and should be the strongest rows.
- Names and companies depend on spaCy NER. Indian ALL-CAPS names in the
  prospectus are handled by a gazetteer second pass that this English
  benchmark barely exercises.
- Dates of birth are only tagged when birth-related context is nearby, so
  recall drops on gold BOD spans that are just a bare date.
- Credit cards must pass a Luhn check; random digit strings in the gold set
  that are labelled SOCIALNUMBER are not treated as cards.

{extra_notes}

## Red Herring Prospectus run

Filled in after `python main.py redact` — the prospectus has no gold labels,
so this section is a count dump plus a spot-check, not precision/recall.

(See the counts printed by the redact command, also saved in the mapping JSON.)
"""


def run(
    sample_size: int = 1500,
    seed: int = 42,
    use_ner: bool = True,
    out_path: str | None = "EVALUATION.md",
) -> dict:
    hf_rows = load_ai4privacy(sample_size, seed)
    syn_rows = load_synthetic()
    docs = hf_rows + syn_rows

    overlap_chunks = []
    exact_chunks = []
    acc_num = 0.0
    acc_den = 0

    texts = [row["source_text"] for row in docs]
    all_pred = detect_corpus(texts, use_ner=use_ner, shared_gazetteer=False)

    for row, pred in zip(docs, all_pred):
        text = row["source_text"]
        gold = gold_spans(text, row.get("privacy_mask"))
        overlap_chunks.append(score_spans(gold, pred, exact=False))
        exact_chunks.append(score_spans(gold, pred, exact=True))
        n = len(text)
        acc_num += token_accuracy(text, gold, pred) * n
        acc_den += n

    overlap_stats = _merge_stats(overlap_chunks)
    exact_stats = _merge_stats(exact_chunks)
    overlap_rows = _format_table(overlap_stats, exclude=("company",))
    exact_rows = _format_table(exact_stats, exclude=("company",))
    accuracy = acc_num / acc_den if acc_den else 0.0

    md = render_markdown(
        overlap_rows,
        exact_rows,
        accuracy,
        n_docs=len(docs),
        extra_notes=f"HuggingFace rows: {len(hf_rows)}. Synthetic rows: {len(syn_rows)}.",
    )
    if out_path:
        Path(out_path).write_text(md, encoding="utf-8")

    return {
        "overall": overlap_rows[-1],
        "accuracy": accuracy,
        "n_docs": len(docs),
        "overlap": overlap_rows,
        "exact": exact_rows,
        "markdown": md,
    }
