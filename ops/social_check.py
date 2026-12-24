"""Exercise a circle invitation and a private event link across isolated browsers."""
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import sync_playwright


def click(page,label):
    page.get_by_role("button",name=label,exact=True).click()


def register(browser,name,width):
    page=browser.new_page(viewport={"width":width,"height":840},is_mobile=width<500,
                          has_touch=width<500,reduced_motion="reduce",
                          permissions=["clipboard-read","clipboard-write"])
    page.set_default_timeout(6000)
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto(origin)
    click(page,"Create account")
    page.fill("[name=name]",name)
    page.fill("[name=password]","example secret only")
    click(page,"Create account")
    page.locator("#create").wait_for()
    return page


def exercise(browser):
    desktop=register(browser,"desktop4",1220)
    mobile=register(browser,"mobile4",360)
    desktop.fill("#create input","Mysuru club")
    click(desktop,"Create circle")
    desktop.locator("#compose").wait_for()
    click(desktop,"Circles")
    mobile.fill("#join input",desktop.locator("input[readonly]").input_value())
    click(mobile,"Join circle")
    mobile.locator("#compose").wait_for()
    click(desktop,"Feed")
    desktop.get_by_text("＋ Event",exact=True).click()
    desktop.fill("#Event [name=title]","Sketch walk")
    desktop.fill("#Event [name=body]","Bring pencils #art")
    desktop.fill("#Event [name=starts]","2038-05-02T10:30")
    click(desktop,"Publish")
    click(desktop,"Copy link")
    desktop.get_by_text("Link copied").wait_for()
    link=desktop.evaluate("navigator.clipboard.readText()")
    assert link.startswith(origin+"/#post=")
    mobile.goto(link)
    mobile.get_by_text("Sketch walk").wait_for()
    click(mobile,"Going")
    mobile.get_by_text("Cancel RSVP").wait_for()
    mobile.fill("[data-op=comment] input","See you there")
    click(mobile,"Comment")
    mobile.get_by_text("See you there",exact=False).wait_for()
    click(mobile,"Latest")
    mobile.locator('[data-id=latest][aria-pressed=true]').wait_for()
    mobile.select_option("#theme","dark")
    for language,label in [("kn","ಇತ್ತೀಚಿನ"),("hi","नवीनतम"),("en","Latest")]:
        mobile.select_option("#lang",language)
        mobile.get_by_role("button",name=label,exact=True).wait_for()
        assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert mobile.locator("html").get_attribute("lang")==language
    mobile.reload()
    mobile.locator("nav").wait_for()
    assert mobile.locator("html").get_attribute("data-theme")=="dark"
    click(mobile,"People")
    mobile.fill("[name=display]","Sketch artist")
    click(mobile,"Save")
    mobile.locator('[name=display][value="Sketch artist"]').wait_for()
    click(mobile,"Follow")
    mobile.get_by_text("Unfollow",exact=True).wait_for()
    click(mobile,"Add friend")
    mobile.get_by_text("Cancel",exact=True).wait_for()
    click(desktop,"People")
    desktop.get_by_text("Sketch artist").wait_for()
    click(desktop,"Accept")
    desktop.get_by_text("Unfriend",exact=True).wait_for()
    click(mobile,"Feed")
    click(mobile,"Thanks 0")
    click(mobile,"Thanks 1")
    mobile.get_by_text("Thanks 0").wait_for()
    mobile.get_by_text("Collection",exact=True).click()
    mobile.fill("[data-op=save] input","Art")
    click(mobile,"Save")
    mobile.get_by_text("Collection Art").wait_for()
    click(mobile,"Saved")
    click(mobile,"Art")
    mobile.get_by_text("Sketch walk").wait_for()
    click(mobile,"Twin")
    mobile.locator("#preferences").wait_for()
    mobile.select_option("#lang","kn")
    mobile.get_by_text("ಸಹಯೋಗಿಯನ್ನು ಹುಡುಕಿ",exact=True).wait_for()
    assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
    desktop.reload()
    click(desktop,"Feed")
    desktop.get_by_text("1 Going",exact=False).wait_for()
    desktop.keyboard.press("Tab")
    assert desktop.evaluate("document.activeElement.matches(':focus-visible')")
    assert not errors, errors


errors=[]
origin="http://localhost:8357"
with tempfile.TemporaryDirectory() as d,sync_playwright() as p:
    env={k:v for k,v in os.environ.items() if not k.startswith("TWIN_")}
    proc=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--port","8357","--log-level","warning"],
                          env=dict(env,TWIN_DB=d+"/browser.sqlite"))
    try:
        for _ in range(60):
            try:
                with urllib.request.urlopen(origin,timeout=1):
                    break
            except OSError:
                time.sleep(.1)
        browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM"),args=["--disable-gpu"])
        exercise(browser)
        browser.close()
        print("Desktop and mobile social flow passed")
    finally:
        proc.terminate()
        proc.wait()
