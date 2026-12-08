"""Browser tests written with Playwright: they open the dashboard and check what a person sees.

They are the kind of test someone writes for the ticket ("closed on Sundays, but Sunday shows more than
Saturday"). They check only what their author thought of: they never compare a number with the meter.
"""


def daily_rows(page) -> dict[str, float]:
    """Weekday label -> kWh shown in the 'Daily energy' table."""
    rows = page.locator('[data-testid^="row-"]')
    out = {}
    for i in range(rows.count()):
        row = rows.nth(i)
        row.scroll_into_view_if_needed()
        weekday = row.locator("td").nth(1).inner_text()
        out[weekday] = float(row.locator('[data-testid^="kwh-"]').get_attribute("data-kwh"))
    return out


def test_dashboard_shows_seven_days(page):
    assert page.locator('[data-testid^="row-"]').count() == 7


def test_closed_sunday_uses_less_than_saturday(page):
    days = daily_rows(page)
    assert days["Sun"] < days["Sat"], f"Sunday {days['Sun']} kWh should be below Saturday {days['Sat']} kWh"
