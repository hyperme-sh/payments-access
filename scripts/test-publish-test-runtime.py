# Contract tests for scripts/publish-test-runtime.sh (no registry access).

from pathlib import Path
import re
import subprocess
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / 'scripts/publish-test-runtime.sh').read_text()


class PublishRuntimeScriptTests(unittest.TestCase):
    def test_does_not_publish_environment_channel_aliases(self):
        self.assertNotIn('$repository:test"', SCRIPT)
        self.assertNotIn('$repository:prod"', SCRIPT)
        self.assertRegex(SCRIPT, r'\$repository:latest')

    def test_accepts_historical_and_latest_manifest_channels(self):
        self.assertIn('channel == "test" or .channel == "latest"', SCRIPT)

    def test_main_tip_resolves_before_latest_without_set_e_in_if(self):
        self.assertIn('main_tip=$(gh api', SCRIPT)
        self.assertNotRegex(SCRIPT, r'if\s+\[\[\s*"\$\(gh api[^)]*ref/heads/main')

    def test_sha_tag_refuses_overwrite_when_digest_differs(self):
        self.assertIn('Refusing to overwrite', SCRIPT)
        block = SCRIPT.split('owner_tag="$repository:sha-$GITHUB_SHA"', 1)[1]
        self.assertIn('existing_digest', block)
        self.assertIn('$digest', block)


class PublishRuntimeBashTests(unittest.TestCase):
    SHA_BLOCK = textwrap.dedent(SCRIPT.split('owner_tag="$repository:sha-$GITHUB_SHA"', 1)[1]
                                .split('main_err="$DOCKER_CONFIG/main-tip.err"', 1)[0])

    def run_sha_block(self, *, docker_mock, digest, temp):
        prelude = textwrap.dedent(f'''
            set -euo pipefail
            owner_tag="ghcr.io/example/runtime:sha-abc"
            digest="{digest}"
            candidate="ghcr.io/example/cand"
            lookup_err="{temp}/imagetools.err"
            {docker_mock}
        ''')
        return subprocess.run(
            ['bash', '-c', prelude + self.SHA_BLOCK],
            env={'DOCKER_CONFIG': temp},
            capture_output=True, text=True, check=False,
        )

    def test_sha_tag_reuses_matching_registry_digest(self):
        docker_mock = r'''
docker() {
  if [[ "$1 $2 $3" == "buildx imagetools inspect" && "$4" == "$owner_tag" ]]; then
    printf '%s\n' "$digest"
    return 0
  fi
  echo "unexpected docker $@" >&2
  return 9
}
'''
        digest = 'sha256:' + 'a' * 64
        with tempfile.TemporaryDirectory() as temp:
            result = self.run_sha_block(docker_mock=docker_mock, digest=digest, temp=temp)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_sha_tag_fails_when_registry_digest_differs(self):
        docker_mock = r'''
docker() {
  printf 'sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\n'
}
'''
        digest = 'sha256:' + 'a' * 64
        with tempfile.TemporaryDirectory() as temp:
            result = self.run_sha_block(docker_mock=docker_mock, digest=digest, temp=temp)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Refusing to overwrite', result.stderr)


if __name__ == '__main__':
    unittest.main()