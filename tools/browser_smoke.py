"""Run from repository root after building frontend. Uses an isolated database."""

import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

with (
    tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as root,
    sync_playwright() as pw,
):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    env = dict(
        os.environ, AIYT_PORT=str(port), GOOGLE_CLIENT_ID="", GOOGLE_CLIENT_SECRET=""
    )
    for key in ("DATA", "PROJECTS", "ASSETS"):
        env[f"AIYT_{key}_DIR"] = str(Path(root) / key)
    shots = Path("docs/screenshots")
    shots.mkdir(exist_ok=True, parents=True)
    errors = []
    for attempt in range(2):
        start = time.monotonic()
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--port",
                str(port),
                "--no-access-log",
            ],
            cwd="backend",
            env=env,
        )
        try:
            while time.monotonic() - start < 60:
                if server.poll() is not None:
                    raise RuntimeError("Startup failed")
                try:
                    urllib.request.urlopen(
                        url + "/api/system/health", timeout=1
                    ).close()
                    break
                except OSError:
                    time.sleep(0.2)
            print("Startup", round(time.monotonic() - start, 2))
            browser = pw.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 940})
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on(
                "response",
                lambda r: (
                    errors.append((r.status, r.url.split("?")[0]))
                    if r.status >= 400
                    else None
                ),
            )
            page.on(
                "console",
                lambda m: errors.append(m.text) if m.type == "error" else None,
            )
            page.goto(url, wait_until="networkidle")
            if not attempt:
                page.screenshot(path=shots / "setup.png")
                page.get_by_text("Load Labeled Sample Demo", exact=True).click()
            page.get_by_text("DEMO · Sample data", exact=True).wait_for(timeout=30000)
            if attempt:
                print("Restart retained demo")
                browser.close()
                break
            page.wait_for_timeout(700)
            page.screenshot(path=shots / "dashboard.png")
            nav = page.locator("nav button")
            assert nav.count() == 12
            for i in range(nav.count()):
                print(i, nav.nth(i).inner_text())
                nav.nth(i).click()
                page.wait_for_timeout(400)
                assert page.locator("main").inner_text().strip()
            main = page.locator("main")
            main.get_by_text("Backup SQLite DB", exact=True).click()
            main.get_by_text("Database backed up to", exact=False).wait_for()
            assert list((Path(root) / "DATA" / "backups").glob("*.db"))
            nav.nth(1).click()
            with page.expect_response(
                lambda r: "/api/channel/audit/run" in r.url
            ) as audit:
                main.get_by_text("Run Fresh Channel Audit", exact=True).click()
            assert audit.value.ok
            main.get_by_text("Videos Audited", exact=True).wait_for()
            nav.nth(2).click()
            with page.expect_response(
                lambda r: "/api/channel/analytics" in r.url and "fmt=short" in r.url
            ) as filtered:
                main.locator("select").first.select_option("short")
            rows = filtered.value.json()["videos"]
            assert rows and all(v["format"] == "short" for v in rows)
            nav.nth(3).click()
            main.get_by_text("Score components", exact=False).first.click()
            main.get_by_text("historical performance", exact=False).first.wait_for()
            nav.nth(9).click()
            main.get_by_text("Pause", exact=True).click()
            main.get_by_text("Resume", exact=True).click()
            main.get_by_text("Pause", exact=True).wait_for()
            print(
                "Backup, audit, Shorts filter, score details and queue controls passed"
            )
            nav.first.click()
            page.get_by_title("Toggle Dark / Light Mode").click()
            page.get_by_title("Toggle English LTR / Arabic RTL").click()
            assert page.locator("[dir=rtl]").count()
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(600)
            page.screenshot(path=shots / "mobile.png")
            assert page.locator("body").evaluate("e=>e.scrollWidth") <= 390
            browser.close()
        finally:
            server.terminate()
            server.wait(timeout=15)
            print(errors)
    assert not errors
