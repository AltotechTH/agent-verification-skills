"""Demo Tower energy dashboard: a tiny stdlib HTTP server.

Routes
  /              dashboard (HTML, server-rendered)
  /api/daily     JSON: {"meter", "site", "tz", "today", "days": [{"day", "kwh"}]}
  /health        JSON: {"ok": true, ...}

Run:  python -m app.server --port 8765
"""
from __future__ import annotations

import argparse
import html
import json
import os
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from app import db
from app.energy import daily_energy

TODAY = os.environ.get("DEMO_TODAY", "2026-12-08")  # fixed "today" so the demo is reproducible


def payload(meter_id: str = db.METER_ID, days: int = 7) -> dict:
    conn = db.connect()
    try:
        site = db.site_for_meter(conn, meter_id)
        rows = daily_energy(conn, meter_id, days=days, today=TODAY)
    finally:
        conn.close()
    return {"meter": meter_id, "meter_name": site["meter_name"], "site": site["name"], "tz": site["tz"], "today": TODAY, "days": rows}


def fmt(kwh: float) -> str:
    return f"{kwh:,.1f}"


def weekday(day: str) -> str:
    return date.fromisoformat(day).strftime("%a")


def render(p: dict) -> str:
    days = p["days"]
    peak = max((d["kwh"] for d in days), default=1) or 1
    bar_w, gap, chart_h = 64, 22, 180
    bars = []
    for i, d in enumerate(days):
        h = d["kwh"] / peak * chart_h
        x = 40 + i * (bar_w + gap)
        weekend = weekday(d["day"]) in ("Sat", "Sun")
        fill = "#94a3b8" if weekend else "#2563eb"
        bars.append(
            f'<g data-testid="bar-{d["day"]}">'
            f'<rect x="{x}" y="{20 + chart_h - h:.1f}" width="{bar_w}" height="{h:.1f}" rx="6" fill="{fill}"/>'
            f'<text x="{x + bar_w / 2}" y="{14 + chart_h - h:.1f}" text-anchor="middle" class="v">{d["kwh"]:,.0f}</text>'
            f'<text x="{x + bar_w / 2}" y="{chart_h + 42}" text-anchor="middle" class="d">{weekday(d["day"])} {d["day"][8:]}</text>'
            "</g>"
        )
    width = 40 + len(days) * (bar_w + gap) + 20
    rows = "".join(
        f'<tr data-testid="row-{d["day"]}"><td>{d["day"]}</td><td>{weekday(d["day"])}</td>'
        f'<td class="num" data-testid="kwh-{d["day"]}" data-kwh="{d["kwh"]}">{fmt(d["kwh"])}</td></tr>'
        for d in days
    )
    y = days[-1] if days else None
    kpi = (
        f'<div class="kpi" data-testid="kpi-yesterday" data-day="{y["day"]}" data-kwh="{y["kwh"]}">'
        f'<div class="label">Yesterday · {weekday(y["day"])} {y["day"]}</div>'
        f'<div class="value">{fmt(y["kwh"])} <span>kWh</span></div></div>'
        if y
        else '<div class="kpi" data-testid="kpi-yesterday">No data</div>'
    )
    esc = html.escape
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{esc(p['site'])} · Daily energy</title>
<style>
  :root {{ --ink:#0f172a; --muted:#64748b; --line:#e2e8f0; --bg:#f8fafc; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif; color:var(--ink); background:var(--bg); }}
  header {{ padding:22px 32px; background:#fff; border-bottom:1px solid var(--line); display:flex; align-items:baseline; gap:14px; }}
  header h1 {{ font-size:20px; margin:0; }}
  header .meta {{ color:var(--muted); }}
  main {{ padding:24px 32px; display:grid; align-items:start; grid-template-columns: 260px 1fr; gap:24px; max-width:1100px; }}
  .card {{ background:#fff; border:1px solid var(--line); border-radius:12px; padding:18px 20px; }}
  .kpi .label {{ color:var(--muted); font-size:13px; text-transform:uppercase; letter-spacing:.04em; }}
  .kpi .value {{ font-size:34px; font-weight:700; margin-top:6px; }}
  .kpi .value span {{ font-size:16px; color:var(--muted); font-weight:500; }}
  h2 {{ font-size:14px; margin:0 0 10px; color:var(--muted); text-transform:uppercase; letter-spacing:.04em; }}
  svg text.v {{ font-size:12px; fill:var(--ink); }}
  svg text.d {{ font-size:12px; fill:var(--muted); }}
  table {{ width:100%; border-collapse:collapse; }}
  td, th {{ padding:7px 10px; border-bottom:1px solid var(--line); text-align:left; }}
  th {{ color:var(--muted); font-weight:600; font-size:13px; }}
  .num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  .legend {{ color:var(--muted); font-size:12px; margin-top:6px; }}
  .legend i {{ display:inline-block; width:10px; height:10px; border-radius:2px; margin:0 4px 0 10px; vertical-align:-1px; }}
</style></head>
<body>
<header><h1>{esc(p['site'])} · Daily energy</h1>
  <div class="meta" data-testid="meta">Meter {esc(p['meter'])} ({esc(p['meter_name'])}) · {esc(p['tz'])} · today {esc(p['today'])}</div></header>
<main>
  <section class="card">{kpi}</section>
  <section class="card"><h2>Last 7 days (kWh)</h2>
    <svg width="{width}" height="{chart_h + 56}" role="img" aria-label="Daily energy bar chart">{''.join(bars)}</svg>
    <div class="legend"><i style="background:#2563eb"></i>Weekday<i style="background:#94a3b8"></i>Weekend</div></section>
  <section class="card" style="grid-column: 1 / -1"><h2>Daily energy</h2>
    <table data-testid="daily-table"><thead><tr><th>Day</th><th>Weekday</th><th class="num">Energy (kWh)</th></tr></thead>
    <tbody>{rows}</tbody></table></section>
</main></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: str, ctype: str) -> None:
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        q = parse_qs(url.query)
        meter = q.get("meter", [db.METER_ID])[0]
        try:
            if url.path == "/health":
                return self._send(200, json.dumps({"ok": True, "today": TODAY, "db": str(db.DB_PATH)}), "application/json")
            if url.path == "/api/daily":
                return self._send(200, json.dumps(payload(meter, int(q.get("days", ["7"])[0]))), "application/json")
            if url.path == "/":
                return self._send(200, render(payload(meter)), "text/html; charset=utf-8")
            return self._send(404, json.dumps({"error": f"no route {url.path}"}), "application/json")
        except KeyError as e:
            return self._send(404, json.dumps({"error": str(e)}), "application/json")

    def log_message(self, fmt: str, *args) -> None:  # quieter logs
        print(f"[server] {self.address_string()} {fmt % args}", flush=True)


def main() -> None:
    p = argparse.ArgumentParser(description="Serve the Demo Tower dashboard.")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--host", default="127.0.0.1")
    a = p.parse_args()
    db.seed()  # no-op when already seeded
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    print(f"[server] http://{a.host}:{a.port}  today={TODAY}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
