"""Resolve operator-mounted secrets before runtime configuration is imported."""
import os
from pathlib import Path

NAMES=("TWIN_MAIL_KEY","TWIN_RESEND_KEY","TWIN_SMTP_PASSWORD","TWIN_DATABASE_URL","TWIN_REDIS_URL","TWIN_GOOGLE_CLIENT_SECRET","TWIN_APPLE_CLIENT_SECRET",
       "TWIN_VAPID_PRIVATE","TWIN_EXPO_ACCESS_TOKEN","TWIN_ENROLLMENT_KEY","TWIN_ICE_SERVERS")


def load():
    for name in NAMES:
        path=os.environ.get(name+"_FILE")
        if not path:
            continue
        if os.environ.get(name) and os.environ[name]!="[]":
            raise RuntimeError("Conflicting secret sources for "+name)
        value=Path(path).read_text(encoding="utf8").rstrip("\r\n")
        if not value or "\x00" in value:
            raise RuntimeError("Empty or invalid secret for "+name)
        os.environ[name]=value


load()
