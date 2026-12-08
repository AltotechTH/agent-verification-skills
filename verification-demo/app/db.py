"""Database access and deterministic demo data for Demo Tower.

Tables
  sites(site_id, name, tz)
  meters(meter_id, site_id, name)
  readings(meter_id, ts, kwh_register)          15-minute cumulative register, ts in UTC ISO-8601 ("...Z")
  meter_midnight_reads(meter_id, local_day, kwh_register)
      The meter's own billing log: register value at local midnight, written by the meter.
      The app never computes it. The verify skill uses it as the independent oracle.
"""
from __future__ import annotations

import argparse
import random
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "demo.db"

SITE_ID = "demo-tower"
SITE_NAME = "Demo Tower"
SITE_TZ = "Asia/Bangkok"
METER_ID = "MDB-1"
METER_NAME = "Main distribution board"

# Local-time window of generated data.
FIRST_LOCAL = datetime(2026, 11, 30, 0, 0, tzinfo=ZoneInfo(SITE_TZ))
LAST_LOCAL = datetime(2026, 12, 8, 12, 0, tzinfo=ZoneInfo(SITE_TZ))
STEP = timedelta(minutes=15)
START_REGISTER = 1_284_503.2

SCHEMA = """
CREATE TABLE IF NOT EXISTS sites (site_id TEXT PRIMARY KEY, name TEXT NOT NULL, tz TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS meters (meter_id TEXT PRIMARY KEY, site_id TEXT NOT NULL REFERENCES sites(site_id), name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS readings (
    meter_id TEXT NOT NULL REFERENCES meters(meter_id),
    ts TEXT NOT NULL,
    kwh_register REAL NOT NULL,
    PRIMARY KEY (meter_id, ts)
);
CREATE TABLE IF NOT EXISTS meter_midnight_reads (
    meter_id TEXT NOT NULL REFERENCES meters(meter_id),
    local_day TEXT NOT NULL,
    kwh_register REAL NOT NULL,
    PRIMARY KEY (meter_id, local_day)
);
"""


def connect(path: Path | str = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn


def create_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)


def utc_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_kw(local: datetime) -> float:
    """Typical office-building load in kW for the 15 minutes starting at `local`."""
    h = local.hour + local.minute / 60
    wd = local.weekday()  # Mon=0 .. Sun=6
    if wd == 0 and h < 7:  # Monday: longer chiller pull-down after the weekend, 04:00-07:00
        return 60 if h < 4 else 300
    if wd <= 4:  # weekdays: chiller pre-cooling 05:00-07:00, office hours 08:00-18:00
        if h < 5:
            return 60
        if h < 7:
            return 260
        if h < 8:
            return 220
        if h < 18:
            return 230 if 12 <= h < 13 else 200
        if h < 20:
            return 140
        return 70
    if wd == 5:  # Saturday: half day
        if h < 8:
            return 60
        if h < 13:
            return 120
        return 65
    return 60  # Sunday: closed, base load only


def seed(path: Path | str = DB_PATH, reset: bool = False) -> dict:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if reset and path.exists():
        path.unlink()
    conn = connect(path)
    create_schema(conn)
    if conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]:
        n = conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
        conn.close()
        return {"seeded": False, "reason": "already seeded", "readings": n, "db": str(path)}

    tz = ZoneInfo(SITE_TZ)
    rng = random.Random(42)
    conn.execute("INSERT INTO sites VALUES (?, ?, ?)", (SITE_ID, SITE_NAME, SITE_TZ))
    conn.execute("INSERT INTO meters VALUES (?, ?, ?)", (METER_ID, SITE_ID, METER_NAME))

    register = START_REGISTER
    t = FIRST_LOCAL.replace(tzinfo=tz)
    end = LAST_LOCAL.replace(tzinfo=tz)
    rows, midnight = [], []
    while t <= end:
        rows.append((METER_ID, utc_iso(t), round(register, 3)))
        if t.hour == 0 and t.minute == 0:
            midnight.append((METER_ID, t.date().isoformat(), round(register, 1)))
        register += load_kw(t) * 0.25 * rng.uniform(0.97, 1.03)
        t = (t.astimezone(timezone.utc) + STEP).astimezone(tz)

    conn.executemany("INSERT INTO readings VALUES (?, ?, ?)", rows)
    conn.executemany("INSERT INTO meter_midnight_reads VALUES (?, ?, ?)", midnight)
    conn.commit()
    conn.close()
    return {"seeded": True, "readings": len(rows), "midnight_reads": len(midnight), "db": str(path)}


def site_for_meter(conn: sqlite3.Connection, meter_id: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT s.site_id, s.name, s.tz, m.name AS meter_name FROM meters m JOIN sites s USING (site_id) WHERE m.meter_id = ?",
        (meter_id,),
    ).fetchone()
    if row is None:
        raise KeyError(f"unknown meter {meter_id!r}")
    return row


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Seed the Demo Tower database.")
    p.add_argument("--reset", action="store_true", help="delete and recreate data/demo.db")
    print(seed(reset=p.parse_args().reset))
