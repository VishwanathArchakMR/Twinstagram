#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export TWIN_RELEASE=$(git rev-parse HEAD)
docker compose config --quiet
docker compose build api
docker compose up -d --no-build --wait --wait-timeout 180
bash ops/verify_stack.sh
