---
name: verify-energy
description: Run, drive and verify the Demo Tower energy dashboard, and produce evidence that a change works. Use after any change to app/, when reproducing a report about energy numbers (wrong day totals, weekend or Monday looks off, dashboard disagrees with the meter), and before saying a task is done.
---

# verify-energy

The verification skill for this repo. It starts the real app, reads what a user sees, compares it with an
independent source of truth, and leaves evidence a reviewer can check without rerunning anything.

A task that changes app/ is **done only when `./verify check --all` says `"verdict": "PASS"`** for the code
you are handing over. A green `pytest`, a clean compile, or your own reading of the diff is not proof.

## The loop

1. **Launch**: `./verify doctor` once per session. Fix anything it reports (its `fix` field says how).
2. **Health**: `check` starts the app on demand and restarts it when app/ code has changed. `./verify status` shows what is running.
3. **Drive what the user sees**: `check` loads the dashboard in a headless browser and reads every day's number from the DOM, then the API, then the meter's own midnight reads.
4. **Capture evidence**: every `check` writes `evidence/<time>-daily-energy/` with `report.json`, `summary.md` and an annotated `dashboard.png`. `evidence/latest.json` is the most recent report.
5. **Clean up only what you started**: `./verify cleanup`. Never kill processes verify did not start.

If a check FAILs, read the `next` field of the JSON. It names the layer that is wrong and where to look.
Then fix, rerun `check`, and repeat until PASS. Do not stop at the first plausible fix.

## Commands

| Command | What it gives you |
|---|---|
| `./verify doctor` | Python, database, Playwright, browser, port: each with a `fix` if broken |
| `./verify check --all` | Dashboard vs API vs meter for the 7 dashboard days. Exit 0 PASS, 1 FAIL |
| `./verify check --day 2026-12-06` | Same, one local day |
| `./verify check --all --brief` | Short JSON: verdict, per-day diffs, next step, evidence paths |
| `./verify api` | `/api/daily` exactly as the app computes it |
| `./verify oracle` | Daily energy from the meter's own midnight reads (independent truth) |
| `./verify ui-read` | The numbers on screen, read from the DOM |
| `./verify snapshot` | Accessibility snapshot of the page, as text |
| `./verify screenshot --out evidence/x.png` | Full-page screenshot |
| `./verify start / status / stop / cleanup` | App lifecycle. `cleanup --evidence --dry-run` shows what it would delete |

Everything prints JSON. Exit code 2 means an environment or usage problem; the JSON says how to fix it.

## Three layers, one verdict

- **UI**: what the facility manager sees (dashboard DOM).
- **API**: what the app computes (`/api/daily`).
- **Oracle**: `meter_midnight_reads`, the meter's own register at each local midnight. The app never computes it.

UI ≠ API means a rendering bug. API ≠ oracle means a computation bug. Both equal means PASS.

## What to put in your final message

- The verdict and `summary` from the last `check`.
- The evidence folder path (the reviewer opens `dashboard.png` and `summary.md`).
- One line on what was wrong and why the fix is right, in terms of the feature map below.

## Feature map

Read `references/features/README.md` before navigating the app or reasoning about a bug report. It lists every
feature, how a user reaches it, how to drive it with this CLI, what observable state proves it works, and gotchas.

## Rules

- Never edit `meter_midnight_reads`, `data/`, or this skill's oracle or tolerance to make a check pass.
- If the app legitimately changed (new feature, new route), update the feature map and the CLI in the same change.
- If you corrected the same mistake twice, propose a rule in `tools/check_rules.py` with a message that says what to do instead.

## Maintaining this skill

Treat it as infrastructure. When a check gives a misleading `next` hint, a feature map entry is stale, or a
command is missing, fix the skill in the same PR. A quick health pass: `./verify doctor && ./verify check --all`.
