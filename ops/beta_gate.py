"""Read-only preflight. Run from a trusted monitoring host against the private endpoint."""
import argparse
import json
import math
import os
from pathlib import Path
import time
from urllib.parse import urlsplit

import httpx


def failures(metrics,backup,drill,now,cap=None,require_email=False):
    issues=[]
    checks={"oldest_brief_seconds":(0,300),"registration_frozen":(0,0),"mail_exhausted":(0,0),"oldest_mail_seconds":(0,120),"worker_recent":(1,1),"alerts_exhausted":(0,0),"oldest_alert_seconds":(0,120),
            "incidents_open":(0,0),"billing_mismatches":(0,0)}
    if cap is not None:
        if not 1<=cap<=1000000:
            return ["configuration"]
        checks.update(invite_only=(1,1),account_cap=(cap,cap),accounts=(0,cap-1),pending_invites=(0,cap))
    if require_email:
        checks.update(mail_configured=(1,1),recent_email_reset=(1,1))
    values={}
    for line in metrics.splitlines():
        parts=line.split()
        if len(parts)==2 and parts[0].startswith("twinstagram_"):
            key=parts[0][len("twinstagram_"):]
            if key in checks:
                try:
                    values[key]=float(parts[1]) if key not in values else math.nan
                except ValueError:
                    values[key]=math.nan
    for key,(low,high) in checks.items():
        value=values.get(key,math.nan)
        if not low<=value<=high or not value.is_integer():
            issues.append(key)
    if cap is not None and not issues and values["accounts"]+values["pending_invites"]>cap:
        issues.append("overbooked")
    try:
        if not (backup.is_file() and backup.stat().st_size>0 and 0<=now-backup.stat().st_mtime<=26*3600):
            issues.append("backup")
    except OSError:
        issues.append("backup")
    try:
        receipt=json.loads(drill.read_text())
        if not (receipt["verified"] is True and type(receipt["finished"]) is int
                and 0<=now-receipt["finished"]<=7*86400 and type(receipt["seconds"]) is int
                and 0<=receipt["seconds"]<=1800):
            issues.append("recovery")
    except (OSError,ValueError,TypeError,KeyError):
        issues.append("recovery")
    return issues


def check(origin,backup,drill,cap=None,require_email=False):
    token=os.getenv("TWIN_METRICS_TOKEN","")
    try:
        url=urlsplit(origin)
        if url.scheme!="https" or not url.hostname or url.username is not None or url.query or url.fragment or url.path not in ("","/") or len(token)<32:
            return ["configuration"]
        with httpx.Client(base_url=origin,trust_env=False,timeout=4,follow_redirects=False) as client:
            if client.get("/healthz").raise_for_status().json().get("ready") is not True:
                return ["readiness"]
            metrics=client.get("/internal/metrics",headers={"Authorization":"Bearer "+token}).raise_for_status().text
        return failures(metrics,backup,drill,time.time(),cap,require_email)
    except (httpx.HTTPError,ValueError,AttributeError):
        return ["probe"]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin")
    parser.add_argument("backup",type=Path)
    parser.add_argument("drill",type=Path)
    parser.add_argument("--cohort-cap",type=int)
    parser.add_argument("--require-email",action="store_true")
    args=parser.parse_args()
    issues=check(args.origin,args.backup,args.drill,args.cohort_cap,args.require_email)
    print(json.dumps({"event":"beta_preflight","passed":not issues,"issues":issues}))
    raise SystemExit(int(bool(issues)))
