"""Circle-only professional networking. Only user-declared work facts enter ranking."""
import json
import secrets
import sources
import time
from collections import Counter
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StrictBool, field_validator

from discovery import normalize
from trust import ensure, rows


class Form(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)


class Skills(Form):
    skills: list[str]=Field(max_length=16)

    @field_validator("skills","seeking",check_fields=False)
    @classmethod
    def clean(cls,values):
        terms={}
        for value in values:
            if not 1<=len(value)<=40 or "," in value or not any(c.isalnum() for c in value):
                raise ValueError("Use short skill names")
            terms.setdefault(normalize(value),value)
        return list(terms.values())


class Profile(Skills):
    headline: str=Field(min_length=1,max_length=100)
    seeking: list[str]=Field(max_length=16)
    goal: Literal["Team","Co-founder","Networking"]
    visible: StrictBool=False


class Evidence(Form):
    title: str=Field(min_length=1,max_length=80)
    link: HttpUrl

    @field_validator("link")
    @classmethod
    def https(cls,url):
        if url.scheme!="https" or url.username or url.password or len(str(url))>500:
            raise ValueError("Use a public HTTPS link")
        return url


class Work(Evidence):
    claim: str=Field(min_length=1,max_length=300,pattern=r"^[^\r\n]+$")


class Opening(Evidence,Skills):
    circle: str
    company: str=Field(min_length=1,max_length=80)
    kind: Literal["Job","Internship"]
    days: int=Field(ge=1,le=60)


class Invitation(Form):
    circle: str
    peer: str
    title: str=Field(min_length=1,max_length=80)
    goal: str=Field(min_length=1,max_length=300)


class Action(Form):
    action: Literal["accept","close","add","toggle","propose","confirm","revise"]
    value: str=Field(default="",max_length=300)


