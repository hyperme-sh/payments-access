from pathlib import Path
import unittest

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github/workflows"


class PublisherTests(unittest.TestCase):
    def test_only_serialized_main_push_can_publish(self):
        caller = (WORKFLOWS / "package.yml").read_text()
        job = (WORKFLOWS / "publish-azure-runtime-image.yml").read_text()
        self.assertIn("queue: max", caller)
        self.assertIn("uses: ./.github/workflows/publish-azure-runtime-image.yml", caller)
        for guard in ("github.event_name == 'push'", "github.ref == 'refs/heads/main'",
                      "github.workflow_ref == 'hyperme-sh/payments-access/.github/workflows/package.yml@refs/heads/main'",
                      "environment: acr-runtime-release", "vars.ACR_NAME"):
            self.assertIn(guard, job)
        self.assertLess(job.index("check-test-runtime.sh"), job.index("azure/login"))
        for forbidden in ("workflow_dispatch", "repository_dispatch", "test_run", "release-manifest"):
            self.assertNotIn(forbidden, caller + job)


if __name__ == "__main__":
    unittest.main()
