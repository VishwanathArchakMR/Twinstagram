"""Private spatial boards. Only explicitly signed cards can leave a circle through a grant."""
import base64
import hashlib
import json
import secrets
import time
from typing import Literal

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils
from fastapi import HTTPException
from pydantic import BaseModel,ConfigDict,Field

from trust import audit,ensure,rows


class Form(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)


class Package(Form):
    format: Literal["twinstagram.card.v1"]
    id: str=Field(max_length=50)
    circle: str=Field(max_length=50)
    owner: str=Field(max_length=24)
    cell: int=Field(ge=0,le=24)
    body: str=Field(min_length=1,max_length=240)
    did: str=Field(pattern=r"^did:jwk:[A-Za-z0-9_-]{80,400}$")
    signature: str=Field(pattern=r"^[A-Za-z0-9_-]{86}$")


class Command(Form):
    action: Literal["join","move","ping","leave","add","archive","erase","sign","verify","restore",
                    "retract","connect","revoke","propose","yes","no","close"]
    target: str=Field(default="",max_length=50)
    cell: int=Field(default=12,ge=0,le=24)
    color: Literal["Mint","Coral","Sky","Amber"]="Mint"
    gesture: Literal["Ready","Wave","Thinking","Celebrate"]="Ready"
    text: str=Field(default="",max_length=240,pattern=r"^[^\x00]*$")
    package: Package|None=None


def decode(value):
    return base64.urlsafe_b64decode(value+"="*(-len(value)%4))


def verified(card,p):
    ensure(p and all(card[k]==getattr(p,k) for k in ("id","circle","owner","cell","body")),422)
    try:
        jwk=json.loads(decode(p.did[8:]))
        if set(jwk)!={"kty","crv","x","y"} or jwk["kty"]!="EC" or jwk["crv"]!="P-256":
            raise ValueError
        x,y=(int.from_bytes(decode(jwk[k]),"big") for k in ("x","y"))
        key=ec.EllipticCurvePublicNumbers(x,y,ec.SECP256R1()).public_key()
        payload=json.dumps([p.format,p.id,p.circle,p.owner,p.cell,p.body,p.did],
                           ensure_ascii=False,separators=(",",":")).encode()
        raw=decode(p.signature)
        signature=utils.encode_dss_signature(int.from_bytes(raw[:32],"big"),int.from_bytes(raw[32:],"big"))
        key.verify(signature,payload,ec.ECDSA(hashes.SHA256()))
    except (ValueError,TypeError,KeyError,AttributeError,InvalidSignature,OverflowError):
        raise HTTPException(422,"Invalid card signature")
    return p.model_dump_json()


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def shared(db,auth):
    ensure(auth.startswith("Bearer "),401)
    record=db.execute("""SELECT c.proof FROM orbit_links l JOIN orbit_cards c ON l.card=c.id
       JOIN sessions s ON s.token=l.token WHERE l.digest=? AND l.expires>unixepoch()
       AND s.expires>unixepoch() AND s.name=c.owner AND c.archived=0""",(digest(auth[7:]),)).fetchone()
    ensure(record and record["proof"])
    return json.loads(record["proof"])


def access(db,cid,user):
    ensure(db.execute("SELECT 1 FROM members WHERE circle=? AND name=?",(cid,user)).fetchone())


VISIBLE=""" AND NOT EXISTS(SELECT 1 FROM excluded e WHERE e.owner=? AND e.target=t.owner)"""


def board(db,cid,user,token,started=False):
    if not started:
        db.execute("BEGIN")
    access(db,cid,user)
    people=rows(db,"""SELECT t.owner,t.cell,t.color,t.gesture,t.token=? AS current FROM orbit_presence t
        JOIN sessions s ON s.token=t.token WHERE t.circle=? AND t.expires>unixepoch() AND s.expires>unixepoch()"""
        +VISIBLE+" ORDER BY t.owner",token,cid,user)
    joined=any(p["current"] for p in people)
    if not joined:
        return dict(joined=False)
    cards=rows(db,"""SELECT t.* FROM orbit_cards t WHERE t.circle=? AND (t.archived=0 OR t.owner=?)"""
               +VISIBLE+" ORDER BY t.cell,t.id",cid,user,user)
    for c in cards:
        c["proof"]=json.loads(c["proof"]) if c["proof"] and not c["archived"] else None
    links=rows(db,"""SELECT l.id,l.card,l.label,l.expires FROM orbit_links l JOIN orbit_cards c ON c.id=l.card
        JOIN sessions s ON s.token=l.token WHERE c.circle=? AND c.owner=? AND l.expires>unixepoch()
        AND s.expires>unixepoch() ORDER BY l.id""",cid,user)
    polls=rows(db,"""SELECT t.*,v.choice AS mine FROM orbit_polls t LEFT JOIN orbit_votes v
        ON v.poll=t.id AND v.owner=? WHERE t.circle=?"""+VISIBLE+" ORDER BY t.created DESC,t.id",user,cid,user)
    from live import call_state
    return dict(joined=True,people=people,cards=cards,links=links,polls=polls,conference=call_state(db,cid,user))


