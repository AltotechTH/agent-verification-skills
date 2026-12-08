#!/usr/bin/env python3
"""verify: drive the Demo Tower dashboard and prove that its numbers are right.

Every command prints JSON. Errors print {"ok": false, "error": ..., "fix": ...} and exit 2.
`check` exits 0 on PASS and 1 on FAIL, and writes an evidence folder either way.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path


def find_root() -> Path:
    for p in Path(__file__).resolve().parents:
        if (p / "app" / "server.py").exists():
            return p
    raise SystemExit(json.dumps({"ok": False, "error": "could not find the project root (no app/server.py above this script)"}))


ROOT = find_root()
sys.path.insert(0, str(ROOT))
STATE_DIR = ROOT / ".verify"
STATE = STATE_DIR / "state.json"
LOG = STATE_DIR / "server.log"
EVIDENCE = ROOT / "evidence"
DEFAULT_PORT = 8765
METER = "MDB-1"


class VerifyError(Exception):
    def __init__(self, error: str, fix: str = ""):
        super().__init__(error)
        self.error, self.fix = error, fix


def out(obj: dict, code: int = 0) -> None:
    try:
        print(json.dumps(obj, indent=2, ensure_ascii=False), flush=True)
    except BrokenPipeError:  # output piped into head and friends
        sys.stdout = open(os.devnull, "w")
    sys.exit(code)


# ---------- server lifecycle ----------

def code_hash() -> str:
    h = hashlib.sha256()
    for f in sorted((ROOT / "app").glob("*.py")):
        h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()[:12]


def read_state() -> dict | None:
    try:
        return json.loads(STATE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except (ProcessLookupError, PermissionError):
        return False


def health(port: int, timeout: float = 1.0) -> dict | None:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=timeout) as r:
            return json.loads(r.read())
    except Exception:
        return None


def port_busy(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def start_server(port: int) -> dict:
    st = read_state()
    if st and pid_alive(st["pid"]) and health(st["port"]):
        return {"started": False, "reason": "already running (started by verify)", **st}
    if port_busy(port):
        raise VerifyError(
            f"port {port} is already in use by a process verify did not start",
            f"stop that process, or run `./verify start --port {port + 1}`",
        )
    from app import db

    db.seed()
    STATE_DIR.mkdir(exist_ok=True)
    log = open(LOG, "ab")
    proc = subprocess.Popen(
        [sys.executable, "-m", "app.server", "--port", str(port)],
        cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
    )
    for _ in range(60):
        h = health(port)
        if h:
            st = {"pid": proc.pid, "port": port, "url": f"http://127.0.0.1:{port}/", "code_hash": code_hash(),
                  "started_at": datetime.now().isoformat(timespec="seconds"), "today": h["today"], "log": str(LOG.relative_to(ROOT))}
            STATE.write_text(json.dumps(st, indent=2))
            return {"started": True, **st}
        if proc.poll() is not None:
            break
        time.sleep(0.2)
    tail = LOG.read_text(errors="replace").splitlines()[-15:] if LOG.exists() else []
    raise VerifyError("the app did not become healthy within 12s", "read the log tail below, fix the error in app/, then rerun `./verify start`\n" + "\n".join(tail))


def stop_server() -> dict:
    st = read_state()
    if not st:
        return {"stopped": False, "reason": "verify has not started a server (nothing to clean up)"}
    if pid_alive(st["pid"]):
        os.killpg(st["pid"], signal.SIGTERM)
        for _ in range(25):
            if not pid_alive(st["pid"]):
                break
            time.sleep(0.1)
    STATE.unlink(missing_ok=True)
    return {"stopped": True, "pid": st["pid"], "port": st["port"]}


def ensure_running(port: int) -> tuple[dict, bool, str | None]:
    """Return (state, started_by_this_call, note). Restarts the server when app/ code changed since it started."""
    st = read_state()
    if st and pid_alive(st["pid"]) and health(st["port"]):
        if st.get("code_hash") != code_hash():
            stop_server()
            return start_server(st["port"]), False, "restarted: app/ code changed since the server started"
        return st, False, None
    STATE.unlink(missing_ok=True)
    return start_server(port), True, None


# ---------- data sources ----------

def api_daily(port: int, days: int) -> dict:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/daily?meter={METER}&days={days}", timeout=5) as r:
        return json.loads(r.read())


def oracle_daily(today: str, days: int) -> list[dict]:
    """Independent truth: the meter's own register at each local midnight (billing log). Never computed by the app."""
    from app import db

    db.seed()  # no-op when already seeded
    conn = db.connect()
    reads = {r["local_day"]: r["kwh_register"] for r in conn.execute(
        "SELECT local_day, kwh_register FROM meter_midnight_reads WHERE meter_id = ?", (METER,))}
    conn.close()
    end = date.fromisoformat(today)
    rows = []
    for i in range(days, 0, -1):
        d = end - timedelta(days=i)
        a, b = reads.get(d.isoformat()), reads.get((d + timedelta(days=1)).isoformat())
        rows.append({"day": d.isoformat(), "kwh": None if a is None or b is None else round(b - a, 1)})
    return rows


