"""Opt-in personal check-ins and a separate, revocable step-count import."""
from datetime import date,datetime,timedelta,timezone
from typing import Literal

from pydantic import BaseModel,ConfigDict,Field,StrictBool,StrictInt,field_validator

from trust import ensure, rows

TOPICS=("Study breaks","Starting a career","Creative pauses")
PHRASES=("I’m taking a short break too.","You can ask for help here.","One small step counts.",
         "Thanks for showing up today.","I’m rooting for you.")


class Form(BaseModel):
    model_config=ConfigDict(extra="forbid")


class Settings(Form):
    consent: StrictBool
    calm: StrictBool=False


class Mood(Form):
    feeling: Literal["Low","Tired","Okay","Good","Great"]


class Permission(Form):
    consent: StrictBool


class Activity(Form):
    day: date
    steps: StrictInt=Field(ge=0,le=200000)

    @field_validator("day",mode="before")
    @classmethod
    def iso_day(cls,value):
        if not isinstance(value,str) or date.fromisoformat(value).isoformat()!=value:
            raise ValueError("Expected YYYY-MM-DD")
        return value


class Support(Form):
    topic: str
    phrase: str


def today():
    return datetime.now(timezone.utc).date()


def require_opt_in(db,user):
    prefs=db.execute("SELECT * FROM wellness WHERE owner=?",(user,)).fetchone()
    ensure(prefs,403)
    return prefs


def configure(db,user,data):
    with db:
        db.execute("BEGIN IMMEDIATE")
        if data.consent:
            db.execute("""INSERT INTO wellness(owner,calm) VALUES(?,?)
                ON CONFLICT(owner) DO UPDATE SET calm=excluded.calm""",(user,int(data.calm)))
        else:
            db.execute("DELETE FROM wellness WHERE owner=?",(user,))
    return {}


def change(db,user,data):
    with db:
        db.execute("BEGIN IMMEDIATE")
        prefs=require_opt_in(db,user)
        if isinstance(data,Mood):
            db.execute("""INSERT INTO moods VALUES(?,?,?) ON CONFLICT(owner,day)
                        DO UPDATE SET feeling=excluded.feeling""",(user,today().isoformat(),data.feeling))
        elif isinstance(data,Permission):
            db.execute("UPDATE wellness SET wearable=? WHERE owner=?",(int(data.consent),user))
            if not data.consent:
                db.execute("DELETE FROM activity_imports WHERE owner=?",(user,))
        elif isinstance(data,Activity):
            ensure(prefs["wearable"],403)
            ensure(0<=(today()-data.day).days<30,422)
            db.execute("""INSERT INTO activity_imports VALUES(?,?,?) ON CONFLICT(owner,day)
                        DO UPDATE SET steps=excluded.steps""",(user,data.day.isoformat(),data.steps))
        elif isinstance(data,Support):
            ensure(data.topic in TOPICS and data.phrase in PHRASES,422)
            db.execute("""INSERT INTO encouragement VALUES(?,?,?,unixepoch()) ON CONFLICT(owner,topic)
                DO UPDATE SET phrase=excluded.phrase,created=excluded.created""",(user,data.topic,data.phrase))
    return {}


def dashboard(db,user):
    db.execute("BEGIN")
    prefs=db.execute("SELECT * FROM wellness WHERE owner=?",(user,)).fetchone()
    if not prefs:
        return {"enabled":False}
    start=(today()-timedelta(days=29)).isoformat()
    moods=rows(db,"SELECT day,feeling FROM moods WHERE owner=? AND day>=? ORDER BY day DESC",user,start)
    activity=rows(db,"SELECT day,steps FROM activity_imports WHERE owner=? AND day>=? ORDER BY day DESC",user,start) if prefs["wearable"] else []
    wall=rows(db,"""SELECT topic,phrase,count(*) AS total FROM encouragement e
        WHERE created>unixepoch()-604800 AND NOT EXISTS(SELECT 1 FROM excluded x WHERE x.owner=? AND x.target=e.owner)
        GROUP BY topic,phrase ORDER BY topic,phrase""",user)
    months={}
    for item in rows(db,"""SELECT substr(day,1,7) AS month,feeling,count(*) AS n FROM moods
          WHERE owner=? AND day>=? GROUP BY substr(day,1,7),feeling ORDER BY month DESC,feeling""",
          user,(today()-timedelta(days=365)).isoformat()):
        month=months.setdefault(item["month"],dict(month=item["month"],days=0,feelings={}))
        month["feelings"][item["feeling"]]=item["n"]
        month["days"]+=item["n"]
    return dict(months=list(months.values()),enabled=True,calm=bool(prefs["calm"]),wearable=bool(prefs["wearable"]),
                today=today().isoformat(),moods=moods,activity=activity,wall=wall,topics=TOPICS,phrases=PHRASES)
