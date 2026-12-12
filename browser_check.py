"""Optional integration smoke test using locally installed Chrome."""
import os
import threading
import tempfile
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright
from backend import create_app


def exercise(page):
    page.set_default_timeout(4500)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto("http://127.0.0.1:8731/")
    page.locator(".hero").wait_for()

    def send(text):
        page.locator("textarea").fill(text)
        page.locator("textarea").press("Enter")
        page.locator('main[aria-busy="false"]').wait_for()

    page.locator("[data-example='0']").click()
    page.locator(".send").click()
    page.locator("article.decision").wait_for()
    send("North on 2026-12-01 expected 1200 got 1500")
    page.get_by_text("Proposed patch", exact=True).click()
    assert "settled_only" in page.locator(".resolution").inner_text()
    page.locator("[data-go=new]").click()
    page.locator(".hero").wait_for()
    send("We need AI to improve agent productivity.")
    send("Agents spend 10 minutes on manual notes.")
    send("Target 5 minutes.")
    page.locator("article.prd").wait_for()
    page.locator("#actor").fill("Lee")
    send("Target 3 minutes.")
    page.locator("#actor").fill("Sam")
    page.locator("#actor").blur()
    page.locator(".tabs [data-tab=Requirements]").click()
    page.locator("select").select_option(label="5 minutes")
    page.locator("[name=reason]").fill("Agreed pilot")
    page.locator(".conflict button").click()
    page.locator("#approve").click()
    page.locator("article.approval").wait_for()
    page.locator("[data-go=tickets]").click()
    page.locator(".grid article").first.wait_for()
    assert page.locator(".grid article").count() == 2
    page.set_viewport_size({"width":390, "height":844})
    page.locator("#menu").click()
    page.locator("[data-go=cases]").click()
    page.locator("#search").fill("productivity")
    assert page.locator("#rows button").count() == 1
    page.locator("#rows button").click()
    page.locator("article.approval").wait_for()
    assert page.evaluate("document.querySelector('main').scrollWidth <= innerWidth")
    assert not errors, errors
    print("Browser workflows passed")


if __name__ == "__main__":
    os.environ.pop("CRED_OLLAMA_MODEL", None)
    os.environ.pop("CRED_LLAMA_LOCAL", None)
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as playwright:
        app = create_app(Path(temp) / "check.sqlite")
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8731, log_level="error"))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        assert server.started
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page()
        try:
            exercise(page)
        except Exception:
            print(page.locator("body").inner_text()[-700:])
            raise
        finally:
            browser.close()
            server.should_exit = True
            thread.join(3)
