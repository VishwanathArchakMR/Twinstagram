"""Private daily recommendations. Only post references and feedback survive a run."""
import secrets
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

import intelligence
import memory
import operations
import related
import trust


class Form(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)


class Start(Form):
    card:str=Field(min_length=1,max_length=64,pattern=r"^[a-zA-Z0-9_-]+$")
    circle:str=Field(min_length=1,max_length=64,pattern=r"^[a-zA-Z0-9_-]+$")
    kind:Literal["Offer","Request"]
    consent:bool


class Revision(Form):
    revision:str=Field(min_length=1,max_length=64,pattern=r"^[a-zA-Z0-9_-]+$")


class Semantic(Revision):
    consent:bool


class Vote(Revision):
    post:str=Field(min_length=1,max_length=64,pattern=r"^[a-zA-Z0-9_-]+$")
    helpful:bool


def version():
    return secrets.token_hex(16)


def allowed(db,user):
    paused=db.execute("SELECT 1 FROM twin_preferences WHERE owner=? AND paused=1",(user,)).fetchone()
    return (not paused and not memory.settings(db,user)["paused"] and not trust.restricted(db,user,"automation")
            and operations.enabled(db,user,"automation"))


def start(db,user,data):
    trust.ensure(data.consent,403)
    with db:
        db.execute("BEGIN IMMEDIATE")
        trust.ensure(allowed(db,user),403)
        card=db.execute("""SELECT m.id FROM memories m JOIN members j ON j.name=m.owner
            WHERE m.owner=? AND m.id=? AND j.circle=? AND (m.scope IS NULL OR m.scope=j.circle)
            AND m.expires>unixepoch()""",(user,data.card,data.circle)).fetchone()
        trust.ensure(card,404)
        trust.ensure(not db.execute("SELECT 1 FROM twin_briefs WHERE owner=? AND expires>unixepoch()",(user,)).fetchone(),409)
        db.execute("DELETE FROM twin_briefs WHERE owner=?",(user,))
        db.execute("""INSERT INTO twin_briefs(owner,circle,card,kind,revision,expires,due)
            SELECT owner,?,id,?,?,CASE WHEN expires<unixepoch()+604800 THEN expires ELSE unixepoch()+604800 END,
            unixepoch() FROM memories WHERE id=? AND owner=?""",(data.circle,data.kind,version(),data.card,user))
        memory.log(db,user,"Started a private daily brief")
    return {}


def state(db,user):
    row=db.execute("""SELECT b.*,m.detail FROM twin_briefs b JOIN memories m ON m.id=b.card AND m.owner=b.owner
        JOIN members j ON j.circle=b.circle AND j.name=b.owner
        WHERE b.owner=? AND b.expires>unixepoch() AND m.expires>unixepoch()
        AND (m.scope IS NULL OR m.scope=b.circle)""",(user,)).fetchone()
    if not row or not allowed(db,user):
        return None
    # Reuse the same visibility checks for display, learning and refresh.
    posts=trust.rows(db,"""SELECT p.id,p.author,p.topic,i.position,i.vote,i.reason,
        NOT EXISTS(SELECT 1 FROM restrictions r WHERE r.owner=p.author AND r.capability='models') AS model_ok
        FROM visible_posts p LEFT JOIN brief_items i ON i.post=p.id AND i.owner=?
        WHERE p.circle=? AND p.kind=? AND p.author<>? AND p.published>=unixepoch()-2592000
        AND NOT EXISTS(SELECT 1 FROM excluded e WHERE e.owner=? AND e.target=p.author)
        AND NOT EXISTS(SELECT 1 FROM twin_hidden h WHERE h.owner=? AND h.post=p.id)
        AND NOT EXISTS(SELECT 1 FROM intros t WHERE t.guest=? AND t.post=p.id)
        ORDER BY p.published DESC,p.rowid DESC LIMIT 40""",user,row["circle"],row["kind"],user,user,user,user)
    return dict(row),posts


def view(db,user):
    db.execute("BEGIN")
    snapshot=state(db,user)
    if not snapshot:
        return {}
    brief,posts=snapshot
    for item in posts:
        item.pop("model_ok")
    brief.pop("owner")
    brief.pop("detail")
    brief["items"]=sorted((p for p in posts if p["position"] is not None and p["vote"]!=-1),
                          key=lambda p:p["position"])
    return brief


def change(db,user,data):
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not isinstance(data,Vote):
            db.execute("DELETE FROM twin_briefs WHERE owner=?",(user,))
            memory.log(db,user,"Stopped daily brief and cleared feedback")
            return {}
        snapshot=state(db,user)
        trust.ensure(snapshot and snapshot[0]["revision"]==data.revision,409)
        trust.ensure(any(p["id"]==data.post and p["position"] is not None and p["vote"]!= -1
                         for p in snapshot[1]),404)
        db.execute("UPDATE brief_items SET vote=? WHERE owner=? AND post=?",
                   (1 if data.helpful else -1,user,data.post))
        db.execute("UPDATE twin_briefs SET revision=?,due=unixepoch() WHERE owner=?",(version(),user))
    return {}


