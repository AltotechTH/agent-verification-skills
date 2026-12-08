"""Playwright fixtures for the browser tests.

HEADED=1 opens a visible, slowed-down browser (for demos). The app must be running: ./verify start
"""
from __future__ import annotations

import os
import shutil

import pytest

BASE_URL = f"http://127.0.0.1:{os.environ.get('VERIFY_PORT', '8765')}/"
HEADED = os.environ.get("HEADED") == "1"


def _launch(p):
    common = {"headless": not HEADED, "slow_mo": 500 if HEADED else 0}
    attempts = [{}, {"channel": "chrome"}, {"channel": "chromium"}]
    attempts += [{"executable_path": shutil.which(n)} for n in ("chromium", "chromium-browser", "google-chrome") if shutil.which(n)]
    errors = []
    for kw in attempts:
        try:
            return p.chromium.launch(**common, **kw)
        except Exception as e:  # noqa: BLE001
            errors.append(str(e).splitlines()[0])
    pytest.skip("no browser for Playwright: " + "; ".join(errors))


@pytest.fixture
def page():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = _launch(p)
        page = browser.new_page(viewport={"width": 1180, "height": 860})
        page.goto(BASE_URL, wait_until="load")
        yield page
        if HEADED:
            page.wait_for_timeout(1500)
        browser.close()
