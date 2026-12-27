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


def until(page,expression,timeout=15000):
    deadline=time.monotonic()+timeout/1000
    while time.monotonic()<deadline:
        if page.evaluate(expression):
            return
        page.wait_for_timeout(150)
    raise AssertionError((expression,page.inner_text("#calling"),page.inner_text("#chatError")))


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
    request(a,"memory",dict(kind="Skill",detail="Python mentoring",scope=cid))
    a.goto(origin)
    a.fill("#compose [name=topic]","ಪೈಥಾನ್")
    a.fill("#compose [name=body]","Code review")
    a.click('[data-action="retrieve"]')
    a.click('[data-action="include"]')
    assert a.is_checked("#compose [name=memory]")
    a.click("#compose .primary")
    a.locator("#review").get_by_text("Python mentoring",exact=False).wait_for()
    a.click('[data-action="discard"]')
    a.locator('[data-id="Twin"]').click()
    a.get_by_text("Writing style · Off").click()
    a.fill("#examples textarea","Thanks for that!\nThank you!")
    a.check("#examples input")
    a.click("#examples button")
    a.get_by_text("Writing style · Warm").wait_for()
    b.goto(origin)
    b.locator('[data-id="Twin"]').click()
    b.get_by_text("Authorize a message",exact=True).click()
    b.select_option("#grant select",iid)
    b.fill("#grant [name=phrase]","Available?")
    b.fill("#grant [name=reply]","After the meeting")
    b.once("dialog",lambda dialog:dialog.accept())
    b.click("#grant button")
    b.get_by_text("Revoke",exact=True).wait_for()
    request(a,"chat/"+iid,{"body":"Available?"})
    b.click('[data-action="stopGrant"][data-id="all"]')
    b.get_by_text("0 active permissions").wait_for()
    assert not request(b,"intelligence/run")["processed"]
    assert len(a.request.get(origin+"/api/chat/"+iid).json())==1
    print("Memory selection, tone consent and pending reply revocation passed")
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
    b.locator("#preview").wait_for()
    b.click("#discardVoice")
    assert b.locator("#preview").is_hidden()
    b.click("#record")
    b.get_by_text("Stop recording").wait_for()
    b.wait_for_timeout(600)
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
    a.set_input_files("#file",dict(name="private-note.txt",mimeType="text/plain",buffer=b"sealed sample"))
    send(a,"Document attached")
    b.get_by_text("🔒 Document attached").wait_for()
    item=b.request.get(origin+"/api/chat/"+iid).json()[-1]
    assert item["filename"]=="locked.bin"
    raw=b.request.get(origin+"/api/chat/"+iid+"/files/"+str(item["seq"])).body()
    assert b"private-note" not in raw and b"sealed sample" not in raw
    b.once("dialog",lambda d:d.accept())
    with b.expect_download() as download:
        b.get_by_role("button",name="Decrypt file").click()
    assert download.value.suggested_filename=="private-note.txt"
    assert download.value.path().read_bytes()==b"sealed sample"
    print("Protected attachment round trip passed",flush=True)
    for kind in ("voice","video"):
        print("Checking",kind,flush=True)
        a.click("#"+kind+"Call")
        b.click("#answer")
        a.get_by_text("Connected",exact=True).wait_for(timeout=22000)
        b.get_by_text("Connected",exact=True).wait_for()
        a.click("#hang")
        b.locator("#hang").wait_for(state="hidden")
    c=browser.new_page()
    c.set_default_timeout(18000)
    c.on("pageerror",lambda e:errors.append(str(e)))
    request(c,"auth/register",dict(name="thirdparty",password="only testing 4545"))
    request(c,"join",{"code":invite})
    for page in (a,b,c):
        open_chat(page,"g."+cid)
    send(a,"Can you review the file tomorrow?")
    b.locator("#thread").get_by_text("Can you review the file tomorrow?").wait_for()
    b.fill("#findText","tomorrow")
    assert b.locator("#thread p:visible").count()==1
    b.get_by_text("On-device help").click()
    b.click("#actions")
    assert "Questions" in b.inner_text("#summary")
    # A browser model may stall during initial availability checks.
    b.evaluate("""()=>Object.defineProperty(window,'LanguageModel',{
        configurable:true,value:{availability:()=>new Promise(()=>{})}})""")
    b.click("#suggest")
    until(b,"document.querySelector('#message textarea').value.length>0")
    assert b.input_value("#message textarea")=="Which part should I look at first?"
    b.fill("#findText","")
    for page in (a,b):
        page.get_by_text("Private text · experimental").click()
    a.once("dialog",lambda d:(keys.insert(0,d.default_value),d.accept()))
    a.click("#generateKey")
    unlock(a)
    unlock(b)
    send(a,"Protected circle note")
    b.get_by_text("🔒 Protected circle note",exact=True).wait_for()
    c.get_by_text("🔒 Locked text",exact=True).wait_for()
    a.click("#videoCall")
    b.click("#voiceCall")
    c.click("#videoCall")
    for page in (a,b,c):
        until(page,"""[...document.querySelectorAll('#participants figcaption')]
          .filter(n=>n.textContent.endsWith('· connected')).length===2""",timeout=32000)
    until(b,"""[...document.querySelectorAll('#participants video')]
      .filter(v=>v.srcObject?.getVideoTracks().length).length===2""")
    a.click("#muteMic")
    a.click("#muteCamera")
    assert a.evaluate("Array.from(document.querySelector('#local').srcObject.getTracks()).every(t=>!t.enabled)")
    c.evaluate("window.oldStream=document.querySelector('#local').srcObject")
    c.click("#hang")
    assert c.evaluate("window.oldStream.getTracks().every(t=>t.readyState==='ended')")
    until(a,"document.querySelectorAll('#participants figure').length===1")
    a.click("#hang")
    b.click("#hang")
    for page in (a,b):
        page.goto(origin+"/orbit.html")
        page.select_option("#circle",cid)
        page.click("#join")
        page.click("#voiceCall")
        page.locator("#muteMic").wait_for()
    for page in (a,b):
        page.locator("#participants figcaption",has_text="· connected").first.wait_for(timeout=30000)
    a.evaluate("window.orbitAudio=document.querySelector('#local').srcObject")
    a.click("#muteMic")
    assert not a.evaluate("window.orbitAudio.getAudioTracks()[0].enabled")
    a.click("#leave")
    until(a,"window.orbitAudio.getTracks().every(t=>t.readyState==='ended')")
    b.click("#hang")
    print("Orbit circle audio and teardown passed")
    print("Group keys, search, review drafts and three-way mixed audio/video passed")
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
