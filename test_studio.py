import base64
import io
import sqlite3
import time
import unittest
from unittest.mock import patch

from PIL import Image

import database
import studio
from test_app import account
from app import DB


def photo():
    buf=io.BytesIO()
    Image.new("RGB",(120,100),"orange").save(buf,"PNG")
    return dict(mime="image/png",data=base64.b64encode(buf.getvalue()).decode())


class Studio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.owner,cls.subject,cls.peer=map(account,["artist7","subject7","viewer7"])

    def setUp(self):
        self.cid=self.owner.post("/api/circles",json={"title":"Studio"}).raise_for_status().json()["id"]
        invite=next(c["invite"] for c in self.owner.get("/api/home").json()["circles"] if c["id"]==self.cid)
        self.subject.post("/api/join",json={"code":invite}).raise_for_status()
        self.invite=invite
        self.brief=dict(title="Meet",brief="Saturday",kind="Poster",alt="A sunrise",look="Sunset",circle=self.cid,rights=True)
        self.proof=dict(password="example only 321")

    def create(self,**fields):
        self.key=self.owner.post("/api/studio/brief",json=dict(self.brief,**fields)).raise_for_status().json()["id"]
        self.path="/api/studio/"+self.key
        self.asset=self.path+"/asset/0"

    def approve(self):
        self.subject.post(self.path+"/release",json=self.proof).raise_for_status()

    def render(self):
        self.owner.post(self.path+"/render").raise_for_status()

    def review(self,**opts):
        self.owner.post(self.path+"/review",json=dict({"approve":True},**opts)).raise_for_status()

    def due(self):
        with sqlite3.connect(DB) as db:
            db.execute("UPDATE studio_projects SET due=1 WHERE id=?",(self.key,))

    def tick(self):
        with database.connect(DB) as db:
            return studio.process(db)

    def test_private_carousel(self):
        self.create(kind="Carousel",brief="First\nSecond")
        self.assertEqual(self.owner.post(self.path+"/review",json={"approve":True}).status_code,409)
        self.render()
        self.assertEqual(self.subject.get(self.asset).status_code,404)
        self.assertEqual(self.subject.post(self.path+"/review",json={"approve":True}).status_code,404)
        self.review()
        self.assertEqual(self.peer.get(self.asset).status_code,404)
        self.assertTrue(self.subject.get(self.asset).content.startswith(b"\xff\xd8"))
        item=self.subject.get("/api/social?pid="+self.key).json()["posts"][0]
        self.assertEqual([a["slot"] for a in item["assets"]],[0,1])
        self.subject.post("/api/safety/block/artist7").raise_for_status()
        try:
            self.assertEqual(self.subject.get(self.asset).status_code,404)
        finally:
            self.subject.post("/api/safety/unblock/artist7").raise_for_status()

    def test_schedule(self):
        self.create()
        self.render()
        self.review(due=int(time.time())+900)
        self.review(approve=False)
        self.assertFalse(self.tick())
        self.assertFalse(self.subject.get("/api/social?pid="+self.key).json()["posts"])
        self.review(due=int(time.time())+900)
        self.due()
        self.assertTrue(self.tick())
        self.assertFalse(self.tick())
        self.assertEqual(self.subject.get(self.asset).status_code,200)

    def test_consent_revocation(self):
        self.create(subject="subject7",sources=[photo()])
        self.assertEqual(self.owner.post(self.path+"/render").status_code,404)
        self.assertEqual(self.owner.post(self.path+"/release",json=self.proof).status_code,404)
        self.assertEqual(self.subject.post(self.path+"/release",json={"password":"not the right one"}).status_code,403)
        self.approve()
        self.owner.post(self.path+"/render?queue=true").raise_for_status()
        self.subject.delete(self.path).raise_for_status()
        self.assertFalse(self.tick())
        self.assertEqual(self.owner.get(self.path+"/asset/-1").status_code,404)
        self.create(subject="subject7",sources=[photo()])
        self.approve()
        self.render()
        self.review(due=int(time.time())+900)
        self.due()
        self.subject.delete(self.path).raise_for_status()
        self.assertFalse(self.tick())
        self.assertEqual(self.owner.get(self.asset).status_code,404)

    def test_revoke_in_flight(self):
        self.create(subject="subject7",sources=[photo()])
        self.approve()
        def revoke(*_):
            self.subject.delete(self.path).raise_for_status()
            return [("image/jpeg",b"discard")]
        with patch("studio_render.render",side_effect=revoke):
            self.assertEqual(self.owner.post(self.path+"/render").status_code,404)
        self.assertEqual(self.owner.get(self.asset).status_code,404)

    def test_published_withdrawal(self):
        self.create(subject="subject7",sources=[photo()])
        self.approve()
        self.render()
        self.review()
        self.peer.post("/api/join",json={"code":self.invite}).raise_for_status()
        self.assertEqual(self.peer.get(self.asset).status_code,200)
        self.assertEqual(self.peer.get(self.path+"/asset/-1").status_code,404)
        self.subject.delete(self.path).raise_for_status()
        self.assertEqual(self.peer.get(self.asset).status_code,404)
        self.assertFalse(self.owner.get("/api/social?pid="+self.key).json()["posts"])

    def test_reel_and_edit(self):
        self.create(kind="Reel",brief="Meet\nExplore")
        self.render()
        self.review()
        clip=self.subject.get(self.asset).content
        self.assertEqual(clip[4:8],b"ftyp")
        part=self.subject.get(self.asset,headers={"Range":"bytes=4-7"})
        self.assertEqual((part.status_code,part.content),(206,b"ftyp"))
        self.assertEqual(self.subject.get(self.asset,headers={"Range":"bytes=99999999-"}).status_code,416)
        self.assertEqual(self.subject.get("/api/social?mode=reels").json()["posts"][0]["id"],self.key)
        self.create(kind="Reel",start_at=1,look="Mono",sources=[dict(mime="video/mp4",data=base64.b64encode(clip).decode())])
        self.render()
        self.assertNotEqual(self.owner.get(self.asset).content,clip)

    def test_budget_and_validation(self):
        for fields in (dict(rights=False),dict(kind="Carousel"),dict(clone=True),dict(start_at=10)):
            self.assertEqual(self.owner.post("/api/studio/brief",json=dict(self.brief,**fields)).status_code,422)
        self.create()
        with sqlite3.connect(DB) as db:
            db.executemany("INSERT INTO actions VALUES('artist7','Studio render',unixepoch())",[()]*20)
        try:
            self.assertEqual(self.owner.post(self.path+"/render").status_code,429)
        finally:
            with sqlite3.connect(DB) as db:
                db.execute("DELETE FROM actions WHERE owner='artist7' AND action='Studio render'")

    def test_model_stop(self):
        import os
        url="/api/privacy/models"
        self.addCleanup(self.owner.put,url,json={"disabled":False})
        with patch.dict(os.environ,TWIN_STUDIO_AI="1"):
            self.create(ai=True)
            self.owner.post(self.path+"/render?queue=true").raise_for_status()
            self.owner.put(url,json={"disabled":True}).raise_for_status()
            self.assertFalse(self.tick())
            self.assertEqual(self.owner.post(self.path+"/render").status_code,403)
            self.owner.put(url,json={"disabled":False}).raise_for_status()
            self.assertFalse(self.tick())
            def disable(*_):
                self.owner.put(url,json={"disabled":True}).raise_for_status()
                return [("image/jpeg",b"discard")]
            with patch("studio_render.render",side_effect=disable):
                self.assertEqual(self.owner.post(self.path+"/render").status_code,409)
            self.assertEqual(self.owner.get(self.asset).status_code,404)

    def test_ai_background(self):
        import os
        import json
        with patch.dict(os.environ,TWIN_STUDIO_AI="1"),patch("studio_render.httpx.stream") as model:
            response=model.return_value.__enter__.return_value
            response.iter_bytes.return_value=[json.dumps({"images":[photo()["data"]]}).encode()]
            self.create(ai=True)
            self.render()
            self.assertEqual(model.call_args.kwargs["json"]["prompt"],self.brief["brief"])
            self.review()
            item=self.subject.get("/api/social?pid="+self.key).json()["posts"][0]
            self.assertEqual(item["engine"],"AI")
            self.assertEqual(self.subject.get(self.asset).headers["content-type"],"image/jpeg")

    def test_expiring_video(self):
        self.create(kind="Reel",brief="Today\nOnly")
        self.render()
        scheduled=dict(approve=True,story=True,due=int(time.time())+300)
        self.owner.post(self.path+"/review",json=scheduled).raise_for_status()
        self.review(approve=False)
        self.review(story=True)
        item=self.subject.get("/api/social?mode=stories&scope="+self.cid).json()["posts"][0]
        self.assertEqual(item["expires"]-item["published"],86400)
        self.assertEqual(self.subject.get(self.asset,headers={"Range":"bytes=4-7"}).content,b"ftyp")
        with sqlite3.connect(DB) as db:
            db.execute("UPDATE moments SET expires=1 WHERE post=?",(self.key,))
        for client in (self.owner,self.subject):
            self.assertEqual(client.get(self.asset).status_code,404)
        self.assertFalse(self.owner.get("/api/social?pid="+self.key).json()["posts"])


