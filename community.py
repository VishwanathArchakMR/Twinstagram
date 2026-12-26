"""Private feed preferences, circle controls and explicitly public member updates."""
import json
import secrets
from typing import Literal

from pydantic import Field, StrictBool

import social
from trust import audit, ensure, rows


class Preferences(social.Form):
    interests: list[str]=Field(max_length=12)
    muted: list[str]=Field(max_length=12)


class Guidelines(social.Form):
    guidelines: str=Field(max_length=500,pattern=r"^[^\x00]*$")
    locked: StrictBool


class Note(social.Form):
    body: str=Field(min_length=1,max_length=500,pattern=r"^[^\x00]+$")
    publish: StrictBool


def customize(db,user,data):
    def clean(values):
        result=set()
        for value in values:
            tag="#"+social.folded(value.strip().removeprefix("#"))
            ensure(social.tags(tag)=={tag},422)
            result.add(tag)
        return result
    interests,muted=clean(data.interests),clean(data.muted)
    ensure(not interests.intersection(muted),422)
    with db:
        db.execute("""INSERT INTO curation VALUES(?,?,?) ON CONFLICT(owner)
            DO UPDATE SET interests=excluded.interests,muted=excluded.muted""",
            (user,json.dumps(sorted(interests)),json.dumps(sorted(muted))))
    return {}


def settings(db,user):
    data=db.execute("SELECT interests,muted FROM curation WHERE owner=?",(user,)).fetchone()
    return dict(interests=json.loads(data[0]),muted=json.loads(data[1])) if data else dict(interests=[],muted=[])


def manage(db,user,cid,data):
    with db:
        db.execute("BEGIN IMMEDIATE")
        ensure(db.execute("SELECT 1 FROM circles WHERE id=? AND owner=?",(cid,user)).fetchone(),403)
        db.execute("""INSERT INTO circle_options(circle,guidelines,locked) VALUES(?,?,?)
            ON CONFLICT(circle) DO UPDATE SET guidelines=excluded.guidelines,locked=excluded.locked""",
            (cid,data.guidelines,int(data.locked)))
        audit(db,user,"Updated circle rules and invitation access")
    return {}


def promote(db,user,pid,action):
    with db:
        db.execute("BEGIN IMMEDIATE")
        if action=="undo":
            db.execute("DELETE FROM reposts WHERE post=? AND owner=?",(pid,user))
            return {}
        p=db.execute("SELECT p.circle,p.author,p.kind,c.owner"+social.ACCESS+" AND p.id=?",(user,pid)).fetchone()
        ensure(p)
        ensure(p["kind"]!="Story",422)
        if action=="repost":
            ensure(p["author"]!=user,422)
            ensure(db.execute("SELECT count(*) FROM reposts WHERE owner=? AND created>unixepoch()-3600",
                              (user,)).fetchone()[0]<20,429)
            db.execute("INSERT OR IGNORE INTO reposts VALUES(?,?,?,unixepoch())",(pid,user,p["circle"]))
        else:
            ensure(p["owner"]==user,403)
            if action=="pin":
                db.execute("""INSERT INTO circle_options VALUES(?,'',0,?) ON CONFLICT(circle)
                    DO UPDATE SET pinned=excluded.pinned""",(p["circle"],pid))
            else:
                db.execute("UPDATE circle_options SET pinned=NULL WHERE circle=? AND pinned=?",(p["circle"],pid))
    return {}


def publish(db,user,data):
    ensure(data.publish,403)
    with db:
        db.execute("BEGIN IMMEDIATE")
        ensure(db.execute("SELECT 1 FROM directory WHERE owner=? AND listed=1 AND hidden=0",(user,)).fetchone(),403)
        ensure(db.execute("""SELECT count(*) FROM actions WHERE owner=? AND action='Shared member update'
            AND created>unixepoch()-3600""",(user,)).fetchone()[0]<10,429)
        key=secrets.token_urlsafe(18)
        db.execute("INSERT INTO public_notes VALUES(?,?,?,unixepoch())",(key,user,data.body))
        audit(db,user,"Shared member update")
    return dict(id=key)


def explore(db,user,q,before,anchor):
    ensure(0<=before<=4102444800 and len(anchor)<=64 and len(q)<=80 and "\x00" not in q+anchor,422)
    ensure(bool(anchor)==bool(before),422)
    db.execute("BEGIN")
    prefs=settings(db,user)
    query="%"+q.strip().lower().replace("!","!!").replace("%","!%").replace("_","!_")+"%"
    items=rows(db,"""SELECT n.id,n.owner,n.body,n.created,d.headline FROM public_notes n
        JOIN directory d ON d.owner=n.owner AND d.listed=1 AND d.hidden=0
        WHERE NOT EXISTS(SELECT 1 FROM excluded x WHERE x.owner=? AND x.target=n.owner)
        AND (?=0 OR n.created<? OR (n.created=? AND n.id<?))
        AND lower(n.owner||' '||d.headline||' '||n.body) LIKE ? ESCAPE '!'
        ORDER BY n.created DESC,n.id DESC LIMIT 31""",user,before,before,before,anchor,query)
    visible=[]
    for item in items[:30]:
        tags=social.tags(item["body"])
        if item["owner"]!=user and tags.intersection(prefs["muted"]):
            continue
        item["matched"]=sorted(tags.intersection(prefs["interests"]))
        visible.append(item)
    visible.sort(key=lambda n:-len(n["matched"]))
    cursor=dict(before=items[29]["created"],anchor=items[29]["id"]) if len(items)>30 else None
    return dict(items=visible,cursor=cursor)


def analytics(db,user):
    db.execute("BEGIN")
    metrics=[]
    for table in ("reactions","comments","reposts"):
        metrics.append(f"""(SELECT count(*) FROM {table} a WHERE a.post=p.id AND a.owner<>p.author
            AND NOT EXISTS(SELECT 1 FROM excluded x WHERE x.owner=p.author AND x.target=a.owner)) AS {table}""")
    posts=rows(db,"SELECT p.id,p.kind,p.topic,p.published,"+",".join(metrics)+"""
        FROM visible_posts p WHERE p.author=? AND p.published>=unixepoch()-2592000
        ORDER BY p.published DESC,p.rowid DESC LIMIT 100""",user)
    return sorted(posts,key=lambda post:-sum(post[k] for k in ("reactions","comments","reposts")))[:10]
