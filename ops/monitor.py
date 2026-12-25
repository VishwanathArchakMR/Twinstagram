"""Run once per monitoring interval. Send exit failures to the on-call destination."""
import json
import sys
import time

import httpx


def probe(origin):
    start=time.monotonic()
    healthy=False
    try:
        with httpx.Client(timeout=3,trust_env=False) as client:
            response=client.get(origin.rstrip("/")+"/healthz")
            healthy=response.status_code==200 and response.json().get("ready") is True
    except (httpx.HTTPError,ValueError,AttributeError):
        pass
    ms=round(1000*(time.monotonic()-start))
    ok=healthy and ms<3000
    print(json.dumps(dict(event="ready" if ok else "availability_alert",ms=ms)),flush=True)
    return ok


if __name__=="__main__":
    sys.exit(0 if probe(sys.argv[1]) else 1)
