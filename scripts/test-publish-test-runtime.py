"""Exercise the publisher against in-memory registry stand-ins in CI."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
STUB = r"""#!/usr/bin/env bash
set -eu
case "${0##*/}" in
docker)
  if [[ "$1" == image ]]; then echo "$GITHUB_SHA"; else cat >/dev/null; fi ;;
az) echo stub ;;
gh)
  case "$*" in
    *--paginate*) printf 'v0.1.2\tprevious\n' ;;
    *--method*) echo "$*" >> "$DOCKER_CONFIG/log" ;;
    *) echo "$TIP" ;;
  esac ;;
skopeo)
  target=${!#}
  file="$DOCKER_CONFIG/${target//\//_}"
  if [[ "$1" == copy ]]; then
    echo "$target" >> "$DOCKER_CONFIG/log"
    echo manifest > "$file"
    if [[ "$*" == *--digestfile* ]]; then
      echo "sha256:$(sha256sum "$file" | cut -d' ' -f1)" > "$DOCKER_CONFIG/pushed"
    fi
  elif [[ "$*" == *--config* ]]; then
    echo '{"config":{"Labels":{"org.opencontainers.image.revision":"current"}}}'
  elif [[ -f "$file" ]]; then cat "$file"
  elif [[ "$target" == *azurecr* && "$MODE" == *conflict ]]; then echo unrelated
  else echo "$MODE" >&2; exit 1
  fi ;;
esac
"""


class PublishTests(unittest.TestCase):
    def publish(self, tip="current", mode="manifest unknown"):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for command in ("docker", "az", "gh", "skopeo"):
                path = root / command
                path.write_text(STUB)
                path.chmod(0o700)
            env = dict(PATH=folder + ":" + os.environ["PATH"], DOCKER_CONFIG=folder,
                       GITHUB_REPOSITORY="hyperme-sh/payments-access", GITHUB_REF="refs/heads/main",
                       GITHUB_SHA="current", GH_TOKEN="stub", GITHUB_ACTOR="ci", TEST_IMAGE="local",
                       ACR_NAME="acrfybereus2cg47", GITHUB_STEP_SUMMARY=str(root / "summary"),
                       TIP=tip, MODE=mode)
            result = subprocess.run(["bash", "scripts/publish-test-runtime.sh"], cwd=ROOT, env=env)
            return result.returncode, (root / "log").read_text()

    def test_publish(self):
        code, log = self.publish()
        self.assertEqual(code, 0)
        self.assertIn("refs/tags/v0.1.3", log)
        for registry in ("ghcr.io/hyperme-sh", "acrfybereus2cg47.azurecr.io"):
            for tag in ("v0.1.3", "latest"):
                self.assertIn(f"{registry}/payments-access:{tag}", log)

    def test_stale_main(self):
        code, log = self.publish(tip="newer")
        self.assertEqual(code, 0)
        self.assertNotIn(":latest", log)

    def test_registry_failure(self):
        for mode in ("denied", "manifest unknown conflict"):
            code, log = self.publish(mode=mode)
            self.assertNotEqual(code, 0)
            self.assertNotIn(":latest", log)


if __name__ == "__main__":
    unittest.main()
