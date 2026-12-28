"""Social graph and circle-authorized feeds."""
import media
import secrets
import time
import unicodedata
from collections import Counter
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from trust import ensure, rows, restricted


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Profile(Form):
    focus: str=Field(default="",max_length=64,pattern=r"^[^\x00]*$")
    accent: Literal["Forest","Plum","Ocean"]="Forest"
    avatar: str|None=Field(None,max_length=64)
    cover: str|None=Field(None,max_length=64)
    display: str = Field(min_length=1,max_length=48)
    bio: str = Field(default="",max_length=240)


class Moment(Form):
    photo: str|None=Field(None,max_length=64)
    alt: str=Field("",max_length=240)
    kind: Literal["Story","Event"]
    title: str = Field(min_length=1,max_length=42)
    body: str = Field(min_length=1,max_length=500)
    starts: int | None = Field(None,ge=0,le=4102444800)


def people(db,user):
    return rows(db,"""SELECT DISTINCT a.name,coalesce(p.display,a.name) AS display,coalesce(p.bio,'') AS bio,p.focus,p.accent,
        EXISTS(SELECT 1 FROM following f WHERE f.owner=? AND f.target=a.name) AS followed,
        (SELECT CASE WHEN status='friends' THEN status WHEN sender=a.name THEN 'incoming' ELSE 'sent' END
         FROM friendships WHERE (sender=a.name AND recipient=?) OR (recipient=a.name AND sender=?) LIMIT 1) AS relation
        FROM members a JOIN members b ON a.circle=b.circle LEFT JOIN profiles p ON p.owner=a.name
        WHERE b.name=? AND a.name<>? AND NOT EXISTS(SELECT 1 FROM excluded WHERE owner=? AND target=a.name)
        ORDER BY a.name""",user,user,user,user,user,user)


def relation(db,user,target,action):
    with db:
        db.execute("BEGIN IMMEDIATE")
        peer=next((p for p in people(db,user) if p["name"]==target),None)
        ensure(peer)
        if action in ("follow","request"):
            capability="followers" if action=="follow" else "requests"
            ensure(not restricted(db,target,capability),403)
        if action=="follow":
            db.execute("INSERT OR IGNORE INTO following VALUES(?,?)",(user,target))
        elif action=="unfollow":
            db.execute("DELETE FROM following WHERE owner=? AND target=?",(user,target))
        elif action=="request":
            ensure(not peer["relation"],409)
            db.execute("INSERT INTO friendships VALUES(?,?,'pending')",(user,target))
        elif action=="accept":
            ensure(db.execute("""UPDATE friendships SET status='friends'
                WHERE sender=? AND recipient=? AND status='pending'""",(target,user)).rowcount,409)
        else:
            db.execute("DELETE FROM friendships WHERE (sender=? AND recipient=?) OR (sender=? AND recipient=?)",
                       (user,target,target,user))
    return {}


def publish(db,user,cid,data):
    now=int(time.time())
    event=data.kind=="Event"
    ensure((event and data.starts and data.starts>now) or (not event and data.starts is None),422)
    pid=secrets.token_urlsafe(18)
    with db:
        db.execute("BEGIN IMMEDIATE")
        ensure(db.execute("SELECT 1 FROM members WHERE circle=? AND name=?",(cid,user)).fetchone())
        ensure(db.execute("SELECT count(*) FROM posts WHERE author=? AND published>unixepoch()-60",(user,)).fetchone()[0]<30,429)
        db.execute("INSERT INTO posts VALUES(?,?,?,?,?,?,'Original',?)",(pid,cid,user,data.kind,data.title,data.body,now))
        media.attach(db,user,pid,data)
        db.execute("INSERT INTO moments VALUES(?,?,?)",(pid,data.starts,None if event else now+86400))
        if event:
            import runtime,worker,discovery
            if runtime.ASYNC:
                worker.enqueue(db,pid)
            else:
                discovery.on_publish(db,pid)
    return {"id":pid}


