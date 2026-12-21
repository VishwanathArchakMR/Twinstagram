import sqlite3
import unittest

from test_app import account
from app import DB
from discovery import contains, normalize


class DiscoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reader, cls.writer, cls.other = map(account, ("reader", "writer", "other"))

    def setUp(self):
        self.reader.delete("/api/twin")
        self.circle = self.shared("Art")
        self.prefs = dict(seeking=["Kannada", "kannada", "ಕನ್ನಡ"], offering=["Python"], scope=self.circle)

    def shared(self, title):
        cid = self.writer.post("/api/circles", json={"title":title}).json()["id"]
        circles = self.writer.get("/api/home").json()["circles"]
        code = next(c["invite"] for c in circles if c["id"] == cid)
        self.reader.post("/api/join", json={"code":code})
        return cid

    def publish(self, author, kind, topic, cid=None, draft=False):
        data = dict(kind=kind, topic=topic, body="Test")
        pid = author.post(f"/api/circles/{cid or self.circle}/drafts", json=data).json()["id"]
        if not draft:
            author.post(f"/api/posts/{pid}/approve")
        return pid

    def view(self):
        return self.reader.get("/api/twin").json()

    def test_scope_and_visibility(self):
        self.assertIsNone(self.view()["profile"])
        self.assertEqual(self.other.put("/api/twin",json=self.prefs).status_code,404)
        self.reader.put("/api/twin",json=self.prefs)
        self.assertIsNone(self.writer.get("/api/twin").json()["profile"])
        self.publish(self.reader,"Offer","Kannada")
        self.publish(self.writer,"Offer","Kannada",draft=True)
        self.publish(self.writer,"Update","Kannada")
        self.publish(self.writer,"Request","Kannada")
        self.publish(self.writer,"Offer","Kannada",self.shared("Second"))
        self.assertFalse(self.view()["matches"])
        self.assertEqual(self.view()["profile"]["seeking"],["Kannada","ಕನ್ನಡ"])
        pid = self.publish(self.writer,"Request","PYTHON")
        self.assertEqual(self.view()["matches"][0]["id"], pid)
        self.assertEqual(self.other.post("/api/twin/hide/"+pid).status_code,404)
        self.reader.post("/api/posts/"+pid+"/connect")
        self.assertFalse(self.view()["matches"])

    def test_controls(self):
        self.reader.put("/api/twin",json=self.prefs)
        pid = self.publish(self.writer,"Offer","ಕನ್ನಡ")
        self.assertEqual(self.view()["matches"][0]["reasons"],["ಕನ್ನಡ"])
        self.reader.post("/api/twin/hide/"+pid)
        self.assertFalse(self.view()["matches"])
        self.reader.post("/api/twin/restore")
        self.assertTrue(self.view()["matches"])
        self.reader.post("/api/twin/pause")
        self.reader.put("/api/twin",json=self.prefs)
        self.assertFalse(self.view()["matches"])
        self.reader.post("/api/twin/resume")
        self.assertTrue(self.view()["matches"])
        with sqlite3.connect(DB) as db:
            db.execute("UPDATE twin_preferences SET expires=1 WHERE owner='reader'")
        self.assertFalse(self.view()["matches"])
        self.reader.put("/api/twin",json=self.prefs)
        self.reader.post("/api/twin/hide/"+pid)
        self.reader.delete("/api/twin")
        self.assertEqual(self.view(),{"profile":None,"matches":[],"hidden":0})

    def test_ranking(self):
        self.reader.put("/api/twin",json=self.prefs)
        self.publish(self.writer,"Offer","Kannada")
        self.publish(self.writer,"Offer","Kannada review")
        self.assertEqual([m["topic"] for m in self.view()["matches"]],["Kannada"])

    def test_all_circles_and_restricted_posts(self):
        private = self.writer.post("/api/circles", json={"title":"Hidden"}).json()["id"]
        self.publish(self.writer,"Offer","Rust",private)
        self.reader.put("/api/twin",json=dict(seeking=["Rust"],offering=[]))
        self.assertFalse(self.view()["matches"])
        second = self.shared("Another")
        pid = self.publish(self.writer,"Offer","Rust",second)
        self.assertEqual(self.view()["matches"][0]["id"],pid)
        self.writer.delete("/api/posts/"+pid)
        self.assertFalse(self.view()["matches"])

    def test_boundaries(self):
        self.assertFalse(contains("email","ai"))
        self.assertFalse(contains("c++","c"))
        self.assertTrue(contains(normalize("Try C++!"),"c++"))
        self.assertTrue(contains("हिंदी में","हिंदी"))
        self.assertEqual(self.reader.put("/api/twin",json=dict(seeking=[],offering=[])).status_code,422)

    def badge(self):
        return self.reader.get("/api/home").json()["unread"]

    def test_offline_alerts(self):
        self.reader.put("/api/twin",json=self.prefs)
        self.publish(self.writer,"Offer","Kannada")
        self.assertEqual(self.badge(),0)
        self.reader.post("/api/twin/watch")
        self.publish(self.writer,"Offer","Kannada",draft=True)
        self.publish(self.writer,"Request","Kannada")
        self.publish(self.writer,"Offer","Kannada",self.shared("Elsewhere"))
        self.publish(self.reader,"Offer","Kannada")
        self.assertEqual(self.badge(),0)
        pid = self.publish(self.writer,"Offer","ಕನ್ನಡ")
        self.writer.post(f"/api/posts/{pid}/approve")
        self.other.post("/api/twin/seen/"+pid)
        self.assertEqual(self.badge(),1)
        self.assertEqual(self.view()["alerts"][0]["reasons"],["ಕನ್ನಡ"])
        self.reader.post("/api/twin/seen/"+pid)
        self.writer.post(f"/api/posts/{pid}/approve")
        self.assertEqual(self.badge(),0)
        self.publish(self.writer,"Request","Python")
        self.assertEqual(self.badge(),1)
        self.reader.post("/api/twin/stop")
        self.assertEqual(self.badge(),0)
        self.reader.post("/api/twin/watch")
        self.assertEqual(self.badge(),0)

    def test_alert_controls(self):
        self.reader.put("/api/twin",json=self.prefs)
        self.reader.post("/api/twin/watch")
        self.reader.post("/api/twin/pause")
        self.publish(self.writer,"Offer","Kannada")
        self.reader.post("/api/twin/resume")
        self.assertEqual(self.badge(),0)
        pid=self.publish(self.writer,"Offer","Kannada")
        self.reader.post("/api/twin/hide/"+pid)
        self.assertEqual(self.badge(),0)
        pid=self.publish(self.writer,"Offer","Kannada")
        self.reader.post("/api/posts/"+pid+"/connect")
        self.assertEqual(self.badge(),0)
        pid=self.publish(self.writer,"Offer","Kannada")
        self.writer.delete("/api/posts/"+pid)
        self.assertEqual(self.badge(),0)
        self.publish(self.writer,"Offer","Kannada")
        self.assertEqual(self.badge(),1)
        with sqlite3.connect(DB) as db:
            db.execute("UPDATE twin_preferences SET expires=1 WHERE owner='reader'")
        self.assertEqual(self.badge(),0)
        self.reader.put("/api/twin",json=self.prefs)
        self.assertEqual(self.badge(),0)
        self.reader.delete("/api/twin")
        self.reader.put("/api/twin",json=self.prefs)
        self.assertFalse(self.view()["profile"]["watching"])
