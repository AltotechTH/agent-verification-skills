# Agent verification skills

Make a coding agent **prove** its work instead of just saying "done".

From the "Verification" section of **Agentic AI Coding Fitness #30**
("Is your AI actually paying off? Measuring AI productivity, evals and ROI"), 8 Dec 2026, Rust Bar, Bangkok.
The ideas come from Lauren Tan's talks and her pstack skills (sources below).

## The demo in plain words

A building's energy dashboard shows Sunday using more energy than Saturday, but the building is closed on Sundays.

1. **The agent's fix.** It counts days in Bangkok time instead of UTC. The unit tests pass, a Playwright browser
   test of the dashboard passes, and the chart looks right.
2. **Verification.** `./verify check` opens the real dashboard and compares every day with the electricity meter's
   own midnight reading, a number the app never computes. Every day is about 17 kWh short, so the check fails.
3. **Why 17 kWh.** The meter sends a reading every 15 minutes. The code took the day's last reading minus its first,
   so the last 15 minutes of every day were never counted. On one meter that is about 6 MWh a year.
4. **The agent fixes it and proves it.** It reruns the check until every day matches, and hands back a screenshot
   and a short report.

The same bug also meets the cheaper gates before verification:

| Gate | In this repo |
|---|---|
| Codebase | `app/meter.py` is the one place that reads the meter, and it refuses a time with no time zone |
| Static analysis | `ruff` (a standard Python linter) plus four project rules in `tools/check_rules.py`. Ruff passes the agent's fix; all four project rules flag it |
| Verification | A Playwright browser test (`e2e/`) passes the agent's fix. `./verify check --all` uses the same Playwright browser but compares dashboard, API and meter, with a screenshot: it fails |
| Prose | `CLAUDE.md` and the notes in `.claude/skills/verify-energy/` tell the agent how this app works |
| Human review | You read the final verdict and the screenshot |

## Replay it yourself

Requirements: Python 3.10+, git, and Chromium or Chrome.

```bash
git clone https://github.com/AltotechTH/agent-verification-skills
cd agent-verification-skills
./replay/demo.sh setup      # one time: Python packages, browser, demo data, health check
```

Setup uses [uv](https://docs.astral.sh/uv/) when it is installed. Without uv it uses `python3 -m venv`, which on
Debian and Ubuntu needs the `python3-venv` package.

Then follow [`replay/README.md`](replay/README.md), step by step.

## What's inside

```
verification-demo/                 the project the agent works in (open Claude Code here)
  app/                             a small web dashboard (Python + SQLite)
    meter.py                       the only code that reads the meter; refuses times without a time zone
  tests/                           unit tests
  e2e/                             Playwright browser tests: what a person sees on the dashboard
  verify                           the verification command the agent runs
  CLAUDE.md                        the agent's definition of done: "./verify check" must pass
  ruff.toml                        the standard linter's settings
  tools/check_rules.py             static analysis: ruff, then the four project rules
  .claude/settings.json            two hooks: run static analysis after every edit; refuse "done" without a passing check
  .claude/skills/verify-energy/    the verification skill: instructions, the verify script, notes on each feature

replay/                            kept outside the agent's project, so the agent cannot copy the answer
  demo.sh                          one command per demo step (setup, reset, pr, guard, lint, e2e, fix, open)
  scenarios/                       the buggy app, the agent's pull request, a correct fix
  expected/                        what each step should show (screenshots and reports)
```

## Build one for your own app

1. **A command the agent can run** that starts your app, uses it like a user, and compares the result with
   something the code did not compute (a meter, a known file, a second system). It saves a screenshot and a report.
2. **Notes per feature**: how a user reaches it, how to check it, and the mistakes people keep making.
3. **A definition of done**: the agent may only say "done" when that command passes, and a hook enforces it.
4. **A lint rule** for any mistake you correct twice, with a message that tells the agent the fix.

pstack's `/create-verification-skill` sets up the first three for your app: `npx skills add backnotprop/pstack`.

## Sources

- Lauren Tan, "All Code Is Slop (Except Mine)", AI Engineer: https://youtu.be/O_zcc6Xl12g
- Lauren Tan on trust, verification, feature maps and pstack: https://youtu.be/I_oMJk6barY
- @poteto, "The Complete Guide to pstack, Pt. 1: Verification is all you need" (31 Aug 2026)
- pstack: https://github.com/backnotprop/pstack (mirror of https://github.com/cursor/plugins)

The demo app, data and building are fictional.
