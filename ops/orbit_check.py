"""Two-account Orbit acceptance test through the browser."""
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
                          permissions=[])
    page.set_default_timeout(10000)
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
    for page in (desktop,mobile):
        page.on("dialog",lambda d:d.accept("Demo") if d.type=="prompt" else d.accept())
        page.get_by_text("Orbit",exact=True).click()
        click(page,"Join room")
        page.locator("#room").wait_for()
    desktop.locator("#map button").nth(4).click()
    desktop.locator("#location",has_text="E1").wait_for()
    desktop.select_option("#gesture","Wave")
    mobile.locator("#people",has_text="@desktop4 · E1 · Mint · Wave").wait_for()
    if desktop.locator("#mode").is_visible():
        click(desktop,"Show 3D")
        click(desktop,"Rotate right")
        assert desktop.evaluate("document.getElementById('scene').getContext('webgl').getError()===0")
        print("WebGL view active")
    desktop.fill("#add textarea","Build a shared prototype")
    click(desktop,"Pin card")
    click(desktop,"Sign card")
    click(mobile,"Verify signature")
    mobile.get_by_text("Verified signature",exact=False).wait_for()
    assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
    with desktop.expect_download() as exported:
        click(desktop,"Export JSON")
    package=exported.value.path()
    desktop.set_input_files("#file",package)
    click(desktop,"Verify file")
    desktop.get_by_text("Verified signature",exact=False).wait_for()
    click(desktop,"Connect service")
    desktop.locator("#secret").wait_for()
    headers={"Authorization":"Bearer "+desktop.input_value("#secret")}
    api=desktop.context.request
    assert api.get(origin+"/api/connected-card",headers=headers).json()["body"]=="Build a shared prototype"
    desktop.locator("#links button").click()
    desktop.locator("#links button").wait_for(state="detached")
    assert api.get(origin+"/api/connected-card",headers=headers).status==404
    click(desktop,"Archive")
    desktop.get_by_text("Archived receipt",exact=False).wait_for()
    click(desktop,"Restore archived card")
    desktop.get_by_text("Card restored.",exact=True).wait_for()
    desktop.fill("#propose input","Host a demo?")
    click(desktop,"Start vote")
    click(desktop,"Yes")
    desktop.get_by_text("Your vote · Yes").wait_for()
    click(mobile,"Yes")
    mobile.get_by_text("Your vote · Yes").wait_for()
    click(desktop,"Close vote")
    mobile.get_by_text("Adopted · 2 yes / 0 no").wait_for()
    click(mobile,"Leave room")
    mobile.locator("#join").wait_for()
    desktop.locator("#people li").nth(1).wait_for(state="detached")
    click(desktop,"Leave room")
    desktop.locator("#join").wait_for()
    assert not errors,errors


errors=[]
origin="http://localhost:8390"
with tempfile.TemporaryDirectory() as d,sync_playwright() as p:
    env={k:v for k,v in os.environ.items() if not k.startswith("TWIN_")}
    proc=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--port","8390","--log-level","warning"],
                          env=dict(env,TWIN_DB=d+"/browser.sqlite"))
    try:
        for _ in range(60):
            try:
                with urllib.request.urlopen(origin,timeout=1):
                    break
            except OSError:
                time.sleep(.1)
        browser=p.webkit.launch() if os.getenv("WEBKIT") else p.chromium.launch(executable_path=os.getenv("CHROMIUM"),args=["--enable-unsafe-swiftshader"])
        exercise(browser)
        browser.close()
        print("Orbit collaboration flow passed")
    finally:
        proc.terminate()
        proc.wait()
