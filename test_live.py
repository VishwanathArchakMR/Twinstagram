import os
import unittest
from unittest.mock import patch

from starlette.websockets import WebSocketDisconnect
from test_app import app, TestClient

ORIGIN={"origin":"http://testserver"}


def account(name):
    # Model a separate network for chat participants, as in the mobile tests.
    client=TestClient(app,headers={"X-Twin":"web"},client=("phase14",50014))
    client.post("/api/auth/register",json={"name":name,"password":"example only 321"}).raise_for_status()
    return client


class Live(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.host,cls.guest=map(account,("hostfive","guestfive"))

    def setUp(self):
        self.cid=self.host.post("/api/circles",json={"title":"Live"}).json()["id"]
        invite=next(c["invite"] for c in self.host.get("/api/home").json()["circles"] if c["id"]==self.cid)
        self.guest.post("/api/join",json={"code":invite}).raise_for_status()
        self.room="g."+self.cid
        self.path="/api/chat/"+self.room
        self.ws="/api/live/"+self.room+"?account=guestfive"

    def test_reconnect(self):
        with self.guest.websocket_connect(self.ws,headers=ORIGIN) as ws:
            self.assertFalse(ws.receive_json()["messages"])
            item={"body":"first","nonce":"browser_one"}
            first=self.host.post(self.path,json=item).json()
            self.assertEqual(self.host.post(self.path,json=item).json(),first)
            self.assertEqual([m["seq"] for m in ws.receive_json()["messages"]],[first["seq"]])
        for body in ("second","third"):
            self.host.post(self.path,json={"body":body}).raise_for_status()
        with self.guest.websocket_connect(self.ws+"&after="+str(first["seq"]),headers=ORIGIN) as ws:
            items=ws.receive_json()["messages"]
            self.assertEqual([m["body"] for m in items],["second","third"])
            self.host.post(self.path+"/seen",json=str(items[-1]["seq"])).raise_for_status()
            self.assertEqual(ws.receive_json()["presence"][0]["seen"],items[-1]["seq"])

    def test_sealed_file_policy(self):
        import base64
        payload=dict(body="protected.v1.test",mime="application/octet-stream",filename="locked.bin",
                     payload=base64.b64encode(b"x"*64).decode())
        with patch("runtime.PRODUCTION",True):
            self.assertEqual(self.host.post(self.path,json=payload).status_code,403)
        with patch.dict(os.environ,TWIN_CLAMD_HOST="scanner"):
            self.assertEqual(self.host.post(self.path,json=payload).status_code,403)
        self.assertEqual(self.host.post(self.path,json=dict(payload,body="plain")).status_code,422)
        self.assertEqual(self.host.post(self.path,json=dict(payload,filename="secret.txt")).status_code,422)

    def test_eviction(self):
        data={"filename":"note.txt","mime":"text/plain","payload":"aGk="}
        seq=self.host.post(self.path,json=data).json()["seq"]
        link=self.path+"/files/"+str(seq)
        self.assertEqual(self.guest.get(link).content,b"hi")
        with self.guest.websocket_connect(self.ws,headers=ORIGIN) as ws:
            ws.receive_json()
            self.host.delete("/api/circles/"+self.cid+"/members/guestfive").raise_for_status()
            self.host.post(self.path,json={"body":"private"}).raise_for_status()
            with self.assertRaises(WebSocketDisconnect):
                ws.receive_json()
        for url in (link,self.path):
            self.assertEqual(self.guest.get(url).status_code,404)
        self.assertEqual(self.guest.post(self.path,json=data).status_code,404)

    def test_origin_and_block(self):
        with self.assertRaises(WebSocketDisconnect):
            with self.guest.websocket_connect(self.ws,headers={"origin":"https://other.invalid"}):
                self.fail()
        self.guest.post("/api/safety/block/hostfive").raise_for_status()
        try:
            self.host.post(self.path,json={"body":"hidden"}).raise_for_status()
            self.assertFalse(self.guest.get(self.path).json())
        finally:
            self.guest.post("/api/safety/unblock/hostfive").raise_for_status()

    def test_private_push(self):
        with patch.dict(os.environ,TWIN_VAPID_PUBLIC="test",TWIN_VAPID_PRIVATE="test",TWIN_VAPID_CONTACT="mailto:test@example.com"),patch("pywebpush.webpush") as delivery:
            sub={"endpoint":"https://invalid.example/test","keys":{"p256dh":"mock","auth":"mock"}}
            self.assertEqual(self.guest.put("/api/push",json=sub).status_code,422)
            sub["endpoint"]="https://fcm.googleapis.com/test"
            self.guest.put("/api/push",json=sub).raise_for_status()
            self.host.post(self.path,json={"body":"secret"}).raise_for_status()
            delivery.assert_called_once()
            self.assertEqual(delivery.call_args.kwargs["data"],"new")
            delivery.reset_mock()
            self.host.post("/api/conference/"+self.cid,json=dict(action="join")).raise_for_status()
            delivery.assert_called_once()
            self.assertEqual(delivery.call_args.kwargs["data"],"call")
            self.assertEqual(delivery.call_args.kwargs["ttl"],30)
            self.guest.delete("/api/push").raise_for_status()

    def test_earlier_messages(self):
        ids=[self.host.post(self.path,json=dict(body=str(i))).json()["seq"] for i in range(4)]
        batch=self.guest.get(self.path,params=dict(before=ids[2])).json()
        self.assertEqual([r["seq"] for r in batch],ids[:2])
        self.assertEqual(self.guest.get(self.path+"?before=3&after=1").status_code,422)
        self.assertEqual(self.guest.get(self.path+"?before=-1").status_code,422)

    def test_private_signaling(self):
        path="/api/conference/"+self.cid
        outsider=account("listener14")
        self.assertEqual(outsider.post(path,json={"action":"join"}).status_code,404)
        users={client.post(path,json={"action":"join"}).raise_for_status().json()["seat"]:client
               for client in (self.host,self.guest)}
        a,b=sorted(users)
        offer=dict(action="offer",seat=a,target=b,sdp="example")
        self.assertEqual(users[b].post(path,json=offer).status_code,409)
        self.assertEqual(users[a].post(path,json=dict(offer,target="missing")).status_code,403)
        users[a].post(path,json=offer).raise_for_status()
        for seat,client in users.items():
            name="hostfive" if client==self.host else "guestfive"
            with client.websocket_connect("/api/live/"+self.room+"?account="+name,headers=ORIGIN) as ws:
                state=ws.receive_json()["conference"]
                self.assertEqual(len(state["seats"]),2)
                self.assertEqual(len(state["links"]),int(seat==b))
        self.host.delete("/api/circles/"+self.cid+"/members/guestfive").raise_for_status()
        self.assertEqual(self.guest.post(path,json={"action":"join"}).status_code,404)
        with self.host.websocket_connect("/api/live/"+self.room+"?account=hostfive",headers=ORIGIN) as ws:
            state=ws.receive_json()["conference"]
            self.assertEqual(len(state["seats"]),1)
            self.assertEqual(state["links"],[])

    def test_group_block(self):
        path="/api/conference/"+self.cid
        for person in (self.host,self.guest):
            person.post(path,json=dict(action="join")).raise_for_status()
        self.guest.post("/api/safety/block/hostfive").raise_for_status()
        try:
            self.assertEqual(self.guest.post(path,json={"action":"join"}).status_code,403)
            with self.guest.websocket_connect(self.ws,headers=ORIGIN) as ws:
                self.assertEqual(ws.receive_json()["conference"],{"links":[],"seats":[]})
        finally:
            self.guest.post("/api/safety/unblock/hostfive").raise_for_status()

    def test_call_limit_and_leave(self):
        path="/api/conference/"+self.cid
        invite=next(c["invite"] for c in self.host.get("/api/home").json()["circles"] if c["id"]==self.cid)
        others=[account("member14"+str(i)) for i in range(3)]
        for person in others:
            person.post("/api/join",json=dict(code=invite)).raise_for_status()
        for person in (self.host,self.guest,*others[:2]):
            seat=person.post(path,json=dict(action="join")).raise_for_status().json()["seat"]
        self.assertEqual(others[2].post(path,json=dict(action="join")).status_code,409)
        others[1].post(path,json=dict(action="leave",seat=seat)).raise_for_status()
        self.assertEqual(others[1].post(path,json=dict(action="heartbeat",seat=seat)).status_code,409)
        others[2].post(path,json=dict(action="join")).raise_for_status()
