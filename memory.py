"""Explicit, per-draft consent for private context."""
import secrets
import json
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field


class Card(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    kind: Literal["Goal", "Skill", "Project"]
    detail: str = Field(min_length=1, max_length=180, pattern=r"^[^\r\n\x00]+$")
    scope: str | None = Field(None, min_length=1, max_length=64)
    days: Literal[7, 30, 90] = 30


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tone: Literal["Neutral", "Warm", "Direct", "Professional"]
    paused: bool


def log(db, user, action):
    db.execute("INSERT INTO memory_events(owner,action) VALUES(?,?)", (user, action))
    db.execute("""DELETE FROM memory_events WHERE owner=? AND rowid NOT IN
        (SELECT rowid FROM memory_events WHERE owner=? ORDER BY rowid DESC LIMIT 25)""", (user,user))


def settings(db, user):
    row = db.execute("SELECT tone,paused FROM memory_settings WHERE owner=?", (user,)).fetchone()
    return dict(row) if row else {"tone":"Neutral", "paused":0}


def purge(db):
    db.execute("DELETE FROM twin_briefs WHERE expires<=unixepoch()")
    db.execute("DELETE FROM twin_styles WHERE expires<=unixepoch()")
    db.execute("DELETE FROM memories WHERE expires<=unixepoch()")
    db.execute("DELETE FROM memory_events WHERE created<=unixepoch()-2592000")


def dashboard(db, user):
    with db:
        db.execute("BEGIN IMMEDIATE")
        purge(db)
        cards = db.execute("""SELECT id,kind,detail,scope,created,expires,
            (SELECT count(*) FROM draft_context d JOIN posts p ON p.id=d.post
             WHERE d.memory=memories.id AND p.published IS NULL) AS pending FROM memories
            WHERE owner=? ORDER BY rowid DESC""", (user,))
        events = db.execute("""SELECT action,created FROM memory_events
            WHERE owner=? ORDER BY rowid DESC""", (user,))
        result=dict(settings(db,user),cards=list(map(dict,cards)),events=list(map(dict,events)))
        style=db.execute("SELECT tone,expires,intents FROM twin_styles WHERE owner=? AND expires>unixepoch()",(user,)).fetchone()
        if style:
            result["learned"]=dict(style,intents=json.loads(style["intents"]))
        return result


def save(db, user, data, previous=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        purge(db)
        if data.scope and not db.execute("SELECT 1 FROM members WHERE name=? AND circle=?",
                                         (user,data.scope)).fetchone():
            raise HTTPException(404,"Circle unavailable")
        if previous is not None:
            remove(db, user, previous)
        if db.execute("SELECT count(*) FROM memories WHERE owner=?", (user,)).fetchone()[0] >= 24:
            raise HTTPException(409,"Remove one of your 24 memories before adding another.")
        mid = secrets.token_urlsafe(18)
        db.execute("""INSERT INTO memories(id,owner,kind,detail,scope,expires)
            VALUES(?,?,?,?,?,unixepoch()+?)""", (mid,user,data.kind,data.detail,data.scope,data.days*86400))
        log(db,user,"Edited a memory" if previous else "Saved a memory")
    return {"id":mid}


def remove(db, user, mid):
    if not db.execute("DELETE FROM memories WHERE id=? AND owner=?", (mid,user)).rowcount:
        raise HTTPException(404, "Memory unavailable")


def configure(db, user, data):
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""INSERT INTO memory_settings(owner,tone,paused) VALUES(?,?,?)
            ON CONFLICT(owner) DO UPDATE SET tone=excluded.tone,paused=excluded.paused""",
            (user,data.tone,data.paused))
        if data.paused:
            db.execute("DELETE FROM twin_briefs WHERE owner=?",(user,))
            db.execute("""DELETE FROM posts WHERE author=? AND published IS NULL
                AND id IN (SELECT post FROM draft_context)""", (user,))
        log(db,user,"Paused memory" if data.paused else "Enabled memory and saved tone")
    return {}


def resolve(db, user, cid, data):
    prefs = settings(db,user)
    if data.memory_ids and (not data.assist or prefs["paused"]):
        raise HTTPException(409,"Enable memory and Twin assistance to use saved details.")
    cards = []
    for mid in dict.fromkeys(data.memory_ids):
        row = db.execute("""SELECT id,kind,detail FROM memories WHERE id=? AND owner=?
            AND (scope IS NULL OR scope=?) AND expires>unixepoch()""", (mid,user,cid)).fetchone()
        if not row:
            raise HTTPException(409,"Selected memory unavailable. Refresh your canvas.")
        cards.append(dict(row))
    tone = prefs["tone"] if data.assist and not prefs["paused"] else "Neutral"
    if data.assist and not prefs["paused"]:
        learned=db.execute("SELECT tone,intents FROM twin_styles WHERE owner=? AND expires>unixepoch()",(user,)).fetchone()
        if learned:
            tone=json.loads(learned[1]).get(data.kind,learned[0])
    return tone, cards


def append_context(body, cards):
    if not cards:
        return body
    labels = {"Goal":"My goal", "Project":"My project", "Skill":"I can help with"}
    return body + "\n\n" + "\n".join(f"{labels[c['kind']]} — {c['detail']}" for c in cards)


def consolidate(db,user,review=None):
    """Remove exact duplicate details only within the same kind and scope."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        purge(db)
        seen=set()
        duplicates=[]
        cards=db.execute("""SELECT * FROM memories WHERE owner=?
            ORDER BY expires ASC,rowid ASC""",(user,)).fetchall()
        for card in cards:
            group=(card["scope"],card["kind"],card["detail"])
            if group in seen:
                duplicates.append(card["id"])
            seen.add(group)
        if review is not None and set(review.ids)!=set(duplicates):
            raise HTTPException(409,"Duplicates changed. Refresh to review them again.")
        for mid in duplicates:
            remove(db,user,mid)
        removed=len(duplicates)
        if removed:
            log(db,user,f"Removed {removed} duplicate memories")
    return dict(removed=removed)


def renew(db,user,mid):
    with db:
        db.execute("BEGIN IMMEDIATE")
        updated=db.execute("""UPDATE memories SET expires=unixepoch()+2592000
            WHERE id=? AND owner=? AND expires>unixepoch() AND expires<=unixepoch()+604800
            AND (scope IS NULL OR EXISTS(SELECT 1 FROM members WHERE name=? AND circle=memories.scope))""",
            (mid,user,user))
        if not updated.rowcount:
            raise HTTPException(409,"Only active details expiring this week can be renewed.")
        log(db,user,"Renewed one memory for 30 days")
    return {}


class Selection(BaseModel):
    model_config=ConfigDict(extra="forbid")
    ids: list[str]=Field(min_length=1,max_length=24)


def forget_selected(db,user,selection):
    ids=set(selection.ids)
    if any(not mid or len(mid)>64 or "\x00" in mid for mid in ids):
        raise HTTPException(422,"Invalid memory selection.")
    with db:
        db.execute("BEGIN IMMEDIATE")
        for mid in sorted(ids):
            remove(db,user,mid)
        log(db,user,f"Forgot {len(ids)} selected memories")
    return dict(removed=len(ids))
