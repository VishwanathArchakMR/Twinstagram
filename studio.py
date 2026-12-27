"""Immutable creative briefs, subject releases and transactional publishing."""
import base64
import os
import secrets
import time
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

import media
import scanning
import studio_render
from trust import audit, ensure, rows, require_allowed


class Form(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)


class Source(Form):
    mime: Literal["image/png","image/jpeg","video/mp4","video/webm"]
    data: str = Field(min_length=1,max_length=2796204)


class Brief(Form):
    circle: str = Field(min_length=1,max_length=64)
    title: str = Field(min_length=1,max_length=42)
    brief: str = Field(min_length=1,max_length=800)
    alt: str = Field(min_length=1,max_length=400)
    kind: Literal["Poster","Carousel","Reel"]
    look: Literal["Lagoon","Sunset","Indigo","Mono"]
    start_at: int = Field(default=0,ge=0,le=120)
    subject: str|None = Field(default=None,pattern=r"^[a-z0-9_]{3,24}$")
    rights: StrictBool
    ai: StrictBool=False
    generation: Literal["standard","image","restyle","video","video_edit"]="standard"
    model_upload: StrictBool=False
    instruction: str=Field(default="",max_length=320,pattern=r"^[^\x00]*$")
    pace: int=Field(default=3,strict=True,ge=2,le=5)
    motion: Literal["Still","Zoom","Drift"]="Still"
    captions: StrictBool=False
    synthetic: StrictBool=False
    sources: list[Source] = Field(default_factory=list,max_length=5)

    @model_validator(mode="after")
    def validate_brief(self):
        lines=[s for s in self.brief.splitlines() if s.strip()]
        video=any(s.mime.startswith("video/") for s in self.sources)
        if not self.rights or not lines or len(lines)>5 or any(len(s)>160 for s in lines):
            raise ValueError("Confirm rights and use 1–5 lines of up to 160 characters")
        if self.kind=="Poster" and max(len(lines),len(self.sources))>1:
            raise ValueError("One line and at most one photo per poster")
        if self.kind=="Carousel" and max(len(lines),len(self.sources))<2:
            raise ValueError("Use at least two captions or photos")
        if video and (len(self.sources)!=1 or self.kind!="Reel"):
            raise ValueError("Use a single video for a reel")
        if self.start_at and not video:
            raise ValueError("Trim applies to clips only")
        if self.ai:
            if self.generation!="standard":
                raise ValueError("Choose one model")
            self.generation="image"
        if self.instruction and self.generation=="standard":
            raise ValueError("Choose an AI model to use a visual instruction")
        if self.generation in ("restyle","video_edit"):
            if not self.model_upload or self.subject or len(self.sources)!=1 or video!=(self.generation=="video_edit"):
                raise ValueError("Model editing requires one matching source, no depicted members and explicit consent")
        elif self.model_upload or (self.generation!="standard" and self.sources):
            raise ValueError("Text generation does not accept uploads")
        if self.generation=="video" and self.kind!="Reel":
            raise ValueError("Video generation requires a reel")
        if self.generation=="video_edit" and self.start_at:
            raise ValueError("Trim before uploading for model editing")
        if self.kind!="Reel" and (self.captions or self.motion!="Still" or self.pace!=3):
            raise ValueError("Timing and motion apply to reels")
        if self.kind=="Reel" and max(len(lines),len(self.sources))*self.pace>15:
            raise ValueError("Use at most 15 seconds of captions")
        if self.motion!="Still" and (video or self.generation=="video"):
            raise ValueError("Motion applies to still scenes")
        if self.subject and not self.sources:
            raise ValueError("Subject releases require source media")
        if sum(len(s.data) for s in self.sources)>2796220:
            raise ValueError("2 MiB total upload limit")
        return self


class Review(Form):
    story: StrictBool=False
    approve: StrictBool
    due: int|None=None
    previous_due: int|None=None


def permitted(db,p):
    if not db.execute("SELECT 1 FROM members WHERE circle=? AND name=?",(p["circle"],p["owner"])).fetchone():
        return False
    if not p["subject"]:
        return True
    return bool(p["approved"] and db.execute("""SELECT 1 FROM members WHERE circle=? AND name=?
        AND NOT EXISTS(SELECT 1 FROM excluded WHERE owner=? AND target=?)""",
        (p["circle"],p["subject"],p["owner"],p["subject"])).fetchone())


def store(db,project,slot,mime,raw):
    db.execute("INSERT INTO studio_assets VALUES(?,?,?,?)",
               (project,slot,mime,base64.b64encode(raw).decode("ascii")))


