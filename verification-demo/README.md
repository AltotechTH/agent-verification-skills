# Verification skills demo: Demo Tower energy dashboard

Agentic Coding Fitness #30 · "Is your AI actually paying off?" · Verification section

A tiny app with a realistic data bug, plus the verification skill that lets a coding agent **prove** its fix instead of claiming it.
Modelled on Lauren Tan's pstack approach (verification skill + CLI + feature map), adapted for Claude Code.

```
app/                         the app: stdlib HTTP server, SQLite, daily-energy logic (app/energy.py)
tests/                       unit tests (written by the same "author" as the code)
verify                       ./verify ...  -> the CLI the agent drives
.claude/skills/verify-energy/
  SKILL.md                   when and how to verify; definition of done
  scripts/verify.py          the CLI: doctor, check, api, oracle, ui-read, snapshot, screenshot, cleanup
  references/features/       feature map: how to reach, drive and prove each feature
.claude/settings.json        hooks: lint on every edit; block "done" without passing evidence
tools/check_rules.py         review comments turned into lint rules that say what to do instead
tools/hooks/                 Stop hook: no evidence, no done
CLAUDE.md                    project rules for the agent
```

## Quick start

```bash
python3 -m venv .venv && .venv/bin/pip install playwright pytest
.venv/bin/python -m playwright install chromium   # or use a system chromium/chrome
./verify doctor
./verify check --all          # FAIL on purpose: the dashboard is wrong
open evidence/*/dashboard.png # annotated screenshot: dashboard vs meter, per day
```

Then open the folder in Claude Code and ask:
> The facility manager says the dashboard shows Sunday using more energy than Saturday, but the building is closed on Sundays. Fix it.

## The idea in one paragraph

`pytest` is green and the diff looks plausible, so is it done? The verify skill runs the real app, reads what a user
sees, and compares it with an independent truth (the meter's own midnight register reads). It writes evidence
(JSON + annotated screenshot) and tells the agent which layer is wrong. Hooks make "done" mean "PASS for this exact code".

## Build your own

1. A CLI your agent can drive: start, health, read what the user sees, compare with something the code did not compute, write evidence, clean up. JSON output, `--help`, errors that say what to do.
2. A feature map: per feature, how a user reaches it, how to drive it, what proves it works, gotchas.
3. A SKILL.md that defines done as a passing check, plus hooks that enforce it.
4. Each time you correct the same mistake twice, add a lint rule whose message tells the agent the fix.

pstack users: `/create-verification-skill` generates the first three for your app.
