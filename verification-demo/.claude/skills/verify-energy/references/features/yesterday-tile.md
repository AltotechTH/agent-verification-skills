# Yesterday tile

## Summary
KPI card with yesterday's energy (the last complete local day), the number a facility manager reads first.

## How a user reaches it
Open `/`. Top-left card, label "Yesterday · <weekday> <date>".

## How to drive it
```bash
./verify ui-read   # -> kpi_yesterday: {"day": ..., "kwh": ...}
```
DOM hook: `data-testid="kpi-yesterday"` with `data-day` and `data-kwh`.

## What proves it works
`kpi_yesterday.day` is the day before `today` in **site local time**, and its kWh equals that day's meter value
(`./verify oracle`, last row).

## Gotchas
- It is the last row of the daily-energy series, so any daily-energy bug shows up here too, usually first.
- On a Monday (today is Tuesday 2026-12-08), UTC bucketing hides the Monday pull-down and the tile reads several hundred kWh low.
