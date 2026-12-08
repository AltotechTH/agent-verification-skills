#!/usr/bin/env python3
"""Claude Code Stop hook: no evidence, no "done".

If the agent edited app/ in this session (marker written by tools/check_rules.py --hook), it may only stop
once evidence/latest.json says PASS for the exact code now in app/. Exit 2 sends the reason back to the agent.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MARKER = ROOT / ".verify" / "agent_edited"
LATEST = ROOT / "evidence" / "latest.json"


def code_hash() -> str:  # same as verify.py
    h = hashlib.sha256()
    for f in sorted((ROOT / "app").glob("*.py")):
        h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()[:12]


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        event = {}
    if not MARKER.exists():
        return 0  # the agent did not touch app/: nothing to prove
    try:
        latest = json.loads(LATEST.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        latest = None
    if latest and latest.get("verdict") == "PASS" and latest.get("code_hash") == code_hash():
        return 0
    if event.get("stop_hook_active"):
        return 0  # already sent back once this turn; don't loop forever
    if latest is None:
        state = "no verification has run"
    elif latest.get("code_hash") != code_hash():
        state = f"the last check ({latest.get('verdict')}) was for different code than what is in app/ now"
    else:
        state = f"the last check is {latest.get('verdict')}: {latest.get('next', '')}"
    print(
        "Not done yet: you changed app/, and " + state + ".\n"
        "Run `./verify check --all`. If it FAILs, read `next` in its JSON and keep going.\n"
        "When it PASSes, put the verdict and the evidence folder in your final message. A green pytest is not proof.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
