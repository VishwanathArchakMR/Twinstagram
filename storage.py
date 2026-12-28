"""Schema upgrades and non-overwriting SQLite backups for the local server."""
import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MIGRATIONS = [ROOT / "migrations/001_memory.sql", ROOT / "migrations/002_jobs.sql", ROOT / "migrations/003_trust.sql", ROOT / "migrations/004_social.sql", ROOT / "migrations/005_live.sql", ROOT / "migrations/006_intelligence.sql", ROOT / "migrations/007_studio.sql", ROOT / "migrations/008_career.sql", ROOT / "migrations/009_mobile.sql", ROOT / "migrations/010_orbit.sql", ROOT / "migrations/011_beta.sql", ROOT / "migrations/012_sources.sql", ROOT / "migrations/013_style.sql", ROOT / "migrations/014_preferences.sql", ROOT / "migrations/015_social.sql", ROOT / "migrations/016_calls.sql", ROOT / "migrations/017_studio.sql", ROOT / "migrations/018_wellbeing.sql", ROOT / "migrations/019_career.sql", ROOT / "migrations/020_guardrails.sql", ROOT / "migrations/021_admission.sql", ROOT / "migrations/022_pilot.sql", ROOT / "migrations/023_delivery.sql", ROOT / "migrations/024_briefs.sql"]


def initialize(path):
    with closing(sqlite3.connect(path, timeout=15)) as db:
        if db.execute("PRAGMA user_version").fetchone()[0] > len(MIGRATIONS):
            raise RuntimeError("Database requires a newer server")
        db.executescript((ROOT / "schema.sql").read_text(encoding="utf8"))
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            for number, file in enumerate(MIGRATIONS, 1):
                if number <= version:
                    continue
                sql = ""
                for line in file.read_text(encoding="utf8").splitlines(True):
                    sql += line
                    if sqlite3.complete_statement(sql):
                        db.execute(sql)
                        sql = ""
                if sql.strip():
                    raise RuntimeError("Incomplete migration")
                db.execute(f"PRAGMA user_version={number}")


def snapshot(source, destination):
    """For backup or restore, always write a new file and verify it."""
    src, dest = Path(source).resolve(), Path(destination).absolute()
    with closing(sqlite3.connect(src.as_uri()+"?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='users'").fetchone():
            raise ValueError("Unknown database")
        os.close(os.open(dest, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        try:
            with closing(sqlite3.connect(dest)) as copy:
                db.backup(copy)
                if copy.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or copy.execute(
                        "PRAGMA foreign_key_check").fetchone():
                    raise ValueError("Snapshot failed verification")
                # Restored sessions must never reauthenticate a previous device.
                copy.execute("PRAGMA foreign_keys=ON")
                with copy:
                    if copy.execute("SELECT 1 FROM sqlite_master WHERE name='devices'").fetchone():
                        copy.execute("DELETE FROM devices")
                        copy.execute("DELETE FROM challenges")
                    copy.execute("DELETE FROM sessions")
                    for table in ("call_seats","call_signals"):
                        if copy.execute("SELECT 1 FROM sqlite_master WHERE name=?",(table,)).fetchone():
                            copy.execute(f"DELETE FROM {table}")
                    if copy.execute("SELECT 1 FROM sqlite_master WHERE name='studio_projects'").fetchone():
                        copy.execute("UPDATE studio_projects SET state='ready',due=NULL WHERE state='scheduled'")
                        copy.execute("UPDATE studio_projects SET state='failed' WHERE state IN ('queued','rendering')")
                    for transient in ("brief_items","twin_briefs","mail_dispatch","mail_tokens","trial_options","beta_invites","pulse","alert_jobs","orbit_presence","orbit_links","semantic_cache"):
                        if copy.execute("SELECT 1 FROM sqlite_master WHERE name=?",(transient,)).fetchone():
                            copy.execute(f"DELETE FROM {transient}")
                    # Restore must never replay a previously approved message.
                    if copy.execute("SELECT 1 FROM sqlite_master WHERE name='twin_grants'").fetchone():
                        copy.execute("DELETE FROM twin_grants")
                        copy.execute("DELETE FROM twin_pairing")
                    if copy.execute("SELECT 1 FROM sqlite_master WHERE name='job_watches'").fetchone():
                        copy.execute("DELETE FROM job_watches")
        except BaseException:
            dest.unlink(missing_ok=True)
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=snapshot.__doc__)
    parser.add_argument("source")
    parser.add_argument("destination")
    args = parser.parse_args()
    snapshot(args.source, args.destination)
