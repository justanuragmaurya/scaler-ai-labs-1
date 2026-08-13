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

Character-level accuracy (overlap gold vs predictions): **0.922**

Headline overlap numbers below treat **company separately**: the public
dataset almost never labels organizations, so every spaCy ORG hit looks like
a false positive and would dominate the micro-average. Full overall is still
in the table.

Headline (overlap, excluding company) precision **0.578**,
recall **0.486**, F1 **0.528**.

## Overlap match

| Type | Gold | Pred | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| name | 1703 | 1208 | 0.445 | 0.386 | 0.414 |
| email | 640 | 649 | 0.977 | 0.991 | 0.984 |
| phone | 507 | 882 | 0.495 | 0.866 | 0.630 |
| company | 2 | 62 | 0.032 | 1.000 | 0.062 |
| address | 2115 | 511 | 0.425 | 0.110 | 0.174 |
| ssn | 662 | 755 | 0.458 | 0.523 | 0.488 |
| credit_card | 3 | 3 | 1.000 | 1.000 | 1.000 |
| dob | 625 | 937 | 0.512 | 0.765 | 0.614 |
| ip | 522 | 519 | 0.973 | 0.967 | 0.970 |
| overall | 6779 | 5526 | 0.572 | 0.486 | 0.526 |
| overall excl. company | 6777 | 5464 | 0.578 | 0.486 | 0.528 |

## Exact match

| Type | Gold | Pred | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| name | 1703 | 1208 | 0.249 | 0.177 | 0.207 |
| email | 640 | 649 | 0.971 | 0.984 | 0.978 |
| phone | 507 | 882 | 0.253 | 0.440 | 0.321 |
| company | 2 | 62 | 0.032 | 1.000 | 0.062 |
| address | 2115 | 511 | 0.294 | 0.071 | 0.114 |
| ssn | 662 | 755 | 0.453 | 0.517 | 0.483 |
| credit_card | 3 | 3 | 0.667 | 0.667 | 0.667 |
| dob | 625 | 937 | 0.435 | 0.653 | 0.522 |
| ip | 522 | 519 | 0.971 | 0.966 | 0.968 |
| overall | 6779 | 5526 | 0.464 | 0.378 | 0.416 |
| overall excl. company | 6777 | 5464 | 0.469 | 0.378 | 0.418 |

## Notes

This run uses **Microsoft Presidio** (`en_core_web_lg`) instead of the custom spaCy NER
pass. Regex still handles email/phone/SSN/card/IP/Indian IDs. Phones sitting after
a "Social Number" label are scored as SSN.

Vs main (custom NER, no Presidio), overlap excl. company:

| | Precision | Recall | F1 |
|---|---:|---:|---:|
| main | 0.641 | 0.337 | 0.442 |
| this branch | 0.578 | 0.486 | 0.528 |

Name F1 0.26 → 0.41 (Presidio PERSON). SSN F1 0.09 → 0.49 (looser numbers next to
"social"). DOB F1 0.36 → 0.61 because DATE_TIME is mapped to dob, which also
over-predicts (937 pred vs 625 gold) and would redact ordinary prospectus dates.
Address did not improve. Email/IP stayed high.

HuggingFace rows: 1500. Synthetic rows: 5.

## Red Herring Prospectus run

Filled in after `python main.py redact` — the prospectus has no gold labels,
so this section is a count dump plus a spot-check, not precision/recall.

(See the counts printed by the redact command, also saved in the mapping JSON.)
