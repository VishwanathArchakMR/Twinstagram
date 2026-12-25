"""Local-only synthetic burst, process loss and bad release rollback rehearsal."""
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import httpx
from monitor import probe

root=Path(__file__).resolve().parents[1]
primary="http://127.0.0.1:8431"
reserve="http://127.0.0.1:8432"


@contextmanager
def launch(origin,env,module="app"):
    proc=subprocess.Popen([sys.executable,"-m","uvicorn",module+":app","--port",origin.rsplit(":",1)[1],
                           "--log-level","warning"],env=env,cwd=root)
    try:
        with httpx.Client(base_url=origin,headers={"X-Twin":"web"},trust_env=False,timeout=8) as client:
            for _ in range(120):
                if proc.poll() is not None:
                    raise RuntimeError("API failed to start")
                try:
                    client.get("/healthz")
                    break
                except httpx.ConnectError:
                    time.sleep(.1)
            else:
                raise RuntimeError("Readiness timeout")
            yield client
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def burst(client):
    def read(_):
        start=time.monotonic()
        assert client.get("/api/home").raise_for_status().json()["name"]=="pilot9"
        return round((time.monotonic()-start)*1000)
    for concurrency in (4,16,32):
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            times=sorted(pool.map(read,range(64)))
        print(f"64 reads, concurrency {concurrency}, p95 {times[60]} ms, max {times[-1]} ms")


def run():
    with tempfile.TemporaryDirectory() as d:
        env={k:v for k,v in os.environ.items() if not k.startswith("TWIN_")}
        env.update(TWIN_DB=d+"/drill.sqlite",PYTHONPATH=d)
        Path(d,"candidate.py").write_text('from fastapi import FastAPI,Response\napp=FastAPI()\n'
            '@app.get("/healthz")\ndef health():return Response(status_code=503)\n')
        with launch(reserve,env) as backup:
            with launch(primary,env) as active:
                active.post("/api/auth/register",json=dict(name="pilot9",password="synthetic credentials")).raise_for_status()
                backup.cookies.update(active.cookies)
                first=active.get("/api/notebook").raise_for_status().json()
                first.pop("owner")
                first["body"]="During rehearsal"
                active.put("/api/notebook",json=first).raise_for_status()
                burst(active)
            started=time.monotonic()
            assert not probe(primary) and probe(reserve)
            copy=backup.get("/api/notebook").raise_for_status().json()
            assert copy["body"]==first["body"]
            copy.pop("owner")
            copy["body"]="Saved on standby"
            backup.put("/api/notebook",json=copy).raise_for_status()
            print("Standby read/write verified after",round(time.monotonic()-started,3),"seconds")
            with launch(primary,env,"candidate"):
                assert not probe(primary)
            with launch(primary,env) as restored:
                assert probe(primary)
                restored.cookies.update(backup.cookies)
                assert restored.get("/api/notebook").raise_for_status().json()["body"]==copy["body"]
                print("Previous API restored with standby write intact")


if __name__=="__main__":
    run()
