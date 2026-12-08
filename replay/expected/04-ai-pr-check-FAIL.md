# verify-energy · FAIL · 0/7 days match the meter's midnight reads (tolerance 0.5 kWh) · 2026-12-08 14:51:08

| Day | | Dashboard | API | Meter | Diff | |
|---|---|---:|---:|---:|---:|---|
| 2026-12-01 | Tue | 3608.7 | 3608.7 | 3625.9 | -17.2 | FAIL |
| 2026-12-02 | Wed | 3619.9 | 3619.9 | 3637.0 | -17.1 | FAIL |
| 2026-12-03 | Thu | 3624.3 | 3624.3 | 3641.7 | -17.4 | FAIL |
| 2026-12-04 | Fri | 3612.6 | 3612.6 | 3630.4 | -17.8 | FAIL |
| 2026-12-05 | Sat | 1777.7 | 1777.7 | 1794.3 | -16.6 | FAIL |
| 2026-12-06 | Sun | 1422.4 | 1422.4 | 1437.7 | -15.3 | FAIL |
| 2026-12-07 | Mon | 3943.4 | 3943.4 | 3961.1 | -17.7 | FAIL |

Next: Every failing day is short by a similar small amount, about one 15-minute interval. Check the day boundaries: a day's energy is the register at the next local midnight minus the register at this local midnight. MAX-MIN inside a day drops the last interval. See references/features/daily-energy.md#gotchas.

Screenshot: evidence/20261208-145107-daily-energy/dashboard.png
