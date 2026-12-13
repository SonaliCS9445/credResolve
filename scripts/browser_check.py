"""Optional integration smoke test using locally installed Chrome."""
import os
import threading
import tempfile
import time
from pathlib import Path
from urllib.parse import urljoin

from tests.test_support import PASSWORDS
import uvicorn
from playwright.sync_api import sync_playwright
from credresolve.backend import create_app


def exercise(page):
    page.set_default_timeout(15000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto("http://127.0.0.1:8731/")
    for name, password in PASSWORDS.items():
        page.locator(f"#login [name={name}]").fill(password)
    page.get_by_text("Create accounts", exact=True).click()

    def signin(name, dest=None):
        if dest:
            page.locator("#logout").click()
        page.locator("#login select").select_option(name)
        page.locator("#login [name=password]").fill(PASSWORDS[name])
        page.locator("#login button").click()
        page.locator("#profile").wait_for()
        page.locator('main[aria-busy="false"]').wait_for()
        if dest in {"case", "latest"}:
            page.locator("nav [data-go=cases]").click()
            page.locator("#rows button").first.click()
            if dest == "case":
                page.locator("article.prd").first.wait_for()
        if dest == "tickets":
            page.locator("nav [data-go=tickets]").click()
            page.locator(".grid article").first.wait_for()

    signin("Sam")
    page.locator(".hero").wait_for()
    assert page.locator("#intake-composer form").is_visible()
    icon_url = urljoin(page.url, page.locator('link[rel="icon"]').get_attribute("href"))
    icon = page.request.get(icon_url)
    assert icon.ok and icon.headers["content-type"].startswith("image/svg+xml")

    def send(text):
        page.locator("textarea").fill(text)
        page.locator("textarea").press("Enter")
        page.locator('main[aria-busy="false"]').wait_for()

    page.locator("[data-example='0']").click()
    page.locator(".send").click()
    page.locator("article.decision").wait_for()
    for size in ({"width": 1280, "height": 720}, {"width": 390, "height": 610}):
        page.set_viewport_size(size)
        heights = page.evaluate("""() => ({
            top: document.querySelector('.workspace-bar').offsetHeight,
            workspace: document.querySelector('#workspace-scroll').clientHeight,
            bottom: document.querySelector('#composer-dock').offsetHeight
        })""")
        assert heights["top"] <= 48 and heights["bottom"] <= 64, heights
        assert heights["workspace"] >= size["height"] - 112, heights
        print(f'{size["width"]}×{size["height"]}: {heights["workspace"]} px for content '
              f'({heights["top"]} px header, {heights["bottom"]} px composer)')
    page.set_viewport_size({"width": 1280, "height": 900})
    send("North on 2026-12-01 expected 1200 got 1500")
    page.get_by_text("Proposed patch", exact=True).click()
    assert "settled_only" in page.locator(".resolution").inner_text()
    signin("Lee", "latest")
    page.once("dialog", lambda dialog: dialog.accept("Reviewed the passing fixture checks."))
    page.get_by_role("button", name="Accept tested patch").click()
    page.get_by_text("Requester · Verify that the outcome addresses the report.").wait_for()
    signin("Sam", "latest")
    page.once("dialog", lambda dialog: dialog.accept("The reported total reconciles."))
    page.get_by_role("button", name="Confirm outcome").click()
    page.get_by_text("The requester confirmed the outcome.").wait_for()
    page.locator("[data-go=new]").click()
    page.locator("[data-example='4']").click()
    page.locator(".send").click()
    page.locator('main[aria-busy="false"]').wait_for()
    send("North on 2026-12-01 expected 1200 got 1500")
    assert page.locator(".resolution summary").get_by_text("Failed", exact=False).count() == 2
    assert page.get_by_role("button", name="Download patch").count() == 0
    page.locator("[data-go=new]").click()
    page.locator(".hero").wait_for()
    send("We need AI to improve agent productivity.")
    send("Agents spend 10 minutes on manual notes.")
    send("Target 5 minutes.")
    page.locator("article.prd").wait_for()
    signin("Lee", "case")
    send("Target 3 minutes.")
    signin("Reviewer", "case")
    page.locator(".tabs [data-tab=Requirements]").click()
    page.locator(".conflict select").select_option(label="5 minutes")
    page.locator("[name=reason]").fill("Agreed pilot")
    page.locator(".conflict button").click()
    page.locator("#approve").click()
    page.locator("article.approval").wait_for()
    page.locator("nav [data-go=tickets]").click()
    page.locator(".grid article").first.wait_for()
    assert page.locator(".grid article").count() == 2
    def update(operation, status):
        card = page.locator(".grid article").first
        card.locator("[name=operation]").select_option(operation)
        if operation == "assign":
            card.locator("[name=owner]").select_option("Lee")
        card.locator("[name=note]").fill("Verified demo outcome")
        card.get_by_text("Save update").click()
        page.locator('main[aria-busy="false"]').wait_for()
        assert card.locator(".badge").text_content() == status

    signin("Sam", "tickets")
    update("assign", "open")
    signin("Lee", "tickets")
    update("start", "in progress")
    update("block", "blocked")
    page.locator("[data-go=follow-ups]").click()
    page.get_by_text("Unblock Implement pilot", exact=False).first.wait_for()
    page.locator("nav [data-go=tickets]").click()
    update("start", "in progress")
    update("deliver", "delivered")
    signin("Sam", "tickets")
    update("reopen", "reopened")
    page.set_viewport_size({"width":390, "height":844})
    page.locator("#menu").click()
    page.locator("[data-go=cases]").click()
    page.locator("#search").fill("productivity")
    assert page.locator("#rows button").count() == 1
    page.locator("#rows button").click()
    page.locator("article.approval").wait_for()
    assert page.evaluate("document.querySelector('main').scrollWidth <= innerWidth")
    page.set_viewport_size({"width":1280, "height":900})
    page.locator("[data-go=new]").click()
    page.locator(".hero").wait_for()
    send("The system is not allowing agents to call customers after 7 PM.")
    send("North on 2026-12-01")
    page.get_by_text("Calling policy, settings and log", exact=True).click()
    assert "OPS-01 v2" in page.locator(".investigation").inner_text()
    signin("Reviewer", "tickets")
    page.locator("nav [data-go=cases]").click()
    page.locator("#rows button").first.click()
    page.get_by_text("Knowledge", exact=True).click()
    page.locator("#feedback [name=category]").select_option("operational")
    page.locator("#feedback [name=note]").fill("Confirmed cutoff in Operations policy.")
    page.locator("#feedback button").click()
    page.get_by_text("Confirmed cutoff in Operations policy.", exact=True).wait_for()
    assert not errors, errors
    print("Browser workflows passed")


if __name__ == "__main__":
    os.environ.pop("CRED_OLLAMA_MODEL", None)
    os.environ.pop("CRED_LLAMA_LOCAL", None)
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as playwright:
        app = create_app(Path(temp) / "check.sqlite", provider="offline")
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
            print(page.locator("body").inner_text()[-700:].encode("ascii","replace").decode())
            raise
        finally:
            browser.close()
            server.should_exit = True
            thread.join(3)
