import os
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from test_app import TestClient,app
from app import DB
import storage


def client():
    return TestClient(app,headers={"X-Twin":"web"},client=("pilot21",50000))


def signup(name,code=""):
    return client().post("/api/auth/register",json=dict(name=name,password="synthetic password",enrollment=code))


class Admission(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.staff=client()
        cls.staff.post("/api/auth/register",json=dict(name="staff21",password="synthetic password")).raise_for_status()
        with sqlite3.connect(DB) as db:
            db.execute("INSERT INTO moderators VALUES('staff21')")

    def setUp(self):
        env=patch.dict(os.environ,TWIN_REGISTRATION="invite")
        env.start()
        self.addCleanup(env.stop)

    def issue(self):
        return self.staff.post("/api/admission").raise_for_status().json()

    def test_permissions(self):
        c=client()
        self.assertEqual(c.post("/api/admission").status_code,401)
        entry=self.issue()
        c.post("/api/auth/register",json=dict(name="guest21",password="synthetic password",enrollment=entry["code"])).raise_for_status()
        self.assertEqual(c.get("/api/admission").status_code,403)
        self.assertEqual(c.post("/api/admission").status_code,403)
        self.assertEqual(c.delete("/api/admission/"+entry["id"]).status_code,403)
        self.assertNotIn(entry["code"],self.staff.get("/api/admission").text)

    def test_rollback(self):
        code=self.issue()["code"]
        self.assertEqual(signup("staff21",code).status_code,409)
        with patch.dict(os.environ,TWIN_ACCOUNT_CAP="1"):
            self.assertEqual(signup("retry21",code).status_code,403)
        signup("retry21",code).raise_for_status()

    def test_race(self):
        code=self.issue()["code"]
        with ThreadPoolExecutor(2) as pool:
            responses=list(pool.map(lambda name:signup(name,code),["race21a","race21b"]))
        self.assertEqual(sorted(r.status_code for r in responses),[200,403])

    def test_revocation_and_expiry(self):
        entry=self.issue()
        self.staff.delete("/api/admission/"+entry["id"]).raise_for_status()
        self.assertEqual(signup("closed21",entry["code"]).status_code,403)
        entry=self.issue()
        with sqlite3.connect(DB) as db:
            db.execute("UPDATE beta_invites SET expires=unixepoch()-1 WHERE id=?",(entry["id"],))
        self.assertEqual(signup("expired21",entry["code"]).status_code,403)

    def test_paused_and_snapshot(self):
        with patch.dict(os.environ,TWIN_REGISTRATION="paused"):
            code=self.issue()["code"]
            self.assertEqual(signup("paused21",code).status_code,403)
            self.assertTrue(client().get("/api/registration").json()["paused"])
        with tempfile.TemporaryDirectory() as folder:
            dest=Path(folder)/"copy.sqlite"
            storage.snapshot(DB,dest)
            with sqlite3.connect(dest) as db:
                self.assertFalse(db.execute("SELECT 1 FROM beta_invites").fetchone())
        with patch.dict(os.environ,TWIN_ENROLLMENT_KEY="oldshared"):
            self.assertEqual(signup("paused21","oldshared").status_code,403)
            signup("paused21",code).raise_for_status()

    def test_production_queue(self):
        circle=self.staff.post("/api/circles",json={"title":"Worker"}).json()["id"]
        fields=dict(title="Test",brief="Preview",kind="Poster",alt="Test",look="Sunset",circle=circle,rights=True)
        key=self.staff.post("/api/studio/brief",json=fields).raise_for_status().json()["id"]
        with patch("runtime.PRODUCTION",True),patch("studio_render.render") as render:
            self.assertTrue(self.staff.post("/api/studio/"+key+"/render").raise_for_status().json()["queued"])
            render.assert_not_called()
        self.staff.delete("/api/studio/"+key).raise_for_status()

    def test_inventory(self):
        from ops.product_audit import table,inventory,ROOT
        self.assertIn(table(),(ROOT/"ops/PHASE21.md").read_text())
        with self.assertRaises(ValueError):
            inventory((ROOT/"BACKLOG.md").read_text().replace("| 181 |","| 180 |"))

    def test_deployment(self):
        from ops.cloud import render
        release=render("host.example/app@sha256:"+"a"*64,"test.example.com",20,invite=True)
        api=release["items"][0]["spec"]["template"]["spec"]["containers"][0]
        self.assertIn(dict(name="TWIN_REGISTRATION",value="invite"),api["env"])
        with patch.dict(os.environ,TWIN_ENV="production",TWIN_ACCOUNT_CAP=""):
            self.assertEqual(signup("uncapped21",self.issue()["code"]).status_code,403)

    def test_transcoder_environment(self):
        import studio_render
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,TWIN_DATABASE_URL="private"),patch("studio_render.subprocess.run") as run:
            studio_render.transcode(["/path/to/ffmpeg"],Path(folder))
            self.assertNotIn("TWIN_DATABASE_URL",run.call_args.kwargs["env"])
            self.assertEqual(run.call_args.kwargs["cwd"],Path(folder))
