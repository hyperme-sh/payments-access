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

# Both registries receive the same compressed manifest from the checked image.
snapshot="$DOCKER_CONFIG/checked"
skopeo copy --format v2s2 --dest-compress "docker-daemon:$TEST_IMAGE" "dir:$snapshot"
source_digest="sha256:$(sha256sum "$snapshot/manifest.json" | cut -d' ' -f1)"

copy_checked() {
  skopeo copy --authfile "$auth" --preserve-digests "dir:$snapshot" "docker://$1"
  [[ "$(digest "$1")" == "$source_digest" ]]
}

# A retry may reuse a tag only if its bytes match this run's checked image.
for registry in "$ghcr" "$acr"; do
  if existing=$(digest "$registry:$tag"); then
    [[ "$existing" == "$source_digest" ]] || {
      echo "Refusing conflicting $registry:$tag" >&2
      exit 1
    }
  else
    [[ $? == 3 ]]
    copy_checked "$registry:$tag"
  fi
done
echo "Verified $tag in GHCR and ACR" >> "$GITHUB_STEP_SUMMARY"
main_tip=$(gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/main" --jq .object.sha)
if [[ "$main_tip" == "$GITHUB_SHA" ]]; then
  copy_checked "$ghcr:latest"
  copy_checked "$acr:latest"
fi
