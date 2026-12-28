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

    def test_discussion_pages(self):
        pid=self.publish(self.host)
        with sqlite3.connect(DB) as db:
            db.executemany("INSERT INTO comments VALUES(?,?,?,?,unixepoch())",
                [(pid+str(i),pid,"peer4","Comment "+str(i)) for i in range(47)])
        url=f"/api/social/{pid}/comments"
        preview=self.host.get("/api/social",params={"pid":pid}).json()["posts"][0]
        self.assertEqual(preview["comment_count"],47)
        comments=preview["comments"]
        self.assertEqual(len(comments),20)
        for expected in (True,False):
            last=comments[-1]
            params=dict(before=last["created"],anchor=last["id"])
            page=self.host.get(url,params=params).raise_for_status().json()
            self.assertEqual(page["more"],expected)
            comments.extend(page["items"])
        self.assertEqual(len({c["id"] for c in comments}),47)
        self.assertEqual(self.other.get(url,params=params).status_code,404)
        with sqlite3.connect(DB) as db:
            db.execute("INSERT INTO blocks VALUES('host4','peer4')")
        try:
            self.assertFalse(self.host.get(url,params=params).json()["items"])
        finally:
            with sqlite3.connect(DB) as db:
                db.execute("DELETE FROM blocks WHERE owner='host4' AND target='peer4'")
        self.host.delete(f"/api/circles/{self.cid}/members/peer4").raise_for_status()
        self.assertEqual(self.peer.get(url,params=params).status_code,404)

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