def save(db,user,data):
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""INSERT INTO careers VALUES(?,?,?,?,?,?) ON CONFLICT(owner) DO UPDATE SET
           headline=excluded.headline,skills=excluded.skills,seeking=excluded.seeking,
           goal=excluded.goal,visible=excluded.visible""",
           (user,data.headline,json.dumps(data.skills),json.dumps(data.seeking),data.goal,int(data.visible)))
        if not data.visible:
            db.execute("DELETE FROM workspaces WHERE state='invited' AND (creator=? OR peer=?)",(user,user))
    return {}


def add_work(db,user,data):
    with db:
        db.execute("BEGIN IMMEDIATE")
        ensure(db.execute("SELECT 1 FROM careers WHERE owner=?",(user,)).fetchone(),409)
        ensure(db.execute("SELECT count(*) FROM portfolio WHERE owner=?",(user,)).fetchone()[0]<12,429)
        db.execute("INSERT INTO portfolio VALUES(?,?,?,?,?)",
                   (secrets.token_urlsafe(16),user,data.title,data.claim,str(data.link)))
    return {}


def opening(db,user,data):
    with db:
        db.execute("BEGIN IMMEDIATE")
        ensure(db.execute("SELECT 1 FROM members WHERE name=? AND circle=?",(user,data.circle)).fetchone())
        ensure(db.execute("SELECT count(*) FROM opportunities WHERE owner=? AND expires>unixepoch()",(user,)).fetchone()[0]<12,429)
        db.execute("INSERT INTO opportunities VALUES(?,?,?,?,?,?,?,?,unixepoch()+?)",
                   (secrets.token_urlsafe(16),user,data.circle,data.title,data.company,data.kind,
                    json.dumps(data.skills),str(data.link),data.days*86400))
    return {}


def invite(db,user,data):
    key=secrets.token_urlsafe(16)
    with db:
        db.execute("BEGIN IMMEDIATE")
        ensure(user!=data.peer and db.execute("""SELECT count(*) FROM members m JOIN careers c ON m.name=c.owner
            WHERE m.circle=? AND c.visible=1 AND m.name IN (?,?)
            AND NOT EXISTS(SELECT 1 FROM excluded WHERE owner=? AND target=?)""",
            (data.circle,user,data.peer,user,data.peer)).fetchone()[0]==2)
        ensure(db.execute("SELECT count(*) FROM workspaces WHERE creator=? AND state='invited'",(user,)).fetchone()[0]<10,429)
        ensure(not db.execute("""SELECT 1 FROM workspaces WHERE circle=? AND creator=? AND peer=? AND state='invited'""",
                             (data.circle,user,data.peer)).fetchone(),409)
        db.execute("INSERT INTO workspaces VALUES(?,?,?,?,?,?,'invited',NULL,NULL)",
                   (key,data.circle,user,data.peer,data.title,data.goal))
    return {"id":key}


ACCESS=""" FROM workspaces w JOIN circles c ON c.id=w.circle
    WHERE ? IN (w.creator,w.peer) AND NOT EXISTS(
    SELECT 1 FROM excluded x WHERE x.owner=w.creator AND x.target=w.peer)"""


def update(db,user,key,data):
    with db:
        db.execute("BEGIN IMMEDIATE")
        project=db.execute("SELECT w.*"+ACCESS+" AND w.id=?",(user,key)).fetchone()
        ensure(project)
        state=project["state"]
        action,value=data.action,data.value
        if action=="close":
            db.execute("DELETE FROM workspaces WHERE id=?",(key,))
        elif action=="accept":
            ensure(user==project["peer"] and state=="invited",409)
            db.execute("UPDATE workspaces SET state='active' WHERE id=?",(key,))
        elif action in ("confirm","revise"):
            ensure(state=="review" and value==project["outcome"],409)
            if action=="confirm":
                ensure(user!=project["proposer"],403)
                db.execute("UPDATE workspaces SET state='confirmed' WHERE id=?",(key,))
            else:
                db.execute("UPDATE workspaces SET state='active',outcome=NULL,proposer=NULL WHERE id=?",(key,))
        else:
            ensure(state=="active" and value,409)
            if action=="add":
                ensure(db.execute("SELECT count(*) FROM work_items WHERE project=?",(key,)).fetchone()[0]<50,429)
                db.execute("INSERT INTO work_items VALUES(?,?,?,?,0,unixepoch())",
                           (secrets.token_urlsafe(16),key,user,value))
            elif action=="toggle":
                ensure(db.execute("UPDATE work_items SET done=1-done WHERE project=? AND id=?",(key,value)).rowcount)
            elif action=="propose":
                ensure(db.execute("SELECT 1 FROM work_items WHERE project=? AND done=1",(key,)).fetchone(),409)
                db.execute("UPDATE workspaces SET state='review',outcome=?,proposer=? WHERE id=?",(value,user,key))
    return {}


def unpack(profile):
    return dict(profile,skills=json.loads(profile["skills"]),seeking=json.loads(profile["seeking"]))


def overlap(terms,skills):
    known={normalize(s) for s in skills}
    return [s for s in terms if normalize(s) in known]


def dashboard(db,user):
    db.execute("BEGIN")
    row=db.execute("SELECT * FROM careers WHERE owner=?",(user,)).fetchone()
    me=unpack(row) if row else dict(owner=user,headline="",skills=[],seeking=[],goal="Team",visible=0)
    work=rows(db,"SELECT * FROM portfolio WHERE owner=? ORDER BY title,id",user)
    peers={}
    for item in rows(db,"""SELECT p.*,m.circle,c.title FROM careers p JOIN members m ON p.owner=m.name
        JOIN circles c ON m.circle=c.id JOIN members mine ON mine.circle=m.circle AND mine.name=?
        WHERE p.visible=1 AND p.owner<>? AND NOT EXISTS(SELECT 1 FROM excluded WHERE owner=? AND target=p.owner)
        ORDER BY p.owner,c.title LIMIT 500""",user,user,user):
        peer=peers.setdefault(item["owner"],dict(unpack(item),circles=[],work=[]))
        peer["circles"].append(dict(id=item["circle"],title=item["title"]))
    for p in peers.values():
        p["offers"]=overlap(me["seeking"],p["skills"])
        p["needs"]=overlap(me["skills"],p["seeking"])
        p["common"]=overlap(me["skills"],p["skills"])
        p["score"]=2*(len(p["offers"])+len(p["needs"]))+len(p["common"])+int(me["goal"]==p["goal"])
    people=sorted(peers.values(),key=lambda p:-p["score"])[:40]
    if people:
        marks=",".join("?" for _ in people)
        for w in rows(db,f"SELECT * FROM portfolio WHERE owner IN ({marks}) ORDER BY title,id",*(p["owner"] for p in people)):
            peers[w["owner"]]["work"].append(w)
    roles=rows(db,"""SELECT o.*,c.title AS audience FROM opportunities o JOIN members m ON o.circle=m.circle
        JOIN circles c ON c.id=m.circle WHERE m.name=? AND o.expires>unixepoch()
        AND NOT EXISTS(SELECT 1 FROM excluded WHERE owner=? AND target=o.owner)
        ORDER BY o.expires,o.id LIMIT 200""",user,user)
    gaps=Counter()
    for role in roles:
        role["skills"]=json.loads(role["skills"])
        role["match"]=overlap(role["skills"],me["skills"])
        role["gaps"]=[s for s in role["skills"] if s not in role["match"]]
        gaps.update(map(normalize,role["gaps"]))
    roles.sort(key=lambda r:-len(r["match"])/max(1,len(r["skills"])))
    projects=rows(db,"SELECT w.*,c.title AS audience"+ACCESS+" ORDER BY w.title,w.id",user)
    for p in projects:
        p["tasks"]=rows(db,"SELECT * FROM work_items WHERE project=? ORDER BY created,id",p["id"])
    applications=rows(db,"""SELECT a.*,o.title,o.company,o.expires FROM applications a
        JOIN opportunities o ON o.id=a.role JOIN members m ON m.name=a.owner AND m.circle=o.circle
        WHERE a.owner=? AND NOT EXISTS(SELECT 1 FROM excluded e WHERE e.owner=a.owner AND e.target=o.owner)
        ORDER BY a.updated DESC,a.role""",user)
    return dict(watch=sources.current(db,user),applications=applications,profile=me,portfolio=work,people=people,roles=roles,gaps=gaps.most_common(3),projects=projects)


def resume(db,user):
    db.execute("BEGIN")
    profile=db.execute("SELECT * FROM careers WHERE owner=?",(user,)).fetchone()
    ensure(profile)
    lines=[dict(text="@"+user+" · "+profile["headline"],source="Professional profile · headline")]
    skills=json.loads(profile["skills"])
    if skills:
        lines.append(dict(text=", ".join(skills),source="Professional profile · self-reported skills"))
    for item in rows(db,"SELECT * FROM portfolio WHERE owner=? ORDER BY title,id",user):
        lines.append(dict(text=item["title"]+" — "+item["claim"],source=item["link"]))
    for p in rows(db,"SELECT w.*"+ACCESS+" AND w.state='confirmed' ORDER BY w.id",user):
        lines.append(dict(text=p["title"]+" — "+p["outcome"],source="Confirmed project "+p["id"]))
    return lines
