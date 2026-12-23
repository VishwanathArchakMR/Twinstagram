"""Twinstagram same-origin API and web client."""
import hashlib
import os
import secrets
import sqlite3

from pathlib import Path
from typing import Annotated, Literal

import discovery
import memory
import media
import database as backend
import runtime
import worker
import time
import json
import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from starlette.middleware.trustedhost import TrustedHostMiddleware

ROOT = Path(__file__).parent
DB = os.getenv("TWIN_DB", "twinstagram.sqlite")
app = FastAPI(docs_url=None if runtime.PRODUCTION else "/docs", redoc_url=None if runtime.PRODUCTION else "/redoc")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=runtime.HOSTS)
backend.initialize(DB)


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method not in {"GET", "HEAD"}:
        if request.headers.get("x-twin") != "web" or request.headers.get("origin", str(request.base_url).rstrip("/")) != str(request.base_url).rstrip("/"):
            return Response(status_code=403)
    started = time.monotonic()
    response = await call_next(request)
    if runtime.PRODUCTION:
        print(json.dumps({"event":"request","route":getattr(request.scope.get("route"),"path","static"),
                          "status":response.status_code,"ms":round(1000*(time.monotonic()-started))}),flush=True)
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def database():
    with backend.connect(DB) as db:
        yield db


@app.get("/healthz")
def health():
    with backend.connect(DB) as db:
        db.execute("SELECT 1").fetchone()
    if runtime.SHARED:
        runtime.cache().ping()
    return {"ready":True}


Db = Annotated[sqlite3.Connection, Depends(database)]


def key():
    return secrets.token_urlsafe(18)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def require(row):
    if not row:
        raise HTTPException(404, "Unavailable or expired")
    return row


def identity(request: Request, db: Db):
    token = digest(request.cookies.get("sid", ""))
    if runtime.SHARED:
        name = runtime.cache().get(runtime.session(token))
        if not name:
            raise HTTPException(401, "Please sign in")
        runtime.limit("api/"+name,240)
        return name
    row = db.execute("SELECT name FROM sessions WHERE token=? AND expires>unixepoch()", (token,)).fetchone()
    if not row:
        raise HTTPException(401, "Please sign in")
    return row["name"]


User = Annotated[str, Depends(identity)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=42)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1200)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(Input):
    name: str = Field(pattern=r"^[a-z0-9_]{3,24}$")
    password: str = Field(min_length=12, max_length=128)


@app.post("/api/auth/{action}")
def auth(request: Request, action: Literal["register", "login"], data: Credentials, response: Response, db: Db):
    # Bound expensive password derivations across clients on the local server.
    address = request.client.host if request.client else "unknown"
    bucket = digest("auth/" + address)
    if runtime.SHARED:
        runtime.limit(bucket,30)
    else:
        with db:
            db.execute("DELETE FROM request_limits WHERE expires<=unixepoch()")
            db.execute("""INSERT INTO request_limits VALUES(?,1,unixepoch()+60)
                ON CONFLICT(bucket) DO UPDATE SET attempts=request_limits.attempts+1""", (bucket,))
            attempts, remaining = db.execute(
                "SELECT attempts,expires-unixepoch() FROM request_limits WHERE bucket=?", (bucket,)
            ).fetchone()
        if attempts > 30:
            raise HTTPException(429,"Too many sign-in attempts. Try again shortly.",
                                headers={"Retry-After":str(max(1,remaining))})
    row = db.execute("SELECT * FROM users WHERE name=?", (data.name,)).fetchone()
    salt = row["salt"] if row else secrets.token_bytes(16)
    hashed = hashlib.scrypt(data.password.encode(), salt=salt, n=2**17, r=8, p=1, maxmem=256*1024**2)
    token = key()
    with db:
        if action == "register":
            try:
                db.execute("INSERT INTO users VALUES(?,?,?)", (data.name, salt, hashed))
            except sqlite3.IntegrityError:
                raise HTTPException(409, "Handle already taken")
        elif not row or not secrets.compare_digest(hashed, row["digest"]):
            raise HTTPException(401, "Check your handle and password")
        if not runtime.SHARED:
            db.execute("DELETE FROM sessions WHERE expires<=unixepoch()")
            db.execute("INSERT INTO sessions VALUES(?,?,unixepoch()+86400)", (digest(token), data.name))
    if runtime.SHARED:
        runtime.cache().set(runtime.session(digest(token)),data.name,ex=86400)
    response.set_cookie("sid", token, secure=runtime.PRODUCTION, httponly=True, samesite="strict", max_age=86400)
    return {"name": data.name}


