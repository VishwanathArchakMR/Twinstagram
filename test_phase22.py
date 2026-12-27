from concurrent.futures import ThreadPoolExecutor
import os
import sqlite3
import unittest
from unittest.mock import patch
import pyotp

from test_app import TestClient,app,post
from app import DB
import mobile_api
import database


def member(name):
    c=TestClient(app,headers={"X-Twin":"web"},client=("pilot22",50000))
    c.post("/api/auth/register",json=dict(name=name,password="test account 22")).raise_for_status()
    return c


class Pilot(unittest.TestCase):
    def test_verified_recovery(self):
        c=member("mail22")
        d=TestClient(app,headers={"X-Twin":"web"})
        proof=dict(password="test account 22")
        data=dict(name="mail22",password="replacement secret")
        with patch.dict(os.environ,{f"TWIN_SMTP_{k}":"test" for k in ("HOST","USER","PASSWORD","FROM")}),patch("recovery_mail.deliver") as send:
            c.post("/api/mail/bind",json=dict(proof,address="member@example.org")).raise_for_status()
            verify=send.call_args.args[-1]
            for name in ("mail22","unknown22"):
                self.assertEqual(d.post("/api/mail/request",json=dict(name=name)).json(),{})
            self.assertEqual(send.call_count,1)
            self.assertEqual(d.post("/api/mail/reset",json=dict(data,token=verify)).status_code,403)
            c.post("/api/mail/verify",json=verify).raise_for_status()
            self.assertEqual(c.post("/api/mail/verify",json=verify).status_code,403)
            d.post("/api/mail/request",json=dict(name="mail22")).raise_for_status()
            token=send.call_args.args[-1]
            self.assertNotIn(token,c.post("/api/security/export",json=proof).text)
            with sqlite3.connect(DB) as db:
                db.execute("UPDATE mail_tokens SET expires=0 WHERE owner='mail22'")
            self.assertEqual(d.post("/api/mail/reset",json=dict(data,token=token)).status_code,403)
            d.post("/api/mail/request",json=dict(name="mail22")).raise_for_status()
            token=send.call_args.args[-1]
            secret=pyotp.random_base32()
            with sqlite3.connect(DB) as db:
                db.execute("INSERT INTO factors(owner,secret,active) VALUES('mail22',?,1)",(secret,))
            self.assertEqual(d.post("/api/mail/reset",json=dict(data,token=token)).status_code,403)
            with patch("trust.time") as clock:
                clock.time.return_value=1800000010
                d.post("/api/mail/reset",json=dict(data,token=token,code=pyotp.TOTP(secret).at(1800000010))).raise_for_status()
                self.assertEqual(c.get("/api/home").status_code,401)
                self.assertEqual(d.post("/api/mail/reset",json=dict(data,token=token)).status_code,403)
                clock.time.return_value+=30
                d.post("/api/auth/login",json=dict(data,code=pyotp.TOTP(secret).at(1800000040))).raise_for_status()
            self.assertTrue(d.get("/api/security").json()["verified_email"])

    def test_no_mail_provider(self):
        c=member("disabled22")
        self.assertEqual(c.post("/api/mail/bind",json=dict(password="test account 22",address="test@example.org")).status_code,503)
        self.assertFalse(c.get("/api/registration").json()["email"])

    def test_renewal(self):
        c=member("renew22")
        def change(action,n):
            return c.post("/api/trial",json=dict(action=action,revision=n,ceiling=198)).raise_for_status().json()
        change("limit",0)
        change("subscribe",1)
        due=change("automatic",2)["due"]
        def run(_):
            with database.connect(DB) as db:
                return mobile_api.renew_due(db)
        with patch("mobile_api.time",return_value=due):
            with ThreadPoolExecutor(2) as pool:
                self.assertEqual(sum(pool.map(run,range(2))),1)
            plan=c.get("/api/trial").json()
            self.assertEqual(plan["spent"],198)
        with patch("mobile_api.time",return_value=plan["due"]):
            self.assertTrue(run(0))
            plan=c.get("/api/trial").json()
            self.assertFalse(plan["automatic"])
            self.assertEqual(plan["spent"],198)
            self.assertFalse(run(0))

    def test_credits_and_metering(self):
        a,b=member("maker22"),member("backer22")
        cid=a.post("/api/circles",json={"title":"Credits"}).json()["id"]
        pid=post(a,cid).json()["id"]
        a.post("/api/posts/"+pid+"/approve").raise_for_status()
        b.post("/api/trial",json=dict(action="limit",revision=0,ceiling=6)).raise_for_status()
        tip=dict(action="tip",post=pid,revision=1)
        self.assertEqual(b.post("/api/trial",json=tip).status_code,404)
        b.post("/api/join",json=dict(code=a.get("/api/home").json()["circles"][0]["invite"])).raise_for_status()
        b.post("/api/trial",json=tip).raise_for_status()
        self.assertEqual(b.post("/api/trial",json=tip).status_code,409)
        self.assertEqual(a.get("/api/trial").json()["credits"],5)
        b.post("/api/trial",json=dict(action="meter",revision=2)).raise_for_status()
        with patch.dict(os.environ,TWIN_MODEL="mock"),patch("app.draft",return_value=("Draft","Original")):
            post(b,cid).raise_for_status()
            self.assertEqual(post(b,cid).status_code,402)
        self.assertEqual(b.get("/api/trial").json()["spent"],6)
        with database.connect(DB) as db:
            self.assertEqual(mobile_api.billing_mismatches(db),0)
