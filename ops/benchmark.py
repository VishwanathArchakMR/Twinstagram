"""Serial synthetic timings. Never use account data or a configured database."""
import argparse
import json
import math
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
parser=argparse.ArgumentParser()
parser.add_argument("--samples",type=int,default=20)
parser.add_argument("--live",action="store_true")
args=parser.parse_args()
if not 1<=args.samples<=200:
    parser.error("Choose 1 to 200 samples")
if args.live and not all(os.getenv(name,"").strip() for name in ("TWIN_MODEL","TWIN_EMBED_MODEL")):
    parser.error("Set both local model names for live measurements")
for name in list(os.environ):
    if name.startswith("TWIN_") and not (args.live and name in {"TWIN_MODEL","TWIN_EMBED_MODEL"}):
        del os.environ[name]
sandbox=tempfile.TemporaryDirectory()
os.environ["TWIN_DB"]=sandbox.name+"/bench.sqlite"

import app
import intelligence
import related
import studio_render


def measure(name,operation):
    values=[]
    for i in range(args.samples):
        start=time.perf_counter()
        if not operation(i):
            raise ValueError("Empty workload output")
        values.append(1000*(time.perf_counter()-start))
    values.sort()
    print(json.dumps(dict(workload=name,samples=len(values),
        p50_ms=round(values[math.ceil(.5*len(values))-1],3),
        p95_ms=round(values[math.ceil(.95*len(values))-1],3),max_ms=round(values[-1],3))))


def sample(i):
    return f"Offering a Python and machine learning workshop for group {i+1}."


engines={}


def draft(i):
    body,engine=app.draft(app.Post(kind="Offer",topic="Study",body=sample(i),assist=True),"Neutral")
    engines[engine]=engines.get(engine,0)+1
    return body


project=dict(kind="Poster",title="Workshop",look="Lagoon",engine="Synthetic")
measure("sparse retrieval vector",lambda i:intelligence.vector(sample(i)))
measure("JPEG poster",lambda i:studio_render.frame(project,sample(i),0,1))
if args.live:
    measure("Ollama embeddings",lambda i:related.embed([sample(i)]))
    measure("Ollama draft",draft)
    print(json.dumps(dict(draft_engines=engines)))
