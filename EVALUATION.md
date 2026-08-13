# Evaluation report

The prospectus has no answer key, so I cannot score it with these numbers. I only
count hits and spot-check (`output/mapping.json`).

For scores I used a public test set: 1500 English rows from
[`ai4privacy/pii-masking-300k`](https://huggingface.co/datasets/ai4privacy/pii-masking-300k)
plus 5 extra rows I wrote for cards and US SSNs. Someone else already marked the
personal data in those rows. I compare my script to those marks.

## What the columns mean

Imagine a marked exam.

- **Gold** = how many personal-data pieces are in the answer key. Example: the
  text has 640 emails marked. Gold for email is 640.
- **Pred** = how many pieces my script said were that type. If I found 626
  emails, Pred is 626.
- **Precision** = of the things I marked, how many were actually right. 0.98
  means almost everything I tagged as email really was an email. 0.33 means a
  lot of my "names" were not names.
- **Recall** = of the real pieces in the answer key, how many I caught. 0.96
  means I found almost all emails. 0.21 means I missed most names.
- **F1** = one number that mixes precision and recall. High only if both are
  decent.
- **Accuracy** = look at every character: did I agree with the answer key on
  "this is personal data" vs "this is not". Most characters are not personal
  data, so accuracy looks high even when I miss many names.

**Overlap** vs **Exact**: overlap counts a hit if my span covers the same text
as the answer key, even if I took "Jane Doe" and they marked "Jane" and "Doe"
apart. Exact needs the same start and end letters. Overlap is the fair score
here. Exact is stricter and looks worse on names.

**Company** is almost never marked in this test set (only 2 gold). So every
company I find looks "wrong". The headline ignores company for that reason.

Current code uses Presidio. I also kept the older run (my own spaCy NER, no
Presidio) so you can see the difference.

## Summary (overlap, company left out)

| Run | Accuracy | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Without Presidio (custom spaCy NER) | 0.923 | 0.641 | 0.337 | 0.442 |
| With Presidio | 0.922 | 0.578 | 0.486 | 0.528 |

With Presidio I catch more (recall 0.34 → 0.49) and F1 goes up. I also mark
more extra stuff, so precision falls a bit (0.64 → 0.58). Names and SSNs get
better. Address does not. Dates of birth look better because Presidio tags many
dates, which can also redact normal dates in the prospectus.

## Without Presidio (custom spaCy NER)

Regex for email / phone / SSN / card / IP. spaCy `en_core_web_lg` for names,
companies, addresses. DOB only if birth words sit nearby. Strict US SSN shape.

### Overlap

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

### Exact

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

## With Presidio

Regex still handles email / phone / SSN / card / IP / Indian IDs. Presidio
(`en_core_web_lg`) handles names, companies, addresses, dates. A number after
"Social Number" is scored as SSN.

### Overlap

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

### Exact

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

- Email and IP stay high in both runs. They are regex.
- Name F1 0.26 → 0.41 with Presidio PERSON.
- SSN F1 0.09 → 0.49. Gold SOCIALNUMBER is often not `xxx-xx-xxxx`.
- Address gold is split (building / street / city / pin). I skip single-token
  cities so "Pune" in the prospectus is not wiped. Address F1 stays ~0.17–0.19.
- Company gold has 2 spans. Ignore that row.
- Prospectus has no gold labels. Counts and a spot-check are in
  `output/mapping.json`. Wrong hits I still see: `ASBA Forms`, `working days`,
  `Bonus Issue`, some `Kushal Motors`-style names.
