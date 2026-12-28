"""Private job tracking, memory consent and support ticket browser tests."""
import json
import sqlite3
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
        page.on("dialog",lambda d:d.accept())
        click(page,"Career")
        page.fill("[data-growth=profile] [name=headline]","Engineer")
        page.fill("[name=skills]","Python")
        page.check("[name=visible]")
        click(page,"Save profile")
        page.locator("[data-growth=work]").wait_for()
    desktop.route("**/api/career/github",lambda r:r.fulfill(json={"title":"tool","link":"https://github.com/example/tool"}))
    desktop.get_by_text("Look up a public GitHub project",exact=True).click()
    desktop.fill("[name=repo]","example/tool")
    desktop.check("[data-growth=github] [name=consent]")
    click(desktop,"Check repository")
    desktop.wait_for_function("""() => document.querySelector('[data-growth=work] [name=title]').value==='tool'""")
    assert desktop.input_value("[data-growth=work] [name=link]")=="https://github.com/example/tool"
    assert desktop.input_value("[data-growth=work] [name=claim]")==""
    click(desktop,"Explore")
    desktop.fill("#directory input[name=headline]","Finding designers")
    desktop.fill("#directory textarea","Working on a prototype")
    desktop.check("#directory [name=listed]")
    click(desktop,"Share introduction")
    desktop.get_by_text("Remove introduction",exact=True).wait_for()
    click(mobile,"Explore")
    mobile.get_by_text("Finding designers",exact=True).wait_for()
    click(desktop,"Career")
    click(mobile,"Career")
    click(desktop,"Jobs")
    for field,value in dict(title="Engineer",company="Lab",skills="Python",link="https://example.org/job").items():
        desktop.fill(f"[data-growth=role] [name={field}]",value)
    click(desktop,"Share listing")
    desktop.get_by_text("Engineer",exact=True).last.wait_for()
    desktop.get_by_text("Track application",exact=True).wait_for()
    mobile.locator('[data-action="tab"][data-id="Twin"]').click()
    mobile.fill("#preferences [name=seeking]","Python")
    click(mobile,"Save for 30 days")
    mobile.get_by_text("Opportunity shortlist",exact=True).click()
    click(mobile,"Find opportunities")
    mobile.locator("#rankedRoles a",has_text="Engineer").wait_for()
    assert mobile.locator("#rankedRoles a").first.get_attribute("href")=="https://example.org/job"
    click(mobile,"Career")
    click(mobile,"Jobs")
    mobile.get_by_text("Track application",exact=True).click()
    mobile.select_option("[data-growth=track] select","Applied")
    mobile.fill("[data-growth=track] textarea","Interview next week")
    click(mobile,"Update tracker")
    mobile.get_by_text("Application · Applied",exact=True).wait_for()
    assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
    mobile.select_option("#applicationStage","Applied")
    assert mobile.inner_text("#applicationCount")=="1 tracked"
    with mobile.expect_download() as download:
        click(mobile,"Export applications")
    records=json.loads(download.value.path().read_text())
    assert len(records)==1 and records[0]["notes"]=="Interview next week"
    click(mobile,"Feed")
    mobile.select_option("#search [name=scope]",label="Mysuru club")
    mobile.select_option("#search [name=days]","7")
    mobile.fill("#search [name=q]","@desktop4 #city")
    click(mobile,"Search")
    mobile.get_by_role("button",name="Clear",exact=True).wait_for()
    assert mobile.input_value("#search [name=days]")=="7"
    click(mobile,"Clear")
    mobile.get_by_role("button",name="Clear",exact=True).wait_for(state="detached")
    assert mobile.input_value("#search [name=days]")=="0"
    click(mobile,"My events")
    mobile.locator('[data-id=attending][aria-pressed=true]').wait_for()
    assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
    mobile.keyboard.press("Control+k")
    mobile.fill("#jumpQuery","mem")
    mobile.keyboard.press("Enter")
    mobile.locator("#card").wait_for()
    assert not mobile.locator("#jump").is_visible()
    mobile.get_by_text("Find memories in my notes").click()
    mobile.fill("#notes","Goal to build a library. Skill in Python. Built Node.js 2.0.")
    click(mobile,"Find suggestions")
    mobile.get_by_text("Project · Built Node.js 2.0",exact=True).wait_for()
    click(mobile,"Skill · Skill in Python")
    assert mobile.input_value("#card textarea")=="Skill in Python"
    assert not mobile.context.request.get(origin+"/api/memory").json()["cards"]
    click(mobile,"Remember this")
    mobile.get_by_text("Skill in Python",exact=True).wait_for()
    mobile.get_by_text("Daily brief from this memory",exact=True).click()
    click(mobile,"Start private brief")
    click(mobile,"Refresh locally")
    mobile.locator("#dailyBrief",has_text="Local ranking").wait_for()
    assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
    click(mobile,"Stop brief")
    mobile.get_by_text("Daily brief from this memory",exact=True).wait_for()
    mobile.check(".forgetChoice")
    mobile.fill("#cardSearch","missing")
    assert mobile.inner_text("#cardCount")=="0 of 1 details"
    assert not mobile.is_visible(".forgetChoice")
    mobile.fill("#cardSearch","python")
    assert not mobile.is_checked(".forgetChoice")
    mobile.check(".forgetChoice")
    click(mobile,"Forget selected")
    mobile.get_by_text("Start with one goal",exact=False).wait_for()
    assert not mobile.context.request.get(origin+"/api/memory").json()["cards"]
    mobile.get_by_role("link",name="Support",exact=True).click()
    mobile.fill("#ticket textarea","Please check the activity view")
    click(mobile,"Submit ticket")
    mobile.locator("#mine",has_text="Please check").wait_for()
    assert not mobile.locator("#admin").is_visible()
    assert not errors,errors


