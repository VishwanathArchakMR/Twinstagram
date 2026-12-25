import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import storage
from test_app import account
from app import DB


class MemoryFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.owner = account("memory_owner")
        cls.peer = account("memory_peer")
        cls.circle = cls.owner.post("/api/circles", json={"title":"Studio"}).json()["id"]
        cls.other = cls.owner.post("/api/circles", json={"title":"Other"}).json()["id"]
        invite = next(c["invite"] for c in cls.owner.get("/api/home").json()["circles"]
                      if c["id"] == cls.circle)
        cls.peer.post("/api/join", json={"code":invite})

    def setUp(self):
        self.owner.delete("/api/memory")
        self.data = dict(kind="Goal", detail="Review 12 captions", scope=self.circle, days=7)
        self.mid = self.owner.post("/api/memory", json=self.data).json()["id"]

    def draft(self, client=None, circle=None, **options):
        data = dict(kind="Request", topic="Kannada", body="Help please", assist=True,
                    memory_ids=[self.mid])
        data.update(options)
        return (client or self.owner).post(f"/api/circles/{circle or self.circle}/drafts",json=data)

    def test_private_by_default(self):
        self.assertEqual(self.peer.get("/api/memory").json()["cards"], [])
        self.assertEqual(self.peer.put("/api/memory/"+self.mid,json=self.data).status_code,404)
        self.assertEqual(self.peer.delete("/api/memory/"+self.mid).status_code,404)
        self.assertEqual(self.draft(self.peer).status_code,409)
        self.assertEqual(self.draft(circle=self.other).status_code,409)
        self.assertEqual(self.draft(assist=False).status_code,409)
        self.assertEqual(self.draft(memory_ids=[self.mid]*4).status_code,422)
        self.assertNotIn(self.data["detail"],self.draft(memory_ids=[]).json()["body"])
        self.assertEqual(self.peer.post("/api/memory",json=dict(self.data,scope=self.other)).status_code,404)

    def test_tone_and_approval(self):
        self.owner.put("/api/memory/settings",json={"tone":"Warm","paused":False})
        d = self.draft().json()
        self.assertIn("appreciate",d["body"])
        self.assertIn(self.data["detail"],d["body"])
        self.assertEqual(d["sources"],["Goal"])
        path="/api/posts/"+d["id"]+"/approve"
        self.assertEqual(self.peer.post(path).status_code,404)
        self.assertEqual(self.owner.post(path).status_code,200)
        self.owner.delete("/api/memory/"+self.mid)
        post=next(p for p in self.peer.get("/api/circles/"+self.circle).json() if p["id"]==d["id"])
        self.assertEqual(post["body"],d["body"])
        self.assertNotIn(self.mid,str(post))
        self.assertNotIn(self.data["detail"],str(self.owner.get("/api/memory").json()["events"]))

    def test_edit_revokes_stale_preview(self):
        pid=self.draft().json()["id"]
        changed=self.owner.put("/api/memory/"+self.mid,json=dict(self.data,detail="New goal")).json()
        self.assertNotEqual(changed["id"],self.mid)
        self.assertEqual(self.owner.post(f"/api/posts/{pid}/approve").status_code,404)
        self.assertEqual(self.draft().status_code,409)

    def test_expiry_at_publish(self):
        pid=self.draft().json()["id"]
        with closing(sqlite3.connect(DB)) as db, db:
            db.execute("UPDATE memories SET expires=0 WHERE id=?",(self.mid,))
        self.assertEqual(self.owner.post(f"/api/posts/{pid}/approve").status_code,409)
        self.assertEqual(self.draft().status_code,409)
        self.assertFalse(self.owner.get("/api/memory").json()["cards"])
        self.assertEqual(self.owner.post(f"/api/posts/{pid}/approve").status_code,404)

    def test_pause_clear(self):
        pid=self.draft().json()["id"]
        self.owner.put("/api/memory/settings",json={"tone":"Warm","paused":True})
        self.assertEqual(self.owner.post(f"/api/posts/{pid}/approve").status_code,404)
        self.assertEqual(self.draft().status_code,409)
        self.assertEqual(self.draft(memory_ids=[]).json()["tone"],"Neutral")
        self.owner.delete("/api/memory")
        self.assertEqual(self.owner.get("/api/memory").json(),
                         dict(tone="Neutral",paused=0,cards=[],events=[]))

    def test_revoked_during_generation(self):
        def revoke(*args, **kwargs):
            self.assertNotIn(self.data["detail"],str(kwargs))
            self.owner.delete("/api/memory/"+self.mid)
            from httpx import Request, Response
            return Response(200,request=Request("POST",args[0]),json={"response":"Example"})
        with patch.dict(os.environ,{"TWIN_MODEL":"test"}),patch("app.httpx.post", side_effect=revoke):
            self.assertEqual(self.draft().status_code,409)

    def test_selective_removal(self):
        pid=self.draft().json()["id"]
        path="/api/memory-tools/forget"
        self.assertEqual(self.owner.get("/api/memory").json()["cards"][0]["pending"],1)
        self.assertEqual(self.peer.post(path,json={"ids":[self.mid]}).status_code,404)
        self.assertEqual(self.owner.post(path,json={"ids":[self.mid,"~missing"]}).status_code,404)
        self.assertEqual(self.owner.get("/api/memory").json()["cards"][0]["id"],self.mid)
        self.owner.post(path,json={"ids":[self.mid]}).raise_for_status()
        self.assertEqual(self.owner.post(f"/api/posts/{pid}/approve").status_code,404)

    def test_renewal_window(self):
        path="/api/memory-tools/renew/"+self.mid
        self.assertEqual(self.peer.post(path).status_code,409)
        self.owner.post(path).raise_for_status()
        self.assertEqual(self.owner.post(path).status_code,409)
        with closing(sqlite3.connect(DB)) as db, db:
            db.execute("UPDATE memories SET expires=0 WHERE id=?",(self.mid,))
        self.assertEqual(self.owner.post(path).status_code,409)

    def test_reviewed_copies(self):
        duplicate=self.owner.post("/api/memory",json=self.data).json()["id"]
        path="/api/memory-tools/consolidate"
        self.assertEqual(self.owner.post(path,json={"ids":[self.mid]}).status_code,409)
        self.assertEqual(self.owner.post(path,json={"ids":[duplicate]}).json()["removed"],1)
        self.assertEqual(self.owner.get("/api/memory").json()["cards"][0]["id"],self.mid)

    def test_clear_style(self):
        self.owner.post("/api/intelligence/style",json=dict(consent=True,samples=["Thanks!","Hello!"])).raise_for_status()
        self.assertIn("learned",self.owner.get("/api/memory").json())
        self.owner.delete("/api/memory").raise_for_status()
        self.assertNotIn("learned",self.owner.get("/api/memory").json())

    def test_rate_limit(self):
        from app import digest
        bucket = digest("auth/testclient")
        with closing(sqlite3.connect(DB)) as db:
            before = db.execute("SELECT * FROM request_limits WHERE bucket=?", (bucket,)).fetchone()
            with db:
                db.execute("INSERT OR REPLACE INTO request_limits VALUES(?,30,unixepoch()+60)",(bucket,))
            try:
                with patch("app.hashlib.scrypt") as derive:
                    reply=self.owner.post("/api/auth/login",json={"name":"example","password":"local example"})
                    self.assertEqual(reply.status_code,429)
                    derive.assert_not_called()
            finally:
                with db:
                    db.execute("DELETE FROM request_limits WHERE bucket=?", (bucket,))
                    if before:
                        db.execute("INSERT INTO request_limits VALUES(?,?,?)",before)


