from pii_redactor.detectors.regex_rules import detect_regex, luhn_ok
from pii_redactor.spans import merge_spans
from pii_redactor.types import PiiSpan


def types_in(text: str) -> set[str]:
    return {s.pii_type for s in detect_regex(text)}


def test_email_phone():
    text = "Write to rohan.dey@gmail.com or +91 98765 43210."
    types = types_in(text)
    assert "email" in types
    assert "phone" in types


def test_ssn_and_luhn_card():
    text = "SSN 078-05-1120 and card 4111111111111111"
    types = types_in(text)
    assert "ssn" in types
    assert "credit_card" in types
    assert luhn_ok("4111111111111111")
    assert not luhn_ok("4111111111111112")


def test_ip_and_dob_context():
    text = "Date of birth 12 March 1988, host 10.0.12.45"
    types = types_in(text)
    assert "dob" in types
    assert "ip" in types


def test_bare_date_is_not_dob():
    text = "Offer dated 12 March 1988 as per the prospectus."
    assert "dob" not in types_in(text)


def test_financial_digits_not_card():
    text = "aggregating up to 4200000000 million"
    assert "credit_card" not in types_in(text)


def test_cin_pan():
    text = "CIN U28129PN1979PLC141032 PAN ABCPE1234F"
    types = types_in(text)
    assert "cin" in types
    assert "pan" in types


def test_merge_prefers_regex():
    spans = [
        PiiSpan(0, 11, "john@x.com", "name", source="ner", score=0.5),
        PiiSpan(0, 11, "john@x.com", "email", source="regex", score=1.0),
    ]
    merged = merge_spans(spans)
    assert len(merged) == 1
    assert merged[0].pii_type == "email"
