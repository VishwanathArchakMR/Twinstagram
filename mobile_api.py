"""Versioned private draft, session-bound delivery and a no-money billing simulator."""
import os
import secrets
from time import time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from trust import ensure, rows


class Input(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)


class Edit(Input):
    notebook: str
    revision: int=Field(ge=0,le=2**53-1)
    body: str=Field(max_length=1200,pattern=r"^[^\x00]*$")


class Address(Input):
    address: str=Field(pattern=r"^Expo(nent)?PushToken\[[a-zA-Z0-9_-]{10,200}\]$")


class Billing(Input):
    action: Literal["limit","subscribe","cancel","renew","refund","automatic","manual","meter","unmeter","tip"]
    post: str=Field(default="",max_length=64)
    revision: int=Field(ge=0,le=2**53-1)
    ceiling: int=Field(default=0,ge=0,le=10000)


def notebook(db,user,edit=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        if edit is None:
            db.execute("""INSERT INTO notebooks VALUES(?,?,0,'')
                ON CONFLICT(owner) DO NOTHING""",(user,secrets.token_urlsafe(18)))
        else:
            ensure(db.execute("""UPDATE notebooks SET body=?,revision=revision+1
                WHERE owner=? AND notebook=? AND revision=?""",
                (edit.body,user,edit.notebook,edit.revision)).rowcount,409)
        return dict(db.execute("SELECT * FROM notebooks WHERE owner=?",(user,)).fetchone())


def native(db,session,data=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM native_push WHERE token=?",(session,))
        if data:
            ensure(os.getenv("TWIN_EXPO_ACCESS_TOKEN"),503)
            db.execute("INSERT INTO native_push VALUES(?,?) ON CONFLICT(address) DO UPDATE SET token=excluded.token",
                       (session,data.address))
    return {}


PRICE=99
PERIOD=30*86400


def model_limit(db,user):
    if os.getenv("TWIN_SIMULATE_PLUS")=="1" and db.execute(
        "SELECT 1 FROM trials WHERE owner=? AND active=1 AND due>unixepoch()",(user,)).fetchone():
        return 20
    return 10


def record(db,user,state,action,charge,now):
    state["revision"]+=1
    db.execute("""INSERT INTO trials VALUES(?,?,?,?,?) ON CONFLICT(owner) DO UPDATE SET
        revision=excluded.revision,active=excluded.active,ceiling=excluded.ceiling,due=excluded.due""",
        (user,state["revision"],state["active"],state["ceiling"],state["due"]))
    db.execute("INSERT INTO trial_receipts VALUES(?,?,?,?,?)",(user,state["revision"],action,charge,now))


def usage(db,user):
    # Runs inside the model reservation transaction. Charge only an opted-in simulation.
    row=db.execute("""SELECT t.* FROM trials t JOIN trial_options o ON o.owner=t.owner
                      WHERE t.owner=? AND o.metered=1""",(user,)).fetchone()
    if row:
        total=db.execute("SELECT coalesce(sum(amount),0) FROM trial_receipts WHERE owner=?",(user,)).fetchone()[0]
        if total>=row["ceiling"]:
            from fastapi import HTTPException
            raise HTTPException(402,"Test cap reached. Turn off request metering in Pocket.")
        record(db,user,dict(row),"model reservation",1,int(time()))


def renew_due(db):
    now=int(time())
    with db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("""SELECT t.* FROM trials t JOIN trial_options o ON t.owner=o.owner
            WHERE o.recurring=1 AND t.active=1 AND t.due<=? ORDER BY t.due,t.owner LIMIT 1""",(now,)).fetchone()
        if not row:
            return False
        state=dict(row)
        user=state["owner"]
        spent=db.execute("SELECT coalesce(sum(amount),0) FROM trial_receipts WHERE owner=?",(user,)).fetchone()[0]
        if spent+PRICE>state["ceiling"]:
            db.execute("UPDATE trial_options SET recurring=0 WHERE owner=?",(user,))
            record(db,user,state,"renewal paused",0,now)
        else:
            state["due"]=now+PERIOD
            record(db,user,state,"renew",PRICE,now)
    return True


def trial(db,user,request=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        state=db.execute("SELECT * FROM trials WHERE owner=?",(user,)).fetchone()
        state=dict(state) if state else dict(owner=user,revision=0,active=0,ceiling=0,due=0)
        spent=db.execute("SELECT COALESCE(SUM(amount),0) FROM trial_receipts WHERE owner=?",(user,)).fetchone()[0]
        now=int(time())
        opt=db.execute("SELECT recurring,metered FROM trial_options WHERE owner=?",(user,)).fetchone()
        automatic,metered=(opt[0],opt[1]) if opt else (0,0)
        if request:
            ensure(request.revision==state["revision"],409)
            action=request.action
            charge=0
            if action=="tip":
                from social import ACCESS
                ensure(db.execute("SELECT 1"+ACCESS+" AND p.id=? AND p.author<>? AND t.expires IS NULL",
                                  (user,request.post,user)).fetchone())
                ensure(spent+5<=state["ceiling"],402)
                ensure(db.execute("INSERT OR IGNORE INTO creator_credits VALUES(?,?,5,?)",
                                  (user,request.post,now)).rowcount,409)
                charge=5
                spent+=5
            elif action in ("automatic","manual"):
                ensure(action=="manual" or (state["active"] and now<state["due"]),409)
                automatic=int(action=="automatic")
            elif action in ("meter","unmeter"):
                metered=int(action=="meter")
            elif action=="limit":
                state["ceiling"]=request.ceiling
            elif action=="refund":
                last=db.execute("""SELECT amount FROM trial_receipts WHERE owner=? AND event IN ('subscribe','renew')
                                   ORDER BY revision DESC LIMIT 1""",(user,)).fetchone()
                ensure(state["active"] and now<state["due"] and last and last[0]>0,409)
                charge=-last[0]
                spent+=charge
                state.update(active=0,due=0)
            elif action=="cancel":
                ensure(state["active"],409)
                state["active"]=0
            else:
                if action=="renew":
                    ensure(state["active"] and now>=state["due"],409)
                else:
                    ensure(not state["active"],409)
                ensure(spent+PRICE<=state["ceiling"],402)
                charge=PRICE
                spent+=charge
                state.update(active=1,due=now+PERIOD)
            if not state["active"]:
                automatic=0
            record(db,user,state,action,charge,now)
            db.execute("""INSERT INTO trial_options VALUES(?,?,?) ON CONFLICT(owner) DO UPDATE SET
                recurring=excluded.recurring,metered=excluded.metered""",(user,automatic,metered))
        credits=db.execute("""SELECT coalesce(sum(c.amount),0) FROM creator_credits c
                              JOIN posts p ON p.id=c.post WHERE p.author=?""",(user,)).fetchone()[0]
        return dict(state,simulation=True,automatic=bool(automatic),metered=bool(metered),credits=int(credits),price=PRICE,spent=int(spent),renewable=bool(state["active"] and now>=state["due"]),
                    refundable=bool(state["active"] and now<state["due"]),model_limit=model_limit(db,user),
                    history=rows(db,"SELECT event,created,amount FROM trial_receipts WHERE owner=? ORDER BY revision DESC LIMIT 10",user))


def billing_mismatches(db):
    """Count trial accounts with gaps, unexpected amounts or inconsistent current state."""
    return db.execute("""SELECT count(*) FROM trials t LEFT JOIN (
        SELECT owner,count(*) AS entries,min(revision) AS first_rev,max(revision) AS last_rev,
        sum(amount) AS net,sum(CASE WHEN
          (event IN ('subscribe','renew') AND amount=?) OR (event='refund' AND amount=?)
          OR (event='model reservation' AND amount=1) OR (event='tip' AND amount=5)
          OR (event IN ('cancel','limit','automatic','manual','meter','unmeter','renewal paused') AND amount=0) THEN 0 ELSE 1 END) AS invalid,
        max(CASE WHEN event IN ('subscribe','renew') THEN revision ELSE 0 END) AS started,
        max(CASE WHEN event IN ('cancel','refund') THEN revision ELSE 0 END) AS stopped
        FROM trial_receipts GROUP BY owner
    ) r ON r.owner=t.owner WHERE r.entries IS NULL OR r.entries<>t.revision OR r.first_rev<>1
        OR r.last_rev<>t.revision OR r.net<0 OR r.invalid>0
        OR t.active<>CASE WHEN r.started>r.stopped THEN 1 ELSE 0 END""",(PRICE,-PRICE)).fetchone()[0]
