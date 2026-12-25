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

    def test_scoped_filters(self):
        post=self.publish(self.host)
        def feed(client=self.peer,**filters):
            return client.get("/api/social",params=dict(scope=self.cid,**filters)).raise_for_status().json()
        params=dict(q="@host4 #ಮೈಸೂರು CITY",days=1,page=12)
        data=feed(**params)
        self.assertEqual((data["matched"],data["page"],data["posts"][0]["id"]),(1,0,post))
        self.assertFalse(feed(q="@host")["posts"])
        self.assertFalse(feed(self.other,**params)["trends"])
        self.assertFalse(feed(mode="attending")["posts"])
        self.peer.post(f"/api/social/{post}/rsvp",json="yes").raise_for_status()
        self.assertEqual(feed(mode="attending")["matched"],1)
        self.peer.post("/api/network/host4/follow").raise_for_status()
        self.assertEqual(feed(mode="following")["matched"],1)
        self.peer.post("/api/network/host4/unfollow").raise_for_status()
        self.assertFalse(feed(mode="following")["posts"])
        for bad in [dict(days=-1),dict(q="a"*101),dict(folder="x"*41),dict(page=20)]:
            self.assertEqual(self.peer.get("/api/social",params=bad).status_code,422)

    def test_author_diversity_and_trends(self):
        for i in range(3):
            self.publish(self.host)
        self.publish(self.peer)
        self.publish(self.peer)
        params=dict(scope=self.cid)
        data=self.host.get("/api/social",params=params).json()
        self.assertEqual(dict(data["trends"])["#city"],5)
        self.assertEqual([p["author"] for p in data["posts"][:2]],["peer4","host4"])
        self.assertEqual(self.host.get("/api/social",params=dict(params,mode="latest")).json()["posts"][1]["author"],"peer4")