ACCESS = """ FROM visible_posts p JOIN members m ON m.circle=p.circle
    JOIN circles c ON c.id=p.circle LEFT JOIN moments t ON t.post=p.id
    LEFT JOIN saved s ON s.post=p.id AND s.owner=m.name
    WHERE m.name=? AND NOT EXISTS (SELECT 1 FROM excluded x WHERE x.owner=m.name AND x.target=p.author)"""


def comment_key(value):
    text=unicodedata.normalize("NFKC",value).casefold()
    return " ".join("".join(c for c in text if unicodedata.category(c)!="Cf").split())


def interact(db,user,pid,action,value):
    with db:
        db.execute("BEGIN IMMEDIATE")
        item=db.execute("SELECT p.kind,t.starts"+ACCESS+" AND p.id=?",(user,pid)).fetchone()
        ensure(item)
        if action=="comment":
            ensure(value and len(value)<=500,422)
            recent=rows(db,"SELECT body FROM comments WHERE owner=? AND created>unixepoch()-60 LIMIT 20",user)
            ensure(len(recent)<20,429)
            signature=comment_key(value)
            ensure(signature,422)
            if sum(comment_key(row["body"])==signature for row in recent)>=3:
                from fastapi import HTTPException
                raise HTTPException(429,"Repeated comment. Wait a minute before posting again.")
            db.execute("INSERT INTO comments VALUES(?,?,?,?,unixepoch())",(secrets.token_urlsafe(18),pid,user,value))
        elif action=="react":
            ensure(value in ("","Thanks","Support","Celebrate"),422)
            db.execute("DELETE FROM reactions WHERE post=? AND owner=?",(pid,user))
            if value:
                db.execute("INSERT INTO reactions VALUES(?,?,?)",(pid,user,value))
        elif action=="save":
            ensure(item["kind"]!="Story" and len(value)<=40,422)
            db.execute("DELETE FROM saved WHERE post=? AND owner=?",(pid,user))
            if value:
                db.execute("INSERT INTO saved VALUES(?,?,?)",(pid,user,value))
        else:
            ensure(item["kind"]=="Event" and item["starts"]>time.time(),409)
            ensure(value in ("yes","no"),422)
            db.execute("DELETE FROM attendance WHERE post=? AND owner=?",(pid,user))
            if value=="yes":
                db.execute("INSERT INTO attendance VALUES(?,?)",(pid,user))
    return {}


def folded(text):
    return unicodedata.normalize("NFC", text.casefold())


def matches_query(terms, text, hashtags, author):
    for term in terms:
        if term.startswith("#"):
            if term not in hashtags:
                return False
        elif term.startswith("@"):
            if term[1:] != folded(author):
                return False
        elif term not in text:
            return False
    return True


def tags(text):
    result=set()
    for part in folded(text).split():
        if part.startswith("#"):
            tag=""
            for ch in part[1:]:
                if ch!="_" and not ch.isalnum() and not unicodedata.category(ch).startswith("M"):
                    break
                tag+=ch
            if tag:
                result.add("#"+tag[:48])
    return result


