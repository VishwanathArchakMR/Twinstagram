"""Durable chat cursors shared by HTTP, WebSockets and multiple API workers."""
import asyncio
import base64
import json
import os
import re
import secrets
from urllib.parse import urlsplit

from fastapi import HTTPException, WebSocket, WebSocketDisconnect
from typing import Literal
from pydantic import BaseModel, Field, StrictBool
from starlette.concurrency import run_in_threadpool

import database
import runtime
import scanning
from trust import ensure, rows, audit


class Entry(BaseModel):
    body: str = Field(default="",max_length=6700)
    nonce: str = Field(default_factory=lambda: secrets.token_urlsafe(18),pattern=r"^[a-zA-Z0-9_-]{8,64}$")
    filename: str = Field(default="",max_length=100)
    mime: str = Field(default="",max_length=60)
    payload: str = Field(default="",max_length=2800000)


def audience(db,room,user):
    if room.startswith("g."):
        cid=room[2:]
        ensure(db.execute("SELECT 1 FROM members WHERE circle=? AND name=?",(cid,user)).fetchone())
        return [r[0] for r in db.execute("""SELECT name FROM members WHERE circle=? AND name<>?
            AND NOT EXISTS (SELECT 1 FROM excluded WHERE owner=? AND target=name)""",(cid,user,user))]
    pair=db.execute("""SELECT i.guest,p.author FROM intros i JOIN visible_posts p ON p.id=i.post
        WHERE i.id=? AND i.state='accepted' AND ? IN (i.guest,p.author)
        AND NOT EXISTS (SELECT 1 FROM excluded e WHERE e.owner=i.guest AND e.target=p.author)""",(room,user)).fetchone()
    ensure(pair)
    return [pair[0] if pair[1]==user else pair[1]]


def history(db,room,user,after=None,before=None):
    audience(db,room,user)
    sql="""SELECT seq,author,body,created,filename,mime,nonce FROM live_messages WHERE room=?
        AND NOT EXISTS(SELECT 1 FROM excluded WHERE owner=? AND target=author)"""
    if before is not None:
        ensure(after is None and 0<before<2**63,422)
        return rows(db,sql+" AND seq<? ORDER BY seq DESC LIMIT 100",room,user,before)[::-1]
    if after is not None:
        return rows(db,sql+" AND seq>? ORDER BY seq LIMIT 100",room,user,after)
    recent=rows(db,sql+" ORDER BY seq DESC LIMIT 100",room,user)[::-1]
    if len(recent)<100 and not room.startswith("g."):
        legacy=rows(db,"SELECT 0 AS seq,author,body,created FROM messages WHERE intro=? ORDER BY rowid DESC LIMIT ?",room,100-len(recent))
        return legacy[::-1]+recent
    return recent


def private_files():
    return not runtime.PRODUCTION and not os.getenv("TWIN_CLAMD_HOST")


def send(db,room,user,data,background):
    body=data.body.strip()
    ensure(body or data.payload,422)
    if data.payload:
        sealed=data.mime=="application/octet-stream"
        if sealed:
            ensure(private_files(),403)
            ensure(data.filename=="locked.bin" and body.startswith("protected.v1."),422)
        else:
            ensure(not body.startswith("protected.v1."),422)
            ensure(data.filename and re.fullmatch(r"[^/\\\x00-\x1f]+\.(?:png|jpg|jpeg|webm|ogg|mp4|pdf|txt)",data.filename,re.I) and data.mime in {"image/jpeg","image/png","audio/webm","audio/ogg","audio/mp4",
               "video/mp4","video/webm","application/pdf","text/plain"},422)
        try:
            raw=base64.b64decode(data.payload,validate=True)
        except ValueError:
            raise HTTPException(422,"Invalid file")
        ensure(0<len(raw)<=2097152,413)
        audience(db,room,user)
        if sealed:
            ensure(len(raw)>30,422)
        else:
            scanning.check(raw)
    else:
        ensure(not data.filename and not data.mime,422)
    group=room.startswith("g.")
    with db:
        db.execute("BEGIN IMMEDIATE")
        peers=audience(db,room,user)
        existing=db.execute("SELECT seq FROM live_messages WHERE room=? AND author=? AND nonce=?",(room,user,data.nonce)).fetchone()
        if existing:
            return {"seq":existing[0]}
        ensure(db.execute("SELECT count(*) FROM live_messages WHERE author=? AND created>unixepoch()-60",(user,)).fetchone()[0]<60,429)
        seq=db.execute("""INSERT INTO live_messages(room,intro,circle,author,nonce,body,created,filename,mime,payload)
            VALUES(?,?,?,?,?,?,unixepoch(),?,?,?) RETURNING seq""",
            (room,None if group else room,None if not group else room[2:],user,data.nonce,body,
             data.filename,data.mime,data.payload)).fetchone()[0]
        if not group and not data.payload and not body.startswith("protected.v1."):
            from automation import incoming
            incoming(db,room,peers[0],body,seq)
        db.execute("UPDATE chat_presence SET typing_until=0 WHERE room=? AND owner=?",(room,user))
    if peers and (push_key() or os.getenv("TWIN_EXPO_ACCESS_TOKEN")):
        background.add_task(notify,room,user)
    return {"seq":seq}


