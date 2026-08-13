# PII redaction tool

Reads a Word file, finds personal data, and writes a redacted copy. Built for the Scaler assignment on `resources/Red Herring Prospectus.docx`.

Live app: https://scalerai.anuragmaurya.com/

## Approach

Regex for data with a clear shape: email, phone, SSN, card, IP, CIN, PAN, DIN, pin code, website. Cards need a Luhn check so share counts are not treated as cards.

Microsoft Presidio (spaCy `en_core_web_lg`) for names, companies, addresses, and dates. I first tried my own spaCy NER. Names were weak, so I switched. Presidio is allowed by the assignment.

No LLM. Nothing is sent outside the machine.

To add a type: return a `PiiSpan`, register it in regex or the Presidio mapper, add a dummy in `CANONICAL`.

## What I redact

Required: names, emails, phones, companies, addresses, SSNs, credit cards, dates of birth, IPs.

Also: CIN, PAN, DIN, Indian pin codes, company websites.

Left alone: ticket numbers, order numbers, share counts. SEBI / BSE / NSE / RBI stay on an allowlist so they are not turned into fake companies.

## Fake values

Same dummy for every hit of a type. `output/mapping.json` still lists each original.

| Type | Becomes |
|---|---|
| name | John Doe (`JOHN DOE` if ALL CAPS) |
| email | john.doe@example.com |
| phone | +91 12345 67645 |
| address | Imaginary Place, Street |
| company | Example Company (keeps Limited / Pvt Ltd) |

Body, tables, headers, footers, and `mailto:` / `http` links are all rewritten.

## Metrics

The prospectus has no gold labels, so I score on 1500 English rows from HuggingFace `ai4privacy/pii-masking-300k` (plus 5 synthetic rows). Overlap match, company left out (that set almost never labels companies):

| | |
|---|---|
| accuracy | 0.922 |
| precision | 0.578 |
| recall | 0.486 |
| F1 | 0.528 |

Email / IP are strong (~0.97 F1). Address is weak. I skip bare city names so "Pune" in the prospectus is not wiped. Full tables (with and without Presidio): `EVALUATION.md`.

Wrong hits I still see on the prospectus: `ASBA Forms`, `working days`, `Bonus Issue`, some `Kushal Motors`-style names.

## Deployment

Upload UI on AWS EC2, Docker: https://scalerai.anuragmaurya.com/

## Run locally

Without Docker:

```bash
uv sync
uv run python main.py redact "resources/Red Herring Prospectus.docx" \
  -o "output/redacted-Red Herring Prospectus.docx" \
  --mapping output/mapping.json

uv run python main.py eval --sample 1500 --out EVALUATION.md
uv run python main.py serve   # http://127.0.0.1:8000
```

`--no-ner` skips Presidio (regex only).

With Docker (web UI only, needs ~2 GB RAM):

```bash
docker build -t pii-redactor .
docker run --rm -p 8000:8000 pii-redactor
```

Or `docker compose up --build`. Then open http://localhost:8000
