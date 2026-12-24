"""Short-lived challenges for browser passkeys and provider ID tokens."""
import base64
import json
import os
import secrets
from functools import lru_cache

import jwt
import webauthn as wa
from fastapi import HTTPException
from webauthn.helpers.structs import AuthenticatorSelectionCriteria, ResidentKeyRequirement, UserVerificationRequirement

from trust import ensure

ISSUERS = {"google":("https://accounts.google.com","https://www.googleapis.com/oauth2/v3/certs"),
           "apple":("https://appleid.apple.com","https://appleid.apple.com/auth/keys")}


@lru_cache
def keys(provider):
    return jwt.PyJWKClient(ISSUERS[provider][1],timeout=5)


def begin(db,request,response,provider,user=None):
    if provider=="passkey" and request.url.hostname=="127.0.0.1":
        raise HTTPException(400,"Open the app on localhost and sign in there to use passkeys.")
    ensure(provider=="passkey" or provider in enabled(),503)
    nonce=secrets.token_urlsafe(32)
    role="link" if user else "login"
    with db:
        db.execute("DELETE FROM challenges WHERE expires<=unixepoch()")
        db.execute("INSERT INTO challenges VALUES(?,?,?,unixepoch()+180)",(nonce,role+provider,user))
    response.set_cookie("challenge",nonce,httponly=True,secure=request.url.scheme=="https",samesite="strict",max_age=180)
    if provider!="passkey":
        ensure(provider in enabled(),503)
        return {"nonce":nonce,"client":os.environ["TWIN_"+provider.upper()+"_CLIENT_ID"]}
    challenge=wa.base64url_to_bytes(nonce)
    host=request.url.hostname
    if user:
        opts=wa.generate_registration_options(rp_id=host,rp_name="Twinstagram",user_name=user,
            user_id=secrets.token_bytes(32),challenge=challenge,
            authenticator_selection=AuthenticatorSelectionCriteria(
                resident_key=ResidentKeyRequirement.REQUIRED,user_verification=UserVerificationRequirement.REQUIRED))
    else:
        opts=wa.generate_authentication_options(rp_id=host,challenge=challenge,
            user_verification=UserVerificationRequirement.REQUIRED)
    return json.loads(wa.options_to_json(opts))


def finish(db,request,provider,payload,user=None):
    nonce=request.cookies.get("challenge","")
    purpose=("link" if user else "login")+provider
    with db:
        row=db.execute("DELETE FROM challenges WHERE id=? AND purpose=? AND expires>unixepoch() RETURNING owner",
                       (nonce,purpose)).fetchone()
        ensure(row and row[0]==user,403)
    material=""
    try:
        if provider=="passkey":
            args=dict(credential=payload,expected_origin=str(request.base_url).rstrip("/"),
                      expected_rp_id=request.url.hostname,expected_challenge=wa.base64url_to_bytes(nonce),
                      require_user_verification=True)
            if user:
                result=wa.verify_registration_response(**args)
                cid=base64.urlsafe_b64encode(result.credential_id).decode().rstrip("=")
                material=base64.b64encode(result.credential_public_key).decode()
                counter=result.sign_count
            else:
                cid=payload["id"]
        else:
            client=os.getenv("TWIN_"+provider.upper()+"_CLIENT_ID")
            ensure(client,503)
            token=exchange(provider,payload["authorization"],request,payload.get("verifier",""))
            public=keys(provider).get_signing_key_from_jwt(token).key
            claims=jwt.decode(token, public, algorithms=["RS256"],issuer=ISSUERS[provider][0],
                              audience=client,options={"require":["iat","exp","sub","nonce"]})
            ensure(claims["nonce"]==nonce,403)
            cid=provider+":"+claims["sub"]
            counter=0
        with db:
            db.execute("BEGIN IMMEDIATE")
            if user:
                ensure(db.execute("INSERT OR IGNORE INTO credentials VALUES(?,?,?,?,?)",
                                  (cid,user,provider,material,counter)).rowcount,409)
                return user
            record=db.execute("SELECT * FROM credentials WHERE id=? AND provider=?",(cid,provider)).fetchone()
            ensure(record,403)
            if provider=="passkey":
                result=wa.verify_authentication_response(**args,
                    credential_public_key=base64.b64decode(record["material"]),
                    credential_current_sign_count=record["counter"])
                db.execute("UPDATE credentials SET counter=? WHERE id=?",(result.new_sign_count,cid))
            return record["owner"]
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(403,"Identity verification failed") from exc


def enabled():
    return [p for p in ISSUERS if os.getenv("TWIN_"+p.upper()+"_CLIENT_ID")
            and os.getenv("TWIN_"+p.upper()+"_CLIENT_SECRET")]


def exchange(provider,code,request,verifier):
    import httpx
    ensure(provider in enabled(),503)
    endpoint={"google":"https://oauth2.googleapis.com/token",
              "apple":"https://appleid.apple.com/auth/token"}[provider]
    prefix="TWIN_"+provider.upper()
    data=dict(client_id=os.environ[prefix+"_CLIENT_ID"],client_secret=os.environ[prefix+"_CLIENT_SECRET"],
              grant_type="authorization_code",code=code,redirect_uri=str(request.base_url))
    if provider=="google":
        data["code_verifier"]=verifier
    reply=httpx.post(endpoint,data=data,timeout=8,trust_env=False)
    reply.raise_for_status()
    return reply.json()["id_token"]
