"""Check collaboration and separate wellbeing controls in three browser sessions."""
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
    third=register(browser,"third17",850)
    third.fill("#join input",desktop.locator("input[readonly]").input_value())
    click(third,"Join circle")
    third.locator("#compose").wait_for()
    for page in (desktop,mobile,third):
        page.on("dialog",lambda d:d.accept())
        click(page,"Career")
        page.fill("[data-growth=profile] [name=headline]","Engineer")
        page.fill("[name=skills]","Python")
        page.select_option("[data-growth=profile] [name=goal]","Co-founder")
        page.fill("[data-growth=profile] [name=interests]","Education")
        page.check("[name=visible]")
        click(page,"Save profile")
        page.locator("[data-growth=work]").wait_for()
    click(desktop,"Network")
    card=desktop.locator("article[data-search]").filter(has_text="@mobile4")
    card.get_by_text("Invite to a project",exact=True).click()
    card.locator("[name=extra]").fill("third17")
    card.locator("[data-growth=invite] [name=title]").fill("Demo")
    card.locator("[data-growth=invite] textarea").fill("Show a prototype")
    card.get_by_role("button",name="Send project invite").click()
    desktop.get_by_text("invited",exact=True).wait_for()
    click(mobile,"Projects")
    click(mobile,"Accept project")
    mobile.get_by_role("button",name="Accept project").wait_for(state="detached")
    assert not mobile.locator("[data-growth=add]").count()
    click(third,"Projects")
    click(third,"Accept project")
    third.get_by_label("New task").wait_for()
    click(mobile,"Projects")
    mobile.get_by_label("New task").fill("Demo")
    mobile.select_option("[data-growth=add] [name=assignee]","third17")
    mobile.fill("[data-growth=add] [name=deadline]","2028-06-01")
    click(mobile,"Add task")
    click(mobile,"Mark done")
    mobile.get_by_label("Useful outcome").fill("Delivered demo")
    click(mobile,"Propose outcome")
    mobile.get_by_text("Waiting for teammates").wait_for()
    click(desktop,"Projects")
    click(desktop,"Confirm outcome")
    desktop.get_by_text("Waiting for teammates").wait_for()
    click(third,"Projects")
    click(third,"Confirm outcome")
    third.get_by_text("Everyone confirmed").wait_for()
    click(mobile,"Profile")
    click(mobile,"Build resume")
    assert "Delivered demo" in mobile.locator("#resumeView").inner_text()
    with mobile.expect_download() as download:
        click(mobile,"Download with sources")
    assert "Confirmed project" in download.value.path().read_text()
    click(desktop,"Jobs")
    for field,value in dict(title="Backend",company="Studio",skills="Python, SQL",link="https://example.org/role").items():
        desktop.fill(f"[data-growth=role] [name={field}]",value)
    desktop.select_option("[data-growth=role] [name=arrangement]","Remote")
    click(desktop,"Share listing")
    desktop.get_by_text("Close listing",exact=True).wait_for()
    click(mobile,"Jobs")
    mobile.fill("[data-growth=preferences] [name=terms]","Backend")
    click(mobile,"Save job preferences")
    mobile.locator(".matchWhy",has_text="Interests").wait_for()
    click(mobile,"Tailor resume for role")
    click(mobile,"Generate tailored resume")
    mobile.locator("#resumeView .draftHint",has_text="Python").wait_for()
    assert "Delivered demo" in mobile.locator("#resumeView").inner_text()
    assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
    click(mobile,"Wellbeing")
    click(mobile,"Enable wellbeing")
    click(mobile,"Good")
    mobile.locator(".stats b",has_text="Good").wait_for()
    mobile.select_option("#energy","Quiet")
    mobile.select_option("#need","Connect")
    click(mobile,"Tired")
    mobile.locator(".stats b",has_text="Tired").wait_for()
    mobile.select_option("[data-growth=plan] [name=goal]","Focus")
    mobile.check("[data-growth=plan] [name=adaptive]")
    mobile.check("[data-growth=plan] [name=consent]")
    click(mobile,"Save my plan")
    mobile.locator(".wellness.quiet").wait_for()
    assert mobile.locator(".wellIdea h3").first.inner_text()=="Say hello"
    assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
    mobile.locator(".wellIdea").first.get_by_role("button",name="Hide idea").click()
    mobile.get_by_text("Write a thank-you",exact=True).wait_for()
    mobile.select_option("#replyContext","Good news")
    mobile.select_option("#replyTone","Brief")
    click(mobile,"Listen")
    assert "best part" in mobile.input_value("#kindDraft")
    click(mobile,"Turn off and erase plan")
    mobile.locator(".wellness.standard").wait_for()
    assert mobile.locator(".stats b",has_text="Tired").count()==1
    assert "best part" in mobile.input_value("#kindDraft")
    click(mobile,"Delete today’s check-in")
    mobile.locator(".wellWeek .filled").wait_for(state="detached")
    click(mobile,"Use calm display")
    mobile.locator("html.calm").wait_for()
    click(mobile,"Allow step imports")
    from datetime import datetime, timezone
    day=datetime.now(timezone.utc).date().isoformat()
    mobile.set_input_files("[name=file]",dict(name="today.json",mimeType="application/json",
        buffer=('{"day":"'+day+'","steps":4321}').encode()))
    click(mobile,"Import steps")
    mobile.get_by_text("4321 steps").wait_for()
    assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
    click(mobile,"Disable and erase wellbeing")
    click(mobile,"Skip to career")
    mobile.locator("[data-growth=work]").wait_for()
    assert not errors,errors


errors=[]
origin="http://localhost:8368"
with tempfile.TemporaryDirectory() as d,sync_playwright() as p:
    env={k:v for k,v in os.environ.items() if not k.startswith("TWIN_")}
    proc=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--port","8368","--log-level","warning"],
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
        print("Desktop and mobile career and wellbeing flow passed")
    finally:
        proc.terminate()
        proc.wait()