def create(db,user,data):
    if data.generation!="standard":
        require_allowed(db,user,"models")
    if data.generation in ("image","restyle"):
        ensure(studio_render.ai_enabled(),503)
    if data.generation in ("video","video_edit"):
        ensure(studio_render.video_enabled(),503)
    key=secrets.token_urlsafe(18)
    sources=[]
    total=0
    for source in data.sources:
        try:
            raw=base64.b64decode(source.data,validate=True)
        except ValueError:
            raise HTTPException(422,"Invalid file encoding")
        total+=len(raw)
        ensure(0<len(raw) and total<=2097152,413)
        if source.mime.startswith("image/"):
            raw=media.clean_image(raw,source.mime)
            ensure(len(raw)<=3000000,413)
            sources.append(("image/jpeg",raw))
        else:
            ensure(raw[4:8]==b"ftyp" if source.mime=="video/mp4" else raw.startswith(b"\x1aE\xdf\xa3"),422)
            scanning.check(raw)
            sources.append((source.mime,raw))
    engine="AI" if data.generation!="standard" else "Synthetic" if data.synthetic or not sources else "Edited"
    with db:
        db.execute("BEGIN IMMEDIATE")
        ensure(db.execute("SELECT 1 FROM members WHERE circle=? AND name=?",(data.circle,user)).fetchone())
        if data.subject:
            ensure(db.execute("""SELECT 1 FROM members WHERE circle=? AND name=?
                AND NOT EXISTS(SELECT 1 FROM excluded WHERE owner=? AND target=?)""",
                (data.circle,data.subject,user,data.subject)).fetchone())
        ensure(db.execute("SELECT count(*) FROM studio_projects WHERE owner=?",(user,)).fetchone()[0]<30,429)
        ensure(db.execute("SELECT count(*) FROM actions WHERE owner=? AND action='Studio brief' AND created>unixepoch()-3600",
                          (user,)).fetchone()[0]<15,429)
        db.execute("""INSERT INTO studio_projects(id,owner,circle,subject,title,brief,alt,kind,look,start_at,
            source_type,engine,state,created,generation,pace,motion,captions,instruction) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,unixepoch(),?,?,?,?,?)""",
            (key,user,data.circle,data.subject,data.title,data.brief,data.alt,data.kind,data.look,data.start_at,
             sources[0][0] if sources else "",engine,"waiting" if data.subject else "draft",data.generation,data.pace,data.motion,int(data.captions),data.instruction))
        for index,(mime,raw) in enumerate(sources,1):
            store(db,key,-index,mime,raw)
        audit(db,user,"Studio brief")
    return {"id":key}


def listing(db,user):
    data=rows(db,"""SELECT p.*,c.title AS audience FROM studio_projects p JOIN circles c ON c.id=p.circle
        WHERE (p.owner=? OR p.subject=?) AND NOT EXISTS
        (SELECT 1 FROM moments WHERE post=p.post AND expires<=unixepoch()) ORDER BY p.created DESC,p.id""",user,user)
    for p in data:
        p["assets"]=rows(db,"SELECT slot,mime FROM studio_assets WHERE project=? ORDER BY slot",p["id"])
    return dict(projects=data,ai=studio_render.ai_enabled(),video=studio_render.video_enabled(),planner=bool(os.getenv("TWIN_MODEL")))


def lookup(db,key):
    p=db.execute("SELECT * FROM studio_projects WHERE id=?",(key,)).fetchone()
    ensure(p)
    return dict(p)


def release(db,user,key):
    p=lookup(db,key)
    ensure(p["subject"]==user and p["state"]=="waiting")
    p["approved"]=1
    ensure(permitted(db,p))
    db.execute("UPDATE studio_projects SET approved=unixepoch(),state='draft' WHERE id=?",(key,))
    audit(db,user,"Studio release "+key)
    return {}


def remove(db,p):
    if p["post"]:
        db.execute("DELETE FROM posts WHERE id=?",(p["post"],))
    db.execute("DELETE FROM studio_projects WHERE id=?",(p["id"],))


def withdraw(db,user,key):
    with db:
        db.execute("BEGIN IMMEDIATE")
        p=lookup(db,key)
        ensure(user in (p["owner"],p["subject"]))
        remove(db,p)
        audit(db,user,"Withdrew studio project "+key)
    return {}


def begin(db,user,key,queue=False):
    with db:
        db.execute("BEGIN IMMEDIATE")
        p=lookup(db,key)
        ensure(p["owner"]==user and permitted(db,p))
        ensure(p["state"] in ("draft","failed","queued"),409)
        if p["generation"]!="standard":
            require_allowed(db,user,"models")
        if queue:
            db.execute("UPDATE studio_projects SET state='queued' WHERE id=?",(key,))
            return None
        used=db.execute("""SELECT count(*) FROM actions WHERE owner=? AND action='Studio render'
            AND created>unixepoch()-86400""",(user,)).fetchone()[0]
        if used>=20:
            if p["state"]=="queued":
                db.execute("UPDATE studio_projects SET state='failed' WHERE id=?",(key,))
                return None
            raise HTTPException(429,"Daily render limit reached")
        audit(db,user,"Studio render")
        p["render_token"]=secrets.token_urlsafe(16)
        db.execute("UPDATE studio_projects SET state='rendering',started=unixepoch(),render_token=? WHERE id=?",(p["render_token"],key))
        sources=[base64.b64decode(r[0]) for r in db.execute(
            "SELECT payload FROM studio_assets WHERE project=? AND slot<0 ORDER BY slot DESC",(key,))]
        return p,sources