def features_for(text):
    terms=intelligence.vector(text)
    for word in ("a","an","and","at","for","from","i","in","is","my","of","on","or","the","to","with"):
        terms.pop(word,None)
    return terms


def rank(brief,posts,semantic):
    query=brief["detail"]
    target=features_for(query)
    features={p["id"]:features_for(p["topic"]) for p in posts}
    examples=[(features[p["id"]],p["vote"]) for p in posts if p["vote"]]
    scores={}
    if semantic:
        labels=[query]
        budget=3360-len(query)
        for p in posts:
            if p["model_ok"] and p["vote"]!=-1 and len(p["topic"])<=budget and p["topic"] not in labels:
                labels.append(p["topic"])
                budget-=len(p["topic"])
        vectors=related.embed(labels)
        scores={topic:sum(a*b for a,b in zip(vectors[query],vectors[topic])) for topic in labels}
    ranked=[]
    for p in posts:
        if p["vote"]==-1:
            continue
        v=features[p["id"]]
        base=intelligence.similarity(target,v)
        semantic_score=scores.get(p["topic"],0) if p["model_ok"] else 0
        if base<.15 and semantic_score<.78:
            continue
        # Bounded relevance feedback cannot promote an unrelated post on its own.
        delta=sum(sign*intelligence.similarity(v,x) for x,sign in examples)/max(1,len(examples))
        reason="Related meaning" if semantic_score>=.78 else "Shared terms"
        if reason=="Shared terms":
            shared=sorted(k for k in target.keys() & v.keys() if not k.startswith("concept:"))
            reason="Shared terms · "+", ".join(shared[:3]) if shared else "Related terms across languages or aliases"
        if delta>.05:
            reason+=" · Similar to helpful posts"
        ranked.append((max(base,semantic_score if semantic_score>=.78 else 0)+.25*delta,p["id"],reason))
    return sorted(ranked,key=lambda entry:-entry[0])[:5]


def refresh(db,user,revision,reserve=None):
    with db:
        snapshot=state(db,user)
        trust.ensure(snapshot and snapshot[0]["revision"]==revision,409)
    brief,posts=snapshot
    if reserve:
        trust.ensure(related.model_name(),409)
        trust.ensure(any(p["vote"]!=-1 and p["model_ok"] for p in posts),409)
        reserve(db,user)
    try:
        ranked=rank(brief,posts,bool(reserve))
    except (*related.MODEL_ERRORS,AttributeError,RecursionError) as exc:
        raise HTTPException(502,"Embedding failed. Your previous brief is unchanged.") from exc
    with db:
        db.execute("BEGIN IMMEDIATE")
        if reserve:
            trust.require_allowed(db,user,"models")
        trust.ensure(state(db,user)==snapshot,409)
        eligible=[p["id"] for p in posts]
        if eligible:
            slots=",".join("?" for _ in eligible)
            db.execute(f"DELETE FROM brief_items WHERE owner=? AND (vote=0 OR post NOT IN ({slots}))",
                       (user,*eligible))
        else:
            db.execute("DELETE FROM brief_items WHERE owner=?",(user,))
        db.execute("UPDATE brief_items SET position=NULL,reason=NULL WHERE owner=?",(user,))
        for pos,(_,pid,reason) in enumerate(ranked):
            db.execute("""INSERT INTO brief_items(owner,post,position,reason) VALUES(?,?,?,?)
                ON CONFLICT(owner,post) DO UPDATE SET position=excluded.position,reason=excluded.reason""",
                (user,pid,pos,reason))
        db.execute("""UPDATE twin_briefs SET revision=?,refreshed=unixepoch(),due=unixepoch()+86400,
            engine=? WHERE owner=?""",(version(),"Hybrid" if reserve else "Local",user))
    return {}


def process(db):
    row=db.execute("""SELECT owner,revision FROM twin_briefs WHERE expires>unixepoch() AND due<=unixepoch()
        ORDER BY due,owner LIMIT 1""").fetchone()
    if not row:
        return False
    try:
        refresh(db,row[0],row[1])
    except HTTPException as exc:
        if exc.status_code!=409:
            raise
        with db:
            db.execute("UPDATE twin_briefs SET due=unixepoch()+60 WHERE owner=? AND revision=?",(row[0],row[1]))
    return True


def reset_feedback(db,user,data):
    with db:
        db.execute("BEGIN IMMEDIATE")
        snapshot=state(db,user)
        trust.ensure(snapshot and snapshot[0]["revision"]==data.revision,409)
        db.execute("DELETE FROM brief_items WHERE owner=?",(user,))
        db.execute("""UPDATE twin_briefs SET revision=?,due=unixepoch(),refreshed=NULL,engine=NULL
                      WHERE owner=?""",(version(),user))
        memory.log(db,user,"Cleared daily brief ratings")
    return {}