class Storage(unittest.TestCase):
    def test_upgrade_backup_and_recovery(self):
        with tempfile.TemporaryDirectory() as root:
            old, backup, restored = [Path(root)/x for x in ("old.sqlite","backup.sqlite","restored.sqlite")]
            with closing(sqlite3.connect(old)) as db, db:
                db.executescript((storage.ROOT/"schema.sql").read_text())
                db.execute("INSERT INTO users VALUES('test',X'01',X'02')")
                db.execute("INSERT INTO sessions VALUES('old','test',9999999999)")
            storage.initialize(old)
            storage.initialize(old)
            with closing(sqlite3.connect(old)) as db, db:
                db.execute("""INSERT INTO memories(id,owner,kind,detail,expires)
                    VALUES('x','test','Skill','SQL',unixepoch()+600)""")
            storage.snapshot(old,backup)
            with self.assertRaises(FileExistsError):
                storage.snapshot(old,backup)
            storage.snapshot(backup,restored)
            storage.initialize(restored)
            with closing(sqlite3.connect(restored)) as db:
                self.assertEqual(db.execute("SELECT detail FROM memories").fetchone()[0],"SQL")
                self.assertEqual(db.execute("SELECT count(*) FROM sessions").fetchone()[0],0)
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0],len(storage.MIGRATIONS))
