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

# Publish only from the checked build. Registry images never become inputs.
snapshot="$DOCKER_CONFIG/checked"
skopeo copy --format v2s2 --dest-compress "docker-daemon:$TEST_IMAGE" "dir:$snapshot"

publish() {
  local ref=$1 errors="$DOCKER_CONFIG/inspect.err"
  if [[ "$ref" != *:latest ]]; then
    if skopeo inspect --authfile "$auth" --raw "docker://$ref" > /dev/null 2>"$errors"; then
      [[ "$reserved" == "$GITHUB_SHA" ]] || { echo "Version already exists: $ref" >&2; exit 1; }
      return 0
    elif ! grep -Eqi 'manifest unknown|name unknown' "$errors"; then
      cat "$errors" >&2
      exit 1
    fi
  fi
  skopeo copy --authfile "$auth" "dir:$snapshot" "docker://$ref"
}

# Compare the two registry responses directly, using only versioned names.
verify_pair() {
  local alias=$1
  skopeo inspect --authfile "$auth" --raw "docker://$ghcr:$alias" > "$DOCKER_CONFIG/ghcr"
  skopeo inspect --authfile "$auth" --raw "docker://$acr:$alias" > "$DOCKER_CONFIG/acr"
  cmp -s "$DOCKER_CONFIG/ghcr" "$DOCKER_CONFIG/acr" || {
    echo "Registry copies differ for $alias" >&2
    exit 1
  }
}

publish "$ghcr:$tag"
publish "$acr:$tag"
verify_pair "$tag"
echo "Verified $tag in GHCR and ACR" >> "$GITHUB_STEP_SUMMARY"
main_tip=$(gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/main" --jq .object.sha)
if [[ "$main_tip" == "$GITHUB_SHA" ]]; then
  # Do not advance either moving tag if a reserved version differs.
  cmp -s "$snapshot/manifest.json" "$DOCKER_CONFIG/ghcr" || {
    echo "Keeping latest unchanged because $tag differs from this build" >&2
    exit 1
  }
  publish "$ghcr:latest"
  publish "$acr:latest"
  verify_pair latest
  cmp -s "$snapshot/manifest.json" "$DOCKER_CONFIG/ghcr"
fi
