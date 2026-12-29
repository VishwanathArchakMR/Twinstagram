#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
expected=$(docker image inspect "twinstagram:${TWIN_RELEASE:-local}" --format '{{.Id}}')
for service in api api2 worker; do
  id=$(docker compose ps -q "$service")
  test -n "$id"
  test "$(docker inspect "$id" --format '{{.Image}}')" = "$expected"
  test "$(docker inspect "$id" --format '{{.State.Health.Status}}')" = healthy
done
docker compose exec -T worker python worker_probe.py
for service in api api2; do
  docker compose exec -T "$service" python - <<'PY'
import os
import httpx
import runtime

if not runtime.PRODUCTION:
    raise SystemExit("Staging settings missing")
with httpx.Client(base_url="http://127.0.0.1:8000",headers={"Host":runtime.HOSTS[0]},
                  trust_env=False,timeout=5) as client:
    if client.get("/healthz").raise_for_status().json().get("ready") is not True:
        raise SystemExit("Service unavailable")
    if "Twinstagram" not in client.get("/").raise_for_status().text:
        raise SystemExit("Missing client")
    policy=client.get("/api/registration").raise_for_status().json()
    if os.getenv("TWIN_REGISTRATION","paused")!="open" and not (policy["paused"] or policy["invitation"]):
        raise SystemExit("Unexpected open registration")
PY
done
echo "Verified API replicas, web entrypoint, registration policy and worker progress."
