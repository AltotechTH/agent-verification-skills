# Daily energy (table and 7-day chart)

## Summary
Energy used per day (kWh) by meter MDB-1 for the 7 complete local days before today, as a bar chart and a table.

## Sub-features
- Bar chart: one bar per day, weekday bars blue, weekend bars grey, value on top.
- Table: Day, Weekday, Energy (kWh).

## How a user reaches it
Open the dashboard at `/`. The chart is "Last 7 days (kWh)", the table is "Daily energy" below it.

## How to drive it
```bash
./verify ui-read                 # numbers on screen: data-testid="kwh-YYYY-MM-DD", attribute data-kwh
./verify check --all --brief     # dashboard vs API vs meter, per day
./verify check --day 2026-12-06  # one day
```
DOM hooks: rows `row-<day>`, value cells `kwh-<day>` (`data-kwh`), bars `bar-<day>`.

## What proves it works
For every day shown, dashboard = API = meter, within 0.5 kWh. The meter value is
`meter_midnight_reads[d+1] - meter_midnight_reads[d]`: the meter's own register at consecutive **local** midnights.

## Gotchas
- **Days are local calendar days.** `readings.ts` is UTC. Bucketing by UTC date (for example `date(ts)` in SQL)
  shifts 7 hours of energy onto the wrong day. Symptom: Sunday shows more than Saturday, Friday and Monday look low.
  Get the zone from `sites.tz` (`app.db.site_for_meter(conn, meter_id)["tz"]`) and use `zoneinfo`. Never hardcode `+7`.
- **Use boundary reads, not MAX-MIN.** A day's energy is the register at the next local midnight minus the register at
  this local midnight. MAX-MIN of the readings inside a day drops the 23:45–24:00 interval. Symptom: every day about
  15–18 kWh short of the meter (about one 15-minute interval).
- **Both of the above are already in `app/meter.py`.** `energy_between(conn, meter_id, *local_day_window(conn, meter_id, day))`
  is one local day's energy from boundary reads. Do not query `readings` from anywhere else (rule R004); `register_at`
  raises `NaiveTimeError` for a time without a time zone.
- A day with a missing boundary read is skipped, not estimated.
- The running server keeps old code in memory. `check` restarts it when app/ changes; `./verify status` shows `stale_code`.
- Tests in `tests/` were written by the same author as the code and can share its blind spots. The meter comparison is the proof.
