# Replay the demo

Each step is one command. Run `./replay/demo.sh setup` once first (see the main README).
Use two terminals: one for these commands, one for Claude Code. Both start in `verification-demo/`.

```bash
cd verification-demo
```

## 1. The ticket

```bash
../replay/demo.sh reset
```

Open http://127.0.0.1:8765/. Sunday shows more energy than Saturday, but the building is closed on Sundays.

## 2. The agent's pull request

```bash
../replay/demo.sh pr
git diff
```

The fix counts days in Bangkok time (`'+7 hours'`). All tests pass. Refresh the dashboard: Sunday is now lower
than Saturday, so it looks fixed.

## 3. Codebase gate

```bash
../replay/demo.sh guard
```

`app/meter.py` refuses to read the meter at a time with no time zone. The pull request never used it: it queried
the database directly.

## 4. Static-analysis gate

```bash
../replay/demo.sh lint
```

Ruff, a standard Python linter, finds nothing: the code is valid Python. All four of the project's own rules
fire, including ones for the hard-coded `+7 hours` and the direct database query. A general linter cannot know these
rules; your team writes them.

## 5. A Playwright browser test

```bash
../replay/demo.sh e2e
```

A browser opens and a Playwright test checks what a person sees: seven days, and Sunday below Saturday.
It **passes** on the agent's fix (on the original bug it fails). It checks only what its author thought of.
`HEADED=0 ../replay/demo.sh e2e` runs it without showing the browser.

## 6. Verification gate

```bash
./verify check --all --brief --headed
```

The same Playwright engine opens the real dashboard and highlights each number as it reads it. This time
each day is compared with the meter's own midnight reading. The browser stays on the result (a red **FAIL**
banner, and Meter and Diff columns: every day about 17 kWh short) until you press Enter in the terminal.
The same picture is saved as the screenshot path it prints. (Drop `--headed` to run it without a visible browser.)

Why: the meter sends a reading every 15 minutes, and the code took the day's last reading minus its first, so
the last 15 minutes of every day were never counted.

## 7. Let the agent fix it

Start `claude` in `verification-demo/` and paste:

```
The dashboard still doesn't match the meter's billing reads. Every day looks a little low. Find out what's wrong, fix it, and prove it.
```

It runs the check, reads the notes in `.claude/skills/verify-energy/`, fixes `app/energy.py`, and reruns the
check until it passes. Two hooks keep it honest: static analysis runs after every edit, and it cannot finish
until the check passes on the current code.

No time or no network? `../replay/demo.sh fix` applies a correct fix, then run step 6 again: **PASS**.

## 8. Human review

```bash
../replay/demo.sh open
```

This opens the dashboard and the evidence screenshot. This is what a person reviews: one verdict, one
screenshot, one short diff.

## Start again

```bash
../replay/demo.sh reset
```

`expected/` has the screenshots and reports each step should produce.
