"""Copy a frozen SQLite database into an empty PostgreSQL database."""
import argparse
import os
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

import psycopg
from psycopg import sql

import database

TABLES = ("users","circles","members","posts","intros","messages","twin_preferences",
          "twin_hidden","twin_watch","twin_alerts","memory_settings","memories",
          "draft_context","memory_events","alert_jobs","uploads","blocks","reports","bans","factors","credentials","actions","profiles","following","friendships","moments","comments","reactions","saved","attendance","live_messages","chat_presence","memory_vectors","twin_styles","twin_receipts","studio_projects","studio_assets","careers","portfolio","opportunities","workspaces","team_members","project_votes","job_preferences","work_items","wellness","wellbeing_plans","wellbeing_feedback","moods","activity_imports","encouragement","notebooks","trials","trial_receipts","orbit_cards","orbit_polls","orbit_votes","post_photos","portraits","applications","visits","tickets","directory","switches","curation","reposts","circle_options","public_notes","restrictions","creator_credits","recovery_addresses")
ORDERED = {"posts","intros","messages","memories","memory_events"}


def transfer(source, target, commit=False):
    report = {}
    with closing(sqlite3.connect(Path(source).resolve().as_uri()+"?mode=ro",uri=True)) as src:
        src.execute("BEGIN")
        if src.execute("PRAGMA integrity_check").fetchall()!=[("ok",)] or src.execute(
                "PRAGMA foreign_key_check").fetchone():
            raise ValueError("SQLite integrity checks failed")
        if src.execute("PRAGMA user_version").fetchone()[0] not in (1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24):
            raise ValueError("Upgrade a snapshot using storage.initialize first")
        tables = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if tables - set(TABLES) - {"twin_briefs","brief_items","mail_dispatch","beta_control","mail_tokens","trial_options","beta_invites","sqlite_sequence","request_limits","sessions","devices","challenges","moderators","call_signals","call_seats","call_links","push_devices","native_push","orbit_presence","orbit_links","pulse","job_watches","semantic_cache","twin_pairing","twin_grants","twin_tasks"}:
            raise ValueError("Unknown source tables")
        with psycopg.connect(target,autocommit=True) as pg:
            with pg.transaction(force_rollback=not commit):
                database.migrate(pg)
                if "beta_control" in tables and src.execute("SELECT frozen FROM beta_control WHERE id=1").fetchone()[0]:
                    pg.execute("UPDATE beta_control SET frozen=1,revision=revision+1 WHERE id=1")
                for name in (*TABLES,"sessions","request_limits"):
                    table = sql.Identifier(name)
                    pg.execute(sql.SQL("LOCK TABLE {} IN ACCESS EXCLUSIVE MODE").format(table))
                    if pg.execute(sql.SQL("SELECT 1 FROM {} LIMIT 1").format(table)).fetchone():
                        raise ValueError("Target must be empty")
                    if name in ("sessions","request_limits"):
                        continue
                    if name not in tables:
                        if name in ("alert_jobs","uploads","blocks","reports","bans","factors","credentials","actions","profiles","following","friendships","moments","comments","reactions","saved","attendance","live_messages","chat_presence","memory_vectors","twin_styles","twin_receipts","studio_projects","studio_assets","careers","portfolio","opportunities","workspaces","team_members","project_votes","job_preferences","work_items","wellness","wellbeing_plans","wellbeing_feedback","moods","activity_imports","encouragement","notebooks","trials","trial_receipts","orbit_cards","orbit_polls","orbit_votes","post_photos","portraits","applications","visits","tickets","directory","switches","curation","reposts","circle_options","public_notes","restrictions","creator_credits","recovery_addresses"):
                            continue
                        raise ValueError("Missing source table")
                    fields = [r[1] for r in src.execute(f"PRAGMA table_info({name})")]
                    if name in ORDERED:
                        fields.append("rowid")
                    names = sql.SQL(",").join(map(sql.Identifier,fields))
                    query = f'SELECT {names.as_string(pg)} FROM "{name}"'
                    expected = Counter()
                    with pg.cursor() as cur, cur.copy(sql.SQL("COPY {} ({}) FROM STDIN").format(table,names)) as stream:
                        for row in src.execute(query):
                            stream.write_row(row)
                            expected[row] += 1
                    report[name] = expected.total()
                    with pg.cursor(name="verify") as check:
                        check.execute(sql.SQL("SELECT {} FROM {}").format(names,table))
                        for row in check:
                            if expected[row] <= 0:
                                raise ValueError("Data mismatch in "+name)
                            expected[row] -= 1
                    if any(expected.values()):
                        raise ValueError("Missing rows in "+name)
                    if name in ORDERED or name=="live_messages":
                        field=sql.Identifier("seq" if name=="live_messages" else "rowid")
                        next_id=pg.execute(sql.SQL("SELECT coalesce(max({}),0)+1 FROM {}").format(field,table)).fetchone()[0]
                        if name=="live_messages":
                            # Retain the high-water mark even if the newest messages were deleted.
                            last=src.execute("SELECT seq FROM sqlite_sequence WHERE name='live_messages'").fetchone()
                            if last:
                                next_id=max(next_id,last[0]+1)
                        pg.execute(sql.SQL("ALTER TABLE {} ALTER COLUMN {} RESTART WITH {}").format(
                            table,field,sql.Literal(next_id)))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("--commit",action="store_true",help="Default rehearses and rolls back")
    args = parser.parse_args()
    print(transfer(args.source,os.environ["TWIN_DATABASE_URL"],args.commit))
    print("Committed" if args.commit else "Rehearsal rolled back")
