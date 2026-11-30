#!/usr/bin/env bash
set -euo pipefail
[[ "$GITHUB_REPOSITORY" == hyperme-sh/payments-access && "$GITHUB_REF" == refs/heads/main ]]
export DOCKER_CONFIG
DOCKER_CONFIG=$(mktemp -d "$RUNNER_TEMP/access-registry.XXXXXX")
repository=ghcr.io/hyperme-sh/payments-access/runtime
candidate="$repository:test-$GITHUB_SHA-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
trap 'docker image rm "$candidate" >/dev/null 2>&1 || true; rm -rf -- "$DOCKER_CONFIG"' EXIT
test "$(docker image inspect "$TEST_IMAGE" --format '{{ index .Config.Labels "org.opencontainers.image.revision" }}')" = "$GITHUB_SHA"
config=$(docker image inspect "$TEST_IMAGE" --format '{{.Id}}')
printf '%s' "$GH_TOKEN" | docker login ghcr.io -u "$GITHUB_ACTOR" --password-stdin
docker tag "$TEST_IMAGE" "$candidate"
digest=$(docker push "$candidate" | awk '/digest: sha256:/ {print $3}')
[[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]]
reference="$repository@$digest"
docker pull "$reference"
test "$(docker image inspect "$reference" --format '{{.Id}}')" = "$config"
owner_tag="$repository:sha-$GITHUB_SHA"
docker buildx imagetools create --prefer-index=false --tag "$owner_tag" "$candidate"
test "$(docker buildx imagetools inspect "$owner_tag" --format '{{printf "%s" .Manifest.Digest}}')" = "$digest"
if [[ "$(gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/main" --jq .object.sha)" == "$GITHUB_SHA" ]]; then
  docker buildx imagetools create --prefer-index=false --tag "$repository:test" "$reference"
  test "$(docker buildx imagetools inspect "$repository:test" --format '{{printf "%s" .Manifest.Digest}}')" = "$digest"
  printf 'Qualified TEST runtime %s from %s (run %s)\n' "$reference" "$GITHUB_SHA" "$GITHUB_RUN_ID"
else
  echo 'Superseded main build; the moving TEST channel was left unchanged.'
fi

printf 'digest=%s\n' "$digest" >> "$GITHUB_OUTPUT"
