"""Live Ollama and pgvector rehearsal. Only operates on an isolated CI database."""
import os
import sys
import time
from unittest.mock import patch
from pathlib import Path

import psycopg

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
if os.getenv("TWIN_DATABASE_URL")!="postgresql://postgres:synthetic@127.0.0.1:5432/twin_check":
    raise SystemExit("Use the disposable database in the Twin workflow.")
with psycopg.connect(os.environ["TWIN_DATABASE_URL"]) as pg:
    if pg.execute("SELECT to_regclass('public.users')").fetchone()[0]:
        raise SystemExit("Expected an empty database")
    pg.execute("CREATE EXTENSION IF NOT EXISTS vector")
import database
import intelligence
import related

database.initialize("unused")
labels=["Python coding","Python programming","Gardening"]
batch=related.embed(labels)
assert len(batch)==3 and len(batch[labels[0]])>=64
with database.connect("unused") as db:
    with db:
        for name in ("alice","bob"):
            db.execute("INSERT INTO users VALUES(?,?,?)",(name,b"x",b"y"))
        db.execute("INSERT INTO circles VALUES('room','Demo','alice','test')")
        db.execute("INSERT INTO members VALUES('room','alice')")
        for name in ("alice","bob"):
            db.execute("""INSERT INTO memories(id,owner,kind,detail,expires)
                VALUES(?,?,'Skill','Python coding',unixepoch()+600)""",(name,name))
    for expected in (2,1):
        start=time.perf_counter()
        with patch.object(related,"embed",wraps=related.embed) as requests:
            results=intelligence.semantic_retrieve(db,"alice","room","Python programming")
            assert requests.call_count==expected
            print("Live retrieval calls",requests.call_count,"ms",round(1000*(time.perf_counter()-start),2))
        assert [card["id"] for card in results]==["alice"]
    assert db.execute("SELECT count(*) FROM semantic_cache").fetchone()[0]==1
    with db:
        db.execute("DELETE FROM memories WHERE owner='alice'")
    assert db.execute("SELECT count(*) FROM semantic_cache").fetchone()[0]==0
notes=intelligence.Notes(consent=True,lines=["I can teach Python","I built a weather app","Learning languages is my ambition"])
classified=intelligence.classify_notes(notes)
print("Live constrained extraction",classified)
assert classified[:2]==[dict(index=0,kind="Skill"),dict(index=1,kind="Project")]
assert all(set(row)=={"index","kind"} and row["index"] in (0,1,2) for row in classified)
print("Live embedding, pgvector, cache, isolation and deletion passed")
