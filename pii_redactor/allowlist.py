from __future__ import annotations

import re

from pii_redactor.util import norm

REGULATOR_PHRASES: tuple[str, ...] = tuple(
    dict.fromkeys(
        (
            "SEBI", "BSE", "NSE", "RBI", "MCA", "ROC", "NCLT", "NCLAT",
            "NSDL", "CDSL", "IRDAI", "PFRDA", "CBDT", "CBIC", "GST",
            "PAN", "TAN", "DIN", "CIN", "SSN", "DOB", "URL", "HTTP",
            "HTTPS", "PDF", "LLP", "FDI", "FPI", "QIB", "QIBs", "NII",
            "NIIs", "RII", "RIIs", "HNI", "ASBA", "UPI", "IPO", "DRHP",
            "RHP", "ICDR", "FEMA", "SCRA", "SCRR", "GoI", "BRLM", "BRLMs",
            "SEBI ICDR Regulations", "ICDR Regulations", "Companies Act",
            "Companies Act, 2013", "Companies Act 2013", "Securities Act",
            "Depositories Act", "IT Act", "Income Tax Act", "BSE Limited",
            "National Stock Exchange of India Limited",
            "National Stock Exchange of India", "National Stock Exchange",
            "Bombay Stock Exchange", "Stock Exchanges", "Stock Exchange",
            "Designated Stock Exchange",
            "Securities and Exchange Board of India",
            "Reserve Bank of India", "Ministry of Corporate Affairs",
            "Registrar of Companies", "Government of India", "Union of India",
            "State of Maharashtra", "State of Gujarat", "State of Karnataka",
            "State of Tamil Nadu", "State of Delhi", "Central Government",
            "State Government", "Supreme Court", "High Court",
            "Income Tax Department", "Goods and Services Tax",
            "Book Running Lead Managers", "Book Running Lead Manager",
            "Lead Manager", "Lead Managers", "Registrar to the Offer",
            "Bankers to the Offer", "Syndicate Members", "Equity Shares",
            "Equity Share", "Fresh Issue", "Offer for Sale",
            "Red Herring Prospectus", "Draft Red Herring Prospectus",
            "Red Herring", "Prospectus", "Offer Document", "Annual Report",
            "Board of Directors", "Audit Committee",
            "Nomination and Remuneration Committee",
            "Stakeholders Relationship Committee",
            "Corporate Social Responsibility Committee",
            "Independent Director", "Independent Directors",
            "Whole-time Director", "Managing Director",
            "Chief Financial Officer", "Company Secretary",
            "Compliance Officer", "Statutory Auditors",
            "Chartered Accountants", "Limited Review", "Restated Consolidated",
            "Indian GAAP", "Ind AS", "IFRS", "USD", "INR",
            "United States", "United States of America", "Republic of India",
            "United Kingdom", "European Union", "Anchor Investors",
            "Anchor Investor", "Net Proceeds", "Gross Proceeds",
            "Promoter Group", "Promoter Selling Shareholders",
            "Promoter Selling Shareholder", "Selling Shareholders",
            "Selling Shareholder", "Mutual Funds", "Mutual Fund",
            "Senior Management", "Key Managerial Personnel", "UPI Mechanism",
            "ASBA Account", "Cap Price", "Floor Price", "Offer Price",
            "Cut-off Price", "Book Building Process", "Book Building",
            "working capital", "Working Capital", "manufacturing facilities",
            "Manufacturing Facilities", "Magnet Winding Wires",
            "Qualified Institutional Buyers", "Non-Institutional Investors",
            "Retail Individual Investors", "Revision of Bid", "Bid/Offer",
            "Bid Cum Application", "Allotment Advice",
            "Designated Intermediaries", "Self Certified Syndicate Banks",
            "Registrar and Share Transfer Agents",
            "Collecting Depository Participants",
            "Public Financial Institutions", "Scheduled Commercial Banks",
            "Alternative Investment Funds", "Foreign Portfolio Investors",
            "Qualified Foreign Investors", "Supa Facility", "Chakan Facility",
        )
    )
)

STOP_ORGS: frozenset[str] = frozenset(
    s.lower()
    for s in (
        "company", "companies", "group", "limited", "ltd", "private", "pvt",
        "inc", "llc", "corp", "corporation", "bank", "banks", "trust",
        "trusts", "act", "rules", "regulations", "regulation", "section",
        "chapter", "schedule", "annexure", "appendix", "table", "page",
        "offer", "issue", "shares", "share", "equity", "india", "indian",
        "maharashtra", "gujarat", "karnataka", "delhi", "mumbai", "pune",
        "chennai", "kolkata", "hyderabad", "bengaluru", "bangalore",
        "ahmedabad", "government", "ministry", "department", "court",
        "board", "committee", "exchange", "exchanges", "stock", "securities",
        "depository", "depositories", "registrar", "auditor", "auditors",
        "director", "directors", "promoter", "promoters", "shareholder",
        "shareholders", "investor", "investors", "bidder", "bidders",
        "public", "retail", "website", "email", "telephone", "address",
        "registered", "corporate", "office", "branch", "factory", "plant",
        "unit", "division", "business", "industry", "industries",
        "international", "national", "state", "union", "year", "years",
        "date", "dated", "financial", "fiscal", "quarter", "million",
        "crore", "lakh", "rupees", "rs", "inr", "usd", "www", "http",
        "https", "com", "in", "org", "net", "co", "the", "and", "of",
        "for", "to", "our", "we", "their", "its", "this", "that", "such",
        "any", "all", "including", "pursuant", "under", "between", "among",
    )
)

ALLOWLIST_DOMAINS: frozenset[str] = frozenset(
    {
        "sebi.gov.in", "bseindia.com", "nseindia.com", "rbi.org.in",
        "mca.gov.in", "incometax.gov.in", "gst.gov.in", "india.gov.in",
        "nic.in", "gov.in",
    }
)

_PHRASE_NORMS = {norm(p) for p in REGULATOR_PHRASES}
_SUFFIX_RE = re.compile(
    r"\b(limited|ltd\.?|private limited|pvt\.?\s*ltd\.?|inc\.?|llc|corp\.?)\b"
)


def is_allowlisted(text: str) -> bool:
    n = re.sub(r"^(the|a|an)\s+", "", norm(text))
    if not n or n in _PHRASE_NORMS or n in STOP_ORGS:
        return True
    stripped = " ".join(_SUFFIX_RE.sub("", n).split()).strip(" ,.-")
    return stripped in _PHRASE_NORMS or stripped in STOP_ORGS


def is_allowlisted_domain(host: str) -> bool:
    host = host.lower().removeprefix("www.")
    return host in ALLOWLIST_DOMAINS or any(
        host == d or host.endswith("." + d) for d in ALLOWLIST_DOMAINS
    )
