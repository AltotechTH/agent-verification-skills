#!/usr/bin/env bash
# Replay the verification demo, one step at a time. Run from anywhere; it works in ../verification-demo.
# The before/after versions live here, outside the project the agent works in, so the agent cannot copy the answer.
#   ./replay/demo.sh setup     one-time: venv (uv if installed), Playwright, ruff, browser, demo data, ./verify doctor
#   ./replay/demo.sh reset     the buggy app from the ticket (Sunday > Saturday), app running
#   ./replay/demo.sh pr        apply the agent's pull request: tests pass, chart looks right, still wrong
#   ./replay/demo.sh guard     codebase gate: app/meter.py refuses a time without a time zone
#   ./replay/demo.sh lint      static-analysis gate: ruff, then the project's own rules
#   ./replay/demo.sh e2e       Playwright browser tests (visible browser; HEADED=0 to hide it)
#   ./replay/demo.sh fix       skip the agent: apply a correct fix
#   ./replay/demo.sh open      open the dashboard and the latest evidence screenshot
#   ./replay/demo.sh status    which version is in app/energy.py, server state
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${REPO:-$HERE/../verification-demo}"
SC="$HERE/scenarios"
cd "$REPO"

say() { printf '\033[1;36m▶ %s\033[0m\n' "$*"; }
PY=".venv/bin/python"; [ -x "$PY" ] || PY="python3"
URL="http://127.0.0.1:${VERIFY_PORT:-8765}/"

apply() {  # $1 = scenario name
  cp "$SC/energy_$1.py" app/energy.py
  cp "$SC/test_energy_$1.py" tests/test_energy.py
  rm -f .verify/agent_edited
}

which_scenario() {
  for s in original ai_pr fixed; do cmp -s app/energy.py "$SC/energy_$s.py" && { echo "$s"; return; }; done
  echo "modified (agent's own edit?)"
}

opener() { command -v xdg-open >/dev/null && echo xdg-open || echo open; }

restart_app() {  # the running app loaded the old app/energy.py; restart it so a browser refresh shows the new code
  ./verify stop >/dev/null 2>&1 || true
  ./verify start >/dev/null
}

case "${1:-help}" in
  setup)
    say "venv + dependencies"
    if command -v uv >/dev/null 2>&1; then
      # uv needs neither pip nor python3-venv, and installs into a half-made .venv as it is
      .venv/bin/python -c '' 2>/dev/null || uv venv -q --allow-existing .venv
      uv pip install -q --python .venv/bin/python -r requirements.txt
    elif [ -x .venv/bin/pip ] || python3 -m venv .venv; then
      .venv/bin/pip install -q -r requirements.txt
    else
      echo "  -> could not make a venv. Install uv (https://docs.astral.sh/uv/) and run setup again," >&2
      echo "     or install your distro's python3-venv package." >&2
      exit 1
    fi
    say "browser for UI checks (skip errors if you have system chromium/chrome)"
    .venv/bin/python -m playwright install chromium || echo "  -> playwright browser download failed; ./verify will try system chromium/chrome"
    say "git baseline = original buggy app (so 'git diff' shows exactly what changed)"
    apply original
    if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
      git init -q && git add -A && git -c user.name=demo -c user.email=demo@local commit -qm "baseline: Demo Tower dashboard"
    fi
    ./verify seed
    ./verify doctor
    ;;
  reset)
    ./verify cleanup >/dev/null || true
    apply original
    rm -rf evidence
    ./verify start >/dev/null
    say "original app running at $URL  (Sunday > Saturday: the bug report)"
    $PY -m pytest | tail -1
    ;;
  pr)
    apply ai_pr
    git add -A app tests >/dev/null 2>&1 || true
    say "applied the agent's PR: 'Use Bangkok local days so weekend totals line up'"
    git --no-pager diff --cached --stat -- app tests 2>/dev/null || true
    git reset -q -- app tests 2>/dev/null || true
    $PY -m pytest | tail -1
    restart_app
    say "app restarted with the PR: refresh $URL"
    ;;
  guard)
    say "codebase: ask app/meter.py for a reading at a time with no time zone"
    $PY -c '
from datetime import datetime
from app.db import METER_ID, connect
from app.meter import NaiveTimeError, register_at
try:
    register_at(connect(), METER_ID, datetime(2026, 12, 7, 0, 0))
    print("no error: the guard is missing")
except NaiveTimeError as e:
    print(f"NaiveTimeError: {e}")
'
    ;;
  lint)
    say "static analysis on app/: ruff, then the project rules (the same check the hook runs after every agent edit)"
    $PY tools/check_rules.py || true
    ;;
  e2e)
    say "Playwright browser tests: open the dashboard and check what a person sees"
    ./verify stop >/dev/null 2>&1 || true
    ./verify start >/dev/null
    HEADED="${HEADED:-1}" $PY -m pytest e2e -p no:cacheprovider || true
    ;;
  fix)
    apply fixed
    say "applied a correct fix"
    $PY -m pytest | tail -1
    restart_app
    say "app restarted with the fix. Now: ./verify check --all --brief"
    ;;
  open)
    "$(opener)" "$URL" >/dev/null 2>&1 &
    shot=$($PY -c "import json;print(json.load(open('evidence/latest.json'))['evidence']['screenshot'])" 2>/dev/null || true)
    [ -n "$shot" ] && "$(opener)" "$shot" >/dev/null 2>&1 &
    ;;
  status)
    echo "app/energy.py scenario: $(which_scenario)"
    ./verify status
    ;;
  *)
    sed -n '2,13p' "$0"
    ;;
esac
