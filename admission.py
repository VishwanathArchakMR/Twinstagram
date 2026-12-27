"""Single-use private beta invitations. Never persist or log the bearer code."""
import hashlib
import os
import secrets

from fastapi import HTTPException

from trust import admin, audit, ensure, rows


def mode():
    default="paused" if os.getenv("TWIN_ENV") in ("staging","production") else "open"
    value=os.getenv("TWIN_REGISTRATION",default)
    return value if value in ("open","invite") else "paused"


def control(db):
    row=db.execute("SELECT frozen,revision FROM beta_control WHERE id=1").fetchone()
    ensure(row,503)
    return bool(row[0]),row[1]


def effective(db):
    return "paused" if control(db)[0] else mode()


def freeze(db,user,frozen,revision):
    with db:
        db.execute("BEGIN IMMEDIATE")
        ensure(admin(db,user),403)
        # A moderator cannot use this control to enable public registration.
        ensure(frozen or mode()!="open",409)
        changed=db.execute("""UPDATE beta_control SET frozen=?,revision=revision+1
                              WHERE id=1 AND revision=? AND frozen<>?""",(int(frozen),revision,int(frozen)))
        ensure(changed.rowcount==1,409)
        if frozen:
            db.execute("""UPDATE beta_invites SET fingerprint=NULL,state='revoked'
                          WHERE state='pending' AND expires>unixepoch()""")
        audit(db,user,"Froze beta and revoked pending invitations" if frozen else "Cleared beta freeze")
    return {}


def fingerprint(code):
    return hashlib.sha256(code.strip().encode()).hexdigest()


def check(db,code):
    policy=effective(db)
    if policy=="paused":
        raise HTTPException(403,"Registration is paused.")
    if policy=="invite":
        if not db.execute("""SELECT 1 FROM beta_invites WHERE fingerprint=?
                             AND state='pending' AND expires>unixepoch()""",(fingerprint(code),)).fetchone():
            raise HTTPException(403,"A current beta invitation is required.")
    else:
        key=os.getenv("TWIN_ENROLLMENT_KEY")
        if key and not secrets.compare_digest(code.encode(),key.encode()):
            raise HTTPException(403,"A current beta invitation is required.")
    return policy


def claim(db,policy,code):
    """Call inside the transaction inserting the new user and session."""
    cap=os.getenv("TWIN_ACCOUNT_CAP","")
    db.execute("BEGIN IMMEDIATE")
    ensure(effective(db)==policy and policy!="paused",403)
    if cap or os.getenv("TWIN_ENV")=="production":
        if not cap.isascii() or not cap.isdecimal() or len(cap)>9 or db.execute(
                "SELECT count(*) FROM users").fetchone()[0]>=int(cap):
            raise HTTPException(403,"Beta capacity reached.")
    if policy=="invite":
        used=db.execute("""UPDATE beta_invites SET fingerprint=NULL,state='used'
            WHERE fingerprint=? AND state='pending' AND expires>unixepoch()""",(fingerprint(code),))
        ensure(used.rowcount==1,403)


def panel(db,user):
    ensure(admin(db,user),403)
    frozen,revision=control(db)
    accounts=db.execute("SELECT count(*) FROM users").fetchone()[0]
    pending=db.execute("SELECT count(*) FROM beta_invites WHERE state='pending' AND expires>unixepoch()").fetchone()[0]
    return dict(mode=mode(),frozen=frozen,revision=revision,accounts=accounts,pending=pending,cap=os.getenv("TWIN_ACCOUNT_CAP") or None,
                invites=rows(db,"""SELECT id,issuer,expires,CASE WHEN state='pending' AND expires<=unixepoch()
                       THEN 'expired' ELSE state END AS status FROM beta_invites
                       WHERE expires>unixepoch()-2592000
                       ORDER BY CASE WHEN state='pending' AND expires>unixepoch() THEN 0 ELSE 1 END,
                       created DESC,id LIMIT 100"""))


def create(db,user):
    with db:
        db.execute("BEGIN IMMEDIATE")
        ensure(admin(db,user),403)
        ensure(mode()!="open" and not control(db)[0],409)
        db.execute("DELETE FROM beta_invites WHERE expires<=unixepoch()-2592000")
        ensure(db.execute("SELECT count(*) FROM beta_invites WHERE issuer=? AND created>unixepoch()-3600",
                          (user,)).fetchone()[0]<20,429)
        ensure(db.execute("SELECT count(*) FROM beta_invites WHERE state='pending' AND expires>unixepoch()").fetchone()[0]<100,429)
        code=secrets.token_urlsafe(24)
        ref=secrets.token_hex(8)
        db.execute("INSERT INTO beta_invites VALUES(?,?,?,unixepoch(),unixepoch()+172800,'pending')",
                   (ref,user,fingerprint(code)))
        audit(db,user,"Issued beta invitation "+ref)
    return {"id":ref,"code":code}


def revoke(db,user,ref):
    with db:
        db.execute("BEGIN IMMEDIATE")
        ensure(admin(db,user),403)
        ensure(db.execute("""UPDATE beta_invites SET fingerprint=NULL,state='revoked'
            WHERE id=? AND state='pending' AND expires>unixepoch()""",(ref,)).rowcount,409)
        audit(db,user,"Revoked beta invitation "+ref)
    return {}
