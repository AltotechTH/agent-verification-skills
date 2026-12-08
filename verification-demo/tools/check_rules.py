#!/usr/bin/env python3
"""Static analysis for the agent's code, in two parts:

  1. ruff, the standard Python linter (config in ruff.toml): unused names, likely bugs, datetimes without a time zone.
  2. Project rules: review comments we kept repeating, turned into checks that tell the agent what to do instead.
     A general linter cannot know these, because they are about this domain (meters, local days, app/meter.py).

  python3 tools/check_rules.py [paths...]   human/CI mode (default: app/), exit 1 on findings
  python3 tools/check_rules.py --hook       Claude Code PostToolUse hook: reads the hook JSON on stdin,
                                            checks the edited file, exit 2 sends the message back to the agent
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROVE = "Then prove it: ./verify check --all"

RULES = [
    ("R001 utc-day-bucket",
     re.compile(r"\b(date|strftime)\s*\([^)]*\bts\b", re.I),
     "Day bucketing on the raw UTC `ts` column. A day is the site's local calendar day. "
     "Get the zone with app.db.site_for_meter(conn, meter_id)['tz'] and build local-midnight boundaries with zoneinfo. "
     "See .claude/skills/verify-energy/references/features/daily-energy.md#gotchas."),
    ("R002 hardcoded-utc-offset",
     re.compile(r"""['"]\s*[+-]\s*\d+\s*hours?\s*['"]|timedelta\(\s*hours\s*=\s*[+-]?\d+\s*\)"""),
     "Hardcoded UTC offset. Sites are in different time zones, and some have daylight saving. Use sites.tz with zoneinfo."),
    ("R003 max-minus-min-register",
     re.compile(r"MAX\s*\(\s*kwh_register\s*\)\s*-\s*MIN\s*\(\s*kwh_register\s*\)", re.I),
     "MAX-MIN of a cumulative register inside a bucket drops the interval between the bucket's last read and the next boundary. "
     "Energy for a period = register at the end boundary - register at the start boundary."),
    ("R004 raw-readings-query",
     re.compile(r"\bFROM\s+readings\b", re.I),
     "Raw query on the readings table. Read the register only through app/meter.py: "
     "local_day_window(conn, meter_id, day) for a day's boundaries, energy_between(conn, meter_id, start, end) for its energy. "
     "Those functions refuse times without a time zone."),
]

# Modules allowed to touch the readings table directly: the schema/seed module and the one reader.
RAW_READINGS_OK = {"app/db.py", "app/meter.py"}


def lint_file(path: Path) -> list[str]:
    findings = []
    try:
        lines = path.read_text(errors="replace").splitlines()
    except FileNotFoundError:
        return findings
    rel_posix = path.resolve().relative_to(ROOT).as_posix() if path.resolve().is_relative_to(ROOT) else ""
    for n, line in enumerate(lines, 1):
        for rule, rx, msg in RULES:
            if rule.startswith("R004") and rel_posix in RAW_READINGS_OK:
                continue
            if rx.search(line):
                rel = path.resolve().relative_to(ROOT) if path.resolve().is_relative_to(ROOT) else path
                findings.append(f"{rel}:{n}: {rule}: {msg}\n    > {line.strip()}")
    return findings


def ruff_bin() -> str | None:
    local = ROOT / ".venv" / "bin" / "ruff"
    return str(local) if local.exists() else shutil.which("ruff")


def run_ruff(targets: list[Path]) -> tuple[bool, str]:
    """(ran, findings). findings is empty when ruff passes."""
    exe = ruff_bin()
    if not exe:
        return False, ""
    out = subprocess.run([exe, "check", "--output-format", "concise", "--no-fix", *map(str, targets)],
                         cwd=ROOT, capture_output=True, text=True)
    if out.returncode == 0:
        return True, ""
    lines = [ln for ln in out.stdout.splitlines() if ln and not ln.startswith(("Found ", "[*]"))]
    return True, "\n".join(lines)


def in_scope(path: Path) -> bool:
    p = path.resolve()
    return p.suffix == ".py" and p.is_relative_to(ROOT / "app")


def hook() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    fp = (event.get("tool_input") or {}).get("file_path")
    if not fp:
        return 0
    path = Path(fp)
    if not in_scope(path):
        return 0
    marker = ROOT / ".verify" / "agent_edited"  # read by the Stop hook: app/ changed, evidence now required
    marker.parent.mkdir(exist_ok=True)
    marker.write_text(str(path))
    parts = []
    _, ruff_out = run_ruff([path])
    if ruff_out:
        parts.append("ruff (standard linter):\n" + ruff_out)
    findings = lint_file(path)
    if findings:
        parts.append("Project rules:\n" + "\n\n".join(findings))
    if parts:
        print("Static analysis failed for the file you just edited. Fix these before continuing:\n\n" + "\n\n".join(parts) + f"\n\n{PROVE}", file=sys.stderr)
        return 2
    return 0


def main(argv: list[str]) -> int:
    if "--hook" in argv:
        return hook()
    targets = [Path(a) for a in argv] or [ROOT / "app"]
    files = [f for t in targets for f in ([t] if t.is_file() else sorted(t.rglob("*.py")))]
    ran, ruff_out = run_ruff(targets)
    if not ran:
        print("1. ruff (standard Python linter): not installed, skipped (uv pip install -r requirements.txt)")
    else:
        print("1. ruff (standard Python linter): " + ("no findings" if not ruff_out else "findings\n" + ruff_out))
    findings = [x for f in files for x in lint_file(f)]
    print(f"2. Project rules: {len(findings)} finding(s) in {len(files)} files" + ("\n\n" + "\n\n".join(findings) if findings else ""))
    return 1 if (findings or ruff_out) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
