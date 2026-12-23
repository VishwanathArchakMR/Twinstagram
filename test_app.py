import os
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient

for variable in list(os.environ):
    if variable.startswith("TWIN_"):
        del os.environ[variable]
folder = tempfile.TemporaryDirectory()
os.environ["TWIN_DB"] = folder.name + "/test.sqlite"
os.environ.pop("TWIN_MODEL", None)
from app import app


def account(name):
    client = TestClient(app, headers={"X-Twin":"web"})
    assert client.post("/api/auth/register",json={"name":name,"password":"example only 321"}).is_success
    return client


def post(client,cid,kind="Offer"):
    return client.post(f"/api/circles/{cid}/drafts",json={
        "body":"Kannada caption feedback","topic":"Kannada","kind":kind,"assist":True})


class Flow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a,cls.b,cls.c = map(account,["alice","bob","carol"])

    def setUp(self):
        self.cid = self.a.post("/api/circles",json={"title":"Projects"}).json()["id"]
        self.path = "/api/circles/"+self.cid
        self.code = next(x["invite"] for x in self.a.get("/api/home").json()["circles"] if x["id"]==self.cid)
        self.assertEqual(self.b.post("/api/join",json={"code":self.code}).status_code,200)

    def test_visibility(self):
        d=post(self.a,self.cid).json()
        self.assertEqual(d["engine"],"Template")
        p="/api/posts/"+d["id"]
        self.assertFalse(self.b.get(self.path).json())
        self.assertEqual(self.b.post(p+"/approve").status_code,404)
        self.assertEqual(self.b.post(p+"/connect").status_code,404)
        for _ in range(2):
            self.assertEqual(self.a.post(p+"/approve").status_code,200)
        self.assertEqual(len(self.b.get(self.path).json()),1)
        self.assertEqual(self.c.get(self.path).status_code,404)
        self.assertEqual(self.c.post(p+"/connect").status_code,404)
        self.assertEqual(self.b.delete(p).status_code,404)
        self.assertEqual(self.a.post(p+"/connect").status_code,404)

    def test_introduction(self):
        for client,kind in [(self.b,"Request"),(self.a,"Offer")]:
            p="/api/posts/"+post(client,self.cid,kind).json()["id"]
            client.post(p+"/approve")
        self.assertTrue(self.b.get(self.path).json()[0]["matched"])
        for _ in range(2):
            self.b.post(p+"/connect")
        incoming=[i for i in self.a.get("/api/home").json()["intros"] if i["circle"]==self.cid]
        self.assertEqual(len(incoming),1)
        iid=incoming[0]["id"]
        chat="/api/chat/"+iid
        accept="/api/intros/"+iid+"/accept"
        self.assertEqual(self.b.post(accept).status_code,404)
        self.assertEqual(self.a.get(chat).status_code,404)
        self.assertEqual(self.b.post(chat,json={"body":"Hello"}).status_code,404)
        self.assertEqual(self.a.post(accept).status_code,200)
        self.b.post(chat,json={"body":"Hello"})
        self.assertEqual(self.a.get(chat).json()[0]["body"],"Hello")
        self.c.post("/api/join",json={"code":self.code})
        self.assertEqual(self.c.get(chat).status_code,404)
        self.assertEqual(self.c.post(chat,json={"body":"Hello"}).status_code,404)
        self.a.delete(p)
        self.assertEqual(self.b.get(chat).status_code,404)

    def test_invites(self):
        self.assertTrue(all(not x["invite"] for x in self.b.get("/api/home").json()["circles"]))
        self.assertEqual(self.b.post(self.path+"/rotate").status_code,404)
        self.a.post(self.path+"/rotate")
        self.assertEqual(self.c.post("/api/join",json={"code":self.code}).status_code,404)
        self.assertEqual(post(self.c,self.cid).status_code,404)

    def test_auth(self):
        guest=TestClient(app)
        self.assertEqual(guest.get("/api/home").status_code,401)
        self.assertEqual(guest.post("/api/auth/login",json={}).status_code,403)
        guest.headers["X-Twin"]="web"
        self.assertEqual(guest.post("/api/auth/login",json={"name":"alice","password":"example only 321"}).status_code,200)
        sid=guest.cookies["sid"]
        guest.post("/api/logout")
        guest.cookies.set("sid",sid)
        self.assertEqual(guest.get("/api/home").status_code,401)

    def test_model(self):
        with patch.dict(os.environ,{"TWIN_MODEL":"fake"}),patch("app.httpx.post") as model:
            model.return_value.json.return_value={"response":"A draft"}
            self.assertEqual(post(self.a,self.cid).json()["body"],"A draft")
            model.return_value.json.return_value={}
            self.assertEqual(post(self.a,self.cid).status_code,502)
        self.assertFalse(self.b.get(self.path).json())
