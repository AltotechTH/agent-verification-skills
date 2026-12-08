"""Daily energy (kWh) for a meter, computed from its cumulative kWh register."""
from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta

from app.meter import energy_between, local_day_window, site_tz


def daily_energy(conn: sqlite3.Connection, meter_id: str, days: int = 7, today: str | None = None) -> list[dict]:
    """Return [{"day": "YYYY-MM-DD", "kwh": float}, ...] for the last `days` complete local days before `today`.

    A day is the site's local calendar day (sites.tz). Its energy is the register at the next
    local midnight minus the register at this local midnight. Days missing a boundary read are skipped.
    """
    end_day = date.fromisoformat(today) if today else datetime.now(site_tz(conn, meter_id)).date()
    out = []
    for i in range(days, 0, -1):
        d = end_day - timedelta(days=i)
        kwh = energy_between(conn, meter_id, *local_day_window(conn, meter_id, d))
        if kwh is not None:
            out.append({"day": d.isoformat(), "kwh": round(kwh, 1)})
    return out
