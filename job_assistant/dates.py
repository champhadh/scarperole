from __future__ import annotations

from datetime import datetime, timedelta, timezone


def parse_posted_date(value: str) -> datetime | None:
    raw = (value or "").strip()
    if not raw:
        return None
    if raw.isdigit():
        return datetime.fromtimestamp(int(raw), tz=timezone.utc)
    try:
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def classify_recency(value: str, max_days: int = 7) -> str | None:
    """Return '24h', 'week', or None if the job is too old / undated."""
    posted = parse_posted_date(value)
    if posted is None:
        return None

    now = datetime.now(timezone.utc)
    age = now - posted
    if age < timedelta(0):
        return "24h"
    if age <= timedelta(hours=24):
        return "24h"
    if max_days <= 1:
        return None
    if age <= timedelta(days=max_days):
        return "week"
    return None