def update(db,room,user,action,value,background=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        audience(db,room,user)
        if action=="signal":
            ensure(not room.startswith("g.") and len(value)<=64000,422)
            try:
                signal=json.loads(value)
            except ValueError:
                raise HTTPException(422,"Invalid signal")
            ensure(isinstance(signal,dict) and signal.get("type") in ("offer","answer","end")
                   and isinstance(signal.get("id"),str) and re.fullmatch("[a-zA-Z0-9_-]{8,64}",signal["id"]),422)
            db.execute("DELETE FROM call_signals WHERE expires<=unixepoch()")
            if signal["type"]=="offer" and background and (push_key() or os.getenv("TWIN_EXPO_ACCESS_TOKEN")):
                ensure(db.execute("""SELECT count(*) FROM actions WHERE owner=? AND action='Rang contact'
                    AND created>unixepoch()-300""",(user,)).fetchone()[0]<5,429)
                audit(db,user,"Rang contact")
                background.add_task(notify,room,user,"call")
            if signal["type"] in ("end","answer"):
                db.execute("DELETE FROM call_signals WHERE intro=? AND call_id=?",(room,signal["id"]))
            ensure(db.execute("SELECT count(*) FROM call_signals WHERE intro=? AND author=?",(room,user)).fetchone()[0]<12,429)
            db.execute("INSERT INTO call_signals VALUES(?,?,?,?,?,unixepoch()+40)",(secrets.token_urlsafe(18),signal["id"],room,user,json.dumps(signal,separators=(",",":"))))
        else:
            db.execute("INSERT OR IGNORE INTO chat_presence(room,owner) VALUES(?,?)",(room,user))
            if action=="typing":
                db.execute("UPDATE chat_presence SET typing_until=unixepoch()+4 WHERE room=? AND owner=?",(room,user))
            elif action=="off":
                db.execute("UPDATE chat_presence SET seen=0 WHERE room=? AND owner=?",(room,user))
            else:
                ensure(re.fullmatch("[0-9]{1,18}",value),422)
                seq=int(value)
                ensure(db.execute("SELECT 1 FROM live_messages WHERE room=? AND seq=? AND NOT EXISTS(SELECT 1 FROM excluded WHERE owner=? AND target=author)",(room,seq,user)).fetchone())
                db.execute("UPDATE chat_presence SET seen=? WHERE room=? AND owner=? AND seen<?",(seq,room,user,seq))
    return {}


def snapshot(path,token,room,after,expected):
    with database.connect(path) as db:
        db.execute("BEGIN")
        row=db.execute("SELECT name FROM sessions WHERE token=? AND expires>unixepoch()",(token,)).fetchone()
        ensure(row and row[0]==expected and (not runtime.SHARED or runtime.cache().get(runtime.session(token))==expected),401)
        batch=history(db,room,expected,after)
        presence=rows(db,"""SELECT owner,typing_until>unixepoch() AS typing,seen FROM chat_presence
            WHERE room=? AND owner<>? AND (typing_until>unixepoch() OR seen>0)
            AND NOT EXISTS(SELECT 1 FROM excluded x WHERE x.owner=? AND x.target=chat_presence.owner)""",room,expected,expected)
        signals=rows(db,"SELECT id,body FROM call_signals WHERE intro=? AND author<>? AND expires>unixepoch() ORDER BY expires,id",room,expected)
        event=dict(messages=batch,presence=presence,signals=signals)
        if room.startswith("g."):
            event["conference"]=call_state(db,room[2:],expected)
        return event


async def stream(socket: WebSocket,path,token,room,after,expected):
    scheme="https" if socket.url.scheme=="wss" else "http"
    if socket.headers.get("origin")!=scheme+"://"+socket.headers.get("host","") or not token:
        return await socket.close(code=4403)
    try:
        previous=None
        while True:
            event=await run_in_threadpool(snapshot,path,token,room,after,expected)
            if previous is None:
                await socket.accept()
            if event["messages"] or previous!=event:
                await socket.send_json(event)
            previous=event
            if event["messages"]:
                after=event["messages"][-1]["seq"]
            try:
                await asyncio.wait_for(socket.receive_text(),timeout=.1 if len(event["messages"])==100 else 1)
                return await socket.close(code=1008)
            except asyncio.TimeoutError:
                pass
    except HTTPException:
        await socket.close(code=4403)
    except (WebSocketDisconnect,OSError):
        pass


def push_key():
    if os.getenv("TWIN_VAPID_PRIVATE") and os.getenv("TWIN_VAPID_CONTACT"):
        return os.getenv("TWIN_VAPID_PUBLIC","")
    return ""


def subscribe(db,token,info):
    endpoint=info.get("endpoint","")
    ensure(push_key() and isinstance(endpoint,str) and len(endpoint)<2048,422)
    url=urlsplit(endpoint)
    ensure(url.scheme=="https" and url.netloc in {"fcm.googleapis.com","updates.push.services.mozilla.com","web.push.apple.com"},422)
    keys=info.get("keys")
    ensure(isinstance(keys,dict) and all(isinstance(keys.get(k),str) and len(keys[k])<180 for k in ("auth","p256dh")),422)
    with db:
        db.execute("DELETE FROM push_devices WHERE token=?",(token,))
        db.execute("INSERT OR IGNORE INTO push_devices VALUES(?,?,?)",(endpoint,token,json.dumps({k:keys[k] for k in ("auth","p256dh")})))
    return {}


def notify(room,user,event="new"):
    from pywebpush import webpush
    with database.connect(os.getenv("TWIN_DB","twinstagram.sqlite")) as db:
        try:
            peers=audience(db,room,user)
        except HTTPException:
            return
        devices=[d for peer in peers for d in rows(db,"""SELECT endpoint,keys_json FROM push_devices JOIN sessions USING(token)
            WHERE name=? AND expires>unixepoch()""",peer)]
        native=[d["address"] for peer in peers for d in rows(db,"""SELECT address FROM native_push JOIN sessions USING(token)
            WHERE name=? AND expires>unixepoch()""",peer)]
    secret=os.getenv("TWIN_EXPO_ACCESS_TOKEN")
    if secret and native:
        import httpx
        for start in range(0,len(native),100):
            try:
                result=httpx.post("https://exp.host/--/api/v2/push/send",
                    headers={"Authorization":"Bearer "+secret},timeout=4,trust_env=False,
                    json=[dict(to=address,title="Twinstagram",body="Incoming call" if event=="call" else "New activity",ttl=30 if event=="call" else 60)
                          for address in native[start:start+100]])
                result.raise_for_status()
                if any(t.get("status")!="ok" for t in result.json()["data"]):
                    print("Native notification ticket failed",flush=True)
            except (httpx.HTTPError,ValueError,TypeError,KeyError,AttributeError):
                print("Native notification request failed",flush=True)
    for d in devices:
        try:
            webpush({"endpoint":d["endpoint"],"keys":json.loads(d["keys_json"])},data=event,
                    vapid_private_key=os.environ["TWIN_VAPID_PRIVATE"],
                    vapid_claims={"sub":os.environ["TWIN_VAPID_CONTACT"]},ttl=30 if event=="call" else 60,timeout=4)
        except Exception:
            # Do not log endpoints, key material or subscription data.
            continue


def orbit_snapshot(path,token,cid,account):
    import orbit
    with database.connect(path) as db:
        db.execute("BEGIN")
        row=db.execute("SELECT name FROM sessions WHERE token=? AND expires>unixepoch()",(token,)).fetchone()
        ensure(row and row[0]==account and (not runtime.SHARED or runtime.cache().get(runtime.session(token))==account),401)
        state=orbit.board(db,cid,account,token,started=True)
        ensure(state["joined"],403)
        return state


async def orbit_stream(socket,path,token,cid,account):
    scheme="https" if socket.url.scheme=="wss" else "http"
    if socket.headers.get("origin")!=scheme+"://"+socket.headers.get("host",""):
        return await socket.close(code=4403)
    previous=None
    try:
        while True:
            value=await run_in_threadpool(orbit_snapshot,path,token,cid,account)
            if previous is None:
                await socket.accept()
            if previous!=value:
                await socket.send_json(value)
                previous=value
            try:
                await asyncio.wait_for(socket.receive_text(),timeout=1)
                return await socket.close(code=1008)
            except asyncio.TimeoutError:
                continue
    except HTTPException:
        await socket.close(code=4403)
    except (WebSocketDisconnect,OSError):
        pass


class CallEvent(BaseModel):
    action: Literal["join","heartbeat","leave","offer","answer"]
    seat: str=Field(default="",max_length=48)
    target: str=Field(default="",max_length=48)
    video: StrictBool=False
    sdp: str=Field(default="",max_length=48000,pattern=r"^[^\x00]*$")


def conference(db,cid,user,data,background):
    room="g."+cid
    with db:
        db.execute("BEGIN IMMEDIATE")
        peers=audience(db,room,user)
        db.execute("DELETE FROM call_seats WHERE expires<=unixepoch()")
        db.execute("DELETE FROM call_links WHERE expires<=unixepoch()")
        seats={r["id"]:r["owner"] for r in rows(db,"SELECT id,owner FROM call_seats WHERE circle=?",cid)}
        if data.action=="join":
            ensure(user not in seats.values() and len(seats)<4,409)
            ensure(all(name in peers for name in seats.values()),403)
            seat=secrets.token_urlsafe(18)
            db.execute("INSERT INTO call_seats VALUES(?,?,?,?,unixepoch()+30)",(seat,cid,user,int(data.video)))
            if not seats and (push_key() or os.getenv("TWIN_EXPO_ACCESS_TOKEN")):
                # Only the first participant rings the circle. Bound repeated joins.
                ensure(db.execute("""SELECT count(*) FROM actions WHERE owner=? AND action='Rang circle'
                    AND created>unixepoch()-300""",(user,)).fetchone()[0]<3,429)
                audit(db,user,"Rang circle")
                background.add_task(notify,room,user,"call")
            return {"seat":seat}
        ensure(seats.get(data.seat)==user,409)
        if data.action=="leave":
            db.execute("DELETE FROM call_seats WHERE id=?",(data.seat,))
        elif data.action=="heartbeat":
            db.execute("UPDATE call_seats SET expires=unixepoch()+30 WHERE id=?",(data.seat,))
        else:
            ensure(seats.get(data.target) in peers,403)
            ensure(data.sdp and (data.seat<data.target)==(data.action=="offer"),422)
            if data.action=="answer":
                ensure(db.execute("SELECT 1 FROM call_links WHERE sender=? AND recipient=?",
                                  (data.target,data.seat)).fetchone(),409)
            db.execute("INSERT OR IGNORE INTO call_links VALUES(?,?,?,?,unixepoch()+40)",
                       (data.seat,data.target,data.action,data.sdp))
    return {}


def call_state(db,cid,user):
    seats=rows(db,"""SELECT id,owner,video FROM call_seats WHERE circle=? AND expires>unixepoch()
        AND NOT EXISTS(SELECT 1 FROM excluded x WHERE x.owner=? AND x.target=call_seats.owner)
        ORDER BY id""",cid,user)
    mine=next((s["id"] for s in seats if s["owner"]==user),None)
    links=rows(db,"""SELECT sender,kind,sdp FROM call_links WHERE recipient=?
        AND expires>unixepoch() ORDER BY sender""",mine) if mine else []
    return dict(seats=seats,links=[r for r in links if any(s["id"]==r["sender"] for s in seats)])
