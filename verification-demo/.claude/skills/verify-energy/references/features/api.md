# Daily energy API and health

## Summary
`GET /api/daily?meter=MDB-1&days=7` returns the numbers the dashboard renders. `GET /health` reports liveness and "today".

## How to drive it
```bash
./verify api       # {"meter", "site", "tz", "today", "days": [{"day", "kwh"}]}
./verify status    # running? port? stale_code?
```

## What proves it works
`days` lists exactly the 7 local days before `today`, oldest first, each matching `./verify oracle`.

## Gotchas
- Day labels must be local dates. If the API returns a day outside that window, `check` reports
  "API returned days outside the expected local-day window".
- The server is a stdlib `ThreadingHTTPServer` with no reload. Use `check` (restarts on code change) rather than a long-running server you started by hand.
