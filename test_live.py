import os
import unittest
from unittest.mock import patch

from starlette.websockets import WebSocketDisconnect
from test_app import account

ORIGIN={"origin":"http://testserver"}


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
            self.guest.delete("/api/push").raise_for_status()
