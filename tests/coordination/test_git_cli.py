from __future__ import annotations

from contextlib import redirect_stderr
from io import StringIO
import unittest

from coordination.worker.git_cli import main


class GitCliPublicationGateTests(unittest.TestCase):
    def test_legacy_claim_fails_before_repository_access(self):
        error = StringIO()
        with redirect_stderr(error):
            result = main([
                "--repo", "/path/that/must/not/be-opened",
                "claim", "TAB-20261129-001",
            ])
        self.assertEqual(result, 2)
        self.assertIn("direct claim is disabled", error.getvalue())
        self.assertIn("orchestrator prepare command", error.getvalue())

    def test_legacy_publish_fails_before_repository_access(self):
        error = StringIO()
        with redirect_stderr(error):
            result = main([
                "--repo", "/path/that/must/not/be-opened",
                "publish",
            ])
        self.assertEqual(result, 2)
        self.assertIn("direct publish is disabled", error.getvalue())
        self.assertIn("V1-N publication preflight", error.getvalue())


if __name__ == "__main__":
    unittest.main()
