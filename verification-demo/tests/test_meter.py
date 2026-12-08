import sqlite3
from datetime import date, datetime, timedelta, timezone

import pytest

from app import db
from app.meter import NaiveTimeError, energy_between, local_day_window, register_at

BKK = timezone(timedelta(hours=7))


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    db.create_schema(c)
    c.execute("INSERT INTO sites VALUES ('s1', 'Test site', 'Asia/Bangkok')")
    c.execute("INSERT INTO meters VALUES ('M1', 's1', 'Test meter')")
    start = datetime(2026, 12, 1, tzinfo=BKK)
    c.executemany("INSERT INTO readings VALUES ('M1', ?, ?)",
                  [(db.utc_iso(start + timedelta(hours=h)), 1000.0 + 10 * h) for h in range(25)])
    return c


def test_naive_time_is_refused(conn):
    with pytest.raises(NaiveTimeError, match="no time zone"):
        register_at(conn, "M1", datetime(2026, 12, 1, 0, 0))  # noqa: DTZ001 (the point of the test)


def test_local_day_window_is_site_local_midnight(conn):
    start, end = local_day_window(conn, "M1", date(2026, 12, 1))
    assert db.utc_iso(start) == "2026-11-30T17:00:00Z"
    assert db.utc_iso(end) == "2026-12-01T17:00:00Z"


def test_energy_between_uses_boundary_reads(conn):
    assert energy_between(conn, "M1", *local_day_window(conn, "M1", date(2026, 12, 1))) == 240.0


def test_missing_boundary_returns_none(conn):
    assert energy_between(conn, "M1", *local_day_window(conn, "M1", date(2026, 12, 2))) is None
