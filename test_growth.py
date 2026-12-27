import unittest

from test_app import app, TestClient
from wellbeing import today

C="/api/career"
W="/api/wellbeing"


class Growth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        clients=[]
        for name in ("maker8","partner8","viewer8"):
            client=TestClient(app,headers={"X-Twin":"web"},client=("phase8",50000))
            client.post("/api/auth/register",json=dict(name=name,password="example only 321")).raise_for_status()
            clients.append(client)
        cls.a,cls.b,cls.c=clients
        cls.cid=cls.a.post("/api/circles",json={"title":"Growth"}).json()["id"]
        code=cls.a.get("/api/home").json()["circles"][0]["invite"]
        for client in clients[1:]:
            client.post("/api/join",json=dict(code=code)).raise_for_status()

    def setUp(self):
        self.a.post("/api/safety/unblock/partner8").raise_for_status()
        self.profile=dict(headline="Builder",skills=["Python","python"],seeking=["Design"],goal="Co-founder",visible=True)
        self.a.put(C+"/profile",json=self.profile).raise_for_status()
        self.b.put(C+"/profile",json=dict(self.profile,skills=["Design"],seeking=["Python"])).raise_for_status()
        self.invite=dict(circle=self.cid,peer="partner8",title="Demo",goal="Help students")

    def test_collaboration(self):
        key=self.a.post(C+"/projects",json=self.invite).json()["id"]
        def act(client,action,value="",status=200):
            r=client.post(C+"/projects/"+key,json=dict(action=action,value=value))
            self.assertEqual(r.status_code,status,r.text)
        act(self.a,"accept",status=409)
        act(self.b,"accept")
        act(self.a,"propose","Result",409)
        act(self.b,"add","Show demo")
        act(self.a,"toggle",self.a.get(C).json()["projects"][0]["tasks"][0]["id"])
        act(self.a,"propose","Result")
        act(self.a,"confirm","Result",403)
        act(self.c,"confirm","Result",404)
        act(self.b,"revise","Result")
        act(self.a,"propose","Hosted workshop")
        act(self.b,"confirm","Result",409)
        self.assertNotIn(key,self.b.get(C+"/resume").text)
        act(self.b,"confirm","Hosted workshop")
        for client in (self.a,self.b):
            self.assertIn(dict(text="Demo — Hosted workshop",source="Confirmed project "+key),
                          client.get(C+"/resume").json())
        act(self.a,"add","Edit",409)
        self.a.post("/api/safety/block/partner8").raise_for_status()
        act(self.b,"close",status=404)
        self.assertNotIn(key,self.b.get(C+"/resume").text)
        self.assertFalse(self.b.get(C).json()["people"])

    def test_evidence_visibility(self):
        work=dict(title="Tool",link="https://example.org/demo",claim="Wrote tests")
        self.assertEqual(self.a.post(C+"/work",json=dict(work,link="javascript:bad")).status_code,422)
        self.a.post(C+"/work",json=work).raise_for_status()
        self.assertIn(dict(text="Tool — Wrote tests",source=work["link"]),self.a.get(C+"/resume").json())
        peer=self.b.get(C).json()["people"][0]
        self.assertEqual(peer["offers"],["Python"])
        self.assertEqual(peer["work"][0]["claim"],work["claim"])
        self.assertEqual(self.b.delete(C+"/work/"+peer["work"][0]["id"]).status_code,404)
        self.a.put(C+"/profile",json=dict(self.profile,visible=False)).raise_for_status()
        self.assertFalse(self.b.get(C).json()["people"])
        self.assertEqual(self.a.post(C+"/projects",json=self.invite).status_code,404)

    def test_wellbeing_independence(self):
        role=dict(circle=self.cid,kind="Internship",title="Developer",company="Lab",
                  skills=["PYTHON","SQL"],days=3,link="https://example.org/apply")
        self.b.post(C+"/roles",json=role).raise_for_status()
        def snapshot():
            return [client.get(url).raise_for_status().json() for client in (self.a,self.b) for url in (C,C+"/resume")]
        before=snapshot()
        self.assertEqual(before[0]["roles"][0]["match"],["PYTHON"])
        self.assertEqual(before[0]["gaps"],[["sql",1]])
        self.assertEqual(self.a.get(W).json(),{"enabled":False})
        self.assertEqual(self.a.post(W+"/mood",json=dict(feeling="Okay")).status_code,403)
        for client in (self.a,self.b):
            client.put(W,json=dict(consent=True,calm=True)).raise_for_status()
        entry=dict(day=today().isoformat(),steps=6789)
        self.assertEqual(self.a.post(W+"/activity",json=entry).status_code,403)
        self.a.put(W+"/wearable",json=dict(consent=True)).raise_for_status()
        self.assertEqual(self.a.post(W+"/activity",json=dict(entry,pulse=70)).status_code,422)
        self.a.post(W+"/activity",json=entry).raise_for_status()
        for mood in ("Good","Low"):
            self.a.post(W+"/mood",json=dict(feeling=mood)).raise_for_status()
        data=self.a.get(W).json()
        self.assertEqual(data["activity"],[entry])
        self.assertEqual(data["moods"],[dict(day=entry["day"],feeling="Low")])
        self.a.post(W+"/support",json=dict(topic=data["topics"][0],phrase=data["phrases"][0])).raise_for_status()
        other=self.b.get(W).json()
        self.assertTrue(other["wall"])
        self.assertNotIn("maker8",str(other))
        self.assertFalse(other["activity"] or other["moods"])
        self.assertEqual(snapshot(),before)
        self.a.put(W+"/wearable",json=dict(consent=False)).raise_for_status()
        self.a.put(W+"/wearable",json=dict(consent=True)).raise_for_status()
        self.assertFalse(self.a.get(W).json()["activity"])
        self.a.put(W,json=dict(consent=False)).raise_for_status()
        self.assertEqual(snapshot(),before)
        self.a.put(W,json=dict(consent=True)).raise_for_status()
        data=self.a.get(W).json()
        self.assertFalse(data["wearable"] or data["wall"] or data["moods"])


class WellbeingPilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.people=[]
        for name in ("planner16","reader16"):
            client=TestClient(app,headers={"X-Twin":"web"},client=("phase16",50160))
            client.post("/api/auth/register",json=dict(name=name,password="example only 321")).raise_for_status()
            cls.people.append(client)
        cls.me,cls.other=cls.people

    def setUp(self):
        for client in self.people:
            client.put(W,json=dict(consent=False)).raise_for_status()
            client.put(W,json=dict(consent=True)).raise_for_status()
        self.plan=dict(consent=True,minutes=5,goal="Focus",adaptive=True,reminder=20)

    def guide(self):
        return self.me.get(W).raise_for_status().json()["guide"]

    def test_consent_and_validation(self):
        self.assertIsNone(self.guide())
        vote=dict(suggestion="single",rating="Helpful")
        self.assertEqual(self.me.put(W+"/feedback",json=vote).status_code,403)
        for field in (dict(goal="invalid"),dict(consent=1),dict(minutes=3),dict(reminder=-1),dict(infer=True)):
            self.assertEqual(self.me.put(W+"/plan",json=dict(self.plan,**field)).status_code,422)
        self.me.put(W+"/plan",json=self.plan).raise_for_status()
        self.assertEqual(self.me.put(W+"/feedback",json=dict(vote,suggestion="unknown")).status_code,422)
        self.assertEqual(self.me.post(W+"/mood",json=dict(feeling="Low",notes="test")).status_code,422)
        self.me.put(W,json=dict(consent=False)).raise_for_status()
        self.assertEqual(self.me.put(W+"/plan",json=self.plan).status_code,403)

    def test_choice_time_and_feedback(self):
        self.me.put(W+"/plan",json=self.plan).raise_for_status()
        self.assertEqual(self.guide()["picks"][0]["id"],"single")
        self.me.post(W+"/mood",json=dict(feeling="Good",energy="Quiet",need="Connect")).raise_for_status()
        guide=self.guide()
        self.assertEqual(guide["style"],"quiet")
        self.assertTrue(all(i["minutes"]<=5 and i["reasons"] for i in guide["picks"]))
        self.assertEqual(guide["picks"][0]["id"],"hello")
        for rating,first in [("Hide","thanks"),("Reset","hello")]:
            self.me.put(W+"/feedback",json=dict(suggestion="hello",rating=rating)).raise_for_status()
            self.assertEqual(self.guide()["picks"][0]["id"],first)
        self.me.put(W+"/feedback",json=dict(suggestion="thanks",rating="Helpful")).raise_for_status()
        self.assertEqual(self.guide()["picks"][0]["id"],"thanks")
        self.me.put(W+"/plan",json=dict(self.plan,minutes=2,adaptive=False)).raise_for_status()
        self.assertEqual(self.guide()["style"],"standard")
        self.assertEqual(self.guide()["picks"][0]["id"],"hello")

    def test_seven_day_window(self):
        from datetime import date,timedelta
        from unittest.mock import patch
        now=date(2026,12,27)
        self.me.put(W+"/plan",json=self.plan).raise_for_status()
        for days in (7,6,1):
            with patch("wellbeing.today",return_value=now-timedelta(days=days)):
                self.me.post(W+"/mood",json=dict(feeling="Low",need="Reflect")).raise_for_status()
        with patch("wellbeing.today",return_value=now):
            guide=self.guide()
            self.assertEqual(guide["style"],"standard")
            self.assertIn("Chosen on 2 of the last 7 days",str(guide["picks"]))
            self.me.post(W+"/mood",json=dict(feeling="Great")).raise_for_status()
            self.assertEqual(self.guide()["style"],"bright")
            self.me.delete(W+"/mood/"+now.isoformat()).raise_for_status()
            self.assertEqual(self.guide()["style"],"standard")

    def test_export_and_independent_erasure(self):
        self.me.put(W+"/plan",json=self.plan).raise_for_status()
        self.me.post(W+"/mood",json=dict(feeling="Tired",need="Pause")).raise_for_status()
        self.me.put(W+"/feedback",json=dict(suggestion="screen",rating="Hide")).raise_for_status()
        path=W+"/mood/"+today().isoformat()
        self.assertEqual(self.other.delete(path).status_code,404)
        other=self.other.get(W).json()
        self.assertFalse(other["guide"] or other["moods"])
        def export():
            return self.me.post("/api/security/export",json={"password":"example only 321"}).raise_for_status().json()
        data=export()
        self.assertEqual(data["wellbeing_feedback"][0]["rating"],"Hide")
        self.assertEqual(data["wellbeing_plans"][0]["goal"],"Focus")
        self.me.put(W+"/plan",json=dict(consent=False)).raise_for_status()
        data=export()
        self.assertFalse(data["wellbeing_plans"] or data["wellbeing_feedback"])
        self.assertEqual(data["moods"][0]["need"],"Pause")
        self.me.put(W+"/plan",json=self.plan).raise_for_status()
        self.assertFalse(self.guide()["ratings"])
        self.me.put(W,json=dict(consent=False)).raise_for_status()
        self.me.put(W,json=dict(consent=True)).raise_for_status()
        self.assertFalse(self.guide() or self.me.get(W).json()["moods"])