@app.post("/api/logout")
def logout(request: Request, response: Response, db: Db):
    with db:
        db.execute("DELETE FROM sessions WHERE token=?", (digest(request.cookies.get("sid", "")),))
    if runtime.SHARED:
        runtime.cache().delete(runtime.session(digest(request.cookies.get("sid",""))))
    response.delete_cookie("sid",secure=runtime.PRODUCTION)
    return {}


class Circle(Input):
    title: Short


class Join(Input):
    code: Short


@app.post("/api/circles")
def create_circle(data: Circle, user: User, db: Db):
    cid = key()
    with db:
        db.execute("INSERT INTO circles VALUES(?,?,?,?)", (cid, data.title, user, key()))
        db.execute("INSERT INTO members VALUES(?,?)", (cid, user))
    return {"id": cid}


@app.post("/api/join")
def join(data: Join, user: User, db: Db):
    with db:
        db.execute("BEGIN IMMEDIATE")
        cid = require(db.execute("SELECT id FROM circles WHERE invite=?", (data.code,)).fetchone())[0]
        db.execute("INSERT OR IGNORE INTO members VALUES(?,?)", (cid, user))
    return {"id": cid}


@app.post("/api/circles/{cid}/rotate")
def rotate(cid: str, user: User, db: Db):
    with db:
        require(db.execute("UPDATE circles SET invite=? WHERE owner=? AND id=?", (key(), user, cid)).rowcount)
    return {}


def member(db, cid, user):
    require(db.execute("SELECT 1 FROM members WHERE circle=? AND name=?", (cid, user)).fetchone())


@app.get("/api/home")
def home(user: User, db: Db):
    circles = db.execute("""SELECT id,title,owner,CASE WHEN owner=? THEN invite END AS invite,
        (SELECT count(*) FROM members WHERE circle=id) AS size
        FROM circles JOIN members ON circle=id WHERE name=? ORDER BY title""", (user, user))
    intros = db.execute("""SELECT i.id,i.state,i.guest,p.author,p.topic,p.circle
        FROM intros i JOIN posts p ON i.post=p.id
        WHERE ? IN (i.guest,p.author) AND i.state!='declined' ORDER BY i.rowid DESC""", (user,))
    return {"unread": discovery.unread(db, user), "name": user, "circles": list(map(dict,circles)), "intros": list(map(dict,intros))}


@app.get("/api/memory")
def memory_dashboard(user: User, db: Db):
    return memory.dashboard(db,user)


@app.post("/api/memory")
def add_memory(data: memory.Card, user: User, db: Db):
    return memory.save(db,user,data)


@app.put("/api/memory/settings")
def set_memory(data: memory.Settings, user: User, db: Db):
    return memory.configure(db,user,data)


@app.put("/api/memory/{mid}")
def edit_memory(mid: str, data: memory.Card, user: User, db: Db):
    return memory.save(db,user,data,mid)


@app.delete("/api/memory/{mid}")
def forget_memory(mid: str, user: User, db: Db):
    with db:
        memory.remove(db,user,mid)
        memory.log(db,user,"Forgot a memory")
    return {}


@app.delete("/api/memory")
def clear_memory(user: User, db: Db):
    with db:
        for table in ("memories", "memory_settings", "memory_events"):
            db.execute(f"DELETE FROM {table} WHERE owner=?", (user,))
    return {}


class Post(Input):
    kind: Literal["Request", "Offer", "Update"]
    topic: Short
    body: Text
    assist: bool = False
    memory_ids: list[Short] = Field(default_factory=list, max_length=3)


def draft(data, tone):
    model = os.getenv("TWIN_MODEL")
    if not data.assist:
        return data.body, "Original"
    if not model:
        suffix = {"Request":"Could you help with this?", "Offer":"Let me know if you’d like help.",
                  "Update":"What do you think?"}[data.kind]
        endings = {
            "Warm": ("I’d really appreciate a hand with this.", "I’d love to help!", "I’d love to hear your thoughts."),
            "Direct": ("Can you help?", "Interested?", "Thoughts?"),
            "Professional": ("Please let me know if you can assist.", "Please reach out if interested.", "Feedback is welcome."),
        }
        if tone in endings:
            suffix = endings[tone][("Request","Offer","Update").index(data.kind)]
        return data.body + "\n\n" + suffix, "Template"
    try:
        result = httpx.post("http://127.0.0.1:11434/api/generate", trust_env=False, timeout=45,
            json={"model":model, "stream":False, "prompt":data.kind + "\n" + data.body,
                  "system":f"Use a {tone.lower()} tone. Rewrite concisely in the original language. Preserve all facts. Output only the post."})
        result.raise_for_status()
        payload = result.json()
        text = payload["response"].strip()
        if not text or len(text)>1500 or payload.get("done_reason")=="length":
            raise ValueError()
        return text, "Ollama"
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(502, "Twin unavailable. Uncheck assistance to write manually.")


