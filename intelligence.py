"""Local, permission-filtered retrieval and explicit Twin matching."""
import json
import os
import database
import math
from collections import Counter
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

import discovery
import memory
import related
from trust import ensure, rows


class Examples(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    consent: Literal[True]
    samples: list[str] = Field(min_length=2,max_length=8)


class Search(BaseModel):
    semantic: bool=Field(default=False,strict=True)
    query: str = Field(min_length=1,max_length=1300)


def vector(text):
    """Sparse term and multilingual concept frequencies, normalized for cosine search."""
    normalized=discovery.normalize(text)
    tokens="".join(" " if discovery.boundary(ch) else ch for ch in normalized).split()
    counts=Counter(tokens)
    for group in related.GROUPS:
        if any(discovery.contains(normalized,discovery.normalize(alias)) for alias in group):
            counts["concept:"+group[0]]=3
    norm=math.hypot(*counts.values()) or 1
    return {k:v/norm for k,v in counts.items()}


def similarity(a,b):
    return sum(weight*b.get(term,0) for term,weight in a.items())


def retrieve(db,user,cid,query):
    with db:
        db.execute("BEGIN IMMEDIATE")
        ensure(db.execute("SELECT 1 FROM members WHERE name=? AND circle=?",(user,cid)).fetchone())
        ensure(not memory.settings(db,user)["paused"],409)
        target=vector(query)
        found=[]
        for item in rows(db,"""SELECT m.id,m.detail,m.kind,v.features FROM memories m
            LEFT JOIN memory_vectors v ON v.memory=m.id WHERE m.owner=? AND m.expires>unixepoch()
            AND (m.scope IS NULL OR m.scope=?) ORDER BY m.rowid DESC LIMIT 24""",user,cid):
            encoded=item.pop("features")
            if encoded:
                features=json.loads(encoded)
            else:
                features=vector(item["detail"])
                db.execute("INSERT INTO memory_vectors VALUES(?,?)",(item["id"],json.dumps(features)))
            score=similarity(target,features)
            if score>0:
                found.append(dict(item,score=round(score,4)))
        return sorted(found,key=lambda m:-m["score"])[:3]


def infer(samples):
    votes=Counter()
    for sample in samples:
        s=discovery.normalize(sample)
        if any(x in s for x in ("regards","kindly","sincerely","ದಯವಿಟ್ಟು","कृपया")):
            votes["Professional"]+=1
        elif any(x in s for x in ("thank","love","!","ಧನ್ಯವಾದ","शुक्रिया","धन्यवाद")):
            votes["Warm"]+=1
        elif len(s.split())<=8:
            votes["Direct"]+=1
        else:
            votes["Neutral"]+=1
    return votes.most_common(1)[0][0]


def learn(db,user,data):
    ensure(all(1<=len(s)<=500 for s in data.samples),422)
    tone=infer(data.samples)
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""INSERT INTO twin_styles VALUES(?,?,?,unixepoch()+2592000)
          ON CONFLICT(owner) DO UPDATE SET tone=excluded.tone,samples=excluded.samples,expires=excluded.expires""",
          (user,tone,len(data.samples)))
        memory.log(db,user,"Learned a tone from supplied examples")
    return {"tone":tone}


def compatible(a,b):
    for group in related.GROUPS:
        if a in group and b in group:
            return True
    return a==b


def partners(db,user):
    pairs=rows(db,"""SELECT DISTINCT b.owner,a.seeking,a.offering,b.seeking AS needs,b.offering AS skills,c.title
        FROM twin_preferences a JOIN twin_pairing x ON x.owner=a.owner
        JOIN members m ON a.owner=m.name JOIN circles c ON m.circle=c.id
        JOIN members n ON m.circle=n.circle JOIN twin_preferences b ON b.owner=n.name
        JOIN twin_pairing y ON y.owner=b.owner
        WHERE a.owner=? AND a.owner<>b.owner AND a.paused=0 AND b.paused=0
        AND (a.scope IS NULL OR a.scope=m.circle) AND (b.scope IS NULL OR b.scope=m.circle)
        AND x.expires>unixepoch() AND y.expires>unixepoch() AND a.expires>unixepoch() AND b.expires>unixepoch()
        AND NOT EXISTS (SELECT 1 FROM excluded WHERE owner=a.owner AND target=b.owner)
        ORDER BY b.owner,c.title LIMIT 200""",user)
    results={}
    for p in pairs:
        terms=[]
        for need,skill in (("seeking","skills"),("offering","needs")):
            for t in json.loads(p[need]):
                if any(compatible(discovery.normalize(t),discovery.normalize(s)) for s in json.loads(p[skill])):
                    terms.append(t)
        if terms:
            results.setdefault(p["owner"],dict(name=p["owner"],circle=p["title"],topics=terms))
    return sorted(results.values(),key=lambda r:-len(r["topics"]))[:5]


def overview(db,user):
    style=db.execute("SELECT tone,samples,expires FROM twin_styles WHERE owner=? AND expires>unixepoch()",(user,)).fetchone()
    pairing=db.execute("SELECT expires FROM twin_pairing WHERE owner=? AND expires>unixepoch()",(user,)).fetchone()
    grants=rows(db,"""SELECT id,intro,mode,phrase,reply,remaining,expires,
        (SELECT count(*) FROM twin_tasks WHERE permission=g.id) AS pending
        FROM twin_grants g WHERE owner=? AND state='active' AND expires>unixepoch()""",user)
    receipts=rows(db,"""SELECT permission,action,created,message_seq FROM twin_receipts
        WHERE owner=? ORDER BY created DESC,message_seq DESC LIMIT 20""",user)
    return dict(style=dict(style) if style else None,pairing=pairing[0] if pairing else None,
                partners=partners(db,user) if pairing else [],grants=grants,receipts=receipts)


def semantic_retrieve(db,user,cid,query):
    """Opt-in hybrid search on the caller's eligible, immutable memory IDs."""
    from fastapi import HTTPException
    model=related.model_name()
    ensure(model,409)

    def candidates():
        ensure(db.execute("SELECT 1 FROM members WHERE name=? AND circle=?",(user,cid)).fetchone())
        ensure(not memory.settings(db,user)["paused"],409)
        return rows(db,"""SELECT m.id,m.detail,m.kind,v.embedding FROM memories m
            LEFT JOIN semantic_cache v ON v.memory=m.id AND v.model=?
            WHERE m.owner=? AND m.expires>unixepoch() AND (m.scope IS NULL OR m.scope=?)
            ORDER BY m.rowid DESC LIMIT 24""",model,user,cid)

    with db:
        eligible=candidates()
    if not eligible:
        return []
    try:
        # No database transaction or write lock during inference.
        target=related.embed([query])[query]
        vectors={}
        missing=[]
        for card in eligible:
            if card["embedding"]:
                cached=related.unit(json.loads(card["embedding"]))
                if len(cached)==len(target):
                    vectors[card["id"]]=cached
                    continue
            missing.append(card)
        for start in range(0,len(missing),16):
            batch=missing[start:start+16]
            answers=related.embed([c["detail"] for c in batch])
            for card in batch:
                v=answers[card["detail"]]
                if len(v)!=len(target):
                    raise ValueError("Embedding dimension changed")
                vectors[card["id"]]=v
    except related.MODEL_ERRORS as exc:
        raise HTTPException(502,"Embedding model unavailable. Try standard suggestions.") from exc
    with db:
        db.execute("BEGIN IMMEDIATE")
        latest=candidates()
        ensure(model==related.model_name() and [c["id"] for c in latest]==[c["id"] for c in eligible],409)
        for card in missing:
            db.execute("""INSERT INTO semantic_cache VALUES(?,?,?) ON CONFLICT(memory)
                DO UPDATE SET model=excluded.model,embedding=excluded.embedding""",
                (card["id"],model,json.dumps(vectors[card["id"]])))
        # Each user has at most 24 active cards. Exact cosine avoids approximate
        # index misses when the eligible subset is small. Reuse the cache FK.
        distances={}
        if os.getenv("TWIN_PGVECTOR")=="1":
            ensure(isinstance(db,database.Pg),503)
            distances=dict((r[0],r[1]) for r in db.execute("""
                SELECT v.memory,1-(CAST(v.embedding AS vector) <=> CAST(? AS vector))
                FROM semantic_cache v JOIN memories m ON m.id=v.memory
                WHERE v.model=? AND m.owner=? AND m.expires>unixepoch()
                AND (m.scope IS NULL OR m.scope=?)""",(json.dumps(target),model,user,cid)))
            ensure(set(distances)==set(vectors),409)
        lexical=vector(query)
        results=[]
        for card in latest:
            card.pop("embedding")
            exact=similarity(lexical,vector(card["detail"]))
            cosine=distances[card["id"]] if distances else sum(x*y for x,y in zip(target,vectors[card["id"]]))
            if exact>0 or cosine>=.78:
                results.append(dict(card,score=round(.45*exact+.55*max(0,cosine),4)))
        return sorted(results,key=lambda m:-m["score"])[:3]
