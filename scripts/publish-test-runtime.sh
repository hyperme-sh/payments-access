#!/usr/bin/env bash
set -euo pipefail
[[ "$GITHUB_REPOSITORY" == hyperme-sh/payments-access && "$GITHUB_REF" == refs/heads/main ]]
[[ "$ACR_NAME" == acrfybereus2cg47 ]]
server="$ACR_NAME.azurecr.io"
acr="$server/payments-access"
ghcr=ghcr.io/hyperme-sh/payments-access
auth="$DOCKER_CONFIG/config.json"
command -v skopeo >/dev/null
[[ "$(docker image inspect "$TEST_IMAGE" --format '{{ index .Config.Labels "org.opencontainers.image.revision" }}')" == "$GITHUB_SHA" ]]
printf '%s' "$GH_TOKEN" | docker login ghcr.io --username "$GITHUB_ACTOR" --password-stdin
az acr login --name "$ACR_NAME" --expose-token --query accessToken -o tsv |
  docker login "$server" --username 00000000-0000-0000-0000-000000000000 --password-stdin

version_exists() {
  local errors="$DOCKER_CONFIG/inspect.err"
  if skopeo inspect --authfile "$auth" --raw "docker://$1" > /dev/null 2>"$errors"; then
    return 0
  fi
  if grep -Eqi 'manifest unknown|name unknown' "$errors"; then
    return 1
  fi
  cat "$errors" >&2
  exit 1
}

tags="$DOCKER_CONFIG/tags.tsv"
gh api --paginate "repos/$GITHUB_REPOSITORY/tags?per_page=100" --jq '.[] | [.name,.commit.sha] | @tsv' > "$tags"
tag=$(python3 scripts/next_patch.py "$GITHUB_SHA" < "$tags")
reserved=$(awk -F '\t' -v tag="$tag" '$1 == tag {print $2}' "$tags")
if [[ -z "$reserved" ]]; then
  # Never turn a pre-existing registry entry into a trusted Git reservation.
  for registry in "$acr" "$ghcr"; do
    if version_exists "$registry:$tag"; then
      echo "Unreserved version already exists: $registry:$tag" >&2
      exit 1
    fi
  done
  gh api --method POST "repos/$GITHUB_REPOSITORY/git/refs" \
    -f "ref=refs/tags/$tag" -f "sha=$GITHUB_SHA" >/dev/null
else
  [[ "$reserved" == "$GITHUB_SHA" ]]
fi

# Each registry gets the checked build directly. A retry may already have
# published one or both versions. Reuse those tags only within their registry.
snapshot="$DOCKER_CONFIG/checked"
skopeo copy --format v2s2 --dest-compress "docker-daemon:$TEST_IMAGE" "dir:$snapshot"
declare -A sources
for registry in "$acr" "$ghcr"; do
  if version_exists "$registry:$tag"; then
    [[ "$reserved" == "$GITHUB_SHA" ]] || { echo "Version already exists: $registry:$tag" >&2; exit 1; }
    sources[$registry]="docker://$registry:$tag"
  else
    sources[$registry]="dir:$snapshot"
    skopeo copy --authfile "$auth" "dir:$snapshot" "docker://$registry:$tag"
  fi
done

report_mirrors() {
  local alias=$1
  if ! skopeo inspect --authfile "$auth" --raw "docker://$ghcr:$alias" > "$DOCKER_CONFIG/ghcr" ||
     ! skopeo inspect --authfile "$auth" --raw "docker://$acr:$alias" > "$DOCKER_CONFIG/acr" ||
     ! cmp -s "$DOCKER_CONFIG/ghcr" "$DOCKER_CONFIG/acr"; then
    echo "::warning::Could not confirm identical registry copies for $alias"
  fi
}

report_mirrors "$tag"
echo "Published $tag in GHCR and ACR" >> "$GITHUB_STEP_SUMMARY"
main_tip=$(gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/main" --jq .object.sha)
if [[ "$main_tip" == "$GITHUB_SHA" ]]; then
  for registry in "$acr" "$ghcr"; do
    skopeo copy --authfile "$auth" "${sources[$registry]}" "docker://$registry:latest"
  done
  report_mirrors latest
fi
