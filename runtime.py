"""Shared authentication and throttling for multi-instance service mode."""
import os
import settings_secrets  # Resolve mounted connection URLs before constructing pools.
from functools import lru_cache

from fastapi import HTTPException

PRODUCTION = os.getenv("TWIN_ENV") in {"production","staging"}
SHARED = bool(os.getenv("TWIN_REDIS_URL"))
ASYNC = os.getenv("TWIN_ASYNC") == "1" or PRODUCTION
HOSTS = os.getenv("TWIN_HOSTS","" if PRODUCTION else "localhost,127.0.0.1,testserver").split(",")
if PRODUCTION and (not SHARED or not os.getenv("TWIN_DATABASE_URL") or not all(HOSTS) or "*" in HOSTS):
    raise RuntimeError("Explicit hosts, PostgreSQL and Redis required in staging and production")


@lru_cache
def cache():
    from redis import Redis
    return Redis.from_url(os.environ["TWIN_REDIS_URL"], decode_responses=True,
                          socket_timeout=2, socket_connect_timeout=2)


def limit(bucket, maximum):
    # Atomic expiry avoids permanent locks when a client disconnects between operations.
    count, ttl = cache().eval("""
    local n=redis.call('INCR',KEYS[1])
    if n==1 then redis.call('EXPIRE',KEYS[1],60) end
    return {n,redis.call('TTL',KEYS[1])}
    """, 1, "twin:rate:"+bucket)
    if count > maximum:
        raise HTTPException(429,"Rate limit exceeded",headers={"Retry-After":str(max(1,ttl))})


def session(token):
    return "twin:session:"+token

if os.getenv("TWIN_ENV")=="production" and os.getenv("TWIN_SIMULATE_PLUS")=="1":
    raise RuntimeError("Simulated Plus quotas cannot authorize production model usage")