def render(db,user,key,queue=False):
    job=begin(db,user,key,queue)
    if not job:
        return {}
    try:
        outputs=studio_render.render(*job)
    except Exception:
        with db:
            db.execute("UPDATE studio_projects SET state='failed' WHERE id=? AND state='rendering' AND render_token=?",(key,job[0]["render_token"]))
        raise HTTPException(422,"Render failed. Check your source, trim point or local model.")
    with db:
        db.execute("BEGIN IMMEDIATE")
        p=lookup(db,key)
        ensure(p["state"]=="rendering" and p["render_token"]==job[0]["render_token"] and permitted(db,p),409)
        for index,(mime,raw) in enumerate(outputs):
            store(db,key,index,mime,raw)
        db.execute("UPDATE studio_projects SET state='ready' WHERE id=?",(key,))
    return {}


def publish(db,p,story=False):
    ensure(permitted(db,p),409)
    ensure(db.execute("SELECT count(*) FROM posts WHERE author=? AND published>unixepoch()-60",
                      (p["owner"],)).fetchone()[0]<30,429)
    db.execute("""INSERT INTO posts(id,circle,author,kind,topic,body,engine,published)
        VALUES(?,?,?,?,?,?,?,unixepoch())""",
        (p["id"],p["circle"],p["owner"],"Story" if story else p["kind"],p["title"],p["brief"],p["engine"]))
    if story:
        db.execute("INSERT INTO moments SELECT id,NULL,published+86400 FROM posts WHERE id=?",(p["id"],))
    db.execute("UPDATE studio_projects SET state='published',post=id,due=NULL,story=? WHERE id=?",(int(story),p["id"],))
    audit(db,p["owner"],"Published studio project "+p["id"])


def review(db,user,key,data):
    with db:
        db.execute("BEGIN IMMEDIATE")
        p=lookup(db,key)
        ensure(p["owner"]==user)
        ensure(data.approve or (not data.story and data.due is None),422)
        if data.previous_due is not None:
            ensure(p["state"]=="scheduled" and p["due"]==data.previous_due,409)
        if not data.approve:
            ensure(p["state"]=="scheduled",409)
            db.execute("UPDATE studio_projects SET state='ready',due=NULL,story=0 WHERE id=?",(key,))
            audit(db,user,"Cancelled studio schedule "+key)
        else:
            changing=data.previous_due is not None
            ensure((changing or p["state"]=="ready") and permitted(db,p),409)
            ensure(not changing or data.due is not None,422)
            if data.due is None:
                publish(db,p,data.story)
            else:
                ensure(time.time()<data.due<=time.time()+2592000,422)
                db.execute("UPDATE studio_projects SET state='scheduled',due=?,story=? WHERE id=?",(data.due,int(data.story),key))
                audit(db,user,"Scheduled studio project "+key)
    return {}


def process(db):
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("UPDATE studio_projects SET state='failed' WHERE state='rendering' AND started<unixepoch()-420")
        due=db.execute("SELECT * FROM studio_projects WHERE state='scheduled' AND due<=unixepoch() ORDER BY due LIMIT 1").fetchone()
        if due:
            if permitted(db,due):
                try:
                    publish(db,due,bool(due["story"]))
                except HTTPException as exc:
                    if exc.status_code!=429:
                        raise
                    db.execute("UPDATE studio_projects SET due=unixepoch()+60 WHERE id=?",(due["id"],))
            else:
                remove(db,due)
            return True
        job=db.execute("SELECT id,owner FROM studio_projects WHERE state='queued' ORDER BY created LIMIT 1").fetchone()
    if job:
        try:
            render(db,job["owner"],job["id"])
        except HTTPException:
            pass
        return True
    return False


def asset(db,user,key,slot):
    db.execute("BEGIN")
    p=lookup(db,key)
    if p["post"]:
        ensure(not db.execute("SELECT 1 FROM moments WHERE post=? AND expires<=unixepoch()",(p["post"],)).fetchone())
    if user not in (p["owner"],p["subject"]):
        ensure(slot>=0 and p["state"]=="published" and permitted(db,p))
        ensure(db.execute("""SELECT 1 FROM visible_posts p JOIN members m ON p.circle=m.circle
            WHERE p.id=? AND m.name=? AND NOT EXISTS(SELECT 1 FROM excluded WHERE owner=? AND target=p.author)""",
            (key,user,user)).fetchone())
    record=db.execute("SELECT mime,payload FROM studio_assets WHERE project=? AND slot=?",(key,slot)).fetchone()
    ensure(record)
    return record["mime"],base64.b64decode(record["payload"])
