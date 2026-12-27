"""Real service worker, network loss, competing edits and billing controls."""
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
    page=register(browser,"traveller9",360)
    page.get_by_text("Pocket",exact=True).click()
    page.get_by_text("Offline editor ready.",exact=False).wait_for()
    page.locator("#note:enabled").wait_for()
    click(page,"Save on this device")
    page.context.set_offline(True)
    page.fill("#note","Train draft")
    page.goto(origin)
    assert page.input_value("#note")=="Train draft"
    page.fill("#note","Updated offline")
    page.select_option("#language","kn")
    page.get_by_role("button",name="ಕರಡು ಸಿಂಕ್ ಮಾಡಿ").wait_for()
    page.reload()
    assert page.input_value("#language")=="kn"
    page.select_option("#language","hi")
    page.get_by_role("button",name="ड्राफ़्ट सिंक करें").wait_for()
    assert page.input_value("#note")=="Updated offline"
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.select_option("#language","en")
    page.context.set_offline(False)
    req=page.context.request
    note=req.get(origin+"/api/notebook").json()
    note.pop("owner")
    note["body"]="From another device"
    assert req.put(origin+"/api/notebook",data=note,headers={"X-Twin":"web"}).ok
    click(page,"Sync draft")
    page.locator("#other").wait_for()
    assert page.input_value("#other")==note["body"]
    assert page.input_value("#note")=="Updated offline"
    click(page,"Save my version instead")
    page.get_by_text("Synced privately.").wait_for()
    assert req.get(origin+"/api/notebook").json()["body"]=="Updated offline"
    page.goto(origin+"/pocket.html")
    page.fill("#cap","100")
    click(page,"Set cap")
    page.get_by_text("spent of ₹100",exact=False).wait_for()
    click(page,"Subscribe for ₹99")
    page.on("dialog",lambda d:d.accept())
    click(page,"Enable automatic test renewal")
    click(page,"Stop automatic renewal")
    click(page,"Meter requests at ₹1 each")
    click(page,"Stop metering")
    click(page,"Refund current test period")
    page.get_by_text("Inactive · ₹0",exact=False).wait_for()
    click(page,"Subscribe for ₹99")
    click(page,"Cancel plan")
    page.get_by_text("Inactive · ₹99",exact=False).wait_for()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not page.evaluate("async()=> (await Promise.all((await caches.keys()).map(async k=>(await caches.open(k)).keys()))).flat().some(r=>r.url.includes('/api/'))")
    click(page,"Remove local copy")
    page.wait_for_function("!localStorage.getItem('twinstagram.pocket.v1')")
    assert not errors,errors


errors=[]
origin="http://localhost:8379"
with tempfile.TemporaryDirectory() as d,sync_playwright() as p:
    env={k:v for k,v in os.environ.items() if not k.startswith("TWIN_")}
    proc=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--port","8379","--log-level","warning"],
                          env=dict(env,TWIN_DB=d+"/browser.sqlite"))
    try:
        for _ in range(60):
            try:
                with urllib.request.urlopen(origin,timeout=1):
                    break
            except OSError:
                time.sleep(.1)
        browser=p.webkit.launch() if os.getenv("WEBKIT") else p.chromium.launch(executable_path=os.getenv("CHROMIUM"),args=["--disable-gpu"])
        exercise(browser)
        browser.close()
        print("Pocket offline and recovery flow passed")
    finally:
        proc.terminate()
        proc.wait()
