# Feature map: Demo Tower dashboard

Materialized memory for agents: what exists, how a user reaches it, how to drive it, what proves it works.
Keep it current: when you add or change a feature, update its file in the same change.

| Feature | User path | Drive it | File |
|---|---|---|---|
| Daily energy table and 7-day chart | Open `/` → "Last 7 days" chart and "Daily energy" table | `./verify check --all`, `./verify ui-read` | [daily-energy.md](daily-energy.md) |
| Yesterday tile | Open `/` → top-left KPI card | `./verify ui-read` → `kpi_yesterday` | [yesterday-tile.md](yesterday-tile.md) |
| Daily energy API and health | `GET /api/daily`, `GET /health` | `./verify api`, `./verify status` | [api.md](api.md) |

## Site facts every feature depends on

- One site, **Demo Tower**, time zone **Asia/Bangkok** (`sites.tz`). One meter, **MDB-1**.
- `readings.ts` is UTC (`...Z`). The building's schedule is local time.
- Readings every 15 minutes, including every local midnight.
- "Today" is fixed by `DEMO_TODAY` (default `2026-12-08`) so runs are reproducible.
- Load pattern: weekdays busy with chiller pre-cooling 05:00–07:00; **Monday pull-down 04:00–07:00**; Saturday half day; **Sunday closed** (base load only). Any dashboard where Sunday ≥ Saturday is wrong.
