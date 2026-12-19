"""Portal-agnostic parsers: price, area, land size, property type, amenity flags.

All parsers return None when nothing usable is found. They never guess silently:
where an assumption is made (e.g. currency defaulting to KES) it is reported.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

SQFT_TO_SQM = 0.092903
ACRE_TO_SQM = 4046.8564224
HECTARE_TO_ACRE = 2.47105

_NUM = r"\d[\d,]*(?:\.\d+)?"
_MULT = {
    "k": 1e3, "thousand": 1e3,
    "m": 1e6, "mn": 1e6, "million": 1e6,
    "b": 1e9, "bn": 1e9, "billion": 1e9,
}


def _to_float(num: str) -> float:
    return float(num.replace(",", ""))


# ---------------------------------------------------------------- price
@dataclass(frozen=True)
class ParsedPrice:
    amount: float
    currency: str            # "KES" or "USD"
    currency_assumed: bool   # True if no currency marker was found (KES assumed)


_PRICE_RE = re.compile(
    rf"(?P<num>{_NUM})(?:\s*(?P<mult>billion|bn|b|million|mn|m|thousand|k)\b)?", re.I
)
_USD_RE = re.compile(r"\busd\b|us\$|\$|\bdollars?\b", re.I)
_KES_RE = re.compile(r"\b(?:kes|kshs?)\b|kenya\s+shillings?", re.I)
_RENT_RE = re.compile(
    r"per\s+month|/\s*month|\bpcm\b|\bp\.?m\.?\b|\bmonthly\b|\bto\s+let\b|\bfor\s+rent\b",
    re.I,
)


def parse_price(text) -> ParsedPrice | None:
    if text is None:
        return None
    s = str(text)
    m = _PRICE_RE.search(s)
    if not m:
        return None
    amount = _to_float(m.group("num"))
    mult = m.group("mult")
    if mult:
        amount *= _MULT[mult.lower()]
    if _USD_RE.search(s):
        return ParsedPrice(amount, "USD", False)
    if _KES_RE.search(s):
        return ParsedPrice(amount, "KES", False)
    return ParsedPrice(amount, "KES", True)


def to_kes(amount: float, currency: str, usd_to_kes_rate: float) -> float:
    if currency == "USD":
        return amount * usd_to_kes_rate
    return amount


def looks_like_rent(text) -> bool:
    """Use on the price field or title. 'pm' can false-positive on times of day."""
    return bool(text) and bool(_RENT_RE.search(str(text)))


# ----------------------------------------------------------- floor area
_AREA_RE = re.compile(
    rf"(?P<num>{_NUM})\s*(?P<unit>"
    r"sq\.?\s*ft|sqft|square\s*(?:feet|foot)|ft2|ft²|"
    r"sq\.?\s*m(?:etres?|eters?)?|sqm|m2|m²|square\s*met(?:re|er)s?"
    r")(?![a-z])",
    re.I,
)


def parse_floor_area_sqm(text) -> float | None:
    if text is None:
        return None
    m = _AREA_RE.search(str(text))
    if not m:
        return None
    value = _to_float(m.group("num"))
    unit = m.group("unit").lower()
    if "ft" in unit or "feet" in unit or "foot" in unit:
        return value * SQFT_TO_SQM
    return value


# ------------------------------------------------------------ land size
_FRAC_WORDS = (
    (re.compile(r"\bhalf\s+(?:an?\s+)?acre", re.I), 0.5),
    (re.compile(r"\bquarter\s+(?:of\s+)?(?:an?\s+)?acre", re.I), 0.25),
    (re.compile(r"\beighth\s+(?:of\s+)?(?:an?\s+)?acre", re.I), 0.125),
    (re.compile(r"\bthird\s+(?:of\s+)?(?:an?\s+)?acre", re.I), 1 / 3),
)
_FRAC_RE = re.compile(r"(\d+)\s*/\s*(\d+)\s*(?:of\s+)?(?:an?\s+)?acres?\b", re.I)
_ACRE_RE = re.compile(rf"(?P<num>{_NUM})\s*acres?\b", re.I)
_HA_RE = re.compile(rf"(?P<num>{_NUM})\s*(?:ha|hectares?)\b", re.I)
_LAND_SQM_RE = re.compile(rf"(?P<num>{_NUM})\s*(?:sqm|m2|m²|sq\.?\s*m)(?![a-z])", re.I)
_LAND_SQFT_RE = re.compile(rf"(?P<num>{_NUM})\s*(?:sq\.?\s*ft|sqft)(?![a-z])", re.I)


def parse_land_size_acres(text) -> float | None:
    """Convert a LAND-size field to decimal acres. Use only on land fields,
    never on floor-area fields (sqm is ambiguous otherwise)."""
    if text is None:
        return None
    s = str(text)
    for pat, val in _FRAC_WORDS:
        if pat.search(s):
            return val
    m = _FRAC_RE.search(s)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return a / b if b else None
    m = _ACRE_RE.search(s)
    if m:
        return _to_float(m.group("num"))
    m = _HA_RE.search(s)
    if m:
        return _to_float(m.group("num")) * HECTARE_TO_ACRE
    m = _LAND_SQM_RE.search(s)
    if m:
        return _to_float(m.group("num")) / ACRE_TO_SQM
    m = _LAND_SQFT_RE.search(s)
    if m:
        return _to_float(m.group("num")) * SQFT_TO_SQM / ACRE_TO_SQM
    return None


# ---------------------------------------------------------------- counts
def parse_bedrooms(text) -> int | None:
    if text is None:
        return None
    s = str(text).lower()
    if re.search(r"\bstudio\b|\bbedsit(?:ter)?\b", s):
        return 0
    m = re.search(r"\d+", s)
    return int(m.group()) if m else None


def parse_int(text) -> int | None:
    if text is None:
        return None
    m = re.search(r"\d+", str(text))
    return int(m.group()) if m else None


# --------------------------------------------------------- property type
_TYPE_RULES = (
    ("penthouse", re.compile(r"\bpenthouses?\b", re.I)),
    ("studio", re.compile(r"\bstudios?\b", re.I)),
    ("maisonette", re.compile(r"\bmaisonettes?\b", re.I)),
    ("townhouse", re.compile(r"\btown\s?houses?\b|\btownhomes?\b", re.I)),
    ("bungalow", re.compile(r"\bbungalows?\b", re.I)),
    ("villa", re.compile(r"\bvillas?\b", re.I)),
    ("apartment", re.compile(r"\bapartments?\b|\bflats?\b|\bapt\b", re.I)),
    (
        "standalone_house",
        re.compile(r"\bmansions?\b|\bdetached\b|\bstand[\s\-]?alone\b|\bhouses?\b|\bhomes?\b", re.I),
    ),
)
_LAND_RE = re.compile(r"\b(?:plots?|land|acres?)\b", re.I)


def classify_property_type(title, description=None) -> str | None:
    """Rule-based. Title first, then the first 300 chars of the description.
    Hand-audit a sample: portals label these inconsistently."""
    for text in (title, (description or "")[:300] if description else None):
        if not text:
            continue
        for label, pat in _TYPE_RULES:
            if pat.search(str(text)):
                return label
    return None


def looks_like_land_only(title) -> bool:
    """True for titles like '1/4 acre plot for sale' with no building word."""
    if not title:
        return False
    return bool(_LAND_RE.search(str(title))) and classify_property_type(title) is None


# ------------------------------------------------------- text / amenities
_CURRENCY_TOKENS = re.compile(r"\b(?:kes|kshs?|usd)\b|us\$|\$", re.I)
_NUMBER_TOKENS = re.compile(
    r"\d[\d,\.]*(?:\s*(?:million|mn|bn|k|m)\b)?", re.I
)


def mask_numbers(text) -> str:
    """Strip currency tokens and numbers so price information in free text
    cannot leak into text-derived features."""
    if not text:
        return ""
    s = _CURRENCY_TOKENS.sub(" ", str(text))
    return _NUMBER_TOKENS.sub(" ", s)


_AMENITY_PATTERNS = {
    "has_dsq": re.compile(
        r"\bdsq\b|\bservants?[\s\-]*quarters?\b|\bboys?[\s\-]*quarters?\b"
        r"|\bsq\b(?!\s*(?:ft|feet|m\b|metre|meter))",
        re.I,
    ),
    "is_gated_community": re.compile(r"\bgated\b", re.I),
    "all_ensuite": re.compile(r"\ball\b(?:\s+\w+){0,3}\s+en[\s\-]?suite", re.I),
    "has_borehole": re.compile(r"\bbore[\s\-]?holes?\b", re.I),
    "has_backup_generator": re.compile(r"\bgenerator\b", re.I),
    "has_swimming_pool": re.compile(r"\bswimming[\s\-]*pool\b|\bpool\b(?!\s*table)", re.I),
    "has_elevator": re.compile(r"\belevators?\b|\blifts?\b", re.I),
}
AMENITY_COLUMNS = tuple(_AMENITY_PATTERNS)


def extract_amenity_flags(title=None, description=None) -> dict[str, int]:
    """Numbers are masked first. 'lift' is ambiguous in prose: spot-check it."""
    text = mask_numbers(f"{title or ''} . {description or ''}")
    return {name: int(bool(p.search(text))) for name, p in _AMENITY_PATTERNS.items()}
