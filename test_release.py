import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from test_app import app, TestClient
from app import DB
import storage


class Release(unittest.TestCase):
    def client(self):
        return TestClient(app,headers={"X-Twin":"web"},client=("release20",50000))

    def test_registration(self):
        c=self.client()
        payload=dict(name="cap20",password="local test password")
        with patch.dict(os.environ,TWIN_REGISTRATION="paused"):
            self.assertEqual(c.post("/api/auth/register",json=payload).status_code,403)
        c.post("/api/auth/register",json=payload).raise_for_status()
        with patch.dict(os.environ,TWIN_ACCOUNT_CAP="1"):
            self.assertEqual(c.post("/api/auth/register",json=dict(payload,name="other20")).status_code,403)
            c.post("/api/auth/login",json=payload).raise_for_status()

    def test_metrics(self):
        c=self.client()
        self.assertTrue(c.get("/livez").json()["alive"])
        with patch.dict(os.environ,TWIN_METRICS_TOKEN="a"*40):
            path="/internal/metrics"
            self.assertEqual(c.get(path).status_code,404)
            self.assertEqual(c.get(path,headers={"Authorization":"Bearer wrong"}).status_code,404)
            result=c.get(path,headers={"Authorization":"Bearer "+"a"*40}).raise_for_status().text
            self.assertIn("twinstagram_worker_recent",result)
            self.assertIn("twinstagram_response_seconds_bucket",result)
            self.assertNotIn("a"*40,result)

    def test_conditional_assets(self):
        client=self.client()
        script=client.get("/main.js").raise_for_status()
        self.assertEqual(script.headers["cache-control"],"public, no-cache")
        cached=client.get("/main.js",headers={"If-None-Match":script.headers["etag"]})
        self.assertEqual(cached.status_code,304)
        for url in ("/","/api/home","/api/registration","/api/photos/post/hidden.png","/healthz"):
            self.assertEqual(client.get(url).headers["cache-control"],"no-store")

    def test_refund(self):
        c=self.client()
        c.post("/api/auth/register",json=dict(name="trial20",password="local test password")).raise_for_status()
        def submit(action,n):
            return c.post("/api/trial",json=dict(action=action,ceiling=100,revision=n))
        submit("limit",0).raise_for_status()
        with patch.dict(os.environ,TWIN_SIMULATE_PLUS="1"):
            state=submit("subscribe",1).raise_for_status().json()
            self.assertEqual(state["model_limit"],20)
            with patch("mobile_api.time",return_value=state["due"]):
                self.assertEqual(submit("refund",2).status_code,409)
            result=submit("refund",2).raise_for_status().json()
            self.assertEqual((result["model_limit"],result["spent"],result["history"][0]["amount"]),(10,0,-99))
            self.assertEqual(submit("refund",2).status_code,409)
            self.assertEqual(submit("refund",3).status_code,409)

    def test_recovery(self):
        c=self.client()
        c.post("/api/auth/register",json=dict(name="restore20",password="local test password")).raise_for_status()
        circle=c.post("/api/circles",json={"title":"Recovery"}).json()["id"]
        keys=[]
        with sqlite3.connect(DB) as db:
            for state in ("scheduled","queued","rendering"):
                data=dict(title="Meet",brief="Tomorrow",kind="Poster",alt="Test",look="Sunset",circle=circle,rights=True)
                key=c.post("/api/studio/brief",json=data).raise_for_status().json()["id"]
                keys.append(key)
                db.execute("UPDATE studio_projects SET state=?,due=1 WHERE id=?",(state,key))
                db.commit()
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"safe.sqlite"
            storage.snapshot(DB,path)
            with sqlite3.connect(path) as restored:
                self.assertEqual([restored.execute("SELECT state FROM studio_projects WHERE id=?",(key,)).fetchone()[0]
                                  for key in keys],["ready","failed","failed"])
                self.assertFalse(restored.execute("SELECT 1 FROM sessions").fetchone())
        with sqlite3.connect(DB) as db:
            db.execute("DELETE FROM studio_projects WHERE owner='restore20'")

    def test_cloud(self):
        from ops.cloud import render
        image="registry.example.com/twin@sha256:"+"a"*64
        with self.assertRaises(ValueError):
            render("latest","app.example.com",10)
        items=render(image,"app.example.com",100)["items"]
        self.assertEqual(len(items),5)
        for item in items:
            if item["kind"]=="Deployment":
                container=item["spec"]["template"]["spec"]["containers"][0]
                env={e["name"]:e.get("value") for e in container["env"]}
                self.assertEqual(env["TWIN_REGISTRATION"],"paused")
                self.assertIsNone(env["TWIN_DATABASE_URL"])
                self.assertEqual(env["TWIN_SIMULATE_PLUS"],"0")
            if item["kind"]=="Service":
                self.assertEqual(item["spec"]["type"],"ClusterIP")

    def test_preflight(self):
        import json
        from ops.beta_gate import failures,check
        with tempfile.TemporaryDirectory() as folder:
            backup=Path(folder)/"snapshot.cms"
            backup.write_bytes(b"fixture")
            now=int(backup.stat().st_mtime)+1
            receipt=Path(folder)/"drill.json"
            receipt.write_text(json.dumps(dict(verified=True,seconds=89,finished=now)))
            metrics="\n".join("twinstagram_"+k+" "+str(v) for k,v in
                dict(oldest_brief_seconds=0,registration_frozen=0,mail_exhausted=0,oldest_mail_seconds=0,worker_recent=1,alerts_exhausted=0,oldest_alert_seconds=1,incidents_open=0,billing_mismatches=0).items())
            self.assertEqual(failures(metrics,backup,receipt,now),[])
            cohort=metrics+"".join("\ntwinstagram_"+k+" "+str(v) for k,v in
                dict(account_cap=10,accounts=9,pending_invites=1,invite_only=1,mail_configured=1,recent_email_reset=1).items())
            self.assertEqual(failures(cohort,backup,receipt,now,10,True),[])
            self.assertIn("overbooked",failures(cohort.replace("pending_invites 1","pending_invites 2"),backup,receipt,now,10))
            self.assertIn("accounts",failures(cohort.replace("accounts 9","accounts 8.5"),backup,receipt,now,10))
            self.assertIn("pending_invites",failures(cohort+"\ntwinstagram_pending_invites 1",backup,receipt,now,10))
            for gauge in ("invite_only","recent_email_reset","mail_configured"):
                self.assertIn(gauge,failures(cohort.replace(gauge+" 1",gauge+" 0"),backup,receipt,now,10,True))
            self.assertIn("accounts",failures(cohort.replace("accounts 9","accounts 10"),backup,receipt,now,10))
            self.assertIn("account_cap",failures(cohort,backup,receipt,now,15))
            for gauge in ("mail_exhausted","oldest_mail_seconds","registration_frozen"):
                self.assertIn(gauge,failures(metrics.replace(gauge+" 0",gauge+" 121"),backup,receipt,now))
            self.assertIn("worker_recent",failures(metrics.replace("recent 1","recent 0"),backup,receipt,now))
            self.assertIn("backup",failures(metrics,backup,receipt,now+27*3600))
            self.assertIn("recovery",failures(metrics,backup,receipt,now+8*86400))
            self.assertTrue(failures("",backup,receipt,now))
            self.assertTrue(check("http://example.test",backup,receipt))

    def test_ledger(self):
        import mobile_api
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE trials(owner TEXT,revision INTEGER,active INTEGER)")
            db.execute("CREATE TABLE trial_receipts(owner TEXT,revision INTEGER,event TEXT,amount INTEGER)")
            db.execute("INSERT INTO trials VALUES('member',2,0)")
            db.execute("INSERT INTO trial_receipts VALUES('member',1,'subscribe',99)")
            self.assertEqual(mobile_api.billing_mismatches(db),1)
            db.execute("INSERT INTO trial_receipts VALUES('member',2,'refund',-99)")
            self.assertEqual(mobile_api.billing_mismatches(db),0)
