# Design Decisions

This document records every significant decision made for the PII Redaction Tool assignment, the alternatives considered, and why we chose what we chose.

---

## 1. Detection approach: custom spaCy NER + regex pipeline

**Chosen:** A hand-built pipeline combining spaCy `en_core_web_lg` NER (for names, companies, addresses) with hand-written regex detectors (for emails, phones, SSNs, credit cards, IPs, DOBs, Indian identifiers).

**Alternatives considered:**

| Option | Pros | Cons |
|---|---|---|
| Microsoft Presidio | Battle-tested, built-in recognizers, anonymizer included | Heavy dependency; most logic hidden inside the framework, so less of *our* code to evaluate; customizing for Indian formats still requires writing recognizers anyway |
| Pure regex + gazetteers | Simple, fast, fully deterministic | Weak on unstructured PII — names, company names, and free-form addresses cannot be reliably matched by patterns alone |
| LLM-based detection | Potentially highest recall, handles context well | Slow on a 400-page document, non-deterministic (hard to reproduce eval numbers), API cost, risk of sending PII to a third party |
| Custom spaCy + regex (chosen) | Full control and transparency; regex gives near-perfect precision on structured PII, NER covers unstructured PII; every design choice is our own code, which the assignment explicitly grades ("code quality... how you'd extend it") | More code to write; NER quality caps recall on names/orgs |

**Why it's better here:** The assignment grades code quality and extensibility, not just output. A custom pipeline shows the architecture (detector interface, span merging, replacement engine) explicitly. Structured PII (emails, phones, cards, SSNs, IPs) is best handled by regex regardless of framework — the ML value-add is only for names/orgs/addresses, and spaCy provides that at a fraction of Presidio's dependency weight. Extending to a new PII type is one new detector class, which makes a clean README story.

---

## 2. Evaluation dataset: ai4privacy pii-masking benchmark

**Chosen:** Benchmark precision/recall/accuracy on an English sample (~1,000–2,000 records) of the `ai4privacy/pii-masking-300k` dataset (HuggingFace), with labels mapped to our 9 PII types.

**Alternatives considered:**

- **Hand-label the Red Herring Prospectus itself.** Most honest for the actual run, but ~4,000 paragraphs make full annotation infeasible in 24 hours, and the document contains **zero** instances of 4 of the 9 required PII types (SSNs, credit cards, DOBs, IP addresses) — recall for those types would be undefined (0/0).
- **Synthetic Faker-generated test document.** Ground truth is free and covers all types, but it tests the detectors against the same generator family used for replacement — circular and unrealistically easy.
- **ai4privacy dataset (chosen).** Independently labeled, covers all 9 PII types including the 4 missing from the RHP, large enough for stable metrics, and widely used so the numbers are comparable to published baselines.

**Why it's better here:** It's the only option that yields defensible recall numbers for every required PII type. The evaluation report will still include a section on the RHP run (counts per type, spot-check findings) so the real document isn't ignored — it just can't be the source of the headline metrics.

---

## 3. Replacement strategy: one placeholder per PII type

**Chosen:** Every detected value of a given type is rewritten to the same dummy: John Doe, john.doe@example.com, +91 12345 67645, Imaginary Place, Street, and so on.

**Why:** The assignment examples are dummy people (`John Doe`, `john.doe@example.com`). A single placeholder per type is easier to scan in the redacted prospectus than hundreds of distinct Faker names, and it still removes the original PII. The mapping JSON still records every original string.

Format is preserved where it is cheap: ALL-CAPS names become `JOHN DOE`, `+91` phones stay `+91`, company names keep Limited / Pvt Ltd, websites keep `http` vs `www`.

---

## 4. Scope of "PII": Indian identifiers and company websites included

**Chosen:** Beyond the 9 required types, treat CIN, PAN, DIN, and 6-digit Indian pin codes as sensitive; also redact company website domains alongside company names.

**Alternatives:** Stick strictly to the 9 listed types.

**Why:** The assignment invites explicit choices on borderline items ("reasonable either way, just be explicit"). This is an Indian regulatory document — CIN/PAN/DIN uniquely identify companies and individuals exactly the way SSNs do in the US context, so excluding them would leave the document effectively unredacted. Company websites contain the company name in the domain, so leaving `www.kshinternational.com` intact while redacting "KSH International Limited" would defeat the purpose. All of this is documented in the README as a deliberate scope decision.

---

## 5. Regulator and statute allowlist

**Chosen:** A small allowlist of regulators, exchanges, and laws (SEBI, BSE, NSE, RBI, Companies Act, SEBI ICDR Regulations, etc.) that NER tags as ORG but that we deliberately do **not** redact.

