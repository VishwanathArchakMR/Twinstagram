"""Two authenticated Chromium contexts using temporary data and virtual media devices."""
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from playwright.sync_api import sync_playwright

origin="http://localhost:8358"
errors=[]


def request(page,path,data=None):
    response=page.request.post(origin+"/api/"+path,data=data,headers={"X-Twin":"web"})
    assert response.ok,(path,response.status,response.text())
    return response.json()


def open_chat(page,room):
    page.goto(origin)
    page.locator('[data-id="Inbox"]').click()
    page.locator(f'[data-id="{room}"]').click()
    page.get_by_text("Live",exact=True).wait_for()


def send(page,body):
    page.fill("#message textarea",body)
    page.click("#message .primary")


def exercise(browser):
    a,b=[browser.new_page(viewport={"width":w,"height":840}) for w in (1100,390)]
    for page,name in ((a,"caller"),(b,"receiver")):
        page.set_default_timeout(15000)
        page.add_init_script("""window.WebSocket=class extends WebSocket{
          constructor(...args){super(...args);window.testSocket=this}
        }""")
        page.on("pageerror",lambda e:(print(e,flush=True),errors.append(str(e))))
        request(page,"auth/register",dict(name=name,password="only testing 4545"))
    cid=request(a,"circles",{"title":"Chat group"})["id"]
    invite=a.request.get(origin+"/api/home").json()["circles"][0]["invite"]
    request(b,"join",{"code":invite})
    pid=request(a,f"circles/{cid}/drafts",{"kind":"Offer","topic":"Meet","body":"Coffee tomorrow?"})["id"]
    request(a,f"posts/{pid}/approve")
    request(b,f"posts/{pid}/connect")
    iid=a.request.get(origin+"/api/home").json()["intros"][0]["id"]
    request(a,"intros/"+iid+"/accept")
    for page in (a,b):
        open_chat(page,"g."+cid)
    send(a,"Hello circle")
    b.locator("#thread").get_by_text("Hello circle").wait_for()
    b.evaluate("window.testSocket.close()")
    b.get_by_text("Reconnecting…",exact=True).wait_for()
    request(a,"chat/g."+cid,dict(body="While away",nonce="reconnect_test"))
    b.get_by_text("Live",exact=True).wait_for()
    b.get_by_text("While away",exact=True).wait_for()
    assert b.locator("#thread p").count()==2
    b.check("#receipts")
    b.fill("#message textarea","draft")
    a.get_by_text("@receiver is typing…").wait_for()
    b.set_input_files("#file",dict(name="note.txt",mimeType="text/plain",buffer=b"hello"))
    send(b,"See attached")
    a.locator("#thread a").wait_for()
    assert a.request.get(origin+a.locator("#thread a").get_attribute("href")).body()==b"hello"
    b.click("#record")
    b.get_by_text("Stop recording").wait_for()
    b.wait_for_timeout(550)
    b.click("#record")
    b.get_by_text("Voice note ready").wait_for()
    b.click("#message .primary")
    a.locator("#thread audio").wait_for()
    for page in (a,b):
        open_chat(page,iid)
        page.get_by_text("Private text · experimental").click()
    keys=[]
    a.once("dialog",lambda d:(keys.append(d.default_value),d.accept()))
    a.click("#generateKey")
    def unlock(page):
        page.fill("#secret",keys[0])
        page.click("#unlock")
        page.locator("#fingerprint").filter(has_text="Fingerprint").wait_for()
    unlock(a)
    send(a,"Secret meeting")
    b.get_by_text("🔒 Locked text").wait_for()
    assert "Secret meeting" not in b.request.get(origin+"/api/chat/"+iid).text()
    unlock(b)
    b.get_by_text("🔒 Secret meeting").wait_for()
    assert a.inner_text("#fingerprint")==b.inner_text("#fingerprint")
    open_chat(b,iid)
    b.get_by_text("🔒 Locked text").wait_for()
    b.get_by_text("Private text · experimental").click()
    unlock(b)
    b.get_by_text("🔒 Secret meeting").wait_for()
    for kind in ("voice","video"):
        print("Checking",kind,flush=True)
        a.click("#"+kind+"Call")
        b.click("#answer")
        a.get_by_text("Connected",exact=True).wait_for(timeout=22000)
        b.get_by_text("Connected",exact=True).wait_for()
        a.click("#hang")
        b.locator("#hang").wait_for(state="hidden")
    assert not errors,errors
    print("Group delivery, document, voice note, private text recovery and both call modes passed")


with tempfile.TemporaryDirectory() as d,sync_playwright() as p:
    env={k:v for k,v in os.environ.items() if not k.startswith("TWIN_")}
    proc=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--port","8358","--log-level","warning"],
                          env=dict(env,TWIN_DB=d+"/live.sqlite"))
    try:
        for _ in range(80):
            try:
                with urllib.request.urlopen(origin,timeout=1):
                    break
            except OSError:
                time.sleep(.1)
        browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM"),args=[
            "--disable-gpu","--allow-loopback-in-peer-connection","--disable-features=WebRtcHideLocalIpsWithMdns","--use-fake-device-for-media-stream","--use-fake-ui-for-media-stream"])
        exercise(browser)
        browser.close()
    finally:
        proc.terminate()
        try: proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
