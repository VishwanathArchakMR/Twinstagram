"""Transactional alert outbox. One recipient per job, bounded retries."""
import json
import os
import time
import worker_probe

import database
import discovery
import automation
import studio
import sources
import memory
import mobile_api
import recovery_mail
import briefs


def enqueue(db, pid):
    db.execute("""INSERT INTO alert_jobs(owner,post)
        SELECT w.owner,p.id FROM posts p
        JOIN members m ON m.circle=p.circle
        JOIN twin_watch w ON w.owner=m.name
        JOIN twin_preferences t ON t.owner=w.owner
        WHERE p.id=? AND p.kind IN ('Request','Offer','Event') AND p.author<>w.owner
          AND t.paused=0 AND t.expires>unixepoch() AND (t.scope IS NULL OR t.scope=p.circle)
        ON CONFLICT DO NOTHING""", (pid,))


def process(db):
    with db:
        lock = " FOR UPDATE SKIP LOCKED" if isinstance(db,database.Pg) else ""
        if not lock:
            db.execute("BEGIN IMMEDIATE")
        job = db.execute("""SELECT owner,post,attempts FROM alert_jobs
            WHERE attempts<5 AND due<=unixepoch() ORDER BY due,post,owner LIMIT 1""" + lock).fetchone()
        if not job:
            return False
        pair = (job["owner"],job["post"])
        db.execute("SAVEPOINT deliver")
        try:
            discovery.on_publish(db, job["post"], job["owner"])
        except Exception as exc:
            db.execute("ROLLBACK TO SAVEPOINT deliver")
            db.execute("""UPDATE alert_jobs SET attempts=attempts+1,due=unixepoch()+?
                WHERE owner=? AND post=?""", (2**job["attempts"], *pair))
            print(json.dumps({"event":"alert_retry","error":type(exc).__name__,
                              "attempt":job["attempts"]+1}),flush=True)
        else:
            db.execute("DELETE FROM alert_jobs WHERE owner=? AND post=?",pair)
        db.execute("RELEASE SAVEPOINT deliver")
    return True


if __name__ == "__main__":
    path = os.getenv("TWIN_DB","twinstagram.sqlite")
    worker_probe.MARKER.unlink(missing_ok=True)
    database.initialize(path)
    last=0
    while True:
        with database.connect(path) as conn:
            if time.monotonic()-last>=30 or not last:
                with conn:
                    conn.execute("BEGIN IMMEDIATE")
                    memory.purge(conn)
                    conn.execute("DELETE FROM mail_tokens WHERE expires<=unixepoch()")
                    conn.execute("DELETE FROM beta_invites WHERE expires<=unixepoch()-2592000")
                    for table in ("call_links","call_seats","call_signals"):
                        conn.execute(f"DELETE FROM {table} WHERE expires<=unixepoch()")
                    conn.execute("DELETE FROM posts WHERE id IN (SELECT post FROM moments WHERE expires<=unixepoch())")
                    conn.execute("""INSERT INTO pulse VALUES('worker',unixepoch())
                        ON CONFLICT(service) DO UPDATE SET seen=excluded.seen""")
                worker_probe.beat()
                last=time.monotonic()
                sources.process(conn)
            worked = mobile_api.renew_due(conn)
            worked = recovery_mail.process(conn) or worked
            worked = briefs.process(conn) or worked
            worked = automation.process(conn) or worked
            worked = process(conn) or worked
            worked = studio.process(conn) or worked
        if not worked:
            time.sleep(1)
