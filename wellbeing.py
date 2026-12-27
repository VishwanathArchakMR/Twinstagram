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



Goal=Literal["Pause","Focus","Connect","Reflect"]
Energy=Literal["Quiet","Steady","High"]


class Plan(Form):
    consent: StrictBool
    goal: Goal="Pause"
    minutes: StrictInt=5
    adaptive: StrictBool=False
    reminder: StrictInt=0

    @field_validator("minutes")
    @classmethod
    def duration(cls,value):
        if value not in (2,5,10):
            raise ValueError("Choose 2, 5 or 10 minutes")
        return value

    @field_validator("reminder")
    @classmethod
    def interval(cls,value):
        if value not in (0,10,20,30):
            raise ValueError("Choose a break interval or turn reminders off")
        return value


class Feedback(Form):
    suggestion: str
    rating: Literal["Helpful","Hide","Reset"]


# A closed set of non-clinical activities. Only explicit choices affect the order.
IDEAS={
    "screen": ("Pause",2,"Look away from the feed","Leave the phone face down and notice a sound nearby."),
    "space": ("Pause",5,"Make a little room","Put one distraction out of sight and spend a few minutes away from notifications."),
    "quiet": ("Pause",10,"Take an offline pause","Pick something you enjoy doing without a screen. Leave the next task for later."),
    "start": ("Focus",2,"Pick a first step","Name one small task and decide what would count as a good stopping point."),
    "single": ("Focus",5,"Try a single task","Close the extra tabs and give one small task your attention."),
    "block": ("Focus",10,"Make progress on one thing","Set aside unrelated messages and work on just one part of your project."),
    "hello": ("Connect",2,"Say hello","Think of someone you trust. If you like, ask whether they have time to talk."),
    "thanks": ("Connect",5,"Write a thank-you","Draft a note about one specific thing you appreciated. Sending it is optional."),
    "chat": ("Connect",10,"Make time for a conversation","Invite a friend to catch up when it works for both of you."),
    "notice": ("Reflect",2,"Notice one moment","Think of a moment you want to remember from today."),
    "list": ("Reflect",5,"Think about what helped","Pick one thing you want to repeat and one you could let go of."),
    "review": ("Reflect",10,"Look back at the week","Consider what took your attention and what you want to make room for next.")
}


def guidance(db,user,moods,day):
    plan=db.execute("SELECT goal,minutes,adaptive,reminder FROM wellbeing_plans WHERE owner=?",(user,)).fetchone()
    if not plan:
        return None
    plan=dict(plan)
    plan["adaptive"]=bool(plan["adaptive"])
    ratings=dict((r[0],r[1]) for r in db.execute(
        "SELECT suggestion,rating FROM wellbeing_feedback WHERE owner=? ORDER BY suggestion",(user,)))
    current=next((m for m in moods if m["day"]==day.isoformat()),{})
    feeling=current.get("feeling")
    energy=current.get("energy")
    need=current.get("need")
    quiet=energy=="Quiet" or (not energy and feeling in ("Low","Tired"))
    recent=[m for m in moods if m["day"]>=(day-timedelta(days=6)).isoformat()]
    votes={g:sum(m.get("need")==g for m in recent) for g in ("Pause","Connect","Focus","Reflect")}
    style="standard"
    if plan["adaptive"] and current:
        if quiet:
            style="quiet"
        elif energy=="High" or (not energy and feeling in ("Good","Great")):
            style="bright"
    ranked=[]
    for key,(goal,minutes,title,detail) in IDEAS.items():
        if minutes>plan["minutes"] or ratings.get(key)=="Hide":
            continue
        reasons=[]
        score=0
        if need==goal:
            score+=100
            reasons.append("Today’s choice")
        if goal==plan["goal"]:
            score+=30
            reasons.append("Your goal")
        if votes[goal]>=2:
            score+=4
            reasons.append(f"Chosen on {votes[goal]} of the last 7 days")
        if ratings.get(key)=="Helpful":
            score+=14
            reasons.append("Marked helpful")
        if quiet and minutes==2:
            score+=10
            reasons.append("Short option for a quieter day")
        elif not quiet and minutes==plan["minutes"]:
            score+=3
            reasons.append("Fits your time")
        if feeling in ("Low","Tired") and goal=="Pause":
            score+=7
            reasons.append("A pause based on today’s check-in")
        if feeling in ("Good","Great") and goal=="Connect":
            score+=6
            reasons.append("A chance to share a good moment")
        ranked.append((score,dict(id=key,goal=goal,minutes=minutes,title=title,detail=detail,
                                  reasons=reasons or ["Within your time limit"])))
    ranked.sort(key=lambda pair:-pair[0])
    # Show different kinds of activities whenever possible.
    picks=[]
    for _,item in ranked:
        if not any(other["goal"]==item["goal"] for other in picks):
            picks.append(item)
    # Reflect only the member's own words. No diagnosis or inferred cause.
    reflection={
        "Low":"You marked today as low. You can leave it there without explaining why.",
        "Tired":"You said you’re tired. It’s fine to choose a shorter option or skip it.",
        "Okay":"You chose okay. Is there anything you’d like to make space for today?",
        "Good":"You marked today as good. What would you like to remember about it?",
        "Great":"You chose great. Is there a moment you’d like to enjoy again?"
    }.get(feeling,"Choose a feeling if you want to tailor these ideas to today.")
    return dict(plan=plan,style=style,reflection=reflection,picks=picks[:3],ratings=[
        dict(id=k,title=IDEAS[k][2],rating=v) for k,v in ratings.items() if k in IDEAS])


