# Evaluation report

## Setup

Detectors were scored on 1505 English records sampled from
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

Character-level accuracy (overlap gold vs predictions): **0.923**

Headline overlap numbers below treat **company separately**: the public
dataset almost never labels organizations, so every spaCy ORG hit looks like
a false positive and would dominate the micro-average. Full overall is still
in the table.

Headline (overlap, excluding company) precision **0.641**,
recall **0.337**, F1 **0.442**.

## Overlap match

| Type | Gold | Pred | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| name | 1703 | 749 | 0.327 | 0.215 | 0.259 |
| email | 640 | 626 | 0.978 | 0.956 | 0.967 |
| phone | 507 | 860 | 0.435 | 0.742 | 0.548 |
| company | 2 | 64 | 0.031 | 1.000 | 0.061 |
| address | 2115 | 312 | 0.622 | 0.112 | 0.190 |
| ssn | 662 | 69 | 0.449 | 0.047 | 0.085 |
| credit_card | 3 | 3 | 1.000 | 1.000 | 1.000 |
| dob | 625 | 151 | 0.934 | 0.226 | 0.363 |
| ip | 522 | 532 | 0.974 | 0.992 | 0.983 |
| overall | 6779 | 3366 | 0.630 | 0.337 | 0.439 |
| overall excl. company | 6777 | 3302 | 0.641 | 0.337 | 0.442 |

## Exact match

| Type | Gold | Pred | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| name | 1703 | 749 | 0.017 | 0.008 | 0.011 |
| email | 640 | 626 | 0.963 | 0.942 | 0.953 |
| phone | 507 | 860 | 0.193 | 0.327 | 0.243 |
| company | 2 | 64 | 0.031 | 1.000 | 0.061 |
| address | 2115 | 312 | 0.250 | 0.037 | 0.064 |
| ssn | 662 | 69 | 0.449 | 0.047 | 0.085 |
| credit_card | 3 | 3 | 0.667 | 0.667 | 0.667 |
| dob | 625 | 151 | 0.934 | 0.226 | 0.363 |
| ip | 522 | 532 | 0.972 | 0.990 | 0.981 |
| overall | 6779 | 3366 | 0.461 | 0.229 | 0.306 |
| overall excl. company | 6777 | 3302 | 0.470 | 0.229 | 0.308 |

## Notes

- Email / phone / IP are regex-heavy and should be the strongest rows.
- Names and companies depend on spaCy NER. Indian ALL-CAPS names in the
  prospectus are handled by a gazetteer second pass that this English
  benchmark barely exercises.
- Dates of birth are only tagged when birth-related context is nearby, so
  recall drops on gold BOD spans that are just a bare date.
- Credit cards must pass a Luhn check; random digit strings in the gold set
  that are labelled SOCIALNUMBER are not treated as cards.

HuggingFace rows: 1500. Synthetic rows: 5.

## Red Herring Prospectus run

Filled in after `python main.py redact` — the prospectus has no gold labels,
so this section is a count dump plus a spot-check, not precision/recall.

(See the counts printed by the redact command, also saved in the mapping JSON.)
