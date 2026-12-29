"""Exercise the Pages site from a project subdirectory with no backend."""
import os
import shutil
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class Static(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check(browser, base, width):
    page = browser.new_page(viewport={"width": width, "height": 850}, reduced_motion="reduce")
    errors = []
    page.set_default_timeout(5000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: errors.append((r.status, r.url)) if r.status >= 400 else None)
    page.on("websocket", lambda s: errors.append(s.url))
    page.on("request", lambda r: errors.append(r.url) if not r.url.startswith(base) else None)
    page.on("console", lambda e: print(e.text) if e.type == "error" else None)
    page.goto(base)
    page.wait_for_selector("#compose")

    def visit(name):
        page.click(f'[data-action="tab"][data-id="{name}"]')
        page.wait_for_selector(f'[data-id="{name}"].active')
        assert not page.inner_text("#error"), page.inner_text("#error")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        assert not errors, errors

    for name in "Feed Explore Studio People Canvas Twin Memory Circles Inbox Career Wellbeing Safety".split():
        visit(name)
    visit("Canvas")
    page.fill("#compose [name=topic]", "Web design")
    page.fill("#compose textarea", "Test a mobile layout")
    page.check("#compose [name=assist]")
    page.click("#compose button.primary")
    page.click('[data-action="approve"]')
    page.get_by_text("Test a mobile layout", exact=False).first.wait_for()
    visit("Feed")
    page.locator('[data-action="react"]').first.click()
    page.wait_for_selector('[data-action="react"].active')
    for mode in ("stories", "events", "reels"):
        page.click(f'[data-action="mode"][data-id="{mode}"]')
        page.wait_for_selector(".post")
    page.wait_for_selector("video")
    assert page.locator("video").get_attribute("src") == "./pages/reel-0.mp4"
    visit("Studio")
    page.wait_for_selector(".slides img")
    page.locator(".slides img").first.scroll_into_view_if_needed()
    page.wait_for_function("document.querySelector('.slides img').naturalWidth>0")
    page.locator('[data-action="nextSlide"]').first.click()
    visit("Inbox")
    page.click('[data-action="chat"].primary')
    page.fill("#message textarea", "Hello from Pages")
    page.click("#message button")
    page.get_by_text("Hello from Pages", exact=False).first.wait_for()
    visit("Twin")
    page.locator('[data-action="introduce"]').first.click()
    page.get_by_text("Waiting for approval").first.wait_for()
    for name in ("pocket", "orbit", "support"):
        page.click(f'#sections a[href="./{name}.html"]')
        page.wait_for_url(base + name + ".html")
        if name == "orbit":
            page.click("#join")
            page.wait_for_selector("#room")
            page.fill("#add textarea", "A second idea")
            page.click("#add button")
            page.get_by_text("A second idea").wait_for()
        elif name == "pocket":
            page.fill("#note", "Pages draft")
            page.click("#sync")
            page.get_by_text("Preview updated", exact=False).wait_for()
        else:
            page.fill("#ticket textarea", "Test only")
            page.click("#ticket button")
            page.get_by_text("Preview only", exact=False).wait_for()
        page.click('a[href="./#view=Feed"]')
        page.wait_for_selector('[data-id="Feed"].active')
    assert not errors, errors
    print(f"{width}px: all 15 sections accessible and no backend calls")
    page.close()


with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
    public = Path(folder) / "Twinstagram"
    public.mkdir()
    for path in ("index.html", "orbit.html", "support.html", "pocket.html"):
        shutil.copy(ROOT / path, public)
    for path in ("pages", "web"):
        shutil.copytree(ROOT / path, public / path)
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Static, directory=folder)) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}/Twinstagram/"
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"), args=["--no-sandbox"])
        try:
            for width in (1350, 375):
                check(browser, base, width)
        finally:
            browser.close()
            server.shutdown()