@app.post("/api/circles/{cid}/drafts")
def propose(cid: str, data: Post, user: User, db: Db):
    member(db,cid,user)
    tone, cards = memory.resolve(db,user,cid,data)
    body, engine = draft(data,tone)
    body = memory.append_context(body,cards)
    pid = key()
    with db:
        db.execute("BEGIN IMMEDIATE")
        member(db,cid,user)
        if (tone,cards) != memory.resolve(db,user,cid,data):
            raise HTTPException(409,"Your settings changed. Preview again.")
        db.execute("INSERT INTO posts VALUES(?,?,?,?,?,?,?,NULL)",
                   (pid,cid,user,data.kind,data.topic,body,engine))
        if cards:
            db.executemany("INSERT INTO draft_context VALUES(?,?)", [(pid,c["id"]) for c in cards])
            memory.log(db,user,"Previewed a draft with selected memories")
    return {"id":pid,"body":body,"engine":engine,"tone":tone,"sources":[c["kind"] for c in cards]}


@app.post("/api/posts/{pid}/approve")
def publish(pid: str, user: User, db: Db):
    with db:
        db.execute("BEGIN IMMEDIATE")
        post = require(db.execute("SELECT published,circle FROM posts WHERE id=? AND author=?",
                                  (pid, user)).fetchone())
        if post["published"] is None:
            member(db,post["circle"],user)
            linked = db.execute("""SELECT m.expires>unixepoch() AND m.owner=?
                AND (m.scope IS NULL OR m.scope=?) AS valid
                FROM draft_context d JOIN memories m ON m.id=d.memory WHERE d.post=?""",
                (user,post["circle"],pid)).fetchall()
            if linked:
                if memory.settings(db,user)["paused"] or not all(row["valid"] for row in linked):
                    raise HTTPException(409,"Memory expired or paused. Create a new draft.")
                memory.log(db,user,"Approved a post with selected memories")
                db.execute("DELETE FROM draft_context WHERE post=?", (pid,))
            db.execute("UPDATE posts SET published=unixepoch() WHERE id=?", (pid,))
            if runtime.ASYNC:
                worker.enqueue(db,pid)
            else:
                discovery.on_publish(db, pid)
    return {}


@app.delete("/api/posts/{pid}")
def delete(pid: str, user: User, db: Db):
    with db:
        require(db.execute("DELETE FROM posts WHERE id=? AND author=?",(pid,user)).rowcount)
    return {}


@app.get("/api/circles/{cid}")
def canvas(cid: str, user: User, db: Db):
    member(db,cid,user)
    return [dict(row) for row in db.execute("""SELECT p.id,p.author,p.circle,p.body,p.kind,p.topic,p.engine,p.published,i.state,
        EXISTS(SELECT 1 FROM posts mine WHERE mine.circle=p.circle AND mine.author=?
            AND mine.published IS NOT NULL AND lower(mine.topic)=lower(p.topic)
            AND (mine.kind,p.kind) IN (('Request','Offer'),('Offer','Request'))
            AND p.author!=mine.author) AS matched
        FROM posts p LEFT JOIN intros i ON i.post=p.id AND i.guest=?
        WHERE p.circle=? AND p.published IS NOT NULL
        ORDER BY p.published DESC,p.rowid DESC LIMIT 20""",(user,user,cid))]


@app.post("/api/posts/{pid}/connect")
def connect(pid: str, user: User, db: Db):
    with db:
        db.execute("BEGIN IMMEDIATE")
        require(db.execute("""SELECT 1 FROM posts JOIN members USING(circle)
            WHERE id=? AND published IS NOT NULL AND author!=? AND name=?""",(pid,user,user)).fetchone())
        db.execute("INSERT OR IGNORE INTO intros(id,post,guest) VALUES(?,?,?)",(key(),pid,user))
    return {}