class AdvancedStudio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from test_app import TestClient, app
        cls.owner=TestClient(app,headers={"X-Twin":"web"},client=("studio15",50015))
        cls.owner.post("/api/auth/register",json=dict(name="studio15",password="example only 321")).raise_for_status()
        cid=cls.owner.post("/api/circles",json={"title":"Editing"}).raise_for_status().json()["id"]
        cls.brief=dict(title="Garden",kind="Reel",look="Lagoon",circle=cid,brief="Morning\nEvening",rights=True,alt="Two landscapes")

    create=Studio.create
    render=Studio.render
    review=Studio.review
    tick=Studio.tick
    due=Studio.due

    def test_scene_draft(self):
        import os
        path="/api/studio/plan"
        idea="First light. Late afternoon. Night sky."
        result=self.owner.post(path,json={"idea":idea}).raise_for_status().json()
        self.assertEqual(result["lines"],["First light.","Late afternoon.","Night sky."])
        with patch.dict(os.environ,TWIN_MODEL="fixture"),patch("storyboard.httpx.post") as model:
            model.return_value.json.return_value={"response":'{"lines":["Sunrise","Sunset"]}'}
            draft=self.owner.post(path,json=dict(idea=idea,ai=True)).raise_for_status().json()
            self.assertEqual(draft["lines"],["Sunrise","Sunset"])
            model.return_value.json.return_value={"response":'{"lines":["Only one"]}'}
            self.assertEqual(self.owner.post(path,json=dict(idea=idea,ai=True)).status_code,502)
        self.assertFalse(any(p["title"]==idea for p in self.owner.get("/api/studio").json()["projects"]))

    def test_model_permissions(self):
        for change in (dict(generation="restyle",sources=[photo()]),
                       dict(generation="image",sources=[photo()]),
                       dict(generation="restyle",model_upload=True,sources=[photo()],subject="subject7"),
                       dict(generation="video_edit",model_upload=True,sources=[photo()]),
                       dict(brief="One\nTwo\nThree\nFour",pace=5),dict(motion="Other")):
            self.assertEqual(self.owner.post("/api/studio/brief",json=dict(self.brief,**change)).status_code,422)

    def test_model_scene_and_photo(self):
        import os,json
        with patch.dict(os.environ,TWIN_STUDIO_AI="1"),patch("studio_render.httpx.stream") as model:
            model.return_value.__enter__.return_value.iter_bytes.return_value=[json.dumps({"images":[photo()["data"]]}).encode()]
            self.create(kind="Carousel",generation="image")
            self.render()
            self.assertEqual([c.kwargs["json"]["prompt"] for c in model.call_args_list],["Morning","Evening"])
            self.create(kind="Poster",brief="Garden",instruction="Warm tones",generation="restyle",
                        model_upload=True,sources=[photo()])
            self.render()
            self.assertTrue(model.call_args.args[1].endswith("/img2img"))
            self.assertEqual(model.call_args.kwargs["json"]["prompt"],"Warm tones")
            self.assertIn("init_images",model.call_args.kwargs["json"])
            self.review()
            post=self.owner.get("/api/social?pid="+self.key).json()["posts"][0]
            self.assertNotIn("Warm tones",str(post))
            self.assertEqual(post["engine"],"AI")

    def test_motion_and_video_adapter(self):
        import os, imageio_ffmpeg, tempfile
        self.create(motion="Drift",pace=2)
        self.render()
        clip=self.owner.get(self.asset).raise_for_status().content
        with tempfile.NamedTemporaryFile(suffix=".mp4") as movie:
            movie.write(clip)
            movie.flush()
            count,duration=imageio_ffmpeg.count_frames_and_secs(movie.name)
            self.assertEqual(count,96)
            self.assertAlmostEqual(duration,4,delta=.1)
        with patch.dict(os.environ,TWIN_STUDIO_VIDEO="1"),patch("studio_render.httpx.stream") as model:
            model.return_value.__enter__.return_value.iter_bytes.return_value=[clip]
            self.create(generation="video",captions=True,pace=2)
            self.render()
            self.assertNotIn("source",model.call_args.kwargs["json"])
            self.assertEqual(model.call_args.kwargs["json"]["seconds"],4)
            self.assertEqual(self.owner.get(self.asset).content[4:8],b"ftyp")
            self.create(generation="video_edit",model_upload=True,captions=True,
                        sources=[dict(mime="video/mp4",data=base64.b64encode(clip).decode())])
            self.render()
            self.assertIn("source",model.call_args.kwargs["json"])
            model.return_value.__enter__.return_value.iter_bytes.return_value=[b"invalid"]
            self.create(generation="video")
            self.assertEqual(self.owner.post(self.path+"/render").status_code,422)
            self.assertEqual(self.owner.get(self.asset).status_code,404)

    def test_reschedule_story(self):
        self.create(kind="Poster",brief="One")
        self.render()
        due=int(time.time())+300
        self.review(story=True,due=due)
        self.review(story=True,previous_due=due,due=due+200)
        stale=dict(approve=True,previous_due=due,due=due+600)
        self.assertEqual(self.owner.post(self.path+"/review",json=stale).status_code,409)
        self.assertFalse(self.tick())
        self.due()
        self.assertTrue(self.tick())
        self.assertFalse(self.tick())
        item=self.owner.get("/api/social?pid="+self.key).json()["posts"][0]
        self.assertEqual((item["kind"],item["expires"]-item["published"]),("Story",86400))
