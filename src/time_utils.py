from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

EST = ZoneInfo("America/New_York")


def today_est() -> date:
    """Current calendar date in US Eastern (EST/EDT)."""
    return datetime.now(EST).date()


def now_est_label() -> str:
    """Human-readable EST/EDT timestamp for page headers."""
    now = datetime.now(EST)
    tz = now.strftime("%Z")
    return f"{now.strftime('%b %d, %Y (%a)')} {tz}"
