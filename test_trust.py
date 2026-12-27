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
        with sqlite3.connect(DB) as db:
            db.execute("INSERT INTO moderators VALUES('peer')")
        try:
            self.assertNotIn(rid,[r["id"] for r in self.b.get("/api/security").json()["queue"]])
        finally:
            with sqlite3.connect(DB) as db:
                db.execute("DELETE FROM moderators WHERE owner='peer'")
        self.assertEqual(self.mod.post("/api/safety/hide/"+rid,json="Unreviewed").status_code,422)
        self.mod.post("/api/safety/hide/"+rid,json="Spam").raise_for_status()
        self.assertEqual(self.a.get("/api/security").json()["decisions"][0]["decision"],"Spam")
        self.assertFalse(self.b.get(self.path).json())
        self.a.post("/api/safety/appeal/"+rid,json="Please review").raise_for_status()
        proof={"password":"example only 321"}
        reporter=self.b.post("/api/security/export",json=proof).raise_for_status().json()
        self.assertNotIn("Please review",str(reporter))
        self.assertIn("Please review",str(self.a.post("/api/security/export",json=proof).json()["appeals"]))
        self.mod.post("/api/safety/restore/"+rid).raise_for_status()
        item=self.b.get("/api/security").json()["submitted"][0]
        self.assertEqual((item["state"],item["resolution"]),("restored","No violation"))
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

    def test_revoke_every_other_session(self):
        from fastapi.testclient import TestClient
        from app import app
        guest=TestClient(app,headers={"X-Twin":"web"})
        proof={"password":"example only 321"}
        guest.post("/api/auth/login",json=dict(proof,name="peer")).raise_for_status()
        url="/api/security/revoke-others"
        self.assertEqual(self.b.post(url,json={"password":"wrong password"}).status_code,403)
        guest.get("/api/home").raise_for_status()
        self.assertGreaterEqual(self.b.post(url,json=proof).raise_for_status().json()["revoked"],1)
        self.assertEqual(guest.get("/api/home").status_code,401)
        self.b.get("/api/home").raise_for_status()
        self.a.get("/api/home").raise_for_status()

    def test_model_controls(self):
        import os
        from unittest.mock import patch
        url="/api/privacy/models"
        self.assertEqual(self.a.put(url,json={"disabled":"false"}).status_code,422)
        self.a.put(url,json={"disabled":True}).raise_for_status()
        self.addCleanup(self.a.put,url,json={"disabled":False})
        with patch.dict(os.environ,TWIN_MODEL="local"),patch("httpx.post") as model:
            self.assertEqual(post(self.a,self.cid).status_code,403)
            for path,payload in [("studio/plan",{"idea":"A new idea"}),("career/resume",{"target":"Engineering"})]:
                self.assertEqual(self.a.post("/api/"+path,json=dict(payload,ai=True)).status_code,403)
            self.a.post("/api/studio/plan",json={"idea":"Local draft"}).raise_for_status()
            model.assert_not_called()
        self.assertIn("models",self.a.get("/api/security").json()["restricted"])
        self.assertNotIn("models",self.b.get("/api/security").json()["restricted"])

    def test_privacy_and_spam(self):
        for option,action in [("requests","request"),("followers","follow")]:
            url="/api/privacy/"+option
            self.a.put(url,json={"disabled":True}).raise_for_status()
            self.addCleanup(self.a.put,url,json={"disabled":False})
            self.assertEqual(self.b.post("/api/network/studio/"+action).status_code,403)
        url="/api/social/"+self.pid+"/comment"
        for msg in ("Hello there","HELLO   there","Ｈello there"):
            self.b.post(url,json=msg).raise_for_status()
        self.assertEqual(self.b.post(url,json="hel\u200blo there").status_code,429)
        self.b.post(url,json="Different").raise_for_status()
        self.a.post(url,json="Hello there").raise_for_status()
