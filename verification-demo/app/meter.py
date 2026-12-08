"""The one place that reads the meter's cumulative register.

Its functions make the wrong question hard to ask:
- every time must carry a time zone (a naive datetime means "whatever zone this machine is in"), and
- a day is the site's local calendar day, from local midnight to the next local midnight.

Use local_day_window() to get a day's boundaries and energy_between() for the energy in between.
tools/check_rules.py (R004) flags any other module in app/ that queries the readings table directly.
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.db import site_for_meter, utc_iso


class NaiveTimeError(ValueError):
    """Raised when a meter read is asked for at a time with no time zone."""


def _require_aware(when: datetime) -> None:
    if when.tzinfo is None or when.utcoffset() is None:
        raise NaiveTimeError(
            f"{when.isoformat()} has no time zone. Readings are stored in UTC and a day is the site's local day, "
            "so a naive time silently depends on the machine's clock settings. "
            "Build boundaries with app.meter.local_day_window(conn, meter_id, day)."
        )


def site_tz(conn: sqlite3.Connection, meter_id: str) -> ZoneInfo:
    """The site's time zone, from sites.tz. Never hardcode an offset: sites differ and some have daylight saving."""
    return ZoneInfo(site_for_meter(conn, meter_id)["tz"])


def local_day_window(conn: sqlite3.Connection, meter_id: str, day: date) -> tuple[datetime, datetime]:
    """Start and end of the site's local calendar day `day`, as time-zone-aware datetimes."""
    tz = site_tz(conn, meter_id)
    return datetime.combine(day, time(0), tz), datetime.combine(day + timedelta(days=1), time(0), tz)


def register_at(conn: sqlite3.Connection, meter_id: str, when: datetime) -> float | None:
    """The register value read exactly at `when`, or None if the meter has no reading at that instant."""
    _require_aware(when)
    row = conn.execute(
        "SELECT kwh_register FROM readings WHERE meter_id = ? AND ts = ?", (meter_id, utc_iso(when))
    ).fetchone()
    return None if row is None else row["kwh_register"]


def energy_between(conn: sqlite3.Connection, meter_id: str, start: datetime, end: datetime) -> float | None:
    """kWh used from `start` to `end`: register at `end` minus register at `start`.

    Returns None when either boundary read is missing; the caller skips that period rather than estimating it.
    """
    _require_aware(start)
    _require_aware(end)
    if end <= start:
        raise ValueError(f"end {end.isoformat()} is not after start {start.isoformat()}")
    a, b = register_at(conn, meter_id, start), register_at(conn, meter_id, end)
    return None if a is None or b is None else b - a
