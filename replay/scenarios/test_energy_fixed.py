import sqlite3
from datetime import datetime, timedelta, timezone

from app import db
from app.energy import daily_energy

BKK = timezone(timedelta(hours=7))


def make_conn(readings, tz="Asia/Bangkok"):
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    db.create_schema(conn)
    conn.execute("INSERT INTO sites VALUES ('s1', 'Test site', ?)", (tz,))
    conn.execute("INSERT INTO meters VALUES ('M1', 's1', 'Test meter')")
    conn.executemany("INSERT INTO readings VALUES ('M1', ?, ?)", readings)
    return conn


def hourly(start_local, hours, rate_for_hour, register=1000.0):
    out = []
    for h in range(hours + 1):
        t = start_local + timedelta(hours=h)
        out.append((db.utc_iso(t), register))
        register += rate_for_hour(t)
    return out


def test_full_local_day_includes_last_interval():
    # 24 hours at 10 kWh/h -> 240 kWh, register read at both local midnights
    r = hourly(datetime(2026, 12, 1, tzinfo=BKK), 24, lambda t: 10)
    assert daily_energy(make_conn(r), "M1", days=1, today="2026-12-02") == [{"day": "2026-12-01", "kwh": 240.0}]


def test_buckets_by_site_local_day_not_utc():
    # 06:00-07:00 local carries 100 kWh; UTC bucketing would move it to the previous day
    r = hourly(datetime(2026, 12, 1, tzinfo=BKK), 48, lambda t: 100 if t.hour == 6 else 1)
    days = {d["day"]: d["kwh"] for d in daily_energy(make_conn(r), "M1", days=2, today="2026-12-03")}
    assert days == {"2026-12-01": 123.0, "2026-12-02": 123.0}


def test_skips_day_without_boundary_read():
    r = hourly(datetime(2026, 12, 1, 1, tzinfo=BKK), 20, lambda t: 10)  # starts 01:00, ends 21:00
    assert daily_energy(make_conn(r), "M1", days=1, today="2026-12-02") == []
