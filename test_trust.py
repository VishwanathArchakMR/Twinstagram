import sqlite3
import unittest
import pyotp
from test_app import account,post
from app import DB


class Trust(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a,cls.b,cls.mod=map(account,["studio","peer","moderator"])
        with sqlite3.connect(DB) as db:
            db.execute("INSERT INTO moderators VALUES('moderator')")

    def setUp(self):
        self.a.post("/api/safety/unblock/peer")
        self.cid=self.a.post("/api/circles",json={"title":"Safety"}).json()["id"]
        self.path="/api/circles/"+self.cid
        invite=next(i["invite"] for i in self.a.get("/api/home").json()["circles"] if i["id"]==self.cid)
        self.b.post("/api/join",json={"code":invite})
        self.pid=post(self.a,self.cid).json()["id"]
        self.url="/api/posts/"+self.pid
        self.a.post(self.url+"/approve")

    def test_block(self):
        self.b.put("/api/twin",json=dict(scope=self.cid,seeking=["Kannada"],offering=[]))
        self.b.post("/api/twin/watch")
        other=post(self.a,self.cid).json()["id"]
        self.a.post("/api/posts/"+other+"/approve")
        self.b.post(self.url+"/connect")
        iid=self.a.get("/api/home").json()["intros"][0]["id"]
        self.a.post("/api/intros/"+iid+"/accept")
        self.assertEqual(self.b.get("/api/chat/"+iid).status_code,200)
        self.assertEqual(self.b.get("/api/home").json()["unread"],1)
        self.a.post("/api/safety/block/peer").raise_for_status()
        self.assertEqual(self.b.get("/api/home").json()["unread"],0)
        self.assertFalse(self.b.get("/api/twin").json()["matches"])
        self.assertFalse(self.b.get(self.path).json())
        self.assertEqual(self.b.post(self.url+"/connect").status_code,404)
        self.assertEqual(self.b.get("/api/chat/"+iid).status_code,404)

    def test_report(self):
        self.b.post("/api/safety/report/"+self.pid,json="Spam").raise_for_status()
        rid=self.mod.get("/api/security").json()["queue"][0]["id"]
        self.assertEqual(self.b.post("/api/safety/hide/"+rid).status_code,403)
        self.mod.post("/api/safety/hide/"+rid).raise_for_status()
        self.assertFalse(self.b.get(self.path).json())
        self.a.post("/api/safety/appeal/"+rid,json="Please review").raise_for_status()
        self.mod.post("/api/safety/restore/"+rid).raise_for_status()
        self.assertTrue(self.b.get(self.path).json())

    def test_remove(self):
        self.a.delete(self.path+"/members/peer").raise_for_status()
        self.assertEqual(self.b.get(self.path).status_code,404)

    def test_recover(self):
        c=account("recoverable")
        proof={"password":"example only 321"}
        secret=c.post("/api/security/setup",json=proof).json()["secret"]
        from unittest.mock import patch
        # Freeze enrollment to one OTP interval even on slow CI machines.
        with patch("trust.time") as clock:
            clock.time.return_value=1800000010
            code=pyotp.TOTP(secret).at(clock.time.return_value)
            recovery=c.post("/api/security/activate",json=dict(proof,code=code)).raise_for_status().json()["recovery"]
        data=dict(name="recoverable",recovery=recovery,password="new password 77")
        c.post("/api/recover",json=data).raise_for_status()
        self.assertEqual(c.get("/api/home").status_code,401)
        self.assertEqual(c.post("/api/recover",json=data).status_code,403)
        c.post("/api/auth/login",json=dict(name="recoverable",password=data["password"])).raise_for_status()

    def test_delete(self):
        c=account("removable")
        proof={"password":"example only 321"}
        c.post("/api/circles",json={"title":"Test"})
        data=c.post("/api/security/export",json=proof).json()
        self.assertNotIn("digest",str(data))
        c.post("/api/security/delete",json=proof).raise_for_status()
        self.assertEqual(c.get("/api/home").status_code,401)

    def test_passkey_challenge(self):
        self.assertIn("challenge",self.b.post("/api/login/passkey/begin").json())
        self.assertEqual(self.b.post("/api/login/passkey/finish",json={"id":"unknown"}).status_code,403)

    def test_provider_binding(self):
        import os
        import time
        from unittest.mock import patch
        import jwt
        from cryptography.hazmat.primitives.asymmetric import rsa
        from federation import ISSUERS
        from fastapi.testclient import TestClient
        from app import app
        private=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        for provider in ("google","apple"):
            guest=TestClient(app,headers={"X-Twin":"web"})
            prefix="TWIN_"+provider.upper()
            with patch.dict(os.environ,{prefix+"_CLIENT_ID":"test",prefix+"_CLIENT_SECRET":"test"}),                  patch("federation.keys") as keys, patch("federation.exchange") as exchange:
                keys.return_value.get_signing_key_from_jwt.return_value.key=private.public_key()
                for client,action in [(self.b,"link"),(guest,"login")]:
                    url=f"/api/{action}/{provider}/"
                    start=client.post(url+"begin",json={"password":"example only 321"})
                    nonce=start.json()["nonce"]
                    claims=dict(nonce=nonce,aud="test",sub="local",iss=ISSUERS[provider][0],
                                iat=int(time.time()),exp=int(time.time())+60)
                    exchange.return_value=jwt.encode(claims,private,algorithm="RS256")
                    client.post(url+"finish",json={"authorization":"mock"}).raise_for_status()
                    self.assertEqual(client.post(url+"finish",json={"authorization":"mock"}).status_code,403)
                self.assertEqual(guest.get("/api/home").json()["name"],"peer")

    def test_device_logout(self):
        from fastapi.testclient import TestClient
        from app import app
        guest=TestClient(app,headers={"X-Twin":"web"})
        guest.post("/api/auth/login",json={"name":"peer","password":"example only 321"}).raise_for_status()
        devices=self.b.get("/api/security").json()["devices"]
        for d in devices:
            if not d["current"]:
                self.b.delete("/api/devices/"+d["id"]).raise_for_status()
        self.assertEqual(guest.get("/api/home").status_code,401)

    def test_duplicate_limit(self):
        for _ in range(5):
            d=post(self.a,self.cid).json()
            self.a.post("/api/posts/"+d["id"]+"/approve").raise_for_status()
        d=post(self.a,self.cid).json()
        self.assertEqual(self.a.post("/api/posts/"+d["id"]+"/approve").status_code,429)
        other=post(self.a,self.cid,"Request").json()
        self.a.post("/api/posts/"+other["id"]+"/approve").raise_for_status()
