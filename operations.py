"""Private beta controls. Data shared with moderators excludes message and memory text."""
import hashlib
import os
import mobile_api
import secrets
import time
from typing import Literal

from pydantic import BaseModel,ConfigDict,Field

import runtime
from trust import admin, audit, ensure, rows

Feature=Literal["photos","studio","automation"]
Category=Literal["Feedback","Problem","Incident"]
Stage=Literal["Interested","Applied","Interview","Offer","Closed","Remove"]


class Form(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True,strict=True)


class Ticket(Form):
    category: Category
    body: str=Field(min_length=1,max_length=1000,pattern=r"^[^\x00]*$")


class Resolve(Form):
    state: Literal["Open","Investigating","Resolved"]
    response: str=Field(min_length=1,max_length=500,pattern=r"^[^\x00]*$")


class Rollout(Form):
    feature: Feature
    percent: int=Field(ge=0,le=100)


class Application(Form):
    status: Stage
    notes: str=Field(default="",max_length=500,pattern=r"^[^\x00]*$")


def enabled(db,user,feature):
    setting=db.execute("SELECT percent FROM switches WHERE feature=?",(feature,)).fetchone()
    bucket=int(hashlib.sha256((feature+"/"+user).encode()).hexdigest()[:8],16)%100
    return not setting or bucket<setting[0]


def visit(db,user):
    day=int(time.time())//86400
    if not db.execute("SELECT 1 FROM visits WHERE owner=? AND day=?",(user,day)).fetchone():
        with db:
            db.execute("INSERT OR IGNORE INTO visits VALUES(?,?)",(user,day))
            db.execute("DELETE FROM visits WHERE day<?",(day-59,))


def dashboard(db,user):
    db.execute("BEGIN")
    data=dict(admin=admin(db,user),mine=rows(db,"SELECT * FROM tickets WHERE owner=? ORDER BY created DESC LIMIT 30",user))
    if not data["admin"]:
        return data
    day=int(time.time())//86400
    def count(sql,*args):
        return db.execute(sql,args).fetchone()[0]
    monthly=count("SELECT count(DISTINCT owner) FROM visits WHERE day>=?",day-29)
    previous=count("SELECT count(DISTINCT owner) FROM visits WHERE day BETWEEN ? AND ?",day-59,day-30)
    retained=count("""SELECT count(DISTINCT a.owner) FROM visits a JOIN visits b ON a.owner=b.owner
                     WHERE a.day BETWEEN ? AND ? AND b.day>=?""",day-59,day-30,day-29)
    data["metrics"]={
        "Accounts":count("SELECT count(*) FROM users"),
        "Active today (UTC)":count("SELECT count(*) FROM visits WHERE day=?",day),
        "Active over 30 days":monthly,
        "Returning from prior 30 days":f"{retained} / {previous}",
        "Simulated ledger mismatches":mobile_api.billing_mismatches(db),
        "Current simulated Plus accounts":count("SELECT count(*) FROM trials WHERE active=1 AND due>unixepoch()"),
        "Simulated gross (INR)":int(count("SELECT coalesce(sum(amount),0) FROM trial_receipts WHERE amount>0")),
        "Simulated refunds (INR)":int(count("SELECT -coalesce(sum(amount),0) FROM trial_receipts WHERE amount<0")),
        "Simulated net (INR)":int(count("SELECT coalesce(sum(amount),0) FROM trial_receipts")),
        "Published posts":count("SELECT count(*) FROM visible_posts"),
        "Open moderation reviews":count("SELECT count(*) FROM reports WHERE state IN ('open','appealed')"),
        "Open incidents":count("SELECT count(*) FROM tickets WHERE category='Incident' AND state<>'Resolved'"),
        "Model requests in 24h":count("SELECT count(*) FROM actions WHERE action='Model request' AND created>unixepoch()-86400"),
        "Exhausted alerts":count("SELECT count(*) FROM alert_jobs WHERE attempts>=5"),
        "Queued alerts":count("SELECT count(*) FROM alert_jobs WHERE attempts<5"),
        "Database":"PostgreSQL" if os.getenv("TWIN_DATABASE_URL") else "SQLite",
        "Session cache":"Redis" if runtime.SHARED else "Local",
        "Worker":"Recent heartbeat" if count("SELECT count(*) FROM pulse WHERE service='worker' AND seen>unixepoch()-120") else "No recent heartbeat"}
    data["queue"]=rows(db,"""SELECT * FROM tickets WHERE state<>'Resolved'
        ORDER BY CASE WHEN category='Incident' THEN 0 ELSE 1 END,created LIMIT 100""")
    flags={r["feature"]:r["percent"] for r in rows(db,"SELECT * FROM switches")}
    data["switches"]={k:flags.get(k,100) for k in ("photos","studio","automation")}
    return data


