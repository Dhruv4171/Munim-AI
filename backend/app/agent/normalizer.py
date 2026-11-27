from __future__ import annotations

import re

# Colloquial Hinglish number idioms to numeric expressions
_COLLOQUIAL_NUMBERS = [
    # Lakhs
    (re.compile(r"\b(?:dhed|dedh)\s+(?:lakhs?|lacs?|lac)\b", re.I), "1.5 lakh"),
    (re.compile(r"\b(?:dhai|dhaai)\s+(?:lakhs?|lacs?|lac)\b", re.I), "2.5 lakh"),
    (re.compile(r"\b(?:sawa|sawwa)\s+(?:lakhs?|lacs?|lac)\b", re.I), "1.25 lakh"),
    (re.compile(r"\b(?:paune|pona|pauna)\s+(?:do\s+)?(?:lakhs?|lacs?|lac)\b", re.I), "1.75 lakh"),
    # Thousands (Hazar)
    (re.compile(r"\b(?:dhed|dedh)\s+(?:hazar|hazaar|thousand|k)\b", re.I), "1500"),
    (re.compile(r"\b(?:dhai|dhaai)\s+(?:hazar|hazaar|thousand|k)\b", re.I), "2500"),
    (re.compile(r"\b(?:sawa|sawwa)\s+(?:hazar|hazaar)\b", re.I), "1250"),
    # Hundreds (Sau)
    (re.compile(r"\b(?:dhed|dedh)\s+sau\b", re.I), "150"),
    (re.compile(r"\b(?:dhai|dhaai)\s+sau\b", re.I), "250"),
    # Spoken numbers before units
    (re.compile(r"\bek\s+(?:lakh|lac)\b", re.I), "1 lakh"),
    (re.compile(r"\bdo\s+(?:lakh|lac)\b", re.I), "2 lakh"),
    (re.compile(r"\bteen\s+(?:lakh|lac)\b", re.I), "3 lakh"),
    (re.compile(r"\bchar\s+(?:lakh|lac)\b", re.I), "4 lakh"),
    (re.compile(r"\bpaanch\s+(?:lakh|lac)\b", re.I), "5 lakh"),
    (re.compile(r"\bdas\s+(?:lakh|lac)\b", re.I), "10 lakh"),
    (re.compile(r"\bek\s+(?:hazar|hazaar)\b", re.I), "1000"),
    (re.compile(r"\bdo\s+(?:hazar|hazaar)\b", re.I), "2000"),
    (re.compile(r"\bteen\s+(?:hazar|hazaar)\b", re.I), "3000"),
    (re.compile(r"\bpaanch\s+(?:hazar|hazaar)\b", re.I), "5000"),
    (re.compile(r"\bdas\s+(?:hazar|hazaar)\b", re.I), "10000"),
]

# Common spelling variations and typos in financial Hinglish
_SPELLING_NORMALIZATIONS = [
    (re.compile(r"\b(?:karcha|kharach|kharchaa|karche|kharche)\b", re.I), "kharcha"),
    (re.compile(r"\b(?:slary|salry|slry|tanha|tankha|tankhwa)\b", re.I), "salary"),
    (re.compile(r"\b(?:petroll|petroal|patrol|disel)\b", re.I), "petrol"),
    (re.compile(r"\b(?:grocrey|grocerry|grocerys|kirana|kiraney)\b", re.I), "groceries"),
    (re.compile(r"\b(?:restrant|resturant|restraunt|restro)\b", re.I), "restaurant"),
    (re.compile(r"\b(?:bijlee|bijly|electrity|electrcity)\b", re.I), "bijli"),
]


def normalize_text(text: str) -> str:
    """Pre-processes text: standardizes colloquial Indian number expressions and common typos."""
    normalized = text
    for pattern, replacement in _COLLOQUIAL_NUMBERS:
        normalized = pattern.sub(replacement, normalized)
    for pattern, replacement in _SPELLING_NORMALIZATIONS:
        normalized = pattern.sub(replacement, normalized)
    return normalized