def command(db,cid,user,token,d):
    with db:
        db.execute("BEGIN IMMEDIATE")
        access(db,cid,user)
        action=d.action
        now=int(time.time())
        key=secrets.token_urlsafe(18)
        text=d.text.strip()
        if action=="join":
            db.execute("""INSERT INTO orbit_presence VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(circle,owner) DO UPDATE SET token=excluded.token,cell=excluded.cell,
                color=excluded.color,gesture=excluded.gesture,expires=excluded.expires""",
                (cid,user,token,d.cell,d.color,d.gesture,now+60))
            return {}
        where=" WHERE circle=? AND owner=? AND token=?"
        args=(cid,user,token)
        if action=="leave":
            db.execute("DELETE FROM orbit_presence"+where,args)
            return {}
        me=db.execute("SELECT cell FROM orbit_presence"+where+" AND expires>unixepoch()",args).fetchone()
        ensure(me,409)
        if action=="move":
            db.execute("UPDATE orbit_presence SET cell=?,color=?,gesture=?,expires=?"+where,
                       (d.cell,d.color,d.gesture,now+60,*args))
        elif action=="ping":
            db.execute("UPDATE orbit_presence SET expires=?"+where,(now+60,*args))
        elif action=="add":
            ensure(text,422)
            ensure(db.execute("SELECT count(*) FROM orbit_cards WHERE circle=? AND owner=?",(cid,user)).fetchone()[0]<20,429)
            db.execute("INSERT INTO orbit_cards(id,circle,owner,cell,body) VALUES(?,?,?,?,?)",
                       (key,cid,user,me["cell"],text))
            return {"id":key}
        elif action=="revoke":
            ensure(db.execute("""DELETE FROM orbit_links WHERE id=? AND card IN
                (SELECT id FROM orbit_cards WHERE circle=? AND owner=?)""",(d.target,cid,user)).rowcount)
            audit(db,user,"Revoked Orbit connection")
        elif action=="propose":
            ensure(text,422)
            ensure(db.execute("SELECT count(*) FROM orbit_polls WHERE circle=? AND owner=? AND closed IS NULL",
                              (cid,user)).fetchone()[0]<3,429)
            db.execute("INSERT INTO orbit_polls(id,circle,owner,question,created) VALUES(?,?,?,?,?)",
                       (key,cid,user,text,now))
            return {"id":key}
        elif action in ("yes","no","close"):
            poll=db.execute("SELECT * FROM orbit_polls t WHERE t.id=? AND t.circle=?"+VISIBLE,
                            (d.target,cid,user)).fetchone()
            ensure(poll)
            ensure(poll["closed"] is None,409)
            if action=="close":
                ensure(poll["owner"]==user,403)
                totals=db.execute("SELECT count(*),sum(choice) FROM orbit_votes WHERE poll=?",(d.target,)).fetchone()
                count,yes=totals[0],totals[1]
                ensure(count>=2,409)
                db.execute("UPDATE orbit_polls SET closed=?,yes_count=?,no_count=? WHERE id=?",
                           (now,yes,count-yes,d.target))
            else:
                db.execute("""INSERT INTO orbit_votes VALUES(?,?,?,?) ON CONFLICT(poll,owner)
                    DO UPDATE SET choice=excluded.choice""",(d.target,cid,user,int(action=="yes")))
        else:
            card=db.execute("SELECT * FROM orbit_cards t WHERE t.id=? AND t.circle=?"+VISIBLE,
                            (d.target,cid,user)).fetchone()
            ensure(card and (not card["archived"] or card["owner"]==user))
            if action=="verify":
                ensure(not card["archived"] and card["proof"] and verified(card,d.package)==card["proof"],409)
                return {"verified":True}
            ensure(card["owner"]==user,403)
            if action=="sign":
                ensure(not card["proof"] and not card["archived"],409)
                db.execute("UPDATE orbit_cards SET proof=? WHERE id=?",(verified(card,d.package),d.target))
            elif action=="restore":
                ensure(card["archived"] and d.package,409)
                proof=verified(dict(card,body=d.package.body),d.package)
                ensure(digest(proof)==card["proof"],409)
                db.execute("UPDATE orbit_cards SET archived=0,body=?,proof=? WHERE id=?",
                           (d.package.body,proof,d.target))
            elif action=="connect":
                ensure(card["proof"] and not card["archived"] and 1<=len(text)<=48,422)
                db.execute("DELETE FROM orbit_links WHERE expires<=unixepoch()")
                ensure(db.execute("SELECT count(*) FROM orbit_links WHERE card=?",(d.target,)).fetchone()[0]<5,429)
                secret=secrets.token_urlsafe(32)
                db.execute("INSERT INTO orbit_links VALUES(?,?,?,?,?,?)",(key,d.target,token,text,digest(secret),now+3600))
                audit(db,user,"Granted one-hour Orbit card access")
                return {"id":key,"secret":secret}
            else:
                db.execute("DELETE FROM orbit_links WHERE card=?",(d.target,))
                if action=="archive":
                    ensure(card["proof"] and not card["archived"],409)
                    db.execute("UPDATE orbit_cards SET archived=1,body='',proof=? WHERE id=?",
                               (digest(card["proof"]),d.target))
                elif action=="retract":
                    ensure(not card["archived"],409)
                    db.execute("UPDATE orbit_cards SET proof=NULL WHERE id=?",(d.target,))
                elif action=="erase":
                    db.execute("DELETE FROM orbit_cards WHERE id=?",(d.target,))
        return {}
