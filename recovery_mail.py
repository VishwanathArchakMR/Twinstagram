"""Optional verified recovery addresses. Delivery happens after the database commit."""
import hashlib
import os
import secrets
import smtplib
import ssl
from email.message import EmailMessage

from fastapi import HTTPException
from pydantic import BaseModel,Field

from trust import audit,ensure,hash_password,otp


class Handle(BaseModel):
    name:str=Field(pattern=r"^[a-z0-9_]{3,24}$")


class Reset(Handle):
    token:str=Field(min_length=1,max_length=128)
    password:str=Field(min_length=12,max_length=128)
    code:str=Field(default="",max_length=12)


def enabled():
    return all(os.getenv("TWIN_SMTP_"+key) for key in ("HOST","USER","PASSWORD","FROM"))


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def deliver(address,user,purpose,token):
    try:
        mail=EmailMessage()
        mail["To"]=address
        mail["From"]=os.environ["TWIN_SMTP_FROM"]
        task="verify your recovery address" if purpose=="verify" else "reset your password"
        mail["Subject"]="Twinstagram account confirmation"
        mail.set_content(f"Use this code to {task} for ${user} within 15 minutes.\n\n{token}\n\n"
                         "Do not share this code. Ignore this message if you did not request it.")
        with smtplib.SMTP_SSL(os.environ["TWIN_SMTP_HOST"],465,timeout=8,context=ssl.create_default_context()) as smtp:
            smtp.login(os.environ["TWIN_SMTP_USER"],os.environ["TWIN_SMTP_PASSWORD"])
            smtp.send_message(mail)
    except (OSError,smtplib.SMTPException,ValueError,KeyError):
        print('{"event":"recovery_delivery_failed"}',flush=True)


def throttle(db,source,limit):
    db.execute("DELETE FROM request_limits WHERE expires<=unixepoch()")
    row=db.execute("""INSERT INTO request_limits VALUES(?,1,unixepoch()+900)
        ON CONFLICT(bucket) DO UPDATE SET attempts=request_limits.attempts+1 RETURNING attempts""",
        (digest("mail/"+source),)).fetchone()
    return row[0]<=limit


def issue(db,user,address,purpose,background):
    ensure(enabled(),503)
    token=secrets.token_urlsafe(24)
    db.execute("""INSERT INTO mail_tokens VALUES(?,?,?,?,unixepoch()+900)
        ON CONFLICT(owner,purpose) DO UPDATE SET address=excluded.address,
        fingerprint=excluded.fingerprint,expires=excluded.expires""",(user,purpose,address,digest(token)))
    background.add_task(deliver,address,user,purpose,token)


def request_reset(db,user,ip,background):
    with db:
        db.execute("BEGIN IMMEDIATE")
        if not enabled() or not throttle(db,"ip/"+ip,12) or not throttle(db,"send/"+user,3):
            return {}
        row=db.execute("SELECT address FROM recovery_addresses WHERE owner=?",(user,)).fetchone()
        if row:
            issue(db,user,row[0],"reset",background)
    return {}


def consume(db,user,purpose,token):
    row=db.execute("""DELETE FROM mail_tokens WHERE owner=? AND purpose=? AND fingerprint=?
                      AND expires>unixepoch() RETURNING address""",(user,purpose,digest(token.strip()))).fetchone()
    ensure(row and enabled(),403)
    return row[0]


def reset(db,data,ip):
    # Commit attempt accounting separately so invalid OTPs cannot roll it back.
    with db:
        db.execute("BEGIN IMMEDIATE")
        allowed=throttle(db,"redeem/"+ip,20) and throttle(db,"verify/"+data.name,8)
    if not allowed:
        raise HTTPException(429,"Try again later.")
    with db:
        db.execute("BEGIN IMMEDIATE")
        address=consume(db,data.name,"reset",data.token)
        ensure(db.execute("SELECT 1 FROM recovery_addresses WHERE owner=? AND address=?",
                          (data.name,address)).fetchone(),403)
        otp(db,data.name,data.code)
        salt=secrets.token_bytes(16)
        db.execute("UPDATE users SET salt=?,digest=? WHERE name=?",
                   (salt,hash_password(data.password,salt),data.name))
        db.execute("DELETE FROM sessions WHERE name=?",(data.name,))
        for table in ("mail_tokens","credentials","challenges"):
            db.execute(f"DELETE FROM {table} WHERE owner=?",(data.name,))
        audit(db,data.name,"Password reset via verified email")
    return {}
