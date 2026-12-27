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


def wait_media(page,condition):
    for _ in range(100):
        if page.evaluate(condition):
            return
        page.wait_for_timeout(100)
    raise AssertionError(condition)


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
    click(desktop,"Studio")
    desktop.check("#studioBrief [value=Carousel]")
    desktop.fill("#studioBrief [name=title]","City weekend")
    desktop.fill("#studioBrief [name=brief]","Pack a sketchbook\nFind a quiet spot")
    desktop.fill("#studioBrief [name=alt]","An abstract teal skyline")
    desktop.check("#studioBrief [name=rights]")
    click(desktop,"Save private brief")
    click(desktop,"Render preview")
    click(desktop,"Next →")
    desktop.get_by_text("2 / 2",exact=True).wait_for()
    desktop.fill(".project [name=due]",time.strftime("%Y-%m-%dT%H:%M",time.localtime(time.time()+86400)))
    desktop.check(".project [name=approve]")
    click(desktop,"Confirm publication")
    desktop.get_by_text("Publishing calendar",exact=True).wait_for()
    desktop.get_by_text("Change time",exact=True).click()
    desktop.fill(".project [name=due]",time.strftime("%Y-%m-%dT%H:%M",time.localtime(time.time()+172800)))
    desktop.check(".project [name=approve]")
    click(desktop,"Reschedule")
    desktop.locator(".project [name=due]").wait_for(state="hidden")
    click(desktop,"Cancel schedule")
    desktop.check(".project [name=approve]")
    click(desktop,"Confirm publication")
    desktop.get_by_text("published",exact=True).wait_for()
    mobile.select_option("#lang","en")
    click(mobile,"Feed")
    click(mobile,"Latest")
    mobile.get_by_text("City weekend",exact=True).wait_for()
    click(mobile,"Next →")
    wait_media(mobile,"document.querySelector('figure:not([hidden]) img').naturalWidth>0")
    assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
    slide=mobile.locator("figure:not([hidden])").filter(has=mobile.locator("input.compare-output")).first
    slide.locator("summary").click()
    link=slide.locator("img").get_attribute("src")
    raw=mobile.request.get(origin+link).body()
    picker=slide.locator(".compare-output")
    picker.set_input_files(dict(name="copy.jpg",mimeType="image/jpeg",buffer=raw))
    slide.locator("output",has_text="Exact match").wait_for()
    picker.set_input_files(dict(name="other.jpg",mimeType="image/jpeg",buffer=raw+b"x"))
    slide.locator("output",has_text="Origin unknown").wait_for()
    desktop.check("#studioBrief [value=Reel]")
    desktop.fill("#studioBrief [name=title]","Short reel")
    desktop.fill("#studioBrief [name=brief]","Scene one\nScene two")
    click(desktop,"Build automatic reel")
    click(desktop,"Move up")
    assert desktop.input_value("#studioBrief [name=brief]")=="Scene two\nScene one"
    assert desktop.input_value("#studioBrief [name=motion]")=="Zoom"
    desktop.fill("#studioBrief [name=alt]","Two illustrated scenes")
    desktop.check("#studioBrief [name=rights]")
    click(desktop,"Save private brief")
    click(desktop,"Render preview")
    desktop.check(".project [name=approve]")
    click(desktop,"Confirm publication")
    click(mobile,"Reels")
    wait_media(mobile,"document.querySelector('video')?.duration>5")
    mobile.locator("video").evaluate("v=>{v.currentTime=3.25; v.muted=true; return v.play()}")
    wait_media(mobile,"document.querySelector('video').currentTime>3.3")
    print("Studio schedule cancellation, carousel, reel playback and seeking passed")
    click(mobile,"Repost in circle")
    mobile.get_by_text("Undo repost",exact=True).wait_for()
    click(mobile,"Reposts")
    mobile.get_by_text("Short reel",exact=True).wait_for()
    click(mobile,"Undo repost")
    mobile.get_by_text("No posts found",exact=True).wait_for()
    desktop.check("#studioBrief [value=Reel]")
    desktop.fill("#studioBrief [name=title]","Today only")
    desktop.fill("#studioBrief [name=brief]","Sunrise\nSunset")
    desktop.fill("#studioBrief [name=alt]","Two skies")
    desktop.check("#studioBrief [name=rights]")
    click(desktop,"Save private brief")
    click(desktop,"Render preview")
    desktop.check(".project [name=story]")
    desktop.check(".project [name=approve]")
    click(desktop,"Confirm publication")
    desktop.locator(".project [name=approve]").wait_for(state="detached")
    click(mobile,"Stories")
    wait_media(mobile,"document.querySelector('#screening video')?.duration>5")
    assert mobile.evaluate("document.documentElement.scrollWidth<=innerWidth")
    click(desktop,"Explore")
    desktop.fill("#directory [name=headline]","Studio news")
    desktop.fill("#directory [name=bio]","Visual artists")
    desktop.check("#directory [name=listed]")
    click(desktop,"Share introduction")
    desktop.fill("#publishNote textarea","Drawing together #sketch")
    desktop.check("#publishNote [name=publish]")
    click(desktop,"Publish update")
    desktop.get_by_text("Drawing together #sketch",exact=True).wait_for()
    click(mobile,"Explore")
    mobile.get_by_text("Drawing together #sketch",exact=True).wait_for()
    print("Same-circle repost, video story and member discovery passed")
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
