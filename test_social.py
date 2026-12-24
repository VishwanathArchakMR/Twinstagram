import sqlite3
import time
import unittest

from test_app import account
from app import DB


class Social(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host, cls.peer, cls.other = map(account, ["host4","peer4","other4"])

    def setUp(self):
        self.cid = self.host.post("/api/circles",json={"title":"Studio"}).json()["id"]
        code = next(c["invite"] for c in self.host.get("/api/home").json()["circles"] if c["id"]==self.cid)
        self.assertTrue(self.peer.post("/api/join",json={"code":code}).is_success)

    def publish(self, client, kind="Event"):
        result=client.post("/api/moments/"+self.cid,json=dict(kind=kind,title="Meet",body="#ಮೈಸೂರು #City!",
                         starts=int(time.time())+1800 if kind=="Event" else None))
        self.assertEqual(result.status_code,200,result.text)
        return result.json()["id"]

    def test_audience(self):
        pid=self.publish(self.host)
        path="/api/social/"+pid
        for action,value in (("save","weekend"),("comment","Hello"),("react","Support"),("rsvp","yes")):
            self.assertEqual(self.other.post(path+"/"+action,json=value).status_code,404)
            self.assertTrue(self.peer.post(path+"/"+action,json=value).is_success)
        self.assertFalse(self.other.get("/api/social?pid="+pid).json()["posts"])
        item=self.peer.get("/api/social?mode=saved&folder=weekend").json()["posts"][0]
        self.assertEqual((item["id"],item["total"],item["counts"],item["comments"][0]["body"]),(pid,1,{"Support":1},"Hello"))
        self.assertTrue(self.host.delete(f"/api/circles/{self.cid}/members/peer4").is_success)
        self.assertFalse(self.peer.get("/api/social?pid="+pid).json()["posts"])
        self.assertFalse(self.host.get("/api/social?pid="+pid).json()["posts"][0]["comments"])

    def test_expiration(self):
        pid=self.publish(self.host,"Story")
        self.assertEqual(self.peer.post("/api/social/"+pid+"/save",json="later").status_code,422)
        item=self.peer.get("/api/social?pid="+pid).json()["posts"][0]
        self.assertEqual(item["expires"]-item["published"],86400)
        with sqlite3.connect(DB) as db:
            db.execute("UPDATE moments SET expires=0 WHERE post=?",(pid,))
        self.assertEqual(self.peer.post("/api/social/"+pid+"/comment",json="late").status_code,404)
        self.assertFalse(self.peer.get("/api/social?pid="+pid).json()["posts"])

    def test_graph(self):
        self.peer.put("/api/profile",json={"display":"Artist"})
        for action in ("follow","request"):
            self.assertTrue(self.host.post("/api/network/peer4/"+action).is_success)
        self.assertEqual(self.host.post("/api/network/peer4/accept").status_code,409)
        self.assertTrue(self.peer.post("/api/network/host4/accept").is_success)
        first=self.publish(self.peer)
        second=self.publish(self.host)
        data=self.host.get("/api/social",params={"q":"#ಮೈಸೂರು"}).json()
        self.assertGreaterEqual(dict(data["trends"])["#city"],2)
        self.assertEqual(data["posts"][0]["display"],"Artist")
        self.assertEqual(data["posts"][0]["id"],first)
        self.assertEqual(self.host.get("/api/social?mode=latest").json()["posts"][0]["id"],second)
        self.host.post("/api/safety/block/peer4")
        self.assertFalse(self.host.get("/api/social?pid="+first).json()["posts"])
        self.assertEqual(self.peer.post("/api/network/host4/follow").status_code,404)
        self.host.post("/api/safety/unblock/peer4")
