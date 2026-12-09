#!/usr/bin/env bash
set -euo pipefail
[[ "$GITHUB_REPOSITORY" == hyperme-sh/payments-access && "$GITHUB_REF" == refs/heads/main ]]
export DOCKER_CONFIG
DOCKER_CONFIG=$(mktemp -d "$RUNNER_TEMP/access-registry.XXXXXX")
repository=ghcr.io/hyperme-sh/payments-access/runtime
candidate="$repository:test-$GITHUB_SHA-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
trap 'docker image rm "$candidate" >/dev/null 2>&1 || true; rm -rf -- "$DOCKER_CONFIG"' EXIT
[[ "$(docker image inspect "$TEST_IMAGE" --format '{{ index .Config.Labels "org.opencontainers.image.revision" }}')" == "$GITHUB_SHA" ]]
config=$(docker image inspect "$TEST_IMAGE" --format '{{.Id}}')
printf '%s' "$GH_TOKEN" | docker login ghcr.io -u "$GITHUB_ACTOR" --password-stdin
repo="$repository"
record_error=$(mktemp "$DOCKER_CONFIG/test-release.XXXXXX")
if gh api "repos/$GITHUB_REPOSITORY/releases/tags/test-$GITHUB_SHA"     --jq 'select(.prerelease and (.draft | not)) | .id' > "$DOCKER_CONFIG/test-release-id" 2>"$record_error"; then
  [[ -s "$DOCKER_CONFIG/test-release-id" ]]
  [[ "$(gh api "repos/$GITHUB_REPOSITORY/git/ref/tags/test-$GITHUB_SHA" --jq .object.sha)" == "$GITHUB_SHA" ]]
  digest=$(gh release download "test-$GITHUB_SHA" --repo "$GITHUB_REPOSITORY" --pattern release-manifest.json --output - |
    jq -er --arg repo "$GITHUB_REPOSITORY" --arg sha "$GITHUB_SHA" --arg image "$repo" '
      select(.schema == 1 and .channel == "test" and .repository == $repo and .revision == $sha and .image == $image)
      | .digest | select(test("^sha256:[0-9a-f]{64}$"))')
  [[ "$(docker buildx imagetools inspect "$repo:sha-$GITHUB_SHA" --format '{{printf "%s" .Manifest.Digest}}')" == "$digest" ]]
  echo "digest=$digest" >> "$GITHUB_OUTPUT"
  exit 0
elif ! grep -Fq '(HTTP 404)' "$record_error"; then
  echo "Could not check for an existing TEST release."
  exit 1
fi
docker tag "$TEST_IMAGE" "$candidate"
digest=$(docker push "$candidate" | awk '/digest: sha256:/ {print $3}')
[[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]]
reference="$repository@$digest"
docker pull "$reference"
[[ "$(docker image inspect "$reference" --format '{{.Id}}')" == "$config" ]]
owner_tag="$repository:sha-$GITHUB_SHA"
docker buildx imagetools create --prefer-index=false --tag "$owner_tag" "$candidate"
[[ "$(docker buildx imagetools inspect "$owner_tag" --format '{{printf "%s" .Manifest.Digest}}')" == "$digest" ]]
if [[ "$(gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/main" --jq .object.sha)" == "$GITHUB_SHA" ]]; then
  docker buildx imagetools create --prefer-index=false --tag "$repository:test" "$reference"
  [[ "$(docker buildx imagetools inspect "$repository:test" --format '{{printf "%s" .Manifest.Digest}}')" == "$digest" ]]
  printf 'Qualified TEST runtime %s from %s (run %s)\n' "$reference" "$GITHUB_SHA" "$GITHUB_RUN_ID"
else
  echo 'Superseded main build; the moving TEST channel was left unchanged.'
fi

printf 'digest=%s\n' "$digest" >> "$GITHUB_OUTPUT"
