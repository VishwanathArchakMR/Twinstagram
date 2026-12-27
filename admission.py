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


def fingerprint(code):
    return hashlib.sha256(code.strip().encode()).hexdigest()


def check(db,code):
    policy=mode()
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
    if cap or policy=="invite" or os.getenv("TWIN_ENV")=="production":
        db.execute("BEGIN IMMEDIATE")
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
    return dict(mode=mode(),cap=os.getenv("TWIN_ACCOUNT_CAP") or None,
                invites=rows(db,"""SELECT id,issuer,expires,CASE WHEN state='pending' AND expires<=unixepoch()
                       THEN 'expired' ELSE state END AS status FROM beta_invites
                       WHERE expires>unixepoch()-2592000
                       ORDER BY CASE WHEN state='pending' AND expires>unixepoch() THEN 0 ELSE 1 END,
                       created DESC,id LIMIT 100"""))


def create(db,user):
    with db:
        db.execute("BEGIN IMMEDIATE")
        ensure(admin(db,user),403)
        ensure(mode()!="open",409)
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
