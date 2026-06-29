from __future__ import annotations

import re

CANADA_LOCATION_SIGNALS = [
    "canada",
    "canadian",
    "toronto",
    "vancouver",
    "montreal",
    "calgary",
    "ottawa",
    "edmonton",
    "winnipeg",
    "quebec",
    "québec",
    "ontario",
    "alberta",
    "british columbia",
    "manitoba",
    "saskatchewan",
    "nova scotia",
    "new brunswick",
    "newfoundland",
    "prince edward island",
    "northwest territories",
    "nunavut",
    "yukon",
    "mississauga",
    "brampton",
    "hamilton",
    "kitchener",
    "waterloo",
    "london, on",
    "markham",
    "surrey",
    "burnaby",
    "halifax",
    "victoria",
    "regina",
    "saskatoon",
    ", on",
    ", bc",
    ", ab",
    ", qc",
    ", mb",
    ", sk",
    ", ns",
    ", nb",
    ", nl",
    ", pe",
    ", nt",
    ", nu",
    ", yt",
]

USA_LOCATION_SIGNALS = [
    "united states",
    "usa",
    "u.s.",
    "u.s.a",
    ", us",
    " texas",
    " california",
    "new york",
    " florida",
    " illinois",
    " georgia",
    " washington",
    " colorado",
    " arizona",
    " ohio",
    " pennsylvania",
    " massachusetts",
    " north carolina",
    " virginia",
    " michigan",
    " new jersey",
    " us only",
    "us-remote",
    "united states only",
    " chicago",
    " boston",
    " reston",
    " somerville",
    " cleveland",
    " austin",
    " seattle",
    " denver",
    " atlanta",
    " dallas",
    " houston",
    " phoenix",
    " nashville",
    " charlotte",
    " raleigh",
    " pittsburgh",
    " detroit",
    " minneapolis",
    " portland",
    " san francisco",
    " san jose",
    " los angeles",
    " san diego",
    " silicon valley",
    " bay area",
]

USA_ALL_SIGNALS = USA_LOCATION_SIGNALS


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", f" {(text or '').lower()} ").strip()


def _split_location_parts(location: str) -> list[str]:
    raw = (location or "").lower()
    parts = re.split(r"\s+or\s+|;", raw)
    if len(parts) == 1:
        parts = [p.strip() for p in raw.split(",") if p.strip()]
    return [f" {_normalize(part)} " for part in parts if part.strip()]


def _has_signal(text: str, signals: list[str]) -> bool:
    return any(signal in text for signal in signals)


def location_matches_country(location: str, country: str) -> bool:
    loc = _normalize(location)
    if country != "Canada":
        return True

    parts = _split_location_parts(location)
    if len(parts) > 1:
        for part in parts:
            if _has_signal(part, USA_ALL_SIGNALS):
                return False
        if not any(_has_signal(part, CANADA_LOCATION_SIGNALS) for part in parts):
            return False

    has_canada = _has_signal(loc, CANADA_LOCATION_SIGNALS)
    has_usa = _has_signal(loc, USA_ALL_SIGNALS)

    if has_usa:
        return False

    if has_canada:
        return True

    if "remote" in loc or "hybrid" in loc or "work from home" in loc:
        return False

    if not loc:
        return False

    return False
