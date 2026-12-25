import os
import unittest
from unittest.mock import patch

from test_app import app,TestClient


class Mobile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a,cls.b,cls.phone=[TestClient(app,headers={"X-Twin":"web"},client=("phase9",50000)) for _ in range(3)]
        for client,name,action in ((cls.a,"owner9","register"),(cls.b,"other9","register"),(cls.phone,"owner9","login")):
            client.post("/api/auth/"+action,json=dict(name=name,password="local test password")).raise_for_status()

    def test_conflict(self):
        path="/api/notebook"
        note=self.a.get(path).json()
        note.pop("owner")
        note["body"]="First change"
        self.assertEqual(self.b.put(path,json=note).status_code,409)
        self.a.put(path,json=note).raise_for_status()
        note["body"]="Stale edit"
        self.assertEqual(self.a.put(path,json=note).status_code,409)
        self.assertEqual(self.a.get(path).json()["body"],"First change")
        self.assertFalse(self.b.get(path).json()["body"])

    def test_billing(self):
        path="/api/trial"
        def change(action,revision,status=200,ceiling=0):
            r=self.a.post(path,json=dict(action=action,revision=revision,ceiling=ceiling))
            self.assertEqual(r.status_code,status,r.text)
            return r.json()
        change("subscribe",0,402)
        change("limit",0,ceiling=200)
        change("subscribe",1)
        change("subscribe",1,409)
        change("renew",2,409)
        import mobile_api
        future=mobile_api.time()+31*86400
        with patch("mobile_api.time",return_value=future):
            change("renew",2)
        result=change("cancel",3)
        self.assertFalse(result["active"])
        self.assertEqual(result["spent"],198)
        change("renew",4,409)
        change("subscribe",4,402)
        self.assertFalse(self.b.get(path).json()["history"])

    def test_device_revoke(self):
        cid=self.a.post("/api/circles",json={"title":"Devices"}).json()["id"]
        code=self.a.get("/api/home").json()["circles"][0]["invite"]
        self.b.post("/api/join",json=dict(code=code)).raise_for_status()
        path="/api/native-push"
        chat="/api/chat/g."+cid
        with patch.dict(os.environ,TWIN_EXPO_ACCESS_TOKEN="mock"),patch("httpx.post") as send:
            address="ExpoPushToken[abcdef12345678]"
            self.assertEqual(self.phone.put(path,json=dict(address="bad")).status_code,422)
            self.phone.put(path,json=dict(address=address)).raise_for_status()
            self.b.post(chat,json={"body":"private content"}).raise_for_status()
            send.assert_called_once()
            self.assertEqual(send.call_args.kwargs["json"],[dict(to=address,title="Twinstagram",body="New activity",ttl=60)])
            for d in self.a.get("/api/security").json()["devices"]:
                if not d["current"]:
                    self.a.delete("/api/devices/"+d["id"]).raise_for_status()
            self.assertEqual(self.phone.get("/api/notebook").status_code,401)
            self.b.post(chat,json={"body":"after revoke"}).raise_for_status()
            send.assert_called_once()
