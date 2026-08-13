# PII redaction tool

This script reads `resources/Red Herring Prospectus.docx`, finds personal data, and writes a redacted Word file. Each type of data is replaced with one fake value. All names become John Doe. All emails become john.doe@example.com. Phones become +91 12345 67645.

## Approach

I used regex plus Microsoft Presidio.

Regex handles things with a clear shape: email, phone, SSN, credit card, IP, CIN, PAN, DIN, pin code, website. Credit cards must pass a Luhn check so big share counts in the prospectus are not treated as cards.

Presidio (with spaCy `en_core_web_lg`) handles names, companies, addresses, and dates. I first tried my own spaCy NER. It missed a lot of names. Presidio was better on names, so I kept it.

I do not send the document to any LLM or outside API. Everything runs locally.

## What I redact

The nine types from the assignment: names, emails, phones, company names, addresses, SSNs, credit cards, dates of birth, IP addresses.

I also redact CIN, PAN, DIN, Indian pin codes, and company websites. This is an Indian IPO paper, so those are personal / company identifiers too.

Ticket numbers, order numbers, and share counts are left as they are. I did not treat them as PII.

SEBI, BSE, NSE, RBI and similar public names are on an allowlist. They should not be turned into "Example Company".

## Fake values

Same dummy for every hit of a type:

- name: John Doe (JOHN DOE if the original was ALL CAPS)
- email: john.doe@example.com
- phone: +91 12345 67645
- address: Imaginary Place, Street
- company: Example Company (keeps Limited / Pvt Ltd if it was there)

`output/mapping.json` still lists every original string, so you can see what was caught.

The Word rewrite covers body text, tables, headers and footers. `mailto:` and `http` links are updated too, otherwise the real email stays in the XML.

## Evaluation

The prospectus has no gold labels, so I cannot compute precision / recall on it. I only count hits and spot-check. That count is in `output/mapping.json`.

For numbers I used 1500 English rows from HuggingFace `ai4privacy/pii-masking-300k`, plus 5 small synthetic rows for cards and US SSNs. Labels like username and password are ignored. I map the rest to the nine assignment types.

I report overlap match (spans can touch, not must be exact), exact match, and character-level accuracy.

Current code (Presidio) on that set, overlap, company left out because the dataset almost never labels companies:

- accuracy: 0.922
- precision: 0.578
- recall: 0.486
- F1: 0.528

Full tables: `EVALUATION-presidio.md`. `EVALUATION.md` is the older spaCy-only run (F1 0.44).

## Did I catch everything? (recall)

No. Address recall on the public set is low. Many gold "addresses" are just a house number or a city name. I skip most of those on purpose so "Pune" in the prospectus is not wiped.

SSNs in that dataset are often European IDs, not `xxx-xx-xxxx`. I only fire on SSN-like numbers when words like "social number" sit nearby. That keeps random 9-digit figures in the prospectus safe, and it misses some gold SSNs.

## Did I redact extra stuff? (precision)

On the prospectus I still see a few wrong hits: `ASBA Forms`, `working days`, `Bonus Issue`, and some trade names like `Kushal Motors` tagged as a person. Email, phone, CIN and website rows looked clean when I checked.

Presidio also tags many dates as date of birth. That helps the eval set. It can over-redact normal dates in the prospectus.

I did not redact ticket / order numbers.

## How to add a new PII type

1. Return `PiiSpan` objects from a regex function, or map a Presidio label in `pii_redactor/detectors/presidio.py`.
2. Plug it into `detect_regex` or the Presidio mapper.
3. Add the dummy string in `CANONICAL` inside `ReplacementEngine`.

Overlap merge already prefers regex when two hits cover the same text.

## Run

```bash
uv sync
uv run python main.py redact "resources/Red Herring Prospectus.docx" \
  -o "output/redacted-Red Herring Prospectus.docx" \
  --mapping output/mapping.json

uv run python main.py eval --sample 1500 --out EVALUATION-presidio.md
uv run python main.py serve   # http://127.0.0.1:8000
```

`--no-ner` skips Presidio and runs regex only.

## Docker (web UI)

The upload page is live on an AWS EC2 instance, running this Docker image:

http://15.206.149.158:8000/

I have not pointed a domain at it yet. Namecheap (the DNS I use) has been down for about 8 hours.

To run it yourself:

```bash
docker build -t pii-redactor .
docker run --rm -p 8000:8000 pii-redactor
```

Or `docker compose up --build`. Then open http://localhost:8000

The image is only the upload app. It skips HuggingFace / eval libraries. It still needs spaCy `en_core_web_lg`, so the image is a few hundred MB and wants about 2 GB RAM. First start loads Presidio once, then uploads reuse it.

## Files

- `pii_redactor/` — source
- `output/redacted-Red Herring Prospectus.docx` — redacted prospectus
- `output/mapping.json` — original to fake list
- `EVALUATION-presidio.md` — accuracy, precision, recall
- `app/` — small upload page (optional)
