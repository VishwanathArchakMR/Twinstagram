"""A worker may send only fixed text to the one accepted introduction in a grant."""
import secrets
import json
import operations
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

import live
from trust import ensure, rows, restricted, require_allowed


class Approval(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    approve: Literal[True]
    intro: str = Field(min_length=1,max_length=64)
    mode: Literal["once","reply","context"]
    phrase: str = Field(default="",max_length=80)
    reply: str = Field(min_length=1,max_length=400)
    minutes: int = Field(ge=1,le=1440)
    delay: int = Field(default=0,ge=0,le=1439)
    limit: int = Field(default=1,ge=1,le=3)

    @model_validator(mode="after")
    def valid(self):
        if self.intro.startswith("g.") or self.reply.startswith("protected.v1."):
            raise ValueError("Standard direct chats only")
        if self.mode=="once" and (self.phrase or self.limit!=1 or self.delay>=self.minutes):
            raise ValueError("One scheduled message must precede expiry")
        if self.mode in ("reply","context") and (not self.phrase or self.delay or self.phrase.startswith("protected.v1.")):
            raise ValueError("An exact plain-text trigger is required")
        return self


def receipt(db,owner,gid,action,seq=None):
    db.execute("INSERT INTO twin_receipts VALUES(?,?,?,unixepoch(),?)",(owner,gid,action,seq))


def close(db,g,state):
    db.execute("DELETE FROM twin_tasks WHERE permission=?",(g["id"],))
    db.execute("UPDATE twin_grants SET state=?,phrase='',reply='' WHERE id=?",(state,g["id"]))
    receipt(db,g["owner"],g["id"],state)


def expire(db):
    for g in rows(db,"SELECT id,owner FROM twin_grants WHERE state='active' AND expires<=unixepoch()"):
        close(db,g,"expired")


def stop(db,user,gid=None):
    grants=rows(db,"SELECT id,owner FROM twin_grants WHERE state='active' AND owner=?",user)
    for g in grants:
        if not gid or g["id"]==gid:
            close(db,g,"revoked")
    if gid:
        ensure(any(g["id"]==gid for g in grants))


def check_capacity(db,user,room):
    require_allowed(db,user,"automation")
    expire(db)
    ensure(not db.execute("SELECT 1 FROM twin_grants WHERE owner=? AND intro=? AND state='active'",
                          (user,room)).fetchone(),409)
    ensure(db.execute("SELECT count(*) FROM twin_grants WHERE owner=? AND state='active'",(user,)).fetchone()[0]<5,429)


def allow(db,user,data):
    gid=secrets.token_urlsafe(16)
    with db:
        db.execute("BEGIN IMMEDIATE")
        live.audience(db,data.intro,user)
        check_capacity(db,user,data.intro)
        db.execute("INSERT INTO twin_grants VALUES(?,?,?,?,?,?,?,unixepoch()+?,'active')",
                   (gid,user,data.intro,data.mode,data.phrase,data.reply,data.limit,data.minutes*60))
        receipt(db,user,gid,"approved")
        if data.mode=="once":
            db.execute("INSERT INTO twin_tasks VALUES(?,?,NULL,unixepoch()+?)",(secrets.token_urlsafe(16),gid,data.delay*60))
    return {"id":gid}


def incoming(db,room,peer,body,seq):
    # Called only by a human send. Worker inserts never trigger other rules.
    grant=db.execute("""SELECT id,remaining,phrase,mode FROM twin_grants WHERE intro=? AND owner=?
       AND mode IN ('reply','context') AND state='active' AND expires>unixepoch()""",(room,peer)).fetchone()
    if grant and grant["mode"]=="context":
        from discovery import normalize
        if normalize(grant["phrase"])!=normalize(body):
            return
    elif not grant or grant["phrase"]!=body:
        return
    if grant["mode"]=="context":
        db.execute("DELETE FROM twin_tasks WHERE permission=?",(grant["id"],))
    count=db.execute("SELECT count(*) FROM twin_tasks WHERE permission=?",(grant["id"],)).fetchone()[0]
    if count<grant["remaining"]:
        db.execute("INSERT INTO twin_tasks VALUES(?,?,?,unixepoch())",(secrets.token_urlsafe(16),grant["id"],seq))
        receipt(db,peer,grant["id"],"queued")


def process(db,user=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        expire(db)
        task=db.execute("""SELECT g.*,t.id AS task,t.source FROM twin_tasks t JOIN twin_grants g ON g.id=t.permission
            WHERE t.due<=unixepoch() AND g.state='active' AND g.remaining>0
            AND (CAST(? AS TEXT) IS NULL OR g.owner=?) ORDER BY t.due,t.id LIMIT 1""",(user,user)).fetchone()
        if not task:
            return False
        owner,room=task["owner"],task["intro"]
        try:
            peer=live.audience(db,room,owner)[0]
        except HTTPException:
            close(db,task,"unavailable")
            return True
        if restricted(db,owner,"automation") or not operations.enabled(db,owner,"automation"):
            close(db,task,"disabled")
            return True
        reply=task["reply"]
        if task["mode"]=="plan":
            if latest(db,room)!=task["source"]:
                close(db,task,"conversation changed")
                return True
            reply=json.loads(reply)[2-task["remaining"]]
        if task["mode"] in ("reply","context"):
            event=db.execute("SELECT body FROM live_messages WHERE seq=? AND intro=? AND author=? AND payload=''",
                             (task["source"],room,peer)).fetchone()
            if task["mode"]=="context":
                from discovery import normalize
                if not event or latest(db,room)!=task["source"] or normalize(event[0])!=normalize(task["phrase"]):
                    db.execute("DELETE FROM twin_tasks WHERE id=?",(task["task"],))
                    receipt(db,owner,task["id"],"skipped stale question")
                    return True
            elif not event or event[0]!=task["phrase"]:
                close(db,task,"invalidated")
                return True
        if db.execute("SELECT count(*) FROM live_messages WHERE author=? AND created>unixepoch()-60",(owner,)).fetchone()[0]>=60:
            close(db,task,"rate limited")
            return True
        sent=db.execute("""INSERT INTO live_messages(room,intro,author,nonce,body,created,filename,mime,payload)
            SELECT intro,intro,owner,?,?,unixepoch(),'','','' FROM twin_grants
            WHERE id=? AND state='active' AND remaining>0 AND expires>unixepoch() RETURNING seq""",
            ("twin."+task["task"],reply,task["id"])).fetchone()
        if not sent:
            close(db,task,"expired")
            return True
        db.execute("DELETE FROM twin_tasks WHERE id=?",(task["task"],))
        db.execute("UPDATE twin_grants SET remaining=remaining-1 WHERE id=?",(task["id"],))
        receipt(db,owner,task["id"],"sent",sent[0])
        if task["mode"]=="plan" and task["remaining"]==2:
            due=int(task["phrase"])*60
            db.execute("INSERT INTO twin_tasks VALUES(?,?,?,unixepoch()+?)",
                (secrets.token_urlsafe(16),task["id"],sent[0],due))
            receipt(db,owner,task["id"],"waiting for silence")
        if task["remaining"]==1:
            close(db,task,"completed")
        return True


class Plan(BaseModel):
    """One initial message and a single conditional follow-up."""
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    intro: str=Field(min_length=1,max_length=64,pattern=r"^[a-zA-Z0-9_-]+$")
    first: str=Field(min_length=1,max_length=400,pattern=r"^[^\x00]+$")
    followup: str=Field(min_length=1,max_length=400,pattern=r"^[^\x00]+$")
    wait: int=Field(strict=True,ge=5,le=720)
    approve: bool=Field(strict=True)


def latest(db,room):
    return db.execute("SELECT coalesce(max(seq),0) FROM live_messages WHERE intro=?",(room,)).fetchone()[0]


def schedule(db,user,data):
    ensure(data.approve and not any(x.startswith("protected.v1.") for x in (data.first,data.followup)),422)
    gid=secrets.token_urlsafe(16)
    with db:
        db.execute("BEGIN IMMEDIATE")
        live.audience(db,data.intro,user)
        check_capacity(db,user,data.intro)
        db.execute("""INSERT INTO twin_grants VALUES(?,?,?,'plan',?,?,2,unixepoch()+?,'active')""",
            (gid,user,data.intro,str(data.wait),json.dumps([data.first,data.followup]),(data.wait+30)*60))
        db.execute("INSERT INTO twin_tasks VALUES(?,?,?,unixepoch())",
                   (secrets.token_urlsafe(16),gid,latest(db,data.intro)))
        receipt(db,user,gid,"approved conditional follow-up")
    return {"id":gid}
