"""Daily energy (kWh) for a meter, computed from its cumulative kWh register."""
from __future__ import annotations

import sqlite3


def daily_energy(conn: sqlite3.Connection, meter_id: str, days: int = 7, today: str | None = None) -> list[dict]:
    """Return [{"day": "YYYY-MM-DD", "kwh": float}, ...] for the last `days` complete days before `today`.

    Days are Bangkok local days (UTC+7), so weekend totals line up with the building's schedule.
    """
    rows = conn.execute(
        """
        SELECT date(ts, '+7 hours') AS day,
               MAX(kwh_register) - MIN(kwh_register) AS kwh
        FROM readings
        WHERE meter_id = ?
        GROUP BY date(ts, '+7 hours')
        ORDER BY day
        """,
        (meter_id,),
    ).fetchall()
    out = [{"day": r["day"], "kwh": round(r["kwh"], 1)} for r in rows if today is None or r["day"] < today]
    return out[-days:]
