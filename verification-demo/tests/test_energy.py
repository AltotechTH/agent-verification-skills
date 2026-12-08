import sqlite3

from app import db
from app.energy import daily_energy


def make_conn(readings):
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    db.create_schema(conn)
    conn.execute("INSERT INTO sites VALUES ('s1', 'Test site', 'Asia/Bangkok')")
    conn.execute("INSERT INTO meters VALUES ('M1', 's1', 'Test meter')")
    conn.executemany("INSERT INTO readings VALUES ('M1', ?, ?)", readings)
    return conn


def test_daily_energy_for_one_day():
    # hourly register reads through one day, 10 kWh per hour
    readings = [(f"2026-12-01T{h:02d}:00:00Z", 1000 + 10 * h) for h in range(24)]
    assert daily_energy(make_conn(readings), "M1", days=7, today="2026-12-02") == [{"day": "2026-12-01", "kwh": 230.0}]


def test_excludes_today():
    readings = [(f"2026-12-0{d}T{h:02d}:00:00Z", 1000 + 240 * (d - 1) + 10 * h) for d in (1, 2) for h in range(24)]
    days = [r["day"] for r in daily_energy(make_conn(readings), "M1", days=7, today="2026-12-02")]
    assert days == ["2026-12-01"]