class Mood(Form):
    energy: Energy|None=None
    need: Goal|None=None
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
            db.execute("""INSERT INTO moods(owner,day,feeling,energy,need) VALUES(?,?,?,?,?)
                ON CONFLICT(owner,day) DO UPDATE SET feeling=excluded.feeling,
                    energy=excluded.energy,need=excluded.need""",
                (user,today().isoformat(),data.feeling,data.energy,data.need))
        elif isinstance(data,Plan):
            if data.consent:
                db.execute("""INSERT INTO wellbeing_plans VALUES(?,?,?,?,?)
                    ON CONFLICT(owner) DO UPDATE SET goal=excluded.goal,minutes=excluded.minutes,
                    adaptive=excluded.adaptive,reminder=excluded.reminder""",
                    (user,data.goal,data.minutes,int(data.adaptive),data.reminder))
            else:
                db.execute("DELETE FROM wellbeing_plans WHERE owner=?",(user,))
        elif isinstance(data,Feedback):
            ensure(db.execute("SELECT 1 FROM wellbeing_plans WHERE owner=?",(user,)).fetchone(),403)
            ensure(data.suggestion in IDEAS,422)
            if data.rating=="Reset":
                db.execute("DELETE FROM wellbeing_feedback WHERE owner=? AND suggestion=?",(user,data.suggestion))
            else:
                db.execute("""INSERT INTO wellbeing_feedback VALUES(?,?,?)
                    ON CONFLICT(owner,suggestion) DO UPDATE SET rating=excluded.rating""",
                    (user,data.suggestion,data.rating))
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


def erase_day(db,user,day):
    with db:
        db.execute("BEGIN IMMEDIATE")
        require_opt_in(db,user)
        ensure(db.execute("DELETE FROM moods WHERE owner=? AND day=?",(user,day.isoformat())).rowcount)
    return {}


def dashboard(db,user):
    db.execute("BEGIN")
    prefs=db.execute("SELECT * FROM wellness WHERE owner=?",(user,)).fetchone()
    if not prefs:
        return {"enabled":False}
    day=today()
    start=(day-timedelta(days=29)).isoformat()
    moods=rows(db,"SELECT day,feeling,energy,need FROM moods WHERE owner=? AND day BETWEEN ? AND ? ORDER BY day DESC",user,start,day.isoformat())
    moods=[{k:v for k,v in m.items() if v is not None} for m in moods]
    activity=rows(db,"SELECT day,steps FROM activity_imports WHERE owner=? AND day>=? ORDER BY day DESC",user,start) if prefs["wearable"] else []
    wall=rows(db,"""SELECT topic,phrase,count(*) AS total FROM encouragement e
        WHERE created>unixepoch()-604800 AND NOT EXISTS(SELECT 1 FROM excluded x WHERE x.owner=? AND x.target=e.owner)
        GROUP BY topic,phrase ORDER BY topic,phrase""",user)
    months={}
    for item in rows(db,"""SELECT substr(day,1,7) AS month,feeling,count(*) AS n FROM moods
          WHERE owner=? AND day>=? GROUP BY substr(day,1,7),feeling ORDER BY month DESC,feeling""",
          user,(day-timedelta(days=365)).isoformat()):
        month=months.setdefault(item["month"],dict(month=item["month"],days=0,feelings={}))
        month["feelings"][item["feeling"]]=item["n"]
        month["days"]+=item["n"]
    return dict(months=list(months.values()),enabled=True,calm=bool(prefs["calm"]),wearable=bool(prefs["wearable"]),
                today=day.isoformat(),guide=guidance(db,user,moods,day),moods=moods,activity=activity,wall=wall,topics=TOPICS,phrases=PHRASES)
