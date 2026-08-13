# PII redaction tool

Reads a Word document, finds personally identifiable information, and writes a copy where each value is replaced with a shared placeholder (every name becomes John Doe, every email john.doe@example.com). Built for the Scaler enterprise-data assignment against `resources/Red Herring Prospectus.docx`.

## What it detects

Required: full names, emails, phones, company names, mailing addresses, SSNs, credit cards, dates of birth, IP addresses.

Also treated as sensitive, because this is an Indian prospectus: CIN, PAN, DIN, 6-digit PIN codes, and company websites. Ticket/order numbers are left alone. SEBI, BSE, NSE, RBI and similar public references are allowlisted so they are not rewritten as fake companies.

## How it works

Structured types (email, phone, SSN, card, IP, CIN/PAN/DIN, websites) go through regex. Cards must pass a Luhn check so share counts and rupee figures are not treated as PANs-of-a-different-kind. Dates become DOBs only when birth-related words sit nearby.

Names, companies and addresses go through spaCy `en_core_web_lg` NER. After the first pass, every 2+ token PERSON/ORG is searched again case-insensitively, which is what catches `KUSHAL SUBBAYYA HEGDE` once the title-case form has been seen.

Every hit of a type is rewritten to the same placeholder: names → John Doe, emails → john.doe@example.com, phones → +91 12345 67645, addresses → Imaginary Place, Street. ALL-CAPS names become JOHN DOE. Company suffixes (Limited / Pvt Ltd) are kept. The mapping JSON still lists each original.

Docx rewriting walks body paragraphs, tables, headers and footers. Detection runs on concatenated run text; replacements are projected back onto `w:r` nodes, including runs nested in hyperlinks. `mailto:` and `http` relationship targets are rewritten too, otherwise the real email survives in the XML.

To add a PII type: write a detector that returns `PiiSpan` objects, register it in `detect_regex` or `detect_ner_many`, and add a key to `CANONICAL` in `ReplacementEngine`. Span merge already prefers regex over NER on overlap.

## Run

```bash
uv sync
uv run python main.py redact "resources/Red Herring Prospectus.docx" \
  -o "output/redacted-Red Herring Prospectus.docx" \
  --mapping output/mapping.json

uv run python main.py eval --sample 1500 --out EVALUATION.md
uv run python main.py serve   # http://127.0.0.1:8000
```

`--no-ner` skips spaCy (faster, misses most names).

## Tradeoffs I actually hit

- NER tags random noun phrases as ORG. I require a company suffix or a short Title-Case span without function words. Recall on odd trade names drops; precision on a legal document is otherwise unusable.
- The ai4privacy gold set almost never labels companies, so ORG predictions look like false positives there. EVALUATION.md reports overall with and without company for that reason.
- Gold SOCIALNUMBER values are often 9 bare digits or European IDs. I only fire on `xxx-xx-xxxx` (or 9 digits next to "social security"), which tanks SSN recall on that benchmark and is the right call on a prospectus full of numbers.
- Address gold in the benchmark is fragmented (`163`, `Barry`, `CM21`). I skip single-token cities, so address recall on that set is low by design.
- When a span crosses differently-styled runs, the fake text is written into the first run. Fine for redaction, ugly if someone was highlighting one letter.
- Remaining false positives on the prospectus: `ASBA Forms`, `working days`, `Bonus Issue`, a couple of `Kushal Motors`-style trade names tagged as people. Email/phone/CIN/website rows were clean.

## Deliverables

| File | What |
|---|---|
| `pii_redactor/` | source |
| `output/redacted-Red Herring Prospectus.docx` | redacted prospectus |
| `output/mapping.json` | original → fake audit trail |
| `EVALUATION.md` | accuracy / precision / recall |
| `decisions.md` | why this design |
| `app/` | optional upload UI |
