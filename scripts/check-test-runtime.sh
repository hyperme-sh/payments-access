#!/usr/bin/env bash
set -euo pipefail
name="payments-access-contract-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"
image="${TEST_IMAGE:?}"
context="${RUNTIME_CONTEXT:?}"
cp deploy/Dockerfile "$context/"
docker build --platform linux/amd64 --build-arg "GIT_SHA=$GITHUB_SHA" -t "$image" "$context"
trap 'docker rm -f "$name" >/dev/null 2>&1 || true' EXIT
docker run -d --name "$name" --pull never --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges --env DATABASE_URL=postgresql+psycopg://contract:contract@127.0.0.1/contract "$image" >/dev/null
for attempt in {1..30}; do
  if docker exec "$name" /app/.venv/bin/python -I -B -c '
import importlib.util
import json
import os
from urllib.request import urlopen

assert os.getuid() == 65532
assert importlib.util.find_spec("controlplane_billing") is None
assert importlib.util.find_spec("pytest") is None
with urlopen("http://127.0.0.1:8000/api/v1/health/", timeout=2) as response:
    assert json.load(response)["status"] == "ok"
' >/dev/null 2>&1; then
    exit 0
  fi
  sleep 1
done
docker logs "$name" >&2
exit 1
