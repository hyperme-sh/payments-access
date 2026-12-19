#!/usr/bin/env bash
set -euo pipefail
[[ "$GITHUB_REPOSITORY" == hyperme-sh/payments-access && "$GITHUB_REF" == refs/heads/main ]]
export DOCKER_CONFIG
DOCKER_CONFIG=$(mktemp -d "$RUNNER_TEMP/access-registry.XXXXXX")
repository=ghcr.io/hyperme-sh/payments-access/runtime
candidate="$repository:publish-$GITHUB_SHA-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
trap 'docker image rm "$candidate" >/dev/null 2>&1 || true; rm -rf -- "$DOCKER_CONFIG"' EXIT
[[ "$(docker image inspect "$TEST_IMAGE" --format '{{ index .Config.Labels "org.opencontainers.image.revision" }}')" == "$GITHUB_SHA" ]]
config=$(docker image inspect "$TEST_IMAGE" --format '{{.Id}}')
printf '%s' "$GH_TOKEN" | docker login ghcr.io -u "$GITHUB_ACTOR" --password-stdin
repo="$repository"
record_error=$(mktemp "$DOCKER_CONFIG/test-release.XXXXXX")
if gh api "repos/$GITHUB_REPOSITORY/releases/tags/test-$GITHUB_SHA" \
    --jq 'select(.prerelease and (.draft | not)) | .id' > "$DOCKER_CONFIG/test-release-id" 2>"$record_error"; then
  [[ -s "$DOCKER_CONFIG/test-release-id" ]]
  [[ "$(gh api "repos/$GITHUB_REPOSITORY/git/ref/tags/test-$GITHUB_SHA" --jq .object.sha)" == "$GITHUB_SHA" ]]
  digest=$(gh release download "test-$GITHUB_SHA" --repo "$GITHUB_REPOSITORY" --pattern release-manifest.json --output - |
    jq -er --arg repo "$GITHUB_REPOSITORY" --arg sha "$GITHUB_SHA" --arg image "$repo" '
      select(.schema == 1 and (.channel == "test" or .channel == "latest")
             and .repository == $repo and .revision == $sha and .image == $image)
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
lookup_err="$DOCKER_CONFIG/imagetools.err"
if existing_digest=$(docker buildx imagetools inspect "$owner_tag" --format '{{printf "%s" .Manifest.Digest}}' 2>"$lookup_err"); then
  if [[ "$existing_digest" != "$digest" ]]; then
    echo "Refusing to overwrite $owner_tag; the registry already references a different image." >&2
    exit 1
  fi
else
  if ! grep -Eqi 'not found|manifest unknown' "$lookup_err"; then
    echo "Unable to inspect $owner_tag." >&2
    cat "$lookup_err" >&2
    exit 1
  fi
  docker buildx imagetools create --prefer-index=false --tag "$owner_tag" "$candidate"
  if ! existing_digest=$(docker buildx imagetools inspect "$owner_tag" --format '{{printf "%s" .Manifest.Digest}}' 2>"$lookup_err"); then
    echo "Published $owner_tag but could not verify it." >&2
    cat "$lookup_err" >&2
    exit 1
  fi
  if [[ "$existing_digest" != "$digest" ]]; then
    echo "$owner_tag digest does not match the qualified image." >&2
    exit 1
  fi
fi
main_err="$DOCKER_CONFIG/main-tip.err"
if ! main_tip=$(gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/main" --jq .object.sha 2>"$main_err"); then
  echo 'Could not resolve the main branch tip.' >&2
  cat "$main_err" >&2
  exit 1
fi
if [[ "$main_tip" == "$GITHUB_SHA" ]]; then
  docker buildx imagetools create --prefer-index=false --tag "$repository:latest" "$reference"
  if ! latest_digest=$(docker buildx imagetools inspect "$repository:latest" --format '{{printf "%s" .Manifest.Digest}}' 2>"$lookup_err"); then
    echo 'Published :latest but could not verify it.' >&2
    cat "$lookup_err" >&2
    exit 1
  fi
  if [[ "$latest_digest" != "$digest" ]]; then
    echo ':latest digest does not match the qualified image.' >&2
    exit 1
  fi
  printf 'Qualified runtime %s from %s (run %s)\n' "$reference" "$GITHUB_SHA" "$GITHUB_RUN_ID"
else
  echo 'Superseded main build; :latest was left unchanged.'
fi

printf 'digest=%s\n' "$digest" >> "$GITHUB_OUTPUT"