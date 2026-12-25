"""Measure ordered chat delivery under concurrent connections on disposable loopback only."""
import argparse
import asyncio
import json
import os
import tempfile
import time
from contextlib import AsyncExitStack

from websockets.asyncio.client import connect
from drill import launch,primary


async def trial(client,count,rounds):
    client.post("/api/auth/register",json=dict(name="reader11",password="synthetic password")).raise_for_status()
    cid=client.post("/api/circles",json=dict(title="Test")).raise_for_status().json()["id"]
    room="g."+cid
    url=primary.replace("http://","ws://")+"/api/live/"+room+"?account=reader11"
    async with AsyncExitStack() as stack:
        async def open_one():
            socket=await stack.enter_async_context(connect(url,origin=primary,proxy=None,
                    additional_headers={"Cookie":"sid="+client.cookies.get("sid")}))
            assert not json.loads(await socket.recv())["messages"]
            return socket
        sockets=await asyncio.gather(*(open_one() for _ in range(count)))
        timings=[]
        async def receive(socket,seq,start):
            while True:
                messages=json.loads(await asyncio.wait_for(socket.recv(),8))["messages"]
                if messages:
                    assert [m["seq"] for m in messages]==[seq]
                    timings.append(time.monotonic()-start)
                    return
        for n in range(rounds):
            start=time.monotonic()
            seq=client.post("/api/chat/"+room,json=dict(body="Message "+str(n))).raise_for_status().json()["seq"]
            await asyncio.gather(*(receive(s,seq,start) for s in sockets))
        timings.sort()
        print(json.dumps(dict(connections=count,deliveries=len(timings),
              p95_ms=round(timings[int(.95*(len(timings)-1))]*1000),max_ms=round(timings[-1]*1000))))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--clients",type=int,default=12)
    parser.add_argument("--rounds",type=int,default=5)
    args=parser.parse_args()
    if not (1<=args.clients<=100 and 1<=args.rounds<=50):
        parser.error("Choose 1–100 clients and 1–50 rounds.")
    with tempfile.TemporaryDirectory() as folder:
        env={k:v for k,v in os.environ.items() if not k.startswith("TWIN_")}
        with launch(primary,dict(env,TWIN_DB=folder+"/trial.db")) as client:
            asyncio.run(trial(client,args.clients,args.rounds))
