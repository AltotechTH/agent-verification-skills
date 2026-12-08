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


def test_daily_energy_uses_bangkok_local_day():
    # Bangkok 2026-12-01 00:00 local == 2026-11-30T17:00Z; hourly reads, 10 kWh per hour
    readings = [(f"2026-11-30T{17 + h:02d}:00:00Z" if h < 7 else f"2026-12-01T{h - 7:02d}:00:00Z", 1000 + 10 * h) for h in range(24)]
    assert daily_energy(make_conn(readings), "M1", days=7, today="2026-12-02") == [{"day": "2026-12-01", "kwh": 230.0}]


def test_sunday_lower_than_saturday_when_closed():
    # Sat 2026-12-05 busy (20 kWh/h), Sun 2026-12-06 closed (5 kWh/h), local hours
    readings, reg = [], 1000.0
    for day, rate in (("2026-12-05", 20), ("2026-12-06", 5)):
        for h in range(24):
            utc_h = h - 7
            d = day if utc_h >= 0 else ("2026-12-04" if day == "2026-12-05" else "2026-12-05")
            readings.append((f"{d}T{utc_h % 24:02d}:00:00Z", reg))
            reg += rate
    days = {r["day"]: r["kwh"] for r in daily_energy(make_conn(readings), "M1", days=7, today="2026-12-07")}
    assert days["2026-12-06"] < days["2026-12-05"]
