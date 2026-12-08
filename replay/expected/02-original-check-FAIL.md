# verify-energy · FAIL · 0/7 days match the meter's midnight reads (tolerance 0.5 kWh) · 2026-12-08 14:51:04

| Day | | Dashboard | API | Meter | Diff | |
|---|---|---:|---:|---:|---:|---|
| 2026-12-01 | Tue | 3562.4 | 3562.4 | 3625.9 | -63.5 | FAIL |
| 2026-12-02 | Wed | 3569.6 | 3569.6 | 3637.0 | -67.4 | FAIL |
| 2026-12-03 | Thu | 3573.3 | 3573.3 | 3641.7 | -68.4 | FAIL |
| 2026-12-04 | Fri | 3213.2 | 3213.2 | 3630.4 | -417.2 | FAIL |
| 2026-12-05 | Sat | 1781.3 | 1781.3 | 1794.3 | -13.0 | FAIL |
| 2026-12-06 | Sun | 2089.2 | 2089.2 | 1437.7 | 651.5 | FAIL |
| 2026-12-07 | Mon | 3573.4 | 3573.4 | 3961.1 | -387.7 | FAIL |

Next: Days are off in both directions, largest around the weekend and Monday. That pattern means energy is landing on the wrong day: check that days are bucketed in the site's local time (sites.tz), not UTC. See references/features/daily-energy.md#gotchas.

Screenshot: evidence/20261208-145103-daily-energy/dashboard.png
