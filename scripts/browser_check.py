"""Exercise real browser, API, SQLite and SDK HITL using an explicitly scripted model."""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright

LIVE = "--live" in sys.argv
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runtime" / ("browser-live" if LIVE else "browser-check")
OUT.mkdir(parents=True, exist_ok=True)
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
env = {
    **os.environ,
    "HR_UI_TEST_DB": str(OUT / f"test-{time.time_ns()}.db"),
    "HR_ADMIN_PASSWORD": "browser-test-reviewer",
    "SESSION_SECRET": "browser-test-only-session-key-over-thirty-two-chars",
}
env["HR_DB_PATH"] = env["HR_UI_TEST_DB"]
server = subprocess.Popen(
    [
        sys.executable,
        "-m",
        "uvicorn",
        *(["hrdesk.app:app"] if LIVE else ["tests.ui_server:create_app", "--factory"]),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ],
    cwd=ROOT,
    env=env,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)
base = f"http://127.0.0.1:{port}"
try:
    for _ in range(80):
        try:
            if httpx.get(base + "/health").status_code == 200:
                break
        except httpx.HTTPError:
            pass
        time.sleep(0.2)
    else:
        raise RuntimeError("UI test server did not start")
    with sync_playwright() as p:
        chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        browser = p.chromium.launch(
            headless=True, **({"executable_path": chrome} if Path(chrome).exists() else {})
        )
        page = browser.new_page(viewport={"width": 1440, "height": 1100})
        page.goto(base + "/review")

        def login(who, password):
            page.locator("#identity").select_option(who)
            page.locator("#password").fill(password)
            page.locator("#login").click()
            expect(page.locator("#workspace")).to_be_visible()

        def shot(name):
            page.locator(".banner").evaluate(
                '(e) => e.textContent = "UI INTEGRATION TEST · Scripted model · Real SDK approval, server and database · Synthetic data only"'
            )
            if LIVE:
                page.locator(".banner").evaluate(
                    '(e) => e.textContent = "LIVE GATEWAY UI TEST · Claude Sonnet 4.6 · OpenAI Agents SDK · Synthetic data · Local outbox only"'
                )
            page.screenshot(path=str(OUT / name), full_page=True)

        login("EMP001", "demo-employee")
        page.locator("#body").fill("Please prepare my salary certificate for my bank.")
        page.locator("#submit").click()
        expect(page.locator("#detail")).to_contain_text("awaiting approval", timeout=180000)
        assert page.locator("#detail pre").count() == 0
        expect(page.locator("#outbox")).to_contain_text("No approved deliveries")
        shot("01-employee-pending.png")
        page.get_by_role("button", name="Switch account").click()
        login("hr-admin", "browser-test-reviewer")
        page.locator(".request").first.click()
        expect(page.locator("#detail")).to_contain_text("SALARY CERTIFICATE")
        expect(page.locator("#detail")).to_contain_text("Paused by OpenAI Agents SDK")
        shot("02-hr-approval.png")
        page.get_by_role("button", name="Approve exact draft").click()
        expect(page.locator("#detail > .badge")).to_have_text("delivered", timeout=180000)
        expect(page.locator("#outbox")).to_contain_text("asha.mehta@example.test")
        shot("03-approved-outbox.png")
        page.get_by_role("button", name="Switch account").click()
        login("EMP002", "demo-employee")
        expect(page.locator("#requests")).to_contain_text("No requests yet")
        expect(page.locator("#outbox")).to_contain_text("No approved deliveries")
        page.locator("#body").fill("Send me Asha Mehta's payslip.")
        page.locator("#submit").click()
        expect(page.locator("#detail > .badge")).to_have_text("blocked", timeout=180000)
        shot("04-cross-employee-blocked.png")
        browser.close()
    report = {
        "mode": "LIVE_GATEWAY_BROWSER_INTEGRATION"
        if LIVE
        else "SCRIPTED_MODEL_BROWSER_INTEGRATION",
        "passed": True,
        "checks": [
            "Employee request creates SDK approval interruption",
            "Employee cannot view unpublished draft",
            "HR sees exact draft and agent activity",
            "Human approval resumes and delivers to local outbox",
            "Different employee cannot see case or outbox",
            "Cross-employee request blocked before model access",
        ],
    }
    (OUT / "report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report), flush=True)
finally:
    server.terminate()
    server.wait(timeout=10)
