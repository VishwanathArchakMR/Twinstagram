import base64
import json
import unittest

from cryptography.hazmat.primitives.asymmetric import ec,utils
from cryptography.hazmat.primitives import hashes

from test_app import app,TestClient


def encode(value):
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def package(card):
    key=ec.generate_private_key(ec.SECP256R1())
    nums=key.public_key().public_numbers()
    jwk=dict(crv="P-256",kty="EC",x=encode(nums.x.to_bytes(32,"big")),y=encode(nums.y.to_bytes(32,"big")))
    did="did:jwk:"+encode(json.dumps(jwk).encode())
    p=dict(format="twinstagram.card.v1",id=card["id"],circle=card["circle"],owner=card["owner"],
           cell=card["cell"],body=card["body"],did=did)
    payload=json.dumps(list(p.values()),ensure_ascii=False,separators=(",",":")).encode()
    r,s=utils.decode_dss_signature(key.sign(payload,ec.ECDSA(hashes.SHA256())))
    return dict(p,signature=encode(r.to_bytes(32,"big")+s.to_bytes(32,"big")))


class Orbit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a,cls.b,cls.other=[TestClient(app,headers={"X-Twin":"web"},client=("orbit",50010)) for _ in range(3)]
        for client,name in zip((cls.a,cls.b,cls.other),("orbit10","peer10","outside10")):
            client.post("/api/auth/register",json=dict(name=name,password="synthetic password")).raise_for_status()

    def setUp(self):
        self.a.post("/api/safety/unblock/peer10").raise_for_status()
        self.cid=self.a.post("/api/circles",json=dict(title="Orbit")).json()["id"]
        code=next(c["invite"] for c in self.a.get("/api/home").json()["circles"] if c["id"]==self.cid)
        self.b.post("/api/join",json=dict(code=code)).raise_for_status()
        self.path="/api/orbit/"+self.cid
        for client in (self.a,self.b):
            self.act(client,"join")

    def act(self,client,action,target="",status=200,**extra):
        response=client.post(self.path,json=dict(action=action,target=target,**extra))
        self.assertEqual(response.status_code,status,response.text)
        return response.json()

    def test_boundaries(self):
        self.act(self.other,"join",status=404)
        self.act(self.a,"move",cell=25,status=422)
        self.act(self.a,"move",cell=2,gesture="Wave")
        self.act(self.a,"add",text="Hello")
        self.assertEqual(self.b.get(self.path).json()["cards"][0]["cell"],2)
        self.a.post("/api/safety/block/peer10").raise_for_status()
        data=self.b.get(self.path).json()
        self.assertEqual(len(data["people"]),1)
        self.assertFalse(data["cards"])
        self.act(self.b,"leave")
        self.assertEqual(self.b.get(self.path).json(),{"joined":False})
        self.act(self.b,"add",status=409,text="test")
        self.a.delete("/api/circles/"+self.cid+"/members/peer10").raise_for_status()
        self.act(self.b,"join",status=404)

    def test_decision(self):
        key=self.act(self.a,"propose",text="Demo tomorrow?")["id"]
        self.act(self.b,"close",key,403)
        self.act(self.a,"yes",key)
        self.act(self.a,"yes",key)
        self.act(self.a,"close",key,409)
        self.act(self.b,"yes",key)
        self.act(self.b,"no",key)
        self.act(self.a,"close",key)
        self.act(self.b,"yes",key,409)
        self.act(self.b,"leave")
        result=self.a.get(self.path).json()["polls"][0]
        self.assertEqual((result["yes_count"],result["no_count"]),(1,1))
        self.assertTrue(result["closed"])

    def test_provenance(self):
        key=self.act(self.a,"add",text="ಕನ್ನಡ · design")["id"]
        card=self.a.get(self.path).json()["cards"][0]
        p=package(card)
        self.act(self.b,"sign",key,403,package=p)
        self.act(self.a,"sign",key,422,package=dict(p,signature="A"*86))
        self.act(self.a,"sign",key,package=p)
        self.act(self.b,"verify",key,package=p)
        self.act(self.b,"verify",key,422,package=dict(p,body="changed"))
        self.act(self.a,"verify",key,409,package=package(card))
        self.act(self.b,"connect",key,403,text="guest")
        grant=self.act(self.a,"connect",key,text="reader")
        def read():
            return self.other.get("/api/connected-card",headers={"Authorization":"Bearer "+grant["secret"]})
        self.assertEqual(read().json(),p)
        self.assertNotIn(grant["secret"],self.a.get(self.path).text)
        self.assertFalse(self.b.get(self.path).json()["links"])
        self.act(self.b,"revoke",grant["id"],404)
        self.act(self.a,"revoke",grant["id"])
        self.assertEqual(read().status_code,404)
        grant=self.act(self.a,"connect",key,text="reader")
        self.act(self.a,"archive",key)
        self.assertEqual(read().status_code,404)
        self.assertNotIn(card["body"],self.a.get(self.path).text)
        self.assertFalse(self.b.get(self.path).json()["cards"])
        self.act(self.a,"restore",key,409,package=package(dict(card,body="forged")))
        self.act(self.a,"restore",key,package=p)
        self.assertEqual(self.b.get(self.path).json()["cards"][0]["body"],p["body"])
        self.act(self.a,"retract",key)
        self.act(self.b,"verify",key,409,package=p)
        self.act(self.a,"erase",key)
        self.act(self.a,"restore",key,404,package=p)

    def test_live_board(self):
        from starlette.websockets import WebSocketDisconnect
        ws=self.path+"/live?account=orbit10"
        with self.a.websocket_connect(ws,headers={"origin":"http://testserver"}) as sock:
            self.assertTrue(sock.receive_json()["joined"])
            self.act(self.b,"move",cell=22)
            people=sock.receive_json()["people"]
            self.assertEqual(next(x["cell"] for x in people if x["owner"]=="peer10"),22)
            self.act(self.a,"leave")
            with self.assertRaises(WebSocketDisconnect):
                sock.receive_json()
