from concurrent.futures import ThreadPoolExecutor
import os
import unittest
from unittest.mock import patch
from cryptography.fernet import Fernet
import httpx

from test_phase22 import member
from app import DB
import admission
import database
import recovery_mail as mail
from ops.cloud import render


class Delivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client=member("delivery23")

    def setUp(self):
        env=patch.dict(os.environ,TWIN_MAIL_KEY=Fernet.generate_key().decode(),
                       TWIN_SMTP_FROM="from@example.org",TWIN_RESEND_KEY="fake")
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(self.clear)

    def clear(self):
        with database.connect(DB) as db,db:
            db.execute("DELETE FROM mail_tokens WHERE owner='delivery23'")

    def queue(self):
        with database.connect(DB) as db,db:
            mail.issue(db,"delivery23","to@example.org","verify",None)

    def work(self):
        with database.connect(DB) as db:
            return mail.process(db)

    def test_retry_and_receipt(self):
        self.queue()
        req=httpx.Request("POST","https://api.resend.com/emails")
        with patch("httpx.Client.post",side_effect=[httpx.Response(429,request=req),
              httpx.Response(200,json={"id":"accepted"},request=req)]) as post:
            self.assertTrue(self.work())
            self.assertFalse(self.work())
            with database.connect(DB) as db,db:
                job=db.execute("SELECT * FROM mail_dispatch").fetchone()
                self.assertEqual(job["attempts"],1)
                db.execute("UPDATE mail_dispatch SET due=0")
            self.assertTrue(self.work())
            self.assertFalse(self.work())
            self.assertEqual(*post.call_args_list)
            args=post.call_args.kwargs
            self.assertEqual(args["headers"]["Idempotency-Key"],"recovery/"+job["id"])
            token=args["json"]["text"].splitlines()[2]
            self.assertNotIn(token,job["payload"])
        self.client.post("/api/mail/verify",json=token).raise_for_status()

    def test_workers_and_replacement(self):
        self.queue()
        with patch("recovery_mail.deliver",return_value=True) as send:
            with ThreadPoolExecutor(2) as pool:
                self.assertEqual(sorted(pool.map(lambda _:self.work(),range(2))),[False,True])
            send.assert_called_once()
        self.queue()
        with patch("recovery_mail.deliver",side_effect=lambda *args:self.queue() or True):
            self.assertTrue(self.work())
        with patch("recovery_mail.deliver",return_value=True) as send:
            self.assertTrue(self.work())
            send.assert_called_once()

    def test_bounded_retries_and_revocation(self):
        self.queue()
        with patch("recovery_mail.deliver",return_value=False) as send:
            for _ in range(6):
                self.work()
                with database.connect(DB) as db,db:
                    db.execute("UPDATE mail_dispatch SET due=0")
            self.assertEqual(send.call_count,5)
            self.queue()
            self.clear()
            self.assertFalse(self.work())

    def test_key_and_deployment(self):
        self.queue()
        with patch.dict(os.environ,TWIN_MAIL_KEY="bad"),patch("recovery_mail.deliver") as send:
            self.assertFalse(mail.enabled())
            self.work()
            send.assert_not_called()
        resources=render("registry.test/app@sha256:"+"a"*64,"site.example.org",10,invite=True,resend=True)
        for item in resources["items"]:
            if item["kind"]=="Deployment":
                env=item["spec"]["template"]["spec"]["containers"][0]["env"]
                refs={v["name"] for v in env if "valueFrom" in v}
                self.assertTrue({"TWIN_MAIL_KEY","TWIN_RESEND_KEY","TWIN_SMTP_FROM"}<=refs)


class Controls(unittest.TestCase):
    def test_freeze(self):
        staff=member("moderator23")
        other=member("regular23")
        with database.connect(DB) as db,db:
            db.execute("INSERT INTO moderators VALUES('moderator23')")
        path="/api/admission/freeze"
        with patch.dict(os.environ,TWIN_REGISTRATION="invite"):
            invite=staff.post("/api/admission").raise_for_status().json()
            rev=staff.get("/api/admission").json()["revision"]
            fields=dict(revision=rev,frozen=True)
            self.assertEqual(other.post(path,json=fields).status_code,403)
            staff.post(path,json=fields).raise_for_status()
            try:
                self.assertTrue(other.get("/api/registration").json()["paused"])
                self.assertEqual(staff.post("/api/admission").status_code,409)
                self.assertEqual(staff.post(path,json=dict(revision=rev,frozen=False)).status_code,409)
                with database.connect(DB) as db:
                    self.assertEqual(admission.effective(db),"paused")
            finally:
                staff.post(path,json=dict(revision=rev+1,frozen=False)).raise_for_status()
            self.assertFalse(other.get("/api/registration").json()["paused"])
            entries=staff.get("/api/admission").json()["invites"]
            self.assertEqual(next(i["status"] for i in entries if i["id"]==invite["id"]),"revoked")
