"""Bounded process-local Prometheus counters and shared database gauges."""
import os
import mobile_api
import admission
import recovery_mail
import secrets
import threading
from collections import Counter

from fastapi import HTTPException

_lock=threading.Lock()
_counts=Counter()
_bounds=(.05,.2,.5,1,3,10)
_total=0.


def observe(status,elapsed):
    global _total
    with _lock:
        _counts[str(status//100)+"xx"]+=1
        for boundary in _bounds:
            if elapsed<=boundary:
                _counts[boundary]+=1
        _total+=elapsed


def authorize(header):
    token=os.getenv("TWIN_METRICS_TOKEN","")
    if len(token)<32 or not secrets.compare_digest(header.encode(),("Bearer "+token).encode()):
        raise HTTPException(404,"Unavailable")


def metrics(db):
    with _lock:
        counts=_counts.copy()
        total=_total
    name="twinstagram_response_seconds"
    lines=["# TYPE twinstagram_requests_total counter"]
    n=0
    for group in ("1xx","2xx","3xx","4xx","5xx"):
        lines.append(f'twinstagram_requests_total{{status="{group}"}} {counts[group]}')
        n+=counts[group]
    lines.append(f"# TYPE {name} histogram")
    for bound in _bounds:
        lines.append(f'{name}_bucket{{le="{bound}"}} {counts[bound]}')
    lines.extend([f'{name}_bucket{{le="+Inf"}} {n}',f"{name}_count {n}",f"{name}_sum {total}"])
    cap=os.getenv("TWIN_ACCOUNT_CAP","")
    ceiling=int(cap) if cap.isascii() and cap.isdecimal() and len(cap)<=9 else 0
    lines.extend([f"twinstagram_account_cap {ceiling}",
                  f"twinstagram_invite_only {int(admission.effective(db)=='invite')}",
                  f"twinstagram_mail_configured {int(recovery_mail.enabled())}"])
    gauges={
        "oldest_brief_seconds":"SELECT coalesce(unixepoch()-min(due),0) FROM twin_briefs WHERE expires>unixepoch() AND due<unixepoch()",
        "accounts":"SELECT count(*) FROM users",
        "pending_invites":"SELECT count(*) FROM beta_invites WHERE state='pending' AND expires>unixepoch()",
        "recent_email_reset":"SELECT CASE WHEN EXISTS(SELECT 1 FROM actions WHERE action='Password reset via verified email' AND created BETWEEN unixepoch()-86400 AND unixepoch()) THEN 1 ELSE 0 END",
        "worker_recent":"SELECT count(*) FROM pulse WHERE service='worker' AND seen>unixepoch()-120",
        "alerts_exhausted":"SELECT count(*) FROM alert_jobs WHERE attempts>=5",
        "mail_exhausted":"SELECT count(*) FROM mail_dispatch WHERE attempts>=5 AND due<=unixepoch()",
        "oldest_mail_seconds":"SELECT coalesce(unixepoch()-min(created),0) FROM mail_dispatch",
        "registration_frozen":"SELECT frozen FROM beta_control WHERE id=1",
        "alerts_due":"SELECT count(*) FROM alert_jobs WHERE attempts<5 AND due<=unixepoch()",
        "oldest_alert_seconds":"SELECT coalesce(unixepoch()-min(CASE WHEN j.due=0 THEN p.published ELSE j.due END),0) FROM alert_jobs j JOIN posts p ON p.id=j.post WHERE j.attempts<5 AND j.due<=unixepoch()",
        "incidents_open":"SELECT count(*) FROM tickets WHERE category='Incident' AND state<>'Resolved'",
        "renders_queued":"SELECT count(*) FROM studio_projects WHERE state='queued'"
    }
    lines.append(f"twinstagram_billing_mismatches {mobile_api.billing_mismatches(db)}")
    for key,sql in gauges.items():
        lines.append(f"# TYPE twinstagram_{key} gauge")
        lines.append(f"twinstagram_{key} {db.execute(sql).fetchone()[0]}")
    return "\n".join(lines)+"\n"