def ticket(db,user,data):
    with db:
        db.execute("BEGIN IMMEDIATE")
        ensure(db.execute("SELECT count(*) FROM tickets WHERE owner=? AND created>unixepoch()-3600",(user,)).fetchone()[0]<6,429)
        db.execute("INSERT INTO tickets VALUES(?,?,?,?,unixepoch(),'Open','')",
                   (secrets.token_urlsafe(16),user,data.category,data.body))
    return {}


def moderate(db,user,data,key=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        ensure(admin(db,user),403)
        if key:
            ensure(db.execute("UPDATE tickets SET state=?,response=? WHERE id=? AND owner<>?",
                              (data.state,data.response,key,user)).rowcount)
            audit(db,user,"Support "+key+" "+data.state)
        else:
            db.execute("""INSERT INTO switches VALUES(?,?) ON CONFLICT(feature)
                        DO UPDATE SET percent=excluded.percent""",(data.feature,data.percent))
            audit(db,user,f"Rollout {data.feature} {data.percent}%")
    return {}


def track(db,user,key,data):
    with db:
        db.execute("BEGIN IMMEDIATE")
        if data.status=="Remove":
            db.execute("DELETE FROM applications WHERE owner=? AND role=?",(user,key))
        else:
            ensure(db.execute("""SELECT 1 FROM opportunities o JOIN members m ON m.circle=o.circle
                WHERE o.id=? AND m.name=? AND NOT EXISTS(SELECT 1 FROM excluded x WHERE x.owner=m.name AND x.target=o.owner)
                AND (o.expires>unixepoch() OR EXISTS(SELECT 1 FROM applications a WHERE a.owner=m.name AND a.role=o.id))""",
                (key,user)).fetchone())
            db.execute("""INSERT INTO applications VALUES(?,?,?,?,unixepoch()) ON CONFLICT(owner,role)
                DO UPDATE SET status=excluded.status,notes=excluded.notes,updated=excluded.updated""",
                (user,key,data.status,data.notes))
    return {}


class Listing(Form):
    headline: str=Field(max_length=60,pattern=r"^[^\x00]*$")
    bio: str=Field(max_length=300,pattern=r"^[^\x00]*$")
    listed: bool


def list_profile(db,user,data):
    with db:
        db.execute("BEGIN IMMEDIATE")
        if data.listed:
            ensure(data.headline and data.bio,422)
        else:
            db.execute("DELETE FROM public_notes WHERE owner=?",(user,))
        db.execute("""INSERT INTO directory VALUES(?,?,?,?,0,unixepoch())
            ON CONFLICT(owner) DO UPDATE SET headline=excluded.headline,bio=excluded.bio,
            listed=excluded.listed,updated=excluded.updated""",
            (user,data.headline if data.listed else "",data.bio if data.listed else "",int(data.listed)))
        audit(db,user,"Listed member introduction" if data.listed else "Removed member introduction")
    return {}


def directory(db,user,query,page):
    ensure(0<=page<10000 and len(query)<=80,422)
    db.execute("BEGIN")
    listing=db.execute("SELECT * FROM directory WHERE owner=?",(user,)).fetchone()
    term="%"+query.strip().lower().replace("!","!!").replace("%","!%").replace("_","!_")+"%"
    people=rows(db,"""SELECT d.owner,d.headline,d.bio FROM directory d
        WHERE d.owner<>? AND d.listed=1 AND d.hidden=0 AND NOT EXISTS
        (SELECT 1 FROM excluded e WHERE e.owner=? AND e.target=d.owner)
        AND lower(d.owner||' '||d.headline||' '||d.bio) LIKE ? ESCAPE '!'
        ORDER BY d.updated DESC,d.owner LIMIT 21 OFFSET ?""",user,user,term,page*20)
    stats=db.execute("""SELECT count(*) AS posts,
        coalesce(sum((SELECT count(*) FROM comments c WHERE c.post=p.id AND NOT EXISTS
            (SELECT 1 FROM excluded e WHERE e.owner=p.author AND e.target=c.owner))),0) AS comments,
        coalesce(sum((SELECT count(*) FROM reactions r WHERE r.post=p.id AND NOT EXISTS
            (SELECT 1 FROM excluded e WHERE e.owner=p.author AND e.target=r.owner))),0) AS reactions
        FROM visible_posts p WHERE p.author=? AND p.published>=unixepoch()-2592000""",(user,)).fetchone()
    return dict(listing=dict(listing) if listing else None,people=people[:20],more=len(people)>20,
                stats={k:int(v) for k,v in dict(stats).items()})


def visibility(db,user,handle,hidden):
    with db:
        db.execute("BEGIN IMMEDIATE")
        ensure(admin(db,user) and user!=handle,403)
        ensure(db.execute("UPDATE directory SET hidden=? WHERE owner=?",(int(hidden),handle)).rowcount)
        audit(db,user,("Hid" if hidden else "Restored")+" introduction @"+handle)
    return {}
