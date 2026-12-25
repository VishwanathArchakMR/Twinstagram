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
    action: Literal["limit","subscribe","cancel","renew"]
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


def trial(db,user,request=None):
    # The beta never collects payment credentials or runs unattended renewals.
    with db:
        db.execute("BEGIN IMMEDIATE")
        state=db.execute("SELECT * FROM trials WHERE owner=?",(user,)).fetchone()
        state=dict(state) if state else dict(owner=user,revision=0,active=0,ceiling=0,due=0)
        spent=db.execute("SELECT COALESCE(SUM(amount),0) FROM trial_receipts WHERE owner=?",(user,)).fetchone()[0]
        now=int(time())
        if request:
            ensure(request.revision==state["revision"],409)
            action=request.action
            charge=0
            if action=="limit":
                state["ceiling"]=request.ceiling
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
            state["revision"]+=1
            db.execute("""INSERT INTO trials VALUES(?,?,?,?,?) ON CONFLICT(owner) DO UPDATE SET
                revision=excluded.revision,active=excluded.active,ceiling=excluded.ceiling,due=excluded.due""",
                (user,state["revision"],state["active"],state["ceiling"],state["due"]))
            db.execute("INSERT INTO trial_receipts VALUES(?,?,?,?,?)",(user,state["revision"],action,charge,now))
        return dict(state,simulation=True,price=PRICE,spent=int(spent),renewable=bool(state["active"] and now>=state["due"]),
                    history=rows(db,"SELECT event,created,amount FROM trial_receipts WHERE owner=? ORDER BY revision DESC LIMIT 10",user))
