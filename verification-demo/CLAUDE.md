# Demo Tower energy dashboard

A small app that turns a meter's cumulative kWh register into daily energy and shows it on a dashboard.
Python 3.10+, stdlib server (`app/server.py`), SQLite (`data/demo.db`), logic in `app/energy.py`.
Every read of the meter register goes through `app/meter.py` (`local_day_window`, `energy_between`), which refuses times without a time zone.

## Definition of done
A change to `app/` is done only when `./verify check --all` returns `"verdict": "PASS"` for the current code.
Put the verdict and the evidence folder in your final message.
A green `pytest` is not proof: the tests were written by the same author as the code.

## How to work here
- Use the **verify-energy** skill (`.claude/skills/verify-energy/SKILL.md`). Start with `./verify doctor`.
- Read the feature map (`.claude/skills/verify-energy/references/features/README.md`) before reasoning about a bug report.
- Reproduce before fixing: run `./verify check --all` first and read its `next` field.
- Tests: `python3 -m pytest` (or `.venv/bin/python -m pytest`). Update tests when they encode the bug.
- Project rules run on every edit (`tools/check_rules.py`). If one fires, do what its message says.

## Never
- Edit `data/`, `meter_midnight_reads`, or the verify skill's oracle or tolerance to make a check pass.
- Kill processes that `./verify` did not start.
