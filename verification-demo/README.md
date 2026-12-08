# Demo Tower energy dashboard (the project the agent works in)

A small dashboard with a realistic data bug, plus a verification skill that makes a coding agent **prove** its fix
instead of just saying "done". Open Claude Code in this folder. To replay the full demo step by step, see
[`../replay/README.md`](../replay/README.md).

```
app/                         the dashboard: Python web server, SQLite, daily-energy logic in app/energy.py
  meter.py                   the only code that reads the meter; refuses times without a time zone
tests/                       unit tests (pytest)
e2e/                         Playwright browser tests: what a person sees on the dashboard
verify                       the verification command the agent runs: ./verify check --all
CLAUDE.md                    the agent's rules, including "done" means ./verify check passes
ruff.toml                    settings for ruff, the standard Python linter
tools/check_rules.py         static analysis: ruff, then four project rules a general linter cannot know
tools/hooks/                 the Stop hook: the agent cannot finish without a passing check
.claude/settings.json        turns on two hooks: static analysis after every edit, and the Stop hook
.claude/skills/verify-energy/
  SKILL.md                   when and how the agent verifies, and what its report must show
  scripts/verify.py          the code behind ./verify (check, doctor, ui-read, screenshot, cleanup and more)
  references/features/       notes per feature: how to reach it, how to check it, known pitfalls
```

## Quick start

```bash
uv venv && uv pip install -r requirements.txt     # or: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m playwright install chromium   # or use an installed Chromium or Chrome
./verify doctor                                   # checks Python, data, Playwright, browser, port
./verify check --all --brief                      # FAIL on purpose: the dashboard disagrees with the meter
./verify check --all --brief --headed             # the same, in a visible browser that stays until you press Enter
```

Each check writes an evidence folder with a marked-up screenshot of the dashboard and a short report.

Then ask Claude Code:

> The facility manager says the dashboard shows Sunday using more energy than Saturday, but the building is closed on Sundays. Fix it.

## How the check decides

Tests pass and the diff looks plausible, but is it right? `./verify check` starts the real app, reads the numbers
on the dashboard with Playwright, and compares each day with something the app never computes: the electricity
meter's own reading at each midnight. If they disagree, it says which part is wrong (the page, the API or the
calculation) and where to look. The Stop hook means "done" only counts when this check passes on the current code.

## Other commands

```bash
.venv/bin/python -m pytest          # unit tests
.venv/bin/python -m pytest e2e      # Playwright browser tests (the app must be running: ./verify start)
python3 tools/check_rules.py         # static analysis: ruff, then the project rules
./verify --help                      # every verify command
```
