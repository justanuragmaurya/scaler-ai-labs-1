# PII redaction tool

This script reads a Word file, finds personal data (names, emails, phones, and
so on), and writes a new file where those values are fake. I built it for the
Scaler assignment on `resources/Red Herring Prospectus.docx`.

Try it here: https://scalerai.anuragmaurya.com/

## Approach

Two kinds of finding:

1. **Pattern matching** for things that look the same every time: email
   (`a@b.com`), phone, US social security number, credit card, IP address,
   Indian company/tax IDs (CIN, PAN, DIN), pin code, website. A credit card
   also has to pass a checksum, so a big share-count number in the prospectus
   is not treated as a card.
2. **Microsoft Presidio** for names, companies, addresses, and dates. Presidio
   is a library that finds people and places in English. Under it I use spaCy
   (`en_core_web_lg`), which is a language model. The assignment says Presidio
   is allowed.

I first wrote my own name finder with spaCy. It missed a lot of names, so I
switched to Presidio.

I do not use ChatGPT or any other chat model. The file never leaves the
machine (or the EC2 box, for the website).

To add a new kind of personal data: write a finder that returns a span, plug it
in, and add the fake replacement string.

## What I redact

From the assignment: names, emails, phones, company names, addresses, social
security numbers, credit cards, dates of birth, IP addresses.

Also, because this is an Indian IPO paper: CIN, PAN, DIN, 6-digit pin codes,
company websites.

I leave ticket numbers, order numbers, and share counts as they are. I do not
treat those as personal data.

SEBI, BSE, NSE, RBI and similar public names are on a skip list, so they are
not replaced with "Example Company".

## Fake values

Every name becomes the same fake name, every email the same fake email, and so
on. `output/mapping.json` still lists each original, so you can see what was
caught.

| Type | Becomes |
|---|---|
| name | John Doe (`JOHN DOE` if the original was ALL CAPS) |
| email | john.doe@example.com |
| phone | +91 12345 67645 |
| address | Imaginary Place, Street |
| company | Example Company (keeps Limited / Pvt Ltd if it was there) |

This covers body text, tables, headers, footers, and email/web links inside the
Word file. If I skip the links, the real email can still hide in the file.

## Metrics

The prospectus has no answer key, so I cannot give precision/recall on that
file. I only count hits and read through some pages.

For numbers I used a public test set where someone else already marked the
personal data. I compare my script to those marks. Full tables, with and
without Presidio, plus what Gold / Pred / Precision / Recall mean:
`EVALUATION.md`.

Headline (with Presidio; company left out of the average because that test set
almost never marks companies):

| | Meaning | Score |
|---|---|---:|
| accuracy | For each character: did I agree it is / is not personal data? Most characters are not, so this looks high. | 0.922 |
| precision | Of the things I marked, how many were actually right? | 0.578 |
| recall | Of the real personal data in the answer key, how much did I catch? | 0.486 |
| F1 | Precision and recall mixed into one number. | 0.528 |

Emails and IPs I almost always get right. Addresses I often miss, on purpose:
if I tagged every city name, "Pune" in the prospectus would get wiped.

Things I still wrongly redact in the prospectus: `ASBA Forms`, `working days`,
`Bonus Issue`, and some trade names like `Kushal Motors` treated as a person.

## Deployment

The upload page runs on an AWS EC2 machine, inside Docker:
https://scalerai.anuragmaurya.com/

## Run locally

Without Docker (needs `uv` and Python 3.12):

```bash
uv sync
uv run python main.py redact "resources/Red Herring Prospectus.docx" \
  -o "output/redacted-Red Herring Prospectus.docx" \
  --mapping output/mapping.json

uv run python main.py eval --sample 1500 --out EVALUATION.md
uv run python main.py serve   # http://127.0.0.1:8000
```

`--no-ner` turns off Presidio and uses only the pattern matching. Faster, misses
most names.

With Docker (website only, give it about 2 GB of RAM):

```bash
docker build -t pii-redactor .
docker run --rm -p 8000:8000 pii-redactor
```

Or `docker compose up --build`. Then open http://localhost:8000