def launch_browser(p, headed: bool = False):
    """Playwright Chromium: bundled first, then installed Chrome/Chromium. headed=True opens a visible, slowed-down window."""
    tried = []
    common = {"headless": not headed, "slow_mo": 350 if headed else 0}
    attempts = [("bundled chromium", {})] + [(f"channel {c}", {"channel": c}) for c in ("chrome", "chromium")]
    attempts += [(f"executable {n}", {"executable_path": shutil.which(n)}) for n in
                 ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable") if shutil.which(n)]
    for label, kw in attempts:
        try:
            return p.chromium.launch(**common, **kw), label
        except Exception as e:  # noqa: BLE001
            tried.append(f"{label}: {str(e).splitlines()[0][:120]}")
    raise VerifyError("no browser available for UI checks (" + "; ".join(tried) + ")",
                      "run `python -m playwright install chromium`, or install chromium with your package manager. "
                      "Use `--no-ui` to check API vs meter only (weaker evidence).")


def with_page(port: int, fn, headed: bool = False):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise VerifyError("playwright is not installed", "uv pip install -r requirements.txt (or .venv/bin/pip install ...), then `.venv/bin/python -m playwright install chromium`")
    with sync_playwright() as p:
        browser, how = launch_browser(p, headed)
        try:
            page = browser.new_page(viewport={"width": 1180, "height": 860}, device_scale_factor=1 if headed else 2)
            page.goto(f"http://127.0.0.1:{port}/", wait_until="load")
            return fn(page), how
        finally:
            try:
                browser.close()
            except Exception:  # noqa: BLE001  the window was closed by hand
                pass


HIGHLIGHT_JS = """(el) => { el.scrollIntoView({block: 'center'}); el.style.outline = '3px solid #005494'; el.style.background = '#e6eef4'; }"""


def show_reading(page) -> None:
    """Headed mode only: highlight each value the check reads, so an audience can follow along."""
    cells = page.locator('[data-testid^="kwh-"]')
    for i in range(cells.count()):
        cells.nth(i).evaluate(HIGHLIGHT_JS)
        page.wait_for_timeout(400)


def hold_for_audience(page) -> None:
    """Headed mode only: keep the verdict on screen. In a terminal: until Enter is pressed or the window is closed."""
    page.evaluate("window.scrollTo(0, 0)")
    if not sys.stdin.isatty():
        page.wait_for_timeout(4000)
        return
    print("verify: the browser stays on the result. Press Enter here (or close the window) to finish.",
          file=sys.stderr, flush=True)
    pressed = threading.Event()
    threading.Thread(target=lambda: (sys.stdin.readline(), pressed.set()), daemon=True).start()
    try:
        while not pressed.is_set() and not page.is_closed():
            page.wait_for_timeout(250)
    except Exception:  # noqa: BLE001  the window was closed by hand
        pass


def read_ui(page) -> dict:
    cells = page.locator('[data-testid^="kwh-"]')
    days = [{"day": cells.nth(i).get_attribute("data-testid")[4:], "kwh": float(cells.nth(i).get_attribute("data-kwh"))}
            for i in range(cells.count())]
    kpi = page.locator('[data-testid="kpi-yesterday"]')
    return {"days": days, "kpi_yesterday": {"day": kpi.get_attribute("data-day"), "kwh": float(kpi.get_attribute("data-kwh") or "nan")},
            "title": page.title()}


ANNOTATE_JS = """
(args) => {
  const {rows, verdict, headline} = args;
  const ok = verdict === 'PASS';
  const banner = document.createElement('div');
  banner.setAttribute('data-testid', 'verify-banner');
  banner.style.cssText = `padding:12px 32px;font:600 15px system-ui;color:#fff;background:${ok ? '#15803d' : '#b91c1c'}`;
  banner.textContent = headline;
  document.body.prepend(banner);
  const th = document.querySelector('[data-testid="daily-table"] thead tr');
  th.insertAdjacentHTML('beforeend', '<th class="num">Meter (oracle)</th><th class="num">Diff</th><th>Verify</th>');
  for (const r of rows) {
    const tr = document.querySelector(`[data-testid="row-${r.day}"]`);
    if (!tr) continue;
    const good = r.status === 'PASS';
    const diff = r.diff_kwh === null ? 'n/a' : (r.diff_kwh > 0 ? '+' : '') + r.diff_kwh.toFixed(1);
    tr.insertAdjacentHTML('beforeend', `<td class="num">${r.oracle_kwh === null ? 'n/a' : r.oracle_kwh.toLocaleString('en-US',{minimumFractionDigits:1})}</td>` +
      `<td class="num" style="color:${good ? '#15803d' : '#b91c1c'};font-weight:700">${diff}</td>` +
      `<td style="font-weight:700;color:${good ? '#15803d' : '#b91c1c'}">${good ? 'PASS' : 'FAIL'}</td>`);
    if (!good) tr.style.cssText = 'background:#fef2f2;outline:2px solid #b91c1c;outline-offset:-2px';
    const bar = document.querySelector(`[data-testid="bar-${r.day}"] rect`);
    if (bar && !good) { bar.setAttribute('stroke', '#b91c1c'); bar.setAttribute('stroke-width', '4'); }
  }
}
"""


# ---------- check ----------

def compare(ui: list[dict] | None, api: list[dict], oracle: list[dict], tol: float) -> list[dict]:
    ui_m = {r["day"]: r["kwh"] for r in ui} if ui is not None else None
    api_m = {r["day"]: r["kwh"] for r in api}
    rows = []
    for o in oracle:
        d, ok = o["day"], o["kwh"]
        a = api_m.get(d)
        u = ui_m.get(d) if ui_m is not None else None
        problems = []
        if ok is None:
            problems.append("no meter reads for this day")
        if a is None:
            problems.append("day missing from API")
        if ui_m is not None and u is None:
            problems.append("day missing from dashboard")
        if ok is not None and a is not None and abs(a - ok) > tol:
            problems.append("API differs from meter")
        if ui_m is not None and u is not None and a is not None and abs(u - a) > 0.05:
            problems.append("dashboard differs from API")
        rows.append({
            "day": d, "weekday": date.fromisoformat(d).strftime("%a"),
            "ui_kwh": u, "api_kwh": a, "oracle_kwh": ok,
            "diff_kwh": None if a is None or ok is None else round(a - ok, 1),
            "diff_pct": None if a is None or not ok else round((a - ok) / ok * 100, 2),
            "status": "PASS" if not problems else "FAIL", "problems": problems,
        })
    extra = sorted(set(api_m) - {o["day"] for o in oracle})
    if extra:
        rows.append({"day": ",".join(extra), "status": "FAIL", "problems": ["API returned days outside the expected local-day window"],
                     "ui_kwh": None, "api_kwh": None, "oracle_kwh": None, "diff_kwh": None, "diff_pct": None, "weekday": ""})
    return rows


def diagnose(rows: list[dict]) -> str:
    fails = [r for r in rows if r["status"] == "FAIL"]
    if not fails:
        return "All days match the meter's own midnight reads. Attach the evidence folder to your report."
    probs = {p for r in fails for p in r["problems"]}
    if "dashboard differs from API" in probs:
        return "Dashboard and API disagree: the rendering in app/server.py is wrong, not the computation. See references/features/daily-energy.md."
    if probs & {"day missing from API", "API returned days outside the expected local-day window"}:
        return ("The API's day labels do not line up with the site's local days. Days must be the site's local calendar days (sites.tz). "
                "See references/features/daily-energy.md#gotchas.")
    diffs = [r["diff_kwh"] for r in fails if r["diff_kwh"] is not None]
    if diffs and all(d < 0 for d in diffs) and max(abs(d) for d in diffs) < 0.02 * min(r["oracle_kwh"] for r in fails if r["oracle_kwh"]):
        return ("Every failing day is short by a similar small amount, about one 15-minute interval. Check the day boundaries: "
                "a day's energy is the register at the next local midnight minus the register at this local midnight. "
                "MAX-MIN inside a day drops the last interval. See references/features/daily-energy.md#gotchas.")
    return ("Days are off in both directions, largest around the weekend and Monday. That pattern means energy is landing on the wrong day: "
            "check that days are bucketed in the site's local time (sites.tz), not UTC. See references/features/daily-energy.md#gotchas.")


def cmd_check(a) -> None:
    st, started_here, note = ensure_running(a.port)
    port, today = st["port"], st["today"]
    try:
        api = api_daily(port, a.days)
        oracle = oracle_daily(today, a.days)
        if a.day:
            oracle = [o for o in oracle if o["day"] == a.day] or [{"day": a.day, "kwh": None}]
        api_rows = api["days"] if not a.day else [r for r in api["days"] if r["day"] == a.day]
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        folder = EVIDENCE / f"{stamp}-daily-energy"
        folder.mkdir(parents=True, exist_ok=True)

        def judge(ui):
            rows = compare(ui, api_rows, oracle, a.tolerance_kwh)
            n_fail = sum(r["status"] == "FAIL" for r in rows)
            verdict = "PASS" if n_fail == 0 else "FAIL"
            headline = (f"verify-energy · {verdict} · {len(rows) - n_fail}/{len(rows)} days match the meter's midnight reads "
                        f"(tolerance {a.tolerance_kwh} kWh) · {datetime.now():%Y-%m-%d %H:%M:%S}")
            return rows, n_fail, verdict, headline

        browser, shot = None, None
        if a.no_ui:
            rows, n_fail, verdict, headline = judge(None)
        else:
            def read_judge_annotate(page):
                if a.headed:
                    show_reading(page)
                ui = read_ui(page)["days"]
                if a.day:
                    ui = [r for r in ui if r["day"] == a.day]
                res = judge(ui)
                rows, _, verdict, headline = res
                page.evaluate(ANNOTATE_JS, {"rows": rows, "verdict": verdict, "headline": headline})
                page.screenshot(path=str(folder / "dashboard.png"), full_page=True)
                if a.headed:
                    hold_for_audience(page)
                return res
            (rows, n_fail, verdict, headline), browser = with_page(port, read_judge_annotate, headed=a.headed)
            shot = str((folder / "dashboard.png").relative_to(ROOT))
        report = {
            "ok": True, "check": "daily-energy", "verdict": verdict, "headline": headline,
            "meter": METER, "site_tz": api["tz"], "today": today, "tolerance_kwh": a.tolerance_kwh,
            "layers": {"ui": "dashboard DOM via Playwright (Chromium)" if not a.no_ui else "SKIPPED (--no-ui)", "api": "/api/daily",
                       "oracle": "meter_midnight_reads: the meter's own register at each local midnight"},
            "code_hash": code_hash(), "server": {"port": port, "note": note, "browser": browser},
            "days": rows,
            "summary": {"pass": len(rows) - n_fail, "fail": n_fail,
                        "max_abs_diff_kwh": max((abs(r["diff_kwh"]) for r in rows if r["diff_kwh"] is not None), default=None)},
            "next": diagnose(rows),
            "evidence": {"dir": str(folder.relative_to(ROOT)), "screenshot": shot, "report": str((folder / "report.json").relative_to(ROOT))},
        }
        (folder / "report.json").write_text(json.dumps(report, indent=2))
        md = [f"# {headline}", "", "| Day | | Dashboard | API | Meter | Diff | |", "|---|---|---:|---:|---:|---:|---|"]
        md += [f"| {r['day']} | {r['weekday']} | {r['ui_kwh']} | {r['api_kwh']} | {r['oracle_kwh']} | {r['diff_kwh']} | {r['status']} |" for r in rows]
        md += ["", f"Next: {report['next']}", "", f"Screenshot: {shot}"]
        (folder / "summary.md").write_text("\n".join(md) + "\n")
        (EVIDENCE / "latest.json").write_text(json.dumps(report, indent=2))
    finally:
        if started_here and not a.keep_running:
            stop_server()
    if a.brief:
        report = {k: report[k] for k in ("verdict", "headline", "summary", "next", "evidence")} | {
            "days": [{k: r[k] for k in ("day", "weekday", "api_kwh", "oracle_kwh", "diff_kwh", "status")} for r in rows]}
    out(report, 0 if verdict == "PASS" else 1)


# ---------- other commands ----------

def cmd_doctor(a) -> None:
    checks = []
    checks.append({"check": "python", "ok": sys.version_info >= (3, 10), "detail": sys.version.split()[0], "fix": "use Python 3.10+"})
    dbp = ROOT / "data" / "demo.db"
    checks.append({"check": "database", "ok": dbp.exists(), "detail": str(dbp.relative_to(ROOT)), "fix": "./verify seed"})
    try:
        import playwright  # noqa: F401
        checks.append({"check": "playwright", "ok": True, "detail": "importable"})
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                b, how = launch_browser(p)
                b.close()
            checks.append({"check": "browser", "ok": True, "detail": how})
        except VerifyError as e:
            checks.append({"check": "browser", "ok": False, "detail": e.error, "fix": e.fix})
    except ImportError:
        checks.append({"check": "playwright", "ok": False, "detail": "not installed", "fix": "uv pip install -r requirements.txt, then .venv/bin/python -m playwright install chromium"})
    st = read_state()
    running = bool(st and pid_alive(st["pid"]) and health(st["port"]))
    checks.append({"check": "server", "ok": True, "detail": f"running on {st['port']}" if running else "not running (check starts it on demand)"})
    if not running and port_busy(a.port):
        checks.append({"check": "port", "ok": False, "detail": f"{a.port} busy (not ours)", "fix": f"use --port {a.port + 1}"})
    ok = all(c["ok"] for c in checks)
    out({"ok": ok, "root": str(ROOT), "checks": checks}, 0 if ok else 2)


def cmd_seed(a) -> None:
    from app import db
    if a.dry_run:
        out({"ok": True, "dry_run": True, "would": "delete and recreate data/demo.db" if a.reset else "seed data/demo.db if empty"})
    out({"ok": True, **db.seed(reset=a.reset)})


def cmd_start(a) -> None:
    out({"ok": True, **start_server(a.port)})


def cmd_status(a) -> None:
    st = read_state()
    running = bool(st and pid_alive(st["pid"]) and health(st["port"]))
    stale = running and st.get("code_hash") != code_hash()
    out({"ok": True, "running": running, "stale_code": stale, **(st or {}),
         **({"hint": "app/ changed since start; the next check restarts it"} if stale else {})})


def cmd_stop(a) -> None:
    out({"ok": True, **stop_server()})


def cmd_api(a) -> None:
    st, started, note = ensure_running(a.port)
    try:
        out({"ok": True, "note": note, **api_daily(st["port"], a.days)})
    finally:
        if started:
            stop_server()


def cmd_oracle(a) -> None:
    st = read_state()
    today = (st or {}).get("today") or os.environ.get("DEMO_TODAY", "2026-12-08")
    out({"ok": True, "source": "meter_midnight_reads", "today": today, "days": oracle_daily(today, a.days)})


def cmd_ui_read(a) -> None:
    st, started, note = ensure_running(a.port)
    try:
        data, how = with_page(st["port"], read_ui)
        out({"ok": True, "browser": how, "note": note, **data})
    finally:
        if started:
            stop_server()


def cmd_screenshot(a) -> None:
    st, started, note = ensure_running(a.port)
    path = Path(a.out) if a.out else EVIDENCE / f"{datetime.now():%Y%m%d-%H%M%S}-screenshot.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        _, how = with_page(st["port"], lambda page: page.screenshot(path=str(path), full_page=True))
        out({"ok": True, "screenshot": str(path.resolve().relative_to(ROOT)) if path.resolve().is_relative_to(ROOT) else str(path), "browser": how, "note": note})
    finally:
        if started:
            stop_server()


def cmd_snapshot(a) -> None:
    st, started, note = ensure_running(a.port)
    try:
        snap, how = with_page(st["port"], lambda page: page.locator("body").aria_snapshot())
        out({"ok": True, "browser": how, "note": note, "aria_snapshot": snap})
    finally:
        if started:
            stop_server()


def cmd_cleanup(a) -> None:
    if a.dry_run:
        st = read_state()
        would = {"would_stop": {"pid": st["pid"], "port": st["port"]} if st and pid_alive(st["pid"]) else None}
        if a.evidence:
            would["would_delete"] = str(EVIDENCE.relative_to(ROOT)) if EVIDENCE.exists() else None
        out({"ok": True, "dry_run": True, **would})
    res = stop_server()
    if a.evidence:
        shutil.rmtree(EVIDENCE, ignore_errors=True)
        res["evidence_deleted"] = True
    out({"ok": True, **res})


HELP = """\
Drive the Demo Tower dashboard and prove its numbers against the meter.

typical loop:
  ./verify doctor                      # environment ready? (python, db, playwright, browser)
  ./verify check --all                 # dashboard vs API vs meter, every day; writes evidence/
  ./verify check --day 2026-12-06      # one day
  ./verify cleanup                     # stop only what verify started

inspect:
  ./verify api | oracle | ui-read | snapshot | screenshot --out evidence/x.png

exit codes: 0 ok/PASS, 1 FAIL, 2 environment or usage error (JSON says how to fix)
"""


def main() -> None:
    p = argparse.ArgumentParser(prog="verify", description=HELP, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", type=int, default=int(os.environ.get("VERIFY_PORT", DEFAULT_PORT)), help="app port (default 8765)")
    sub = p.add_subparsers(dest="cmd", required=True, metavar="command")

    sub.add_parser("doctor", help="check python, database, playwright, browser, port").set_defaults(fn=cmd_doctor)
    s = sub.add_parser("seed", help="create the demo database (deterministic data)")
    s.add_argument("--reset", action="store_true", help="delete and recreate data/demo.db")
    s.add_argument("--dry-run", action="store_true", help="say what would happen, change nothing")
    s.set_defaults(fn=cmd_seed)
    sub.add_parser("start", help="start the app in the background and wait for /health").set_defaults(fn=cmd_start)
    sub.add_parser("status", help="is the app running, and is it running the current code?").set_defaults(fn=cmd_status)
    sub.add_parser("stop", help="stop the app if verify started it").set_defaults(fn=cmd_stop)
    for name, fn, h in (("api", cmd_api, "GET /api/daily as the app computes it"),
                        ("oracle", cmd_oracle, "the meter's own daily energy from its midnight reads (independent truth)")):
        s = sub.add_parser(name, help=h)
        s.add_argument("--days", type=int, default=7)
        s.set_defaults(fn=fn)
    sub.add_parser("ui-read", help="read the numbers a user sees, from the dashboard DOM").set_defaults(fn=cmd_ui_read)
    s = sub.add_parser("screenshot", help="full-page screenshot of the dashboard (evidence)")
    s.add_argument("--out", help="output path (default evidence/<time>-screenshot.png)")
    s.set_defaults(fn=cmd_screenshot)
    sub.add_parser("snapshot", help="accessibility snapshot of the dashboard (what is on screen, as text)").set_defaults(fn=cmd_snapshot)
    s = sub.add_parser("check", help="dashboard vs API vs meter for each day; writes an evidence folder")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--all", action="store_true", help="every day in the dashboard window (default)")
    g.add_argument("--day", help="one local day, YYYY-MM-DD")
    s.add_argument("--days", type=int, default=7, help=argparse.SUPPRESS)
    s.add_argument("--tolerance-kwh", type=float, default=0.5, help="allowed |API - meter| per day (default 0.5)")
    s.add_argument("--no-ui", action="store_true", help="skip the browser layer (weaker evidence)")
    s.add_argument("--headed", action="store_true", help="show the browser while it reads the dashboard and keep it on the result until Enter (for demos; needs a display)")
    s.add_argument("--keep-running", action="store_true", help="leave the app running if check started it")
    s.add_argument("--brief", action="store_true", help="shorter JSON (verdict, summary, next, per-day diffs)")
    s.set_defaults(fn=cmd_check)
    s = sub.add_parser("cleanup", help="stop what verify started; optionally delete evidence/")
    s.add_argument("--evidence", action="store_true", help="also delete evidence/")
    s.add_argument("--dry-run", action="store_true", help="say what would be stopped or deleted, change nothing")
    s.set_defaults(fn=cmd_cleanup)

    a = p.parse_args()
    try:
        a.fn(a)
    except VerifyError as e:
        out({"ok": False, "error": e.error, "fix": e.fix}, 2)
    except urllib.error.URLError as e:  # type: ignore[attr-defined]
        out({"ok": False, "error": f"could not reach the app: {e}", "fix": "./verify status, then ./verify stop && ./verify start"}, 2)


if __name__ == "__main__":
    main()
