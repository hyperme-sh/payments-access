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

tags="$DOCKER_CONFIG/tags.tsv"
gh api --paginate "repos/$GITHUB_REPOSITORY/tags?per_page=100" --jq '.[] | [.name,.commit.sha] | @tsv' > "$tags"
tag=$(python3 scripts/next_patch.py "$GITHUB_SHA" < "$tags")
reserved=$(awk -F '\t' -v tag="$tag" '$1 == tag {print $2}' "$tags")
if [[ -z "$reserved" ]]; then
  gh api --method POST "repos/$GITHUB_REPOSITORY/git/refs" \
    -f "ref=refs/tags/$tag" -f "sha=$GITHUB_SHA" >/dev/null
else
  [[ "$reserved" == "$GITHUB_SHA" ]]
fi

digest() {
  local reference=$1 manifest="$DOCKER_CONFIG/manifest.json" errors="$DOCKER_CONFIG/inspect.err"
  if skopeo inspect --authfile "$auth" --raw "docker://$reference" > "$manifest" 2> "$errors"; then
    printf 'sha256:%s\n' "$(sha256sum "$manifest" | cut -d' ' -f1)"
  elif grep -Eqi 'manifest unknown|name unknown' "$errors"; then
    return 3
  else
    cat "$errors" >&2
    return 1
  fi
}

copy_checked() {
  skopeo copy --authfile "$auth" --preserve-digests "docker://$ghcr@$source_digest" "docker://$1"
  [[ "$(digest "$1")" == "$source_digest" ]]
}

# A retry can resume after either registry write. Never replace a version.
if source_digest=$(digest "$ghcr:$tag"); then
  [[ "$reserved" == "$GITHUB_SHA" ]]
else
  [[ $? == 3 ]]
  skopeo copy --authfile "$auth" --digestfile "$DOCKER_CONFIG/pushed" \
    "docker-daemon:$TEST_IMAGE" "docker://$ghcr:$tag"
  source_digest=$(cat "$DOCKER_CONFIG/pushed")
  [[ "$(digest "$ghcr:$tag")" == "$source_digest" ]]
fi
skopeo inspect --authfile "$auth" --config "docker://$ghcr@$source_digest" |
  jq -e --arg sha "$GITHUB_SHA" '.config.Labels["org.opencontainers.image.revision"] == $sha' >/dev/null
if existing=$(digest "$acr:$tag"); then
  [[ "$existing" == "$source_digest" ]]
else
  [[ $? == 3 ]]
  copy_checked "$acr:$tag"
fi
echo "Verified $tag in GHCR and ACR" >> "$GITHUB_STEP_SUMMARY"
main_tip=$(gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/main" --jq .object.sha)
if [[ "$main_tip" == "$GITHUB_SHA" ]]; then
  copy_checked "$ghcr:latest"
  copy_checked "$acr:latest"
fi