class Community(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host,cls.peer,cls.other=map(account,["maker13","fan13","reader13"])

    def setUp(self):
        self.cid=self.host.post("/api/circles",json={"title":"Gallery"}).raise_for_status().json()["id"]
        self.code=next(c["invite"] for c in self.host.get("/api/home").json()["circles"] if c["id"]==self.cid)
        self.peer.post("/api/join",json={"code":self.code}).raise_for_status()

    publish=Social.publish

    def test_circle_access_and_attribution(self):
        path=f"/api/circles/{self.cid}/settings"
        rules=dict(guidelines="Credit artists",locked=True)
        self.assertEqual(self.peer.put(path,json=rules).status_code,403)
        self.host.put(path,json=rules).raise_for_status()
        self.assertFalse(self.other.post("/api/join",json={"code":self.code}).is_success)
        self.host.put(path,json=dict(rules,locked=False)).raise_for_status()
        self.other.post("/api/join",json={"code":self.code}).raise_for_status()
        pid=self.publish(self.host)
        action=f"/api/feed/{pid}/"
        self.assertEqual(self.peer.post(action+"pin").status_code,403)
        self.host.post(action+"pin").raise_for_status()
        self.peer.post(action+"repost").raise_for_status()
        path="/api/social?mode=reposts&scope="+self.cid
        post=self.other.get(path).json()["posts"][0]
        self.assertTrue(post["pinned"])
        self.assertEqual(post["shared_by"],"fan13")
        self.assertEqual(self.host.get("/api/creator/analytics").json()[0]["reposts"],1)
        self.assertFalse(self.other.get("/api/creator/analytics").json())
        self.peer.post(action+"undo").raise_for_status()
        self.assertFalse(self.other.get(path).json()["posts"])
        self.peer.post(action+"repost").raise_for_status()
        self.host.delete(f"/api/circles/{self.cid}/members/fan13").raise_for_status()
        self.assertFalse(self.other.get(path).json()["posts"])
        self.assertEqual(self.peer.post(action+"repost").status_code,404)

    def test_member_updates_are_separate(self):
        listing=dict(headline="Artist",bio="Watercolor",listed=True)
        note=dict(body="Class #ink",publish=True)
        self.assertEqual(self.host.post("/api/explore",json=note).status_code,403)
        self.host.put("/api/directory",json=listing).raise_for_status()
        self.publish(self.host)
        self.assertEqual(self.host.post("/api/explore",json=dict(note,publish=False)).status_code,403)
        key=self.host.post("/api/explore",json=note).raise_for_status().json()["id"]
        self.assertFalse(self.other.get("/api/explore?q=City").json()["items"])
        path="/api/explore?q=ink"
        self.assertEqual(self.other.get(path).json()["items"][0]["id"],key)
        self.assertFalse(self.other.delete("/api/explore/"+key).is_success)
        self.other.post("/api/safety/block/maker13").raise_for_status()
        self.assertFalse(self.other.get(path).json()["items"])
        self.other.post("/api/safety/unblock/maker13").raise_for_status()
        self.host.put("/api/directory",json=dict(listing,listed=False)).raise_for_status()
        self.host.put("/api/directory",json=listing).raise_for_status()
        self.assertFalse(self.other.get(path).json()["items"])

    def test_preferences(self):
        pid=self.publish(self.host,"Story")
        self.assertEqual(self.peer.post(f"/api/feed/{pid}/repost").status_code,422)
        path="/api/social?mode=stories&scope="+self.cid
        prefs="/api/feed/preferences"
        self.peer.put(prefs,json=dict(interests=["City"],muted=[])).raise_for_status()
        self.assertEqual(self.peer.get(path).json()["posts"][0]["interests"],["#city"])
        self.assertEqual(self.peer.put(prefs,json=dict(interests=["City"],muted=["#city"])).status_code,422)
        self.peer.put(prefs,json=dict(interests=[],muted=["city"])).raise_for_status()
        self.assertFalse(self.peer.get(path).json()["posts"])
        self.assertTrue(self.peer.get("/api/social?pid="+pid).json()["posts"])
        self.peer.put(prefs,json=dict(interests=[],muted=[])).raise_for_status()

    def test_search_across_tied_timestamps(self):
        with sqlite3.connect(DB) as db:
            db.executemany("""INSERT INTO posts(id,circle,author,kind,topic,body,engine,published)
                VALUES(?,?,'maker13','Offer',?,'Body','Local',1234567890)""",
                [(f"item{i}",self.cid,"needle" if i==0 else "hay") for i in range(305)])
        params=dict(scope=self.cid,mode="latest",q="needle")
        first=self.peer.get("/api/social",params=params).json()
        self.assertFalse(first["posts"])
        second=self.peer.get("/api/social",params=dict(params,**first["cursor"])).json()
        self.assertEqual([p["id"] for p in second["posts"]],["item0"])
        self.assertIsNone(second["cursor"])

    def test_creator_profile_and_rank(self):
        self.host.put("/api/profile",json=dict(display="Maker",bio="Ink",focus="Visual art",accent="Plum")).raise_for_status()
        profile=next(p for p in self.peer.get("/api/social").json()["people"] if p["name"]=="maker13")
        self.assertEqual((profile["focus"],profile["accent"]),("Visual art","Plum"))
        first=self.publish(self.host)
        newest=self.host.post("/api/moments/"+self.cid,json=dict(kind="Story",title="Work",body="Open studio")).raise_for_status().json()["id"]
        params=dict(scope=self.cid)
        self.peer.put("/api/feed/preferences",json=dict(interests=["city"],muted=[])).raise_for_status()
        self.assertEqual(self.peer.get("/api/social",params=params).json()["posts"][0]["id"],first)
        self.assertEqual(self.peer.get("/api/social",params=dict(params,mode="latest")).json()["posts"][0]["id"],newest)
        self.peer.put("/api/feed/preferences",json=dict(interests=[],muted=[])).raise_for_status()

    def test_member_update_cursor(self):
        self.peer.put("/api/directory",json=dict(headline="Sketchbook",bio="Art",listed=True)).raise_for_status()
        with sqlite3.connect(DB) as db:
            db.executemany("INSERT INTO public_notes VALUES(?,'fan13','gallery13',1234567890)",
                           [(f"key{i}",) for i in range(33)])
        path="/api/explore?q=gallery13"
        first=self.other.get(path).json()
        second=self.other.get(path,params=dict(q="gallery13",**first["cursor"])).json()
        self.assertEqual(len(first["items"]),30)
        self.assertEqual(len(second["items"]),3)
        self.assertEqual(len({n["id"] for n in first["items"]+second["items"]}),33)
        self.assertIsNone(second["cursor"])