@app.post("/api/intros/{iid}/{decision}")
def decide(iid: str, decision: Literal["accept","decline"], user: User, db: Db):
    with db:
        require(db.execute("""UPDATE intros SET state=? WHERE id=? AND state='pending'
            AND post IN (SELECT id FROM posts WHERE author=?)""",
            ("accepted" if decision=="accept" else "declined",iid,user)).rowcount)
    return {}


class Message(Input):
    body: Text


def participant(db,iid,user):
    require(db.execute("""SELECT 1 FROM intros i JOIN posts p ON p.id=i.post
        WHERE i.id=? AND i.state='accepted' AND ? IN (i.guest,p.author)""",(iid,user)).fetchone())


@app.get("/api/chat/{iid}")
def chat(iid: str, user: User, db: Db):
    participant(db,iid,user)
    rows = db.execute("SELECT intro,author,body,created FROM messages WHERE intro=? ORDER BY rowid DESC LIMIT 100",(iid,))
    return list(reversed(list(map(dict,rows))))


@app.post("/api/chat/{iid}")
def send(iid: str, data: Message, user: User, db: Db):
    with db:
        db.execute("BEGIN IMMEDIATE")
        participant(db,iid,user)
        db.execute("INSERT INTO messages VALUES(?,?,?,unixepoch())",(iid,user,data.body))
    return {}


@app.get("/api/twin")
def twin(user: User, db: Db):
    db.execute("BEGIN")
    return discovery.discover(db, user)


@app.post("/api/twin/related/search")
def find_related(user: User, db: Db):
    db.execute("BEGIN")
    result = discovery.discover(db, user, semantic=True)
    # A model may take several seconds. Recheck permissions, preferences and
    # visibility on a fresh snapshot before returning any results.
    db.rollback()
    db.execute("BEGIN")
    eligible = set()
    current = discovery.discover(db, user, eligible=eligible)
    if result["profile"] != current["profile"]:
        raise HTTPException(409, "Twin settings changed. Refresh and try again.")
    current["related"] = [row for row in result.get("related", []) if row["id"] in eligible]
    current["model_error"] = result.get("model_error", False)
    return current


@app.put("/api/twin")
def preferences(data: discovery.Preferences, user: User, db: Db):
    return discovery.save(db, user, data)


@app.delete("/api/twin")
def forget(user: User, db: Db):
    with db:
        db.execute("DELETE FROM twin_preferences WHERE owner=?", (user,))
    return {}


@app.post("/api/twin/{action}")
def control(action: Literal["pause", "resume", "restore", "watch", "stop"], user: User, db: Db):
    with db:
        if action == "watch":
            db.execute("BEGIN IMMEDIATE")
            require(db.execute("SELECT 1 FROM twin_preferences WHERE owner=? AND expires>unixepoch()",
                               (user,)).fetchone())
            db.execute("INSERT OR IGNORE INTO twin_watch VALUES(?)", (user,))
        elif action == "stop":
            db.execute("DELETE FROM twin_watch WHERE owner=?", (user,))
        elif action == "restore":
            db.execute("DELETE FROM twin_hidden WHERE owner=?", (user,))
        else:
            if action=="pause":
                db.execute("DELETE FROM alert_jobs WHERE owner=?", (user,))
            require(db.execute("UPDATE twin_preferences SET paused=? WHERE owner=?",
                               (action == "pause", user)).rowcount)
    return {}


@app.post("/api/twin/hide/{pid}")
def dismiss(pid: str, user: User, db: Db):
    with db:
        db.execute("BEGIN IMMEDIATE")
        eligible = set()
        current = discovery.discover(db, user, eligible=eligible)
        if pid not in eligible and not any(m["id"] == pid for m in current.get("alerts", [])):
            raise HTTPException(404, "Match unavailable")
        db.execute("DELETE FROM twin_alerts WHERE owner=? AND post=?", (user, pid))
        db.execute("INSERT INTO twin_hidden VALUES(?,?)", (user, pid))
    return {}


@app.post("/api/twin/seen/{pid}")
def seen(pid: str, user: User, db: Db):
    with db:
        db.execute("DELETE FROM twin_alerts WHERE owner=? AND post=?", (user, pid))
    return {}


@app.post("/api/uploads")
def reserve_upload(data: media.Upload, user: User, db: Db):
    return media.reserve(db,user,key(),data)


@app.post("/api/uploads/{uid}/finish")
def finish_upload(uid: str, user: User, db: Db):
    return media.finish(db,user,uid)


@app.get("/api/uploads/{uid}")
def download_upload(uid: str, user: User, db: Db):
    return media.download(db,user,uid)


app.mount("/", StaticFiles(directory=ROOT / "web",html=True))
