import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import database
import storage
from test_app import TestClient,app
from app import DB
import briefs


def account(name):
    client=TestClient(app,headers={"X-Twin":"web"},client=("brief24",50000))
    client.post("/api/auth/register",json=dict(name=name,password="synthetic credentials")).raise_for_status()
    return client


class Brief(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.me=account("reader24")
        cls.peer=account("author24")

    def setUp(self):
        self.me.delete("/api/brief").raise_for_status()
        self.me.put("/api/memory/settings",json=dict(tone="Warm",paused=False)).raise_for_status()
        self.cid=self.me.post("/api/circles",json={"title":"Dev club"}).json()["id"]
        join=next(c["invite"] for c in self.me.get("/api/home").json()["circles"] if c["id"]==self.cid)
        self.peer.post("/api/join",json={"code":join}).raise_for_status()
        self.mid=self.me.post("/api/memory",json=dict(kind="Goal",detail="Python",scope=self.cid)).json()["id"]
        self.form=dict(card=self.mid,circle=self.cid,consent=True,kind="Offer")
        self.pid=self.publish("Python testing")

    def publish(self,topic):
        draft=self.peer.post("/api/circles/"+self.cid+"/drafts",
            json=dict(kind="Offer",topic=topic,body="Private body must stay out of model inputs")).raise_for_status().json()
        self.peer.post("/api/posts/"+draft["id"]+"/approve").raise_for_status()
        return draft["id"]

    def get(self):
        return self.me.get("/api/brief").raise_for_status().json()

    def start(self):
        self.me.post("/api/brief",json=self.form).raise_for_status()

    def work(self):
        with database.connect(DB) as db:
            return briefs.process(db)

    def test_consent_and_isolation(self):
        self.assertEqual(self.peer.post("/api/brief",json=self.form).status_code,404)
        self.assertEqual(self.me.post("/api/brief",json=dict(self.form,consent=False)).status_code,403)
        other=self.me.post("/api/circles",json=dict(title="Other")).json()["id"]
        self.assertEqual(self.me.post("/api/brief",json=dict(self.form,circle=other)).status_code,404)
        self.start()
        self.assertEqual(self.peer.get("/api/brief").json(),{})
        with patch("related.embed") as model,ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda _:self.work(),range(2)))
            model.assert_not_called()
        self.assertEqual(self.get()["items"][0]["id"],self.pid)
        self.assertFalse(self.work())
        with database.connect(DB) as db,db:
            db.execute("INSERT INTO blocks VALUES('reader24','author24')")
        try:
            self.assertFalse(self.get()["items"])
        finally:
            with database.connect(DB) as db,db:
                db.execute("DELETE FROM blocks WHERE owner='reader24'")

    def test_reset_feedback(self):
        self.start()
        self.work()
        before=self.get()
        self.me.post("/api/brief/rate",json=dict(revision=before["revision"],post=self.pid,helpful=False)).raise_for_status()
        self.assertEqual(self.me.post("/api/brief/reset",json=dict(revision=before["revision"])).status_code,409)
        current=self.get()
        self.assertFalse(current["items"])
        self.me.post("/api/brief/reset",json=dict(revision=current["revision"])).raise_for_status()
        self.assertTrue(self.work())
        after=self.get()
        self.assertEqual(after["items"][0]["vote"],0)
        self.assertIn("python",after["items"][0]["reason"])
        self.me.post("/api/brief/rate",json=dict(revision=after["revision"],post=self.pid,helpful=True)).raise_for_status()
        with database.connect(DB) as db,db:
            db.execute("UPDATE posts SET published=1 WHERE id=?",(self.pid,))
        self.work()
        with database.connect(DB) as db:
            self.assertFalse(db.execute("SELECT 1 FROM brief_items WHERE post=?",(self.pid,)).fetchone())

    def test_feedback(self):
        other=self.publish("Python design")
        self.start()
        self.work()
        current=self.get()
        self.assertEqual(current["items"][0]["id"],other)
        data=dict(revision=current["revision"],post=self.pid,helpful=True)
        self.me.post("/api/brief/rate",json=data).raise_for_status()
        self.assertEqual(self.me.post("/api/brief/rate",json=data).status_code,409)
        self.work()
        current=self.get()
        self.assertEqual(current["items"][0]["id"],self.pid)
        self.me.post("/api/brief/rate",json=dict(data,revision=current["revision"],helpful=False)).raise_for_status()
        self.work()
        self.assertEqual([p["id"] for p in self.get()["items"]],[other])

    @patch.dict(os.environ,TWIN_EMBED_MODEL="synthetic")
    def test_hybrid(self):
        other=self.publish("Coding")
        self.start()
        self.work()
        payload=dict(revision=self.get()["revision"],consent=True)
        endpoint="/api/brief/semantic"
        with patch("related.httpx.post") as model:
            model.return_value.json.return_value={"embeddings":[[1,0],[1,0],[0,1]]}
            self.me.post(endpoint,json=payload).raise_for_status()
            self.assertEqual(model.call_args.kwargs["json"]["input"],["Python","Coding","Python testing"])
        current=self.get()
        self.assertEqual(current["items"][0]["id"],other)
        payload.update(revision=current["revision"])
        with patch("related.embed",side_effect=ValueError):
            self.assertEqual(self.me.post(endpoint,json=payload).status_code,502)
        self.assertEqual(self.get(),current)
        def revoke(labels):
            self.me.delete("/api/memory/"+self.mid).raise_for_status()
            return {label:[1,0] for label in labels}
        with patch("related.embed",side_effect=revoke):
            self.assertEqual(self.me.post(endpoint,json=payload).status_code,409)
        self.assertEqual(self.get(),{})

    @patch.dict(os.environ,TWIN_EMBED_MODEL="synthetic")
    def test_author_opt_out(self):
        self.start()
        self.work()
        self.peer.put("/api/privacy/models",json=dict(disabled=True)).raise_for_status()
        self.addCleanup(self.peer.put,"/api/privacy/models",json=dict(disabled=False))
        with patch("related.embed") as model:
            current=self.get()
            self.assertNotIn("model_ok",current["items"][0])
            self.assertEqual(self.me.post("/api/brief/semantic",
                json=dict(revision=current["revision"],consent=True)).status_code,409)
            model.assert_not_called()

    def test_pause_and_restore(self):
        self.start()
        self.work()
        with tempfile.TemporaryDirectory() as folder:
            dest=Path(folder)/"copy.sqlite"
            storage.snapshot(DB,dest)
            with database.connect(dest) as db:
                for table in ("twin_briefs","brief_items"):
                    self.assertFalse(db.execute("SELECT 1 FROM "+table).fetchone())
        self.me.put("/api/memory/settings",json=dict(tone="Warm",paused=True)).raise_for_status()
        self.assertFalse(self.get())
        self.assertEqual(self.me.post("/api/brief",json=self.form).status_code,403)

    def test_expiry_and_stop(self):
        self.start()
        with database.connect(DB) as db,db:
            db.execute("UPDATE twin_briefs SET expires=0 WHERE owner='reader24'")
        self.assertFalse(self.work())
        self.assertFalse(self.get())
        self.start()
        self.me.put("/api/privacy/automation",json=dict(disabled=True)).raise_for_status()
        self.addCleanup(self.me.put,"/api/privacy/automation",json=dict(disabled=False))
        self.assertFalse(self.get())
        self.assertEqual(self.me.post("/api/brief",json=self.form).status_code,403)


class Deployment(unittest.TestCase):
    def test_loopback_model_image(self):
        from ops.cloud import render
        base=("registry.test/app@sha256:"+"b"*64,"test.example.org",20)
        with self.assertRaises(ValueError):
            render(*base,model_image="latest")
        items=render(*base,model_image="registry.test/llm@sha256:"+"a"*64,
                     model="qwen2.5:0.5b",embed="all-minilm")["items"]
        api,worker=[r["spec"]["template"]["spec"]["containers"] for r in items if r["kind"]=="Deployment"]
        self.assertEqual(len(worker),1)
        self.assertEqual(api[1]["name"],"ollama")
        self.assertEqual(api[1]["env"][0]["value"],"127.0.0.1:11434")
        self.assertFalse(any("valueFrom" in x for x in api[1]["env"]))
        self.assertIn(dict(name="TWIN_EMBED_MODEL",value="all-minilm"),api[0]["env"])