def feed(db,user,mode,q,folder,pid,page=0,scope="",days=0,boundary=0,offset_id=0):
    import community
    prefs=community.settings(db,user)
    peers=people(db,user)
    me=db.execute("SELECT display,bio,focus,accent FROM profiles WHERE owner=?",(user,)).fetchone()
    result=dict(preferences=prefs,profile=dict(me) if me else dict(display=user,bio=""),people=peers)
    people_map={p["name"]:p for p in peers}
    for r in rows(db,"""SELECT owner,slot FROM portraits WHERE owner=? OR owner IN
          (SELECT a.name FROM members a JOIN members b ON a.circle=b.circle WHERE b.name=?)""",user,user):
        target=result["profile"] if r["owner"]==user else people_map.get(r["owner"])
        if target is not None:
            target[r["slot"]]=True
    sql="""SELECT p.id,p.body,p.topic,p.author,p.kind,p.published,p.engine,c.title,t.starts,t.expires,s.folder,
        p.rowid AS position,c.owner=m.name AS manager,
        EXISTS(SELECT 1 FROM circle_options o WHERE o.circle=c.id AND o.pinned=p.id) AS pinned,
        EXISTS(SELECT 1 FROM reposts r WHERE r.post=p.id AND r.owner=m.name) AS reposted,
        (SELECT r.owner FROM reposts r WHERE r.post=p.id AND NOT EXISTS
        (SELECT 1 FROM excluded x WHERE x.owner=m.name AND x.target=r.owner)
        ORDER BY r.created DESC,r.owner LIMIT 1) AS shared_by"""+ACCESS
    args=[user]
    if pid:
        sql+=" AND p.id=?"
        args.append(pid)
    elif mode=="following":
        sql+=" AND EXISTS(SELECT 1 FROM following f WHERE f.owner=m.name AND f.target=p.author)"
    elif mode=="saved":
        sql+=" AND s.folder IS NOT NULL"
        if folder:
            sql+=" AND s.folder=?"
            args.append(folder)
    elif mode=="stories":
        sql+=" AND p.kind='Story' AND t.expires>unixepoch()"
    elif mode=="reposts":
        sql+=" AND EXISTS(SELECT 1 FROM reposts r WHERE r.post=p.id AND NOT EXISTS(SELECT 1 FROM excluded x WHERE x.owner=m.name AND x.target=r.owner))"
    elif mode=="reels":
        sql+=" AND p.kind='Reel'"
    elif mode in ("events","attending"):
        sql+=" AND t.starts>unixepoch()"
        if mode=="attending":
            sql+=" AND EXISTS(SELECT 1 FROM attendance a WHERE a.post=p.id AND a.owner=m.name)"
    if days and not pid:
        sql+=" AND p.published>=unixepoch()-?"
        args.append(days*86400)
    if scope and not pid:
        sql+=" AND p.circle=?"
        args.append(scope)
    events=mode in ("events","attending") and not pid
    ordering="t.starts ASC" if events else "p.published DESC"
    if boundary and not pid:
        sql+=(" AND (t.starts>? OR (t.starts=? AND p.rowid<?))" if events else
              " AND (p.published<? OR (p.published=? AND p.rowid<?))")
        args.extend([boundary,boundary,offset_id])
    posts=rows(db,sql+" ORDER BY "+ordering+",p.rowid DESC LIMIT 301",*args)
    result["cursor"]=None
    if len(posts)>300:
        posts.pop()
        last=posts[-1]
        result["cursor"]=dict(boundary=last["starts" if events else "published"],offset_id=last["position"])
    trends=Counter()
    contributors=set()
    momentum=Counter()
    now=time.time()
    matches=[]
    terms=folded(q).split()
    result["folders"]=sorted({p["folder"] for p in posts if p["folder"]})
    if mode=="saved" and not pid:
        result["folders"]=[r[0] for r in db.execute("SELECT DISTINCT s.folder"+ACCESS+
            " AND s.folder IS NOT NULL ORDER BY s.folder",(user,))]
    for p in posts:
        text=p["topic"]+" "+p["body"]
        hashtags=tags(text)
        p.pop("position")
        if not pid and mode!="saved" and p["author"]!=user and hashtags.intersection(prefs["muted"]):
            continue
        p["interests"]=sorted(hashtags.intersection(prefs["interests"]))
        age=now-p["published"]
        if age<604800:
            for tag in sorted(hashtags):
                trends[tag]+=1
                key=(tag,p["author"])
                if key not in contributors:
                    contributors.add(key)
                    momentum[tag]+=3 if age<21600 else 2 if age<86400 else 1
        peer=people_map.get(p["author"],{})
        p["display"]=peer.get("display",result["profile"]["display"] if p["author"]==user else p["author"])
        searchable=folded(" ".join((text,p["display"],p["author"],p["title"])))
        if not matches_query(terms,searchable,hashtags,p["author"]):
            continue
        if folder and p["folder"]!=folder:
            continue
        p["priority"]=2 if peer.get("relation")=="friends" else int(peer.get("followed",0))
        matches.append(p)
    if mode in ("personal","reels"):
        # Keep reverse chronology for ties. Give each author a first turn.
        turns=Counter()
        def rank(post):
            author=post["author"]
            turn=turns[author]
            turns[author]+=1
            booster=people_map.get(post["shared_by"],{})
            score=post["priority"]+min(2,len(post["interests"]))+int(bool(booster.get("followed")))
            return (-int(post["pinned"]),-score,turn)
        matches.sort(key=rank)
    result["matched"]=len(matches)
    result["at_limit"]=bool(result["cursor"])
    page=min(page,max(0,(len(matches)-1)//15))
    result["page"]=page
    result["more"]=len(matches)>(page+1)*15
    result["posts"]=matches[page*15:page*15+15]
    result["trends"]=[(tag,trends[tag]) for tag,_ in momentum.most_common(6)]
    by_id={p["id"]:p for p in result["posts"]}
    for p in by_id.values():
        p.update(comments=[],comment_count=0,counts={},mine="",going=False,total=0)
    if by_id:
        marks=",".join("?" for _ in by_id)
        for a in rows(db,f"SELECT post,alt FROM post_photos WHERE post IN ({marks})",*by_id):
            by_id[a["post"]]["photo"]=a["alt"]
        for a in rows(db,f"""SELECT p.post,p.alt,s.slot,s.mime FROM studio_projects p
             JOIN studio_assets s ON s.project=p.id WHERE p.post IN ({marks}) AND s.slot>=0
             AND p.state='published' ORDER BY s.slot""",*by_id):
            by_id[a["post"]].setdefault("assets",[]).append(a)
        visible=f"""post IN ({marks}) AND NOT EXISTS(
            SELECT 1 FROM excluded x WHERE x.owner=? AND x.target=a.owner)"""
        preview=db.execute(f"""SELECT post,id,owner,body,created,amount FROM (
            SELECT post,id,owner,body,created,count(*) OVER(PARTITION BY post) AS amount,
            row_number() OVER(PARTITION BY post ORDER BY created DESC,id DESC) AS ordinal
            FROM comments a WHERE {visible}) ranked WHERE ordinal<=20 ORDER BY post,ordinal""",(*by_id,user))
        for row in preview:
            comment=dict(row)
            post=by_id[row["post"]]
            post["comment_count"]=comment.pop("amount")
            post["comments"].append(comment)
        for table,extra in (("reactions",",emoji"),("attendance","")):
            records=db.execute(f"""SELECT post{extra},count(*) AS amount,
                max(CASE WHEN owner=? THEN 1 ELSE 0 END) AS mine
                FROM {table} a WHERE {visible} GROUP BY post{extra}""",(user,*by_id,user))
            for row in records:
                p=by_id[row["post"]]
                if table=="attendance":
                    p.update(total=row["amount"],going=bool(row["mine"]))
                else:
                    p["counts"][row["emoji"]]=row["amount"]
                    if row["mine"]:
                        p["mine"]=row["emoji"]
    return result


def discussion(db,user,pid,before,anchor):
    db.execute("BEGIN")
    ensure(db.execute("SELECT 1"+ACCESS+" AND p.id=?",(user,pid)).fetchone())
    ensure(0<before<=4102444800 and 0<len(anchor)<=64 and "\x00" not in anchor,422)
    items=rows(db,"""SELECT id,owner,body,created FROM comments a
        WHERE post=? AND (created<? OR (created=? AND id<?))
        AND NOT EXISTS(SELECT 1 FROM excluded x WHERE x.owner=? AND x.target=a.owner)
        ORDER BY created DESC,id DESC LIMIT 21""",pid,before,before,anchor,user)
    return dict(items=items[:20],more=len(items)>20)
