import os
import unittest
from unittest.mock import patch
import sqlite3

from test_app import app,TestClient,folder
import scanning
from fastapi import HTTPException


class Beta(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a,cls.b,cls.c=[TestClient(app,headers={"X-Twin":"web"},client=("betatest",50001)) for _ in range(3)]
        for client,name in zip((cls.a,cls.b,cls.c),("beta11","staff11","other11")):
            client.post("/api/auth/register",json=dict(name=name,password="synthetic password")).raise_for_status()
        with sqlite3.connect(folder.name+"/test.sqlite") as db:
            db.execute("INSERT INTO moderators VALUES('staff11')")
        cls.cid=cls.a.post("/api/circles",json={"title":"Beta"}).json()["id"]
        code=cls.a.get("/api/home").json()["circles"][0]["invite"]
        cls.b.post("/api/join",json=dict(code=code)).raise_for_status()

    def test_directory(self):
        path="/api/directory"
        self.a.put("/api/profile",json=dict(display="Private display",bio="Private note")).raise_for_status()
        self.assertNotIn("beta11",self.c.get(path).text)
        card=dict(headline="Maker",bio="Building 100% open projects",listed=True)
        self.a.put(path,json=card).raise_for_status()
        listing=self.c.get(path,params={"q":"100%"}).json()["people"]
        self.assertEqual(listing,[dict(owner="beta11",headline=card["headline"],bio=card["bio"])])
        self.assertNotIn("Private note",self.c.get(path).text)
        self.assertEqual(self.c.put(path+"/beta11/hide").status_code,403)
        self.b.put(path+"/beta11/hide").raise_for_status()
        self.a.put(path,json=card).raise_for_status()
        self.assertFalse(self.c.get(path).json()["people"])
        self.b.put(path+"/beta11/restore").raise_for_status()
        self.c.post("/api/safety/block/beta11").raise_for_status()
        self.assertFalse(self.c.get(path).json()["people"])
        self.a.put(path,json=dict(card,listed=False)).raise_for_status()
        self.assertFalse(self.b.get(path).json()["people"])

    def test_tickets(self):
        self.a.post("/api/support",json={"category":"Incident","body":"Screen blank"}).raise_for_status()
        mine=self.a.get("/api/operations").json()
        self.assertNotIn("metrics",mine)
        self.assertNotIn("Screen blank",self.c.get("/api/operations").text)
        staff=self.b.get("/api/operations").raise_for_status().json()
        self.assertTrue(staff["metrics"]["Open incidents"])
        key=mine["mine"][0]["id"]
        response=dict(state="Resolved",response="Fixed")
        self.assertEqual(self.c.put("/api/support/"+key,json=response).status_code,403)
        self.b.put("/api/support/"+key,json=response).raise_for_status()
        self.assertEqual(self.a.get("/api/operations").json()["mine"][0]["response"],"Fixed")
        self.assertFalse(self.b.get("/api/operations").json()["queue"])

    def test_rollout(self):
        flag=dict(feature="photos",percent=0)
        self.assertEqual(self.a.put("/api/rollout",json=flag).status_code,403)
        with patch.dict(os.environ,TWIN_BUCKET="mock"):
            self.b.put("/api/rollout",json=flag).raise_for_status()
            try:
                self.assertFalse(self.a.get("/api/home").json()["photos"])
                self.assertEqual(self.a.post("/api/photos",content=b"x",headers={"Content-Type":"image/png"}).status_code,403)
            finally:
                self.b.put("/api/rollout",json=dict(flag,percent=100)).raise_for_status()
            self.assertTrue(self.a.get("/api/home").json()["photos"])

    def test_role_privacy(self):
        self.a.post("/api/career/roles",json=dict(title="Engineer",link="https://example.org/job",circle=self.cid,
            company="Test",skills=["Python"],kind="Job",days=7)).raise_for_status()
        role=self.b.get("/api/career").json()["roles"][0]["id"]
        path="/api/applications/"+role
        data=dict(status="Applied",notes="private interview")
        self.assertEqual(self.c.put(path,json=data).status_code,404)
        self.b.put(path,json=data).raise_for_status()
        self.assertNotIn(data["notes"],self.a.get("/api/career").text)
        self.assertEqual(self.b.get("/api/career").json()["applications"][0]["notes"],data["notes"])
        self.b.put(path,json=dict(status="Remove")).raise_for_status()
        self.assertFalse(self.b.get("/api/career").json()["applications"])

    def test_pagination(self):
        for i in range(16):
            self.a.post("/api/moments/"+self.cid,json=dict(kind="Story",title=str(i),body="Test")).raise_for_status()
        pages=[self.a.get("/api/social?mode=latest&page="+str(i)).json() for i in (0,1)]
        self.assertTrue(pages[0]["more"])
        self.assertFalse(pages[1]["more"])
        self.assertEqual(len({p["id"] for d in pages for p in d["posts"]}),16)
        self.assertFalse(self.c.get("/api/social").json()["posts"])


class Scanner(unittest.TestCase):
    def test_scanning(self):
        with patch.dict(os.environ,TWIN_CLAMD_HOST="scan"),patch("socket.create_connection") as connect:
            sock=connect.return_value.__enter__.return_value
            reply=sock.makefile.return_value.read
            reply.return_value=b"stream: OK\0"
            scanning.check(b"hello")
            reply.return_value=b"stream: sentinel FOUND\0"
            with self.assertRaises(HTTPException) as caught:
                scanning.check(b"test")
            self.assertEqual(caught.exception.status_code,422)
            connect.side_effect=TimeoutError
            with self.assertRaises(HTTPException) as caught:
                scanning.check(b"test")
            self.assertEqual(caught.exception.status_code,503)


class Hybrid(unittest.TestCase):
    def test_cache_scope_and_forgetting(self):
        a=TestClient(app,headers={"X-Twin":"web"},client=("hybrid",50002))
        a.post("/api/auth/register",json=dict(name="hybrid11",password="synthetic password")).raise_for_status()
        cid,other=[a.post("/api/circles",json={"title":n}).json()["id"] for n in ("First","Second")]
        def save(text,scope):
            return a.post("/api/memory",json=dict(kind="Skill",detail=text,scope=scope)).raise_for_status().json()["id"]
        first=save("Photo editing",cid)
        save("Photo editing",cid)
        save("Only for second",other)
        self.assertEqual(a.post("/api/memory-tools/consolidate").json()["removed"],1)
        path="/api/intelligence/search/"+cid
        query=dict(query="retouch pictures",semantic=True)
        with patch.dict(os.environ,TWIN_EMBED_MODEL="stub"),patch("related.embed",side_effect=lambda batch:{t:[1.,0.] for t in batch}) as model:
            a.post(path,json=dict(query="editing")).raise_for_status()
            model.assert_not_called()
            for _ in range(2):
                self.assertEqual(a.post(path,json=query).raise_for_status().json()[0]["id"],first)
            self.assertEqual(model.call_count,3)
            self.assertNotIn("Only for second",str(model.call_args_list))
            a.delete("/api/memory/"+first).raise_for_status()
            self.assertFalse(a.post(path,json=query).json())
            with sqlite3.connect(folder.name+"/test.sqlite") as db:
                self.assertFalse(db.execute("SELECT 1 FROM semantic_cache WHERE memory=?",(first,)).fetchone())
            save("Consent test",cid)
            def pause(batch):
                a.put("/api/memory/settings",json=dict(tone="Neutral",paused=True)).raise_for_status()
                return {t:[1.,0.] for t in batch}
            model.side_effect=pause
            self.assertEqual(a.post(path,json=query).status_code,409)


class Enrollment(unittest.TestCase):
    def test_private_signup(self):
        c=TestClient(app,headers={"X-Twin":"web"},client=("invite",50003))
        fields=dict(name="invite11",password="synthetic password")
        with patch.dict(os.environ,TWIN_ENROLLMENT_KEY="testing"):
            self.assertEqual(c.post("/api/auth/register",json=fields).status_code,403)
            c.post("/api/auth/register",json=dict(fields,enrollment="testing")).raise_for_status()
            c.post("/api/logout").raise_for_status()
            c.post("/api/auth/login",json=fields).raise_for_status()
