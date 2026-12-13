"""Record a narrated walkthrough of a temporary CredResolve workspace on macOS."""
import argparse
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
import wave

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

    def shot(chapter, caption, seconds=5, narration=None):
        page.evaluate("""([chapter, caption, mode]) => {
          document.body.style.height = '822px'
          const bar = document.getElementById('caption') || document.createElement('div')
          bar.id='caption'
          bar.style.cssText='position:fixed;inset:auto 0 0 0;height:78px;background:#182b42;color:white;display:flex;align-items:center;gap:25px;padding:0 32px;z-index:99;font:19px system-ui,sans-serif'
          bar.innerHTML='<b></b><span></span><small></small>'
          bar.children[0].style.cssText='color:#f7a489;font-size:14px;letter-spacing:1px;min-width:180px'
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
        frames.append((name, seconds, narration or caption))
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

    def send(text):
        box = page.locator("#composer textarea")
        box.fill(text)
        box.press("Enter")
        ready()

    def new_case():
        page.locator("[data-go=new]").click()
        page.locator(".hero").wait_for()
        ready()

    def center(selector):
        page.locator(selector).last.evaluate("el=>el.scrollIntoView({block:'center'})")

    login("Sam")
    shot("CREDRESOLVE", "An operations desk for product requests and engineering cases.", narration=
         "Welcome to Cred Resolve. The navigation stays on the left, and the case content gets the rest of the screen. "
         "I’ll walk through five synthetic examples. The recording uses offline rehearsal, with live Codex results in the evaluation report.")
    send("The collection dashboard is showing incorrect numbers.")
    shot("01   /   DASHBOARD", "The report is missing the team, date, and comparison figures.", narration=
         "Sam starts with a dashboard that shows the wrong total. The agent asks for the missing context before looking at the ledger.")
    send("North on 2026-12-01 expected 1200 got 1500")
    page.locator("article.resolution").wait_for()
    shot("01   /   EVIDENCE", "₹1,500 displayed · ₹1,200 settled · ₹300 pending", narration=
         "With North, December first, and the expected total, the sandbox reproduces the discrepancy. "
         "The dashboard counts fifteen hundred rupees, including three hundred that are still pending.")
    failed = page.locator(".resolution details").first
    failed.locator("summary").click()
    center(".resolution details:first-of-type pre")
    shot("01   /   REGRESSION", "The pending-only change still counts a reversed payment.", narration=
         "Excluding pending payments fixes the original example. A separate regression check catches the problem it leaves behind: a reversed payment still gets counted.")
    failed.locator("summary").click()
    page.get_by_text("Proposed patch", exact=True).click()
    center(".resolution details:last-of-type pre")
    shot("01   /   PATCH REVIEW", "The settled-only candidate passes four checks and awaits review.", narration=
         "The second candidate counts only settled payments. It passes all four checks and produces this diff for Lee to review.")
    login("Lee", "latest")
    page.once("dialog", lambda dialog: dialog.accept("Reviewed the passing regression checks."))
    page.get_by_role("button", name="Accept tested patch").click()
    ready()
    login("Sam", "latest")
    page.once("dialog", lambda dialog: dialog.accept("Confirmed that the totals reconcile in the sandbox."))
    page.get_by_role("button", name="Confirm outcome").click()
    ready()
    center(".case-heading")
    shot("01   /   VERIFICATION", "Lee reviews the patch. Sam confirms the outcome.", narration=
         "Lee accepts the tested patch for verification. Sam checks the result and confirms it. The case is now closed.")
    new_case()
    send("We need AI to improve agent productivity.")
    shot("02   /   DISCOVERY", "The agent asks which part of the workflow takes time.", narration=
         "The next request is to use AI to improve productivity. The conversation starts with the work that takes too long.")
    send("Agents spend 10 minutes on manual notes.")
    send("Target 5 minutes. Agents must review drafts.")
    page.locator("article.prd").wait_for()
    page.locator(".tabs [data-tab=Requirements]").click()
    shot("02   /   REQUIREMENTS", "Reported baseline of 10 minutes · target of 5 minutes · human review", narration=
         "After-call notes take ten minutes today. Sam sets a five-minute target and requires agents to review drafts. "
         "The requirements view keeps the baseline, target, proposed approach, and acceptance criteria separate.")
    new_case()
    send("The system is not allowing agents to call customers after 7 PM. Please fix this.")
    send("North team on 2026-12-01. Denied at 19:05 Asia/Kolkata.")
    page.locator("article.investigation").wait_for()
    page.get_by_text("Calling policy, settings and log", exact=True).click()
    center(".investigation")
    shot("03   /   CALLING POLICY", "North policy and dialer stop calls at 19:00. The 19:05 denial is expected.", narration=
         "The next report sounds like a defect. The evidence shows that North’s current policy and dialer both stop calls at seven P M. "
         "The denial at seven oh five is expected. The policy and the configuration are both visible in the case.")
    login("Lee", "latest")
    page.locator("nav [data-go=cases]").click()
    ready()
    page.locator("#rows button").filter(has_text="improve agent productivity").click()
    ready()
    send("Target 3 minutes.")
    login("Reviewer", "latest")
    page.locator(".tabs [data-tab=Requirements]").click()
    page.locator(".conflict select").select_option(label="5 minutes")
    page.locator("[name=reason]").fill("The pilot team agreed to five minutes for the first release.")
    shot("04   /   CONFLICT", "The 3-minute and 5-minute targets stay attributed.", narration=
         "Lee proposes three minutes for the productivity pilot. Cred Resolve keeps both targets and their sources. "
         "Approval waits until the Reviewer picks a target and records why.")
    page.locator(".conflict button").click()
    ready()
    center("#approve")
    shot("04   /   APPROVAL", "The Reviewer approves the current revision and creates two linked tickets.", narration=
         "The Reviewer keeps five minutes for the pilot. Approval applies to this revision and creates separate implementation and measurement tickets.")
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
    shot("04   /   OWNERSHIP", "Sam assigns the pilot. Measurement waits for delivery.", narration=
         "Sam assigns the pilot to Lee. The measurement ticket waits for that work to be delivered.")
    login("Lee", "nav [data-go=tickets]")
    update("start", "Pilot implementation started.")
    update("block", "Waiting for a sample of approved note templates.")
    page.locator("nav [data-go=follow-ups]").click()
    ready()
    shot("04   /   FOLLOW-UP", "The blocker appears in Follow-ups.", narration=
         "When Lee reports a blocker, both Lee and Sam can see the follow-up in their inboxes.")
    page.locator("nav [data-go=tickets]").click()
    ready()
    update("start", "Approved templates received.")
    update("deliver", "Pilot ready for verification.")
    login("Sam", "nav [data-go=tickets]")
    update("reopen", "Pilot still takes eight minutes. Review the extra editing step.")
    shot("04   /   REOPENED", "The pilot takes eight minutes. Sam reopens the ticket.", narration=
         "The pilot is delivered, but it still takes eight minutes. Sam records the gap and reopens the ticket for another pass.")
    new_case()
    page.locator("[data-example='4']").click()
    page.locator(".send").click()
    ready()
    send("North on 2026-12-01 expected 1200 got 1500")
    page.locator("article.resolution").wait_for()
    assert page.locator(".resolution summary").get_by_text("Failed", exact=False).count() == 2
    center(".resolution")
    shot("05   /   FAILED REPAIR", "Both candidates fail the settlement control. Engineering reviews the open case.", narration=
         "In the final scenario, an unverified settlement row makes both candidates fail. "
         "The app keeps the investigation and the two test outcomes, leaves the case open, and routes it to engineering.")
    page.close()
    return frames


def narrate(frames, folder, voice):
    rate = 48_000
    timeline = []
    with wave.open(str(folder / "narration.wav"), "wb") as track:
        track.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        for i, (image, minimum, text) in enumerate(frames):
            clip = folder / f"speech-{i:02}.wav"
            subprocess.run(["say", "-v", voice, "-r", "168", "--file-format=WAVE",
                            "--data-format=LEI16@48000", "-o", str(clip), text], check=True)
            with wave.open(str(clip), "rb") as audio:
                samples = audio.getnframes()
                if not samples or (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) != (1, 2, rate):
                    raise RuntimeError(f"No usable narration for {image}. Check the installed macOS voice.")
                speech = audio.readframes(samples)
            lead = round(rate * .18)
            duration = math.ceil(max(minimum, samples / rate + .6) * 24) / 24
            track.writeframes(b"\0" * (lead * 2) + speech + b"\0" * ((round(duration * rate) - lead - samples) * 2))
            timeline.append((image, duration))
    return timeline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "CredResolve-demo.mp4")
    parser.add_argument("--voice", default="Flo (English (US))")
    args = parser.parse_args()
    if not shutil.which("say"):
        parser.error("Recording narration requires the macOS say command.")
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
        durations = narrate(frames, folder, args.voice)
        timeline = "".join(f"file '{name}'\nduration {duration}\n" for name, duration in durations)
        (folder / "frames.txt").write_text(timeline + f"file '{frames[-1][0]}'\n")
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-f", "concat",
                        "-i", "frames.txt", "-i", "narration.wav", "-vf", "fps=24",
                        "-af", "loudnorm=I=-17:TP=-1.5:LRA=7", "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
                        "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-shortest",
                        "-movflags", "+faststart", "-y", str(args.out.resolve())], cwd=folder, check=True)


if __name__ == "__main__":
    main()
