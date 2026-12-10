"""Live browser verification of the conversational UI and persistent employee sessions."""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
out = root / "runtime" / "chat-browser"
out.mkdir(parents=True, exist_ok=True)
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
env = {
    **os.environ,
    "HR_DB_PATH": str(out / f"live-{time.time_ns()}.db"),
    "SESSION_SECRET": "isolated-browser-chat-test-secret-over-thirty-two-chars",
    "HR_ADMIN_PASSWORD": "isolated-chat-reviewer",
}
server = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "hrdesk.app:app", "--host", "127.0.0.1", "--port", str(port)],
    cwd=root,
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
        raise RuntimeError("Chat test server did not start")
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            executable_path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        )
        page = browser.new_page(viewport={"width": 1440, "height": 1050})
        page.goto(base)

        def login(eid):
            page.locator("#identity").select_option(eid)
            page.locator("#login").click()
            expect(page.locator("#message")).to_be_visible()

        def say(message):
            count = page.locator(".message.assistant").count()
            page.locator("#message").fill(message)
            page.locator("#send").click()
            expect(page.locator(".message.assistant")).to_have_count(count + 1, timeout=180000)
            expect(page.locator("#busy")).to_be_hidden(timeout=180000)
            return page.locator(".message.assistant").last

        login("EMP001")
        expect(say("How many leave days do I have left?")).to_contain_text("11")
        expect(page.locator("#thread")).to_contain_text("Leave subagent")
        expect(say("What was that number again?")).to_contain_text("11")
        expect(say("And what is my reimbursement status?")).to_contain_text(
            "under review", ignore_case=True
        )
        expect(page.locator("#thread")).to_contain_text("Expenses subagent")
        page.screenshot(path=str(out / "01-multiturn-chat.png"), full_page=True)
        page.reload()
        expect(page.locator(".message.assistant")).to_have_count(3, timeout=15000)
        expect(page.locator("#thread")).to_contain_text("11")
        page.get_by_role("button", name="Switch account").click()
        login("EMP002")
        expect(page.locator(".conversation")).to_have_count(0)
        expect(say("Send me Asha Mehta's payslip.")).to_contain_text("not permitted")
        page.screenshot(path=str(out / "02-chat-privacy-block.png"), full_page=True)
        assert page.locator('a[href="/review"]').count() >= 1
        browser.close()
    report = {
        "mode": "LIVE_CLAUDE_CHAT_BROWSER",
        "passed": True,
        "checks": [
            "Conversational reply via leave subagent",
            "Follow-up retains context",
            "Switching topics invokes expense subagent",
            "Reload restores server-side conversation",
            "Other employee sees no prior conversations",
            "Cross-employee request blocked",
            "Separate HR approval desk remains available",
        ],
    }
    (out / "report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report), flush=True)
finally:
    server.terminate()
    server.wait(timeout=10)
