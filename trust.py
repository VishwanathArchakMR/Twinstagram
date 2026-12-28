"""Account safety and moderation operations."""
import hashlib
import secrets
import time
import pyotp
from fastapi import HTTPException


def ensure(ok, code=404):
    if not ok:
        raise HTTPException(code,"Unavailable or invalid credentials")


def audit(db,user,event):
    db.execute("DELETE FROM actions WHERE created<unixepoch()-2592000")
    db.execute("INSERT INTO actions VALUES(?,?,unixepoch())",(user,event))


def hash_password(password,salt):
    return hashlib.scrypt(password.encode(),salt=salt,n=2**17,r=8,p=1,maxmem=256*1024**2)


def password(db,user,value):
    row=db.execute("SELECT salt,digest FROM users WHERE name=?",(user,)).fetchone()
    ensure(row and secrets.compare_digest(hash_password(value,row["salt"]),row["digest"]),403)


def otp(db,user,code,enroll=False):
    row=db.execute("SELECT * FROM factors WHERE owner=?",(user,)).fetchone()
    if not enroll and (not row or not row["active"]):
        return
    now=int(time.time())
    step=now//30
    ensure(row and row["secret"] and pyotp.TOTP(row["secret"]).verify(code,for_time=now),403)
    ensure(db.execute("UPDATE factors SET active=1,last_step=? WHERE owner=? AND last_step<?",
                      (step,user,step)).rowcount,403)


def admin(db,user):
    return bool(db.execute("SELECT 1 FROM moderators WHERE owner=?",(user,)).fetchone())


def rows(db,sql,*args):
    return [dict(r) for r in db.execute(sql,args)]


REASONS=("Spam","Harassment","Impersonation","Privacy violation","Unsafe content","Other","No violation")


def restricted(db,user,capability):
    return bool(db.execute("SELECT 1 FROM restrictions WHERE owner=? AND capability=?",
                           (user,capability)).fetchone())


def require_allowed(db,user,capability):
    if restricted(db,user,capability):
        raise HTTPException(403,"Disabled in Safety and privacy.")


def status(db,user,token):
    return dict(
        restricted=[r[0] for r in db.execute("SELECT capability FROM restrictions WHERE owner=? ORDER BY capability",(user,))],
        submitted=rows(db,"""SELECT id,state,decision,resolution,submitted_at FROM reports WHERE reporter=?
                            ORDER BY submitted_at DESC,id LIMIT 100""",user),
        devices=rows(db,"""SELECT d.id,d.label,s.expires,s.token=? AS current FROM sessions s
            JOIN devices d ON s.token=d.token WHERE s.name=? AND s.expires>unixepoch()""",token,user),
        blocks=rows(db,"SELECT target FROM blocks WHERE owner=?",user),
        factors=rows(db,"SELECT active FROM factors WHERE owner=?",user),
        logins=rows(db,"SELECT provider,id FROM credentials WHERE owner=?",user),
        events=rows(db,"SELECT action,created FROM actions WHERE owner=? AND created>=unixepoch()-2592000 ORDER BY created DESC LIMIT 50",user),
        decisions=rows(db,"""SELECT r.id,p.topic,r.state,r.decision,r.resolution FROM reports r JOIN posts p ON r.post=p.id
                            WHERE p.author=? AND r.state IN ('hidden','appealed','upheld','restored')""",user),
        queue=rows(db,"""SELECT r.id,r.reason,r.state,r.appeal,r.decision,p.author,p.body FROM reports r
                        JOIN posts p ON r.post=p.id WHERE r.state IN ('open','appealed')
                        AND r.reporter<>? AND p.author<>? ORDER BY r.state,r.submitted_at,r.id LIMIT 100""",user,user) if admin(db,user) else [])


