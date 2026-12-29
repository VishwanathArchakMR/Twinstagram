#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ -f REVISION ]]; then
  revision=$(cat REVISION)
  [[ "$revision" =~ ^[0-9a-f]{40}$ ]]
  if command -v sha256sum >/dev/null; then
    sha256sum -c SHA256SUMS
  else
    shasum -a 256 -c SHA256SUMS
  fi
  export TWIN_PREVIEW_IMAGE="twinstagram:$revision"
  docker image inspect "$TWIN_PREVIEW_IMAGE" >/dev/null 2>&1 || docker load -i twinstagram.tar.gz
else
  export TWIN_PREVIEW_IMAGE=twinstagram:preview-local
  docker compose -f compose.preview.yaml build web
fi
docker compose -f compose.preview.yaml up --no-build --pull never -d --wait --wait-timeout 180
echo "Open http://127.0.0.1:8765 and create a test account."
