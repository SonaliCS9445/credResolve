"""Produce a captioned screen walkthrough from a temporary, isolated workspace."""
from pathlib import Path
import subprocess
import tempfile
import threading
import time

import imageio_ffmpeg
from playwright.sync_api import sync_playwright
import uvicorn

from credresolve.backend import create_app
from tests.test_support import PASSWORDS, TestClient

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://127.0.0.1:8735"


def walkthrough(browser, folder):
    frames = []
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.set_default_timeout(100000)
    page.goto(ORIGIN)
    mode = "Offline rehearsal"

    def shot(chapter, caption, seconds=5):
        page.evaluate("""([chapter, caption, mode]) => {
          document.body.style.height = '804px'
          const bar = document.getElementById('caption') || document.createElement('div')
          bar.id='caption'
          bar.style.cssText='position:fixed;inset:auto 0 0 0;height:96px;background:#182b42;color:white;display:flex;align-items:center;gap:30px;padding:0 36px;z-index:99;font:22px system-ui,sans-serif'
          bar.innerHTML='<b></b><span></span><small></small>'
          bar.children[0].style.cssText='color:#f7a489;font-size:16px;letter-spacing:1px;min-width:190px'
          bar.children[1].style.flex='1'
          bar.children[2].style.cssText='font-size:15px;color:#e2ebf1'
          bar.children[0].textContent=chapter
          bar.children[1].textContent=caption
          bar.children[2].textContent=mode
          document.body.append(bar)
        }""", [chapter, caption, mode])
        page.wait_for_timeout(160)
        name = f"frame{len(frames):03}.png"
        page.screenshot(path=folder / name)
        frames.append((name, seconds))
        print(name, chapter, caption, flush=True)

    def ready():
        page.locator('main[aria-busy="false"]').wait_for()
        if page.locator("#notice").inner_text().strip():
            raise RuntimeError(page.locator("#notice").inner_text())

    def login(user, dest=None):
        if dest:
            page.locator("#logout").click()
        page.locator("#login select").select_option(user)
        page.locator("#login [name=password]").fill(PASSWORDS[user])
        page.locator("#login button").click()
        page.locator("#profile").wait_for()
        ready()
        if dest:
            if dest == "latest":
                page.locator("nav [data-go=cases]").click()
                ready()
                page.locator("#rows button").first.click()
            else:
                page.locator(dest).first.click()
            ready()

    def send(text, chapter=None, caption=None):
        box = page.locator("#composer textarea")
        box.fill(text)
        if chapter:
            shot(chapter, caption, 4)
        box.press("Enter")
        ready()

    def new_case():
        page.locator("[data-go=new]").click()
        page.locator(".hero").wait_for()
        ready()

    def center(selector):
        page.locator(selector).last.evaluate("el=>el.scrollIntoView({block:'center'})")

    login("Sam")
    shot("CREDRESOLVE", "An operations request starts a case. Follow the evidence through to review.", 4)
    send("The collection dashboard is showing incorrect numbers.")
    shot("01   /   INTAKE", "Sam reports a discrepancy. The agent asks for the missing context.")
    send("North on 2026-12-01 expected 1200 got 1500")
    page.locator("article.resolution").wait_for()
    shot("02   /   EVIDENCE", "The ledger explains the INR 300 difference. Pending payments were counted.", 6)
    failed = page.locator(".resolution details").first
    failed.locator("summary").click()
    center(".resolution details:first-of-type pre")
    shot("03   /   RECOVERY", "Removing pending payments works here. On December 2, reversed payments still inflate the total.", 7)
    failed.locator("summary").click()
    page.get_by_text("Proposed patch", exact=True).click()
    center(".resolution details:last-of-type pre")
    shot("03   /   RECOVERY", "Counting settled payments passes all four checks. The patch awaits human review.", 6)
    new_case()
    page.locator("[data-example='4']").click()
    page.locator(".send").click()
    ready()
    send("North on 2026-12-01 expected 1200 got 1500")
    page.locator("article.resolution").wait_for()
    shot("FAILED REPAIR", "The settlement control still fails after two tests. The case goes to engineering.", 6)
    new_case()
    send("The system is not allowing agents to call customers after 7 PM. Please fix this.")
    send("North team on 2026-12-01. Denied at 19:05 Asia/Kolkata.", "04   /   POLICY", "The case needs the affected team and incident time.")
    page.locator("article.investigation").wait_for()
    shot("04   /   POLICY", "The fictional North policy and dialer both stop calls at 19:00. The 19:05 denial is expected.", 6)
    new_case()
    send("We need AI to improve agent productivity.")
    shot("05   /   DISCOVERY", "The requested technology is only a suggestion. What slows agents down?")
    send("Agents spend 10 minutes on manual notes.")
    send("Target 5 minutes.", "05   /   DISCOVERY", "Sam defines the target after describing the current workflow.")
    page.locator("article.prd").wait_for()
    page.locator(".tabs [data-tab=Requirements]").click()
    shot("06   /   PRD", "The draft connects a measurable outcome with acceptance criteria and alternatives.", 6)
    login("Lee", "latest")
    send("Target 3 minutes.")
    login("Reviewer", "latest")
    page.locator(".tabs [data-tab=Requirements]").click()
    page.locator(".conflict select").select_option(label="5 minutes")
    page.locator("[name=reason]").fill("The pilot team agreed to five minutes for the first release.")
    shot("07   /   CONFLICT", "Lee proposes three minutes. Both targets remain visible until the reviewer records a decision.", 7)
    page.locator(".conflict button").click()
    ready()
    center("#approve")
    shot("08   /   APPROVAL", "Approval applies only to the revision on screen.")
    page.locator("#approve").click()
    ready()
    login("Sam", "nav [data-go=tickets]")
    card = page.locator(".grid article").first

    def update(op, note):
        card.locator("[name=operation]").select_option(op)
        card.locator("[name=note]").fill(note)
        card.get_by_text("Save update").click()
        ready()

    update("assign", "Lee owns the note-taking pilot.")
    shot("09   /   OWNERSHIP", "Sam assigns the pilot to Lee. Measurement waits for delivery.", 5)
    login("Lee", "nav [data-go=tickets]")
    update("start", "Pilot implementation started.")
    update("block", "Waiting for a sample of approved note templates.")
    page.locator("nav [data-go=follow-ups]").click()
    ready()
    shot("10   /   FOLLOW-UP", "A blocker appears in the owner and requester inboxes.")
    page.locator("nav [data-go=tickets]").click()
    ready()
    update("start", "Approved templates received.")
    update("deliver", "Pilot ready for verification.")
    login("Sam", "nav [data-go=tickets]")
    update("reopen", "Pilot still takes eight minutes. Review the extra editing step.")
    shot("11   /   VERIFICATION", "The pilot missed the target. Sam reopens it and records what still needs work.", 7)
    page.close()
    return frames


def main():
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as driver:
        folder = Path(tmp)
        app = create_app(folder / "demo.sqlite", provider="offline")
        TestClient(app)
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8735, log_level="error"))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        assert server.started
        browser = driver.chromium.launch(channel="chrome", headless=True)
        try:
            frames = walkthrough(browser, folder)
        finally:
            browser.close()
            server.should_exit = True
            thread.join(4)
        timeline = "".join(f"file '{name}'\nduration {duration}\n" for name, duration in frames)
        (folder / "frames.txt").write_text(timeline + f"file '{frames[-1][0]}'\n")
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-f", "concat",
                        "-i", "frames.txt", "-vf", "fps=12", "-c:v", "libx264", "-crf", "17",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-y",
                        str(ROOT / "docs" / "CredResolve-demo.mp4")], cwd=folder, check=True)


if __name__ == "__main__":
    main()
