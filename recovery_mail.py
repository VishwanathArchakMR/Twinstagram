"""Optional verified recovery addresses. Delivery happens after the database commit."""
import hashlib
import httpx
from cryptography.fernet import Fernet, InvalidToken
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


def cipher():
    return Fernet(os.environ["TWIN_MAIL_KEY"].encode("ascii"))


def enabled():
    if os.getenv("TWIN_MAIL_KEY"):
        try:
            cipher()
        except (ValueError,TypeError):
            return False
    elif os.getenv("TWIN_ENV") in ("staging","production") or os.getenv("TWIN_RESEND_KEY"):
        return False
    return bool(os.getenv("TWIN_SMTP_FROM") and (os.getenv("TWIN_RESEND_KEY") or
                all(os.getenv("TWIN_SMTP_"+key) for key in ("HOST","USER","PASSWORD"))))


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def deliver(address,user,purpose,token,job=None):
    try:
        mail=EmailMessage()
        mail["To"]=address
        mail["From"]=os.environ["TWIN_SMTP_FROM"]
        task="verify your recovery address" if purpose=="verify" else "reset your password"
        mail["Subject"]="Twinstagram account confirmation"
        mail.set_content(f"Use this code to {task} for @{user} within 15 minutes.\n\n{token}\n\n"
                         "Do not share this code. Ignore this message if you did not request it.")
        if os.getenv("TWIN_RESEND_KEY"):
            with httpx.Client(timeout=8,trust_env=False,follow_redirects=False) as client:
                result=client.post("https://api.resend.com/emails",
                    headers={"Authorization":"Bearer "+os.environ["TWIN_RESEND_KEY"],
                             "Idempotency-Key":"recovery/"+job},
                    json={"from":str(mail["From"]),"to":[address],"subject":str(mail["Subject"]),
                          "text":mail.get_content()})
                result.raise_for_status()
                receipt=result.json()
                if not isinstance(receipt,dict) or not receipt.get("id"):
                    raise ValueError("Missing receipt")
        else:
            with smtplib.SMTP_SSL(os.environ["TWIN_SMTP_HOST"],465,timeout=8,context=ssl.create_default_context()) as smtp:
                smtp.login(os.environ["TWIN_SMTP_USER"],os.environ["TWIN_SMTP_PASSWORD"])
                smtp.send_message(mail)
        return True
    except (OSError,smtplib.SMTPException,ValueError,KeyError,httpx.HTTPError):
        print('{"event":"recovery_delivery_failed"}',flush=True)
        return False


def process(db):
    # Lease in a short transaction. Never hold the database lock during network I/O.
    with db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("""SELECT d.id,d.owner,d.purpose,d.payload,d.attempts,t.address,t.fingerprint
            FROM mail_dispatch d JOIN mail_tokens t ON t.owner=d.owner AND t.purpose=d.purpose
            WHERE d.due<=unixepoch() AND d.attempts<5 AND t.expires>unixepoch()+15
            ORDER BY d.due,d.id LIMIT 1""").fetchone()
        if not row:
            return False
        job,user,purpose,payload,count,address,fp=tuple(row[k] for k in
            ("id","owner","purpose","payload","attempts","address","fingerprint"))
        db.execute("UPDATE mail_dispatch SET attempts=attempts+1,due=unixepoch()+90 WHERE id=?",(job,))
    sent=False
    try:
        token=cipher().decrypt(payload.encode()).decode()
        if enabled() and secrets.compare_digest(digest(token),fp):
            sent=deliver(address,user,purpose,token,job)
    except (InvalidToken,ValueError,KeyError):
        print('{"event":"recovery_key_error"}',flush=True)
    with db:
        if sent:
            db.execute("DELETE FROM mail_dispatch WHERE id=? AND attempts=?",(job,count+1))
        else:
            db.execute("UPDATE mail_dispatch SET due=unixepoch()+? WHERE id=? AND attempts=?",
                       (15*2**count,job,count+1))
    return True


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
    db.execute("DELETE FROM mail_dispatch WHERE owner=? AND purpose=?",(user,purpose))
    if os.getenv("TWIN_MAIL_KEY"):
        db.execute("""INSERT INTO mail_dispatch(id,owner,purpose,payload,due,created)
                      VALUES(?,?,?,?,unixepoch(),unixepoch())""",
                   (secrets.token_hex(16),user,purpose,cipher().encrypt(token.encode()).decode()))
    else:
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
