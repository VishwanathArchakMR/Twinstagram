"""Use a NEW, empty integration database. Runs an actual two-server rehearsal."""
import os
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import patch

import httpx
import psycopg

root = Path(__file__).resolve().parents[1]
os.chdir(root)
sys.path.insert(0,str(root))
import database
import migrate
import worker
import runtime

target = os.environ["TWIN_DATABASE_URL"]
headers = {"X-Twin":"web"}


@contextmanager
def server(port, env):
    origin = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--port",str(port),
                             "--log-level","warning"],env=env)
    try:
        with httpx.Client(base_url=origin,headers=headers,trust_env=False) as client:
            for _ in range(100):
                if proc.poll() is not None:
                    raise RuntimeError("API failed to start")
                try:
                    if client.get("/healthz").is_success:
                        break
                except httpx.ConnectError:
                    time.sleep(.1)
            else:
                raise RuntimeError("Readiness timeout")
            yield client
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def login(client, name):
    client.post("/api/auth/login",json={"name":name,"password":"local test password"}).raise_for_status()


def run():
    with tempfile.TemporaryDirectory() as folder:
        source = str(Path(folder)/"source.sqlite")
        env = {k:v for k,v in os.environ.items() if not k.startswith("TWIN_")}
        env.update(TWIN_DB=source,TEST_ORIGIN="http://127.0.0.1:8220")
        with server(8220,env) as source_api:
            subprocess.run(["node","test_flow.cjs"],env=env,check=True)
            login(source_api,"artist")
            source_api.put("/api/privacy/requests",json={"disabled":True}).raise_for_status()
        before = migrate.transfer(source,target)
        with psycopg.connect(target) as pg:
            assert not pg.execute("SELECT to_regclass('public.users')").fetchone()[0]
        assert migrate.transfer(source,target,True)==before
        print("Rehearsal rolled back and migration reconciled",before)
        try:
            migrate.transfer(source,target,True)
        except ValueError as e:
            assert "empty" in str(e)
        else:
            raise AssertionError("Nonempty target accepted")

    with server(8220,dict(env,TWIN_DATABASE_URL=target)) as standalone:
        login(standalone,"artist")
        assert standalone.get("/api/home").json()["name"]=="artist"
        standalone.post("/api/logout").raise_for_status()
    import secrets
    token=secrets.token_urlsafe(32)
    env.update(TWIN_REGISTRATION="invite",TWIN_METRICS_TOKEN=token,TWIN_DATABASE_URL=target,TWIN_REDIS_URL=os.environ["TWIN_REDIS_URL"],TWIN_ASYNC="1")
    with ExitStack() as stack:
        a,b = [stack.enter_context(server(port,env)) for port in (8221,8222)]
        login(a,"artist")
        sid = a.cookies.get("sid")
        b.cookies.set("sid",sid)
        assert b.get("/api/home").json()["name"]=="artist"
        assert "requests" in b.get("/api/security").raise_for_status().json()["restricted"]
        a.put("/api/privacy/requests",json={"disabled":False}).raise_for_status()
        assert "requests" not in b.get("/api/security").raise_for_status().json()["restricted"]
        a.post("/api/logout").raise_for_status()
        assert b.get("/api/home").status_code==401
        b.cookies.clear()
        login(a,"artist")
        login(b,"builder")
        print("Two API instances agreed on login and revocation")
        assert a.get("/api/memory").json()["cards"]
        cid = a.get("/api/home").json()["circles"][0]["id"]
        b.put("/api/twin",json={"seeking":["Rust"],"offering":[]}).raise_for_status()
        b.post("/api/twin/watch").raise_for_status()
        post=a.post(f"/api/circles/{cid}/drafts",json={"kind":"Offer","topic":"Rust","body":"Let's pair"})
        post.raise_for_status()
        for _ in range(2):
            a.post("/api/posts/"+post.json()["id"]+"/approve").raise_for_status()
        assert b.get("/api/home").json()["unread"]==0
        with database.connect(None) as db:
            original = worker.discovery.on_publish
            def interrupted(*args):
                original(*args)
                raise RuntimeError("Synthetic interruption before acknowledgement")
            with patch("worker.discovery.on_publish",side_effect=interrupted):
                assert worker.process(db)
            assert db.execute("SELECT count(*) FROM twin_alerts").fetchone()[0]==0
            assert db.execute("SELECT attempts FROM alert_jobs").fetchone()[0]==1
            with db:
                db.execute("UPDATE alert_jobs SET due=0")
            assert worker.process(db)
            assert not worker.process(db)
        assert b.get("/api/home").json()["unread"]==1
        print("Failed job replayed exactly once")
        card=b.post("/api/memory",json=dict(kind="Goal",detail="Rust",scope=cid)).raise_for_status().json()["id"]
        b.post("/api/brief",json=dict(card=card,circle=cid,kind="Offer",consent=True)).raise_for_status()
        with database.connect(None) as db:
            assert worker.briefs.process(db)
            assert not worker.briefs.process(db)
        brief=b.get("/api/brief").raise_for_status().json()
        assert brief["items"][0]["id"]==post.json()["id"]
        b.post("/api/brief/rate",json=dict(revision=brief["revision"],post=post.json()["id"],helpful=True)).raise_for_status()
        b.delete("/api/memory/"+card).raise_for_status()
        assert b.get("/api/brief").json()=={}
        print("PostgreSQL daily brief, rating and memory revocation passed")
        a.put("/api/profile",json={"display":"Studio"}).raise_for_status()
        b.post("/api/network/artist/follow").raise_for_status()
        event=a.post("/api/moments/"+cid,json={"kind":"Event","title":"Lunch","body":"#meet","starts":int(time.time())+3600})
        event.raise_for_status()
        pid=event.json()["id"]
        b.post("/api/social/"+pid+"/rsvp",json="yes").raise_for_status()
        assert a.get("/api/social",params={"pid":pid}).raise_for_status().json()["posts"][0]["total"]==1
        for label in ("First","Next"):
            b.post("/api/social/"+pid+"/comment",json=label).raise_for_status()
        b.post("/api/social/"+pid+"/react",json="Thanks").raise_for_status()
        detail=a.get("/api/social",params={"pid":pid}).raise_for_status().json()["posts"][0]
        assert detail["comment_count"]==2 and detail["counts"]=={"Thanks":1}
        first,second=detail["comments"]
        older=b.get("/api/social/"+pid+"/comments",params={"before":first["created"],"anchor":first["id"]})
        assert older.raise_for_status().json()["items"][0]["id"]==second["id"]
        print("PostgreSQL comment pagination and aggregate counts passed")
        a.put(f"/api/circles/{cid}/settings",json=dict(locked=False,guidelines="Be kind")).raise_for_status()
        a.post(f"/api/feed/{pid}/pin").raise_for_status()
        b.post(f"/api/feed/{pid}/repost").raise_for_status()
        b.put("/api/feed/preferences",json=dict(interests=["meet"],muted=[])).raise_for_status()
        shared=b.get("/api/social?mode=reposts").raise_for_status().json()["posts"][0]
        assert shared["pinned"] and shared["interests"]==["#meet"]
        assert a.get("/api/creator/analytics").raise_for_status().json()[0]["reposts"]==1
        a.put("/api/directory",json=dict(headline="Artist",bio="Local studio",listed=True)).raise_for_status()
        key=a.post("/api/explore",json=dict(body="Class #meet",publish=True)).raise_for_status().json()["id"]
        assert b.get("/api/explore?q=Class").raise_for_status().json()["items"][0]["id"]==key
        a.delete("/api/explore/"+key).raise_for_status()
        print("Cross-instance social feed passed")
        chat="/api/chat/g."+cid
        sent=a.post(chat,json={"body":"from server one","nonce":"server_one"}).raise_for_status().json()
        assert b.get(chat).raise_for_status().json()[-1]["seq"]==sent["seq"]
        assert b.get(chat,params={"after":sent["seq"]}).json()==[]
        assert b.get(chat,params={"before":sent["seq"]}).raise_for_status().json()==[]
        path="/api/conference/"+cid
        seat=a.post(path,json=dict(action="join")).raise_for_status().json()["seat"]
        assert b.get("/api/home").raise_for_status().json()["circles"][0]["in_call"]
        a.post(path,json=dict(action="leave",seat=seat)).raise_for_status()
        assert not b.get("/api/home").raise_for_status().json()["circles"][0]["in_call"]
        print("Cross-instance chat cursor and circle call passed")
        intro=next(i["id"] for i in a.get("/api/home").json()["intros"] if i["state"]=="accepted")
        a.post("/api/intelligence/grants",json={"intro":intro,"mode":"reply","approve":True,
              "phrase":"Meeting?", "reply":"Tomorrow", "minutes":10}).raise_for_status()
        b.post("/api/chat/"+intro,json={"body":"Meeting?"}).raise_for_status()
        with database.connect(None) as db:
            assert worker.automation.process(db)
            assert not worker.automation.process(db)
        assert b.get("/api/chat/"+intro).json()[-1]["body"]=="Tomorrow"
        assert not a.get("/api/intelligence").raise_for_status().json()["grants"]
        assert a.post("/api/intelligence/search/"+cid,json={"query":"Translation"}).raise_for_status().json()
        a.post("/api/intelligence/style",json=dict(samples=["Thanks!","Hi!"],consent=True)).raise_for_status()
        assert a.get("/api/intelligence").json()["style"]["brevity"]=="brief"
        gid=a.post("/api/intelligence/plan",json=dict(intro=intro,first="Start",followup="Still there?",
            wait=5,approve=True)).raise_for_status().json()["id"]
        with database.connect(None) as db:
            assert worker.automation.process(db)
        b.post("/api/chat/"+intro,json={"body":"Seen"}).raise_for_status()
        with database.connect(None) as db:
            with db:
                db.execute("UPDATE twin_tasks SET due=0 WHERE permission=?",(gid,))
            assert worker.automation.process(db)
        assert not a.get("/api/intelligence").json()["grants"]
        assert b.get("/api/chat/"+intro).json()[-1]["body"]=="Seen"
        print("PostgreSQL Twin retrieval, style and conditional actions passed")
        brief=dict(title="Illustration",brief="Join us",alt="Green landscape",
                   kind="Poster",look="Lagoon",circle=cid,rights=True)
        key=a.post("/api/studio/brief",json=brief).raise_for_status().json()["id"]
        project="/api/studio/"+key
        a.post(project+"/render?queue=true").raise_for_status()
        with database.connect(None) as db:
            assert worker.studio.process(db)
        assert b.get(project+"/asset/0").status_code==404
        due=int(time.time())+300
        a.post(project+"/review",json=dict(approve=True,due=due,story=True)).raise_for_status()
        a.post(project+"/review",json=dict(approve=True,due=due+60,story=True,previous_due=due)).raise_for_status()
        with database.connect(None) as db:
            with db:
                db.execute("UPDATE studio_projects SET due=1 WHERE id=?",(key,))
            assert worker.studio.process(db)
            assert not worker.studio.process(db)
        assert b.get(project+"/asset/0").raise_for_status().headers["content-type"]=="image/jpeg"
        story=b.get("/api/social",params={"pid":key}).raise_for_status().json()["posts"][0]
        assert story["expires"]-story["published"]==86400
        print("PostgreSQL studio render and rescheduled story passed")
        for client in (a,b):
            client.put("/api/career/profile",json=dict(headline="Engineer",skills=["Python"],
                       seeking=[],goal="Team",visible=True)).raise_for_status()
        key=a.post("/api/career/projects",json=dict(circle=cid,peer="builder",title="Demo",
                   goal="Host a workshop")).raise_for_status().json()["id"]
        path="/api/career/projects/"+key
        b.post(path,json=dict(action="accept")).raise_for_status()
        a.post(path,json=dict(action="add",value="Present",assignee="builder",deadline="2028-01-01")).raise_for_status()
        task=b.get("/api/career").raise_for_status().json()["projects"][0]["tasks"][0]["id"]
        b.post(path,json=dict(action="toggle",value=task)).raise_for_status()
        a.post(path,json=dict(action="propose",value="Presented demo")).raise_for_status()
        b.post(path,json=dict(action="confirm",value="Presented demo")).raise_for_status()
        assert key in a.get("/api/career/resume").raise_for_status().text
        a.put("/api/career/preferences",json=dict(terms=["API"],kind="Job")).raise_for_status()
        draft=a.post("/api/career/resume",json=dict(target="Python developer")).raise_for_status().json()
        assert draft["matched"]==["Python"] and key in str(draft["lines"])
        before=b.get("/api/career").raise_for_status().json()
        a.put("/api/wellbeing",json=dict(consent=True)).raise_for_status()
        a.post("/api/wellbeing/mood",json=dict(feeling="Okay")).raise_for_status()
        a.put("/api/wellbeing/plan",json=dict(consent=True,goal="Focus",minutes=5)).raise_for_status()
        a.put("/api/wellbeing/feedback",json=dict(suggestion="single",rating="Hide")).raise_for_status()
        dashboard=a.get("/api/wellbeing").raise_for_status().json()
        assert dashboard["moods"] and dashboard["guide"]["picks"][0]["id"]=="start"
        a.put("/api/wellbeing/plan",json=dict(consent=False)).raise_for_status()
        assert a.get("/api/wellbeing").raise_for_status().json()["guide"] is None
        assert before==b.get("/api/career").raise_for_status().json()
        print("PostgreSQL collaboration, resume and wellbeing isolation passed")
        note=a.get("/api/notebook").raise_for_status().json()
        note.pop("owner")
        note["body"]="Private draft"
        a.put("/api/notebook",json=note).raise_for_status()
        assert a.put("/api/notebook",json=note).status_code==409
        assert b.put("/api/notebook",json=note).status_code==409
        for revision,action in enumerate(("limit","subscribe","refund","subscribe","cancel")):
            plan=a.post("/api/trial",json=dict(action=action,revision=revision,ceiling=100)).raise_for_status().json()
        assert plan["spent"]==99 and not plan["active"]
        for revision,action in enumerate(("limit","subscribe","automatic"),5):
            a.post("/api/trial",json=dict(action=action,revision=revision,ceiling=300)).raise_for_status()
        with database.connect(None) as db:
            with db:
                db.execute("UPDATE trials SET due=1 WHERE owner='artist'")
            assert worker.mobile_api.renew_due(db)
            assert not worker.mobile_api.renew_due(db)
        assert a.get("/api/trial").json()["spent"]==297
        assert b.get("/internal/metrics").status_code==404
        metrics=b.get("/internal/metrics",headers={"Authorization":"Bearer "+token}).raise_for_status().text
        assert "twinstagram_billing_mismatches 0" in metrics
        print("Cross-instance monitoring, refund and simulated cancellation passed")
        room="/api/orbit/"+cid
        def command(client,action,**args):
            return client.post(room,json=dict(action=action,**args)).raise_for_status().json()
        command(a,"join",cell=4)
        command(b,"join",cell=9)
        command(a,"add",text="Shared board")
        view=b.get(room).raise_for_status().json()
        assert len(view["people"])==2 and view["cards"][0]["cell"]==4
        poll=command(a,"propose",text="Continue?")["id"]
        command(a,"yes",target=poll)
        command(b,"yes",target=poll)
        command(a,"close",target=poll)
        assert b.get(room).raise_for_status().json()["polls"][0]["yes_count"]==2
        command(b,"leave")
        assert len(a.get(room).raise_for_status().json()["people"])==1
        print("Two PostgreSQL instances agreed on Orbit state and decision")
        a.post("/api/support",json=dict(category="Feedback",body="Synthetic feedback")).raise_for_status()
        assert a.get("/api/operations").raise_for_status().json()["mine"]
        assert not b.get("/api/operations").raise_for_status().json()["mine"]
        with database.connect(None) as db:
            with db:
                db.execute("INSERT INTO moderators VALUES(?) ON CONFLICT DO NOTHING",("builder",))
        invite=b.post("/api/admission").raise_for_status().json()
        with httpx.Client(headers=headers,trust_env=False) as applicant:
            fields=dict(name="pilot21",password="synthetic test secret",enrollment=invite["code"])
            applicant.post("http://127.0.0.1:8221/api/auth/register",json=fields).raise_for_status()
            fields["name"]="second21"
            assert applicant.post("http://127.0.0.1:8222/api/auth/register",json=fields).status_code==403
        assert b.get("/api/admission").json()["invites"][0]["status"]=="used"
        revision=b.get("/api/admission").json()["revision"]
        b.post("/api/admission/freeze",json=dict(frozen=True,revision=revision)).raise_for_status()
        assert a.get("/api/registration").json()["paused"]
        b.post("/api/admission/freeze",json=dict(frozen=False,revision=revision+1)).raise_for_status()
        assert not a.get("/api/registration").json()["paused"]
        print("Single-use admission and emergency pause verified across API replicas")
        from cryptography.fernet import Fernet
        import recovery_mail
        with database.connect(None) as db,patch.dict(os.environ,TWIN_MAIL_KEY=Fernet.generate_key().decode(),
                TWIN_RESEND_KEY="test",TWIN_SMTP_FROM="sender@example.org"):
            with db:
                recovery_mail.issue(db,"builder","user@example.org","verify",None)
            with patch("recovery_mail.deliver",return_value=True) as send:
                assert recovery_mail.process(db)
                with db:
                    assert recovery_mail.consume(db,"builder","verify",send.call_args.args[3])=="user@example.org"
                assert not recovery_mail.process(db)
        print("PostgreSQL recovery queue round trip passed")
        dashboard=b.get("/api/operations").raise_for_status().json()
        assert dashboard["metrics"]["Active today (UTC)"]>=2
        ticket=dashboard["queue"][0]["id"]
        b.put("/api/support/"+ticket,json=dict(state="Resolved",response="Reviewed")).raise_for_status()
        assert a.get("/api/operations").json()["mine"][0]["response"]=="Reviewed"
        a.post("/api/career/roles",json=dict(circle=cid,company="Lab",title="Writer",link="https://example.org",
                skills=["Writing"],kind="Job",days=1)).raise_for_status()
        role=b.get("/api/career").json()["roles"][0]["id"]
        b.put("/api/applications/"+role,json=dict(status="Applied")).raise_for_status()
        assert b.get("/api/career").json()["applications"][0]["status"]=="Applied"
        print("Support queue, private application tracking and usage metrics passed")
        cache=runtime.cache()
        cache.set("twin:rate:api/artist",239,ex=60)
        b.cookies.clear()
        b.cookies.set("sid",a.cookies.get("sid"))
        assert a.get("/api/home").status_code==200
        assert b.get("/api/home").status_code==429
        cache.delete("twin:rate:api/artist")
        print("Shared throttling passed")


if __name__=="__main__":
    run()