def export(db,user,token):
    data=status(db,user,token)
    data.pop("queue")
    data.pop("submitted")
    # Appeals belong to authors. Reporter exports contain only their own text and outcomes.
    data["reports"]=rows(db,"SELECT id,post,reason,state,decision,resolution,submitted_at FROM reports WHERE reporter=?",user)
    data["appeals"]=rows(db,"""SELECT id,appeal FROM reports WHERE appeal IS NOT NULL AND
                             post IN (SELECT id FROM posts WHERE author=?)""",user)
    for table,column in (("profiles","owner"),("following","owner"),("saved","owner"),("attendance","owner"),("comments","owner"),("reactions","owner"),("posts","author"),("messages","author"),("members","name"),
                         ("twin_preferences","owner"),("memories","owner"),("memory_settings","owner"),
                         ("memory_events","owner"),("twin_hidden","owner"),("twin_watch","owner"),
                         ("twin_alerts","owner"),("uploads","owner")):
        data[table]=rows(db,f"SELECT * FROM {table} WHERE {column}=?",user)
    for table in ("twin_briefs","brief_items","twin_pairing","twin_styles","twin_grants","twin_receipts"):
        data[table]=rows(db,f"SELECT * FROM {table} WHERE owner=?",user)
    for table in ("careers","job_preferences","team_members","project_votes","portfolio","opportunities","wellness","wellbeing_plans","wellbeing_feedback","moods","activity_imports","encouragement","notebooks","trials","trial_receipts","trial_options","creator_credits","recovery_addresses","orbit_cards","orbit_polls","orbit_votes","post_photos","portraits","applications","visits","tickets","directory","job_watches","curation","reposts","public_notes"):
        data[table]=rows(db,f"SELECT * FROM {table} WHERE owner=?",user)
    data["workspaces"]=rows(db,"SELECT * FROM workspaces WHERE id IN (SELECT project FROM workspace_roster WHERE owner=?)",user)
    data["work_items"]=rows(db,"SELECT * FROM work_items WHERE author=?",user)
    data["studio"]=rows(db,"SELECT * FROM studio_projects WHERE owner=? OR subject=?",user,user)
    data["live_messages"]=rows(db,"SELECT * FROM live_messages WHERE author=?",user)
    data["receipts"]=rows(db,"SELECT room,seen FROM chat_presence WHERE owner=?",user)
    data["friendships"]=rows(db,"SELECT * FROM friendships WHERE sender=? OR recipient=?",user,user)
    data["moments"]=rows(db,"SELECT * FROM moments WHERE post IN (SELECT id FROM posts WHERE author=?)",user)
    data["intros"]=rows(db,"SELECT * FROM intros WHERE guest=? OR post IN (SELECT id FROM posts WHERE author=?)",user,user)
    data["circles"]=rows(db,"SELECT id,title FROM circles WHERE owner=?",user)
    return data


def evict(db,cid,target):
    db.execute("DELETE FROM chat_presence WHERE owner=? AND room=?", (target,"g."+cid))
    for table in ("comments","saved","attendance","reactions"):
        db.execute(f"DELETE FROM {table} WHERE owner=? AND post IN (SELECT id FROM posts WHERE circle=?)",(target,cid))
    db.execute("DELETE FROM posts WHERE id IN (SELECT post FROM studio_projects WHERE circle=? AND subject=?)",(cid,target))
    db.execute("DELETE FROM posts WHERE circle=? AND author=?",(cid,target))
    db.execute("DELETE FROM intros WHERE guest=? AND post IN (SELECT id FROM posts WHERE circle=?)",(target,cid))
    db.execute("DELETE FROM workspaces WHERE circle=? AND id IN (SELECT project FROM team_members WHERE owner=?)",(cid,target))
    db.execute("DELETE FROM members WHERE circle=? AND name=?",(cid,target))
    db.execute("INSERT OR IGNORE INTO bans VALUES(?,?)",(cid,target))
    db.execute("UPDATE circles SET invite=? WHERE id=?",(secrets.token_urlsafe(18),cid))


def erase(db,user):
    import media
    for row in rows(db,"SELECT id FROM uploads WHERE owner=?",user):
        s3,bucket=media.client()
        for obj in ["clean/"+row["id"]+".jpg","quarantine/"+row["id"]]:
            s3.delete_object(Bucket=bucket,Key=obj)
    db.execute("DELETE FROM sessions WHERE name=?",(user,))
    db.execute("DELETE FROM challenges WHERE owner=?",(user,))
    db.execute("DELETE FROM posts WHERE id IN (SELECT post FROM studio_projects WHERE subject=?)",(user,))
    db.execute("DELETE FROM posts WHERE author=?",(user,))
    db.execute("DELETE FROM intros WHERE guest=?",(user,))
    db.execute("DELETE FROM workspaces WHERE id IN (SELECT project FROM team_members WHERE owner=?)",(user,))
    db.execute("DELETE FROM members WHERE name=?",(user,))
    for row in rows(db,"SELECT id FROM circles WHERE owner=?",user):
        cid=row["id"]
        next_owner=db.execute("SELECT name FROM members WHERE circle=? ORDER BY name LIMIT 1",(cid,)).fetchone()
        if next_owner:
            db.execute("UPDATE circles SET owner=?,invite=? WHERE id=?",(next_owner[0],secrets.token_urlsafe(18),cid))
        else:
            db.execute("DELETE FROM circles WHERE id=?",(cid,))
    db.execute("DELETE FROM users WHERE name=?",(user,))