**Alternative:** Redact every ORG entity uniformly.

**Why:** These are not confidential — they are legally required public references, and redacting them (a) tanks precision against any reasonable ground truth and (b) makes the document nonsensical ("listed on [FakeCorp Ltd]" instead of "listed on BSE"). The allowlist is a single editable list, so the trade-off is transparent and reversible.

---

## 6. Credit card detection: Luhn checksum validation

**Chosen:** Candidate 13–19 digit sequences must pass the Luhn checksum before being classified as credit card numbers.

**Alternative:** Match any 13–19 digit sequence.

**Why:** A financial prospectus is full of long digit sequences (monetary amounts, share counts, application numbers). Raw digit-length matching would produce massive false positives and destroy precision. Luhn filtering keeps recall on genuine card numbers (all real cards pass Luhn) while rejecting almost all financial figures.

---

## 7. DOB detection: context-gated dates

**Chosen:** Dates are classified as dates of birth only when birth-context keywords ("born", "date of birth", "DOB", "d.o.b.") appear nearby; the ai4privacy benchmark additionally exercises labeled DOB formats.

**Alternative:** Treat all dates as potential DOBs.

**Why:** The prospectus contains hundreds of dates (offer dates, certificate dates, fiscal years). Redacting all of them would be precision suicide and would corrupt non-PII content the assignment explicitly warns about.

---

## 8. Docx handling: python-docx with cross-run span replacement

**Chosen:** Read and rewrite the docx with `python-docx`, covering body paragraphs, tables, headers, and footers. Detection runs on concatenated paragraph text; an offset map projects each matched span back onto the underlying `w:r` runs, editing run texts in place.

**Alternatives considered:**

- **Extract to plain text, redact, write a fresh docx.** Much simpler, but loses all formatting, tables, and structure — a 400-page prospectus reduced to a wall of text is a materially worse deliverable.
- **Raw XML string manipulation on `document.xml`.** Preserves everything but is extremely fragile: PII strings are split across XML runs with arbitrary boundaries, and naive string replacement corrupts the XML.
- **python-docx with run-offset mapping (chosen).** Preserves formatting and document structure while still allowing detection on full paragraph text (necessary because names and addresses routinely span multiple runs).

**Known limitation (documented):** When a span crosses runs with different formatting, the replacement text is written into the first run of the span; character-level formatting inside a replaced span may be simplified. Acceptable for a redaction tool.

---

## 9. Metrics definitions: entity-level P/R/F1 plus token-level accuracy

**Chosen:** Report per-type and overall entity-level precision, recall, and F1 (both exact-span and overlap-match variants), plus token-level accuracy.

**Why the split:** "Accuracy" requires true negatives, which don't exist at the entity level (there is no countable set of "non-entities"). At the token level, every non-PII token is a true negative, so accuracy is well-defined there. Reporting both exact and overlap matching is standard for NER-style evaluation and shows honesty about boundary errors (e.g. detecting "Kushal Hegde" inside "Kushal Subbayya Hegde"). The evaluation report explains this methodology explicitly, which the assignment asks for.

---

## 10. Bonus web app: FastAPI + single static page

**Chosen:** After core deliverables are complete, add a FastAPI service (`POST /redact` upload endpoint + `GET /` static page) with a no-build-step vanilla JS page: drag-and-drop upload, table of detected PII (type, original, fake), download of the redacted file.

**Alternatives considered:**

- **No web app.** Safe, but the upload UI is a cheap, high-visibility demonstration of the pipeline's reusability.
- **Separate React/Next/Vite frontend.** Nicer DX for a real product, but adds a build step, a second process, and node tooling — significant reviewer friction for a 24-hour assignment demo.
- **FastAPI + static page (chosen).** One process, one command to run (`uv run uvicorn app.server:app`), zero build tooling.

**Design constraint:** Both the CLI and the API are thin callers of the same `redact_document()` function in the core package. No database, no auth; uploads are processed in a temp directory and cleaned up. This doubles as the extensibility narrative for the README.

**Sequencing decision:** The web app is explicitly last. The graded deliverables (script, redacted docx, README, evaluation report) must be complete first; if time runs out, the submission is still whole.

---

## 11. Tooling: Python 3.12 + uv

**Chosen:** Keep the existing `uv`-managed project (Python 3.12 pinned via `.python-version`, deps in `pyproject.toml`).

**Why:** Already set up in the repo; `uv` gives reproducible installs and a one-command run (`uv run ...`) for the reviewer. Dependencies: `spacy` (+ `en_core_web_lg`), `python-docx`, `datasets`, `fastapi`, `uvicorn`, `python-multipart`.