def admission_flow(browser):
    staff=browser.new_page(viewport={"width":360,"height":810})
    guest=browser.new_page()
    for page in (staff,guest):
        page.set_default_timeout(6000)
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(origin)
    staff.fill("[name=name]","desktop4")
    staff.fill("[name=password]","example secret only")
    click(staff,"Sign in")
    staff.get_by_role("link",name="Support",exact=True).click()
    staff.on("dialog",lambda dialog:dialog.accept())
    click(staff,"Pause registration")
    staff.get_by_role("button",name="Clear registration pause").wait_for()
    assert staff.locator("#issue").is_disabled()
    click(staff,"Clear registration pause")
    click(staff,"Create invitation")
    staff.locator("#code").wait_for()
    code=staff.input_value("#code")
    assert code
    click(staff,"Hide code")
    assert not staff.input_value("#code")
    click(guest,"Create account")
    assert guest.locator("[name=enrollment]").evaluate("el=>el.required")
    guest.fill("[name=name]","pilot_guest")
    guest.fill("[name=password]","example secret only")
    guest.fill("[name=enrollment]",code)
    click(guest,"Create account")
    guest.locator("#create").wait_for()
    staff.reload()
    staff.locator("#invitations",has_text="used").wait_for()
    click(staff,"Create invitation")
    click(staff,"Revoke")
    staff.locator("#invitations",has_text="revoked").wait_for()
    assert staff.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not errors,errors


errors=[]
origin="http://localhost:8388"
with tempfile.TemporaryDirectory() as d,sync_playwright() as p:
    env={k:v for k,v in os.environ.items() if not k.startswith("TWIN_")}
    proc=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--port","8388","--log-level","warning"],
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
        proc.terminate()
        proc.wait()
        with sqlite3.connect(d+"/browser.sqlite") as db:
            db.execute("INSERT INTO moderators VALUES('desktop4')")
        proc=subprocess.Popen(proc.args,env=dict(env,TWIN_DB=d+"/browser.sqlite",TWIN_REGISTRATION="invite"))
        for _ in range(100):
            try:
                with urllib.request.urlopen(origin,timeout=1):
                    break
            except OSError:
                time.sleep(.1)
        admission_flow(browser)
        browser.close()
        print("Tracker, consent and support flow passed")
    finally:
        proc.terminate()
        proc.wait()
