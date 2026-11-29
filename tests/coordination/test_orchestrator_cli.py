from __future__ import annotations

from contextlib import redirect_stderr
from io import StringIO
import unittest

from coordination.worker.orchestrator_cli import main


class OrchestratorCliClaimGateTests(unittest.TestCase):
    def test_claim_only_mode_fails_before_policy_or_repository_access(self):
        error = StringIO()
        with redirect_stderr(error):
            result = main([
                "--repo", "/path/that/must/not/be-opened",
                "--policy", "/policy/that/must/not/be-read.json",
                "claim", "TAB-20261129-001",
            ])
        self.assertEqual(result, 2)
        self.assertIn("claim-only mode is disabled", error.getvalue())
        self.assertIn("prepare command", error.getvalue())


if __name__ == "__main__":
    unittest.main()
