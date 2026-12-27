"""Small SQL adapter for the application's fixed SQLite/PostgreSQL queries."""
import os
import settings_secrets  # Resolve mounted connection URLs before constructing pools.
import re
import sqlite3
from contextlib import closing, contextmanager
from functools import lru_cache
from pathlib import Path

import storage

ROOT = Path(__file__).parent


def url():
    return os.getenv("TWIN_DATABASE_URL")


def migrate(conn):
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(47125)")
        conn.execute("CREATE TABLE IF NOT EXISTS schema_versions(version integer PRIMARY KEY)")
        applied = {r[0] for r in conn.execute("SELECT version FROM schema_versions")}
        files = sorted((ROOT/"migrations/pg").glob("*.sql"))
        if applied != set(range(1,len(applied)+1)) or len(applied)>len(files):
            raise RuntimeError("Database is newer than this server")
        for i, file in enumerate(files, 1):
            if i not in applied:
                conn.execute(file.read_text(encoding="utf8"))
                conn.execute("INSERT INTO schema_versions VALUES(%s)", (i,))


@lru_cache
def pool():
    from psycopg_pool import ConnectionPool
    size=int(os.getenv("TWIN_POOL_SIZE","10"))
    if not 1<=size<=50:
        raise RuntimeError("TWIN_POOL_SIZE must be 1 to 50")
    return ConnectionPool(url(), min_size=1, max_size=size, max_waiting=size*4, timeout=5,
                          kwargs={"autocommit":True,"connect_timeout":5}, open=True)


def initialize(path):
    vectors=os.getenv("TWIN_PGVECTOR")=="1"
    if vectors and not url():
        raise RuntimeError("TWIN_PGVECTOR requires PostgreSQL")
    if url():
        with pool().connection() as conn:
            if vectors and not conn.execute("SELECT 1 FROM pg_extension WHERE extname='vector'").fetchone():
                raise RuntimeError("Install the PostgreSQL vector extension before enabling TWIN_PGVECTOR")
            migrate(conn)
    else:
        storage.initialize(path)


class Record(dict):
    def __getitem__(self, key):
        return tuple(self.values())[key] if isinstance(key,int) else super().__getitem__(key)


class Result:
    def __init__(self, cursor):
        self.cursor = cursor
        self.rowcount = cursor.rowcount
        self.names = [d.name for d in cursor.description or ()]

    def fetchone(self):
        row = self.cursor.fetchone()
        return Record(zip(self.names,row)) if row is not None else None

    def __iter__(self):
        for row in self.cursor:
            yield Record(zip(self.names,row))

    def fetchall(self):
        return list(self)


def translate(sql):
    # All bound values stay separate. Only application-owned statements use this dialect.
    if "INSERT OR IGNORE" in sql:
        sql = sql.replace("INSERT OR IGNORE", "INSERT") + " ON CONFLICT DO NOTHING"
    sql = re.sub(r":([a-zA-Z_]\w*)", r"%(\1)s", sql.replace("?", "%s"))
    return sql.replace("unixepoch()", "floor(extract(epoch from statement_timestamp()))::bigint")


class Pg:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        self.conn.execute("BEGIN")
        return self

    def __exit__(self, exc, *_):
        self.conn.rollback() if exc else self.conn.commit()

    def rollback(self):
        self.conn.rollback()

    def execute(self, sql, params=()):
        import psycopg
        if sql == "BEGIN IMMEDIATE":
            # Serialize short read-modify-write sections. Never hold across inference.
            return Result(self.conn.execute("SELECT pg_advisory_xact_lock(47126)"))
        if sql == "BEGIN":
            return Result(self.conn.execute("BEGIN ISOLATION LEVEL REPEATABLE READ"))
        if not isinstance(params,dict):
            params = tuple(int(v) if isinstance(v,bool) else v for v in params)
        try:
            return Result(self.conn.execute(translate(sql), params))
        except psycopg.IntegrityError as exc:
            raise sqlite3.IntegrityError("Constraint failed") from exc

    def executemany(self, sql, rows):
        with self.conn.cursor() as cur:
            cur.executemany(translate(sql),rows)


@contextmanager
def connect(path):
    if url():
        with pool().connection() as conn:
            try:
                yield Pg(conn)
            finally:
                conn.rollback()
    else:
        with closing(sqlite3.connect(path,check_same_thread=False,timeout=10)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            yield db
