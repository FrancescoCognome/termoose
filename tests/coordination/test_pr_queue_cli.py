from __future__ import annotations

from contextlib import redirect_stdout
from dataclasses import dataclass
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from coordination.worker import pr_queue_cli
from coordination.worker.pr_queue import ReadyPullRequest, PrQueueSnapshot, PrQueueError


@dataclass
class FakeClient:
    snapshot: PrQueueSnapshot

    def list_ready(self, *, allowed_base_refs):
        self.allowed_base_refs = allowed_base_refs
        return self.snapshot


class PrQueueCliTests(unittest.TestCase):
    def setUp(self):
        self.pr = ReadyPullRequest(
            number=9,
            title="Example",
            url="https://github.com/FrancescoCognome/termoose/pull/9",
            head_ref="feat/chatgpt/example",
            head_sha="a" * 40,
            base_ref="main",
            base_sha="b" * 40,
            labels=("tab:ready",),
        )
        self.snapshot = PrQueueSnapshot(
            repository="FrancescoCognome/termoose",
            candidates=(self.pr,),
            scanned=1,
            truncated=False,
        )

    def test_emits_bounded_read_only_queue_report(self):
        client = FakeClient(self.snapshot)
        output = io.StringIO()
        with patch.object(pr_queue_cli, "read_dedicated_token", return_value="not-printed-token"), \
             patch.object(pr_queue_cli, "GitHubPrQueueClient", return_value=client), \
             redirect_stdout(output):
            status = pr_queue_cli.main([
                "--repository", "FrancescoCognome/termoose",
                "--token-file", "/tmp/private-token",
            ])
        result = json.loads(output.getvalue())
        self.assertEqual(status, 0)
        self.assertEqual(result["schema"], "TAB-pr-queue-v1")
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["candidate_count"], 1)
        self.assertEqual(result["pull_requests"][0]["head_sha"], "a" * 40)
        self.assertEqual(client.allowed_base_refs, ("main",))
        self.assertEqual(result["execution"], "not-performed")
        self.assertEqual(result["goose"], "not-invoked")
        self.assertEqual(result["github_mutations"], "none")
        self.assertNotIn("not-printed-token", output.getvalue())

    def test_truncated_queue_exits_blocked(self):
        snapshot = PrQueueSnapshot(
            repository="FrancescoCognome/termoose",
            candidates=(self.pr,),
            scanned=100,
            truncated=True,
        )
        output = io.StringIO()
        with patch.object(pr_queue_cli, "read_dedicated_token", return_value="token"), \
             patch.object(pr_queue_cli, "GitHubPrQueueClient", return_value=FakeClient(snapshot)), \
             redirect_stdout(output):
            status = pr_queue_cli.main([
                "--repository", "FrancescoCognome/termoose",
                "--token-file", "/tmp/private-token",
            ])
        result = json.loads(output.getvalue())
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        self.assertTrue(result["truncated"])

    def test_api_error_is_redacted_and_blocked(self):
        output = io.StringIO()
        with patch.object(pr_queue_cli, "read_dedicated_token", return_value="token"), \
             patch.object(pr_queue_cli, "GitHubPrQueueClient", side_effect=PrQueueError("HTTP 403")), \
             redirect_stdout(output):
            status = pr_queue_cli.main([
                "--repository", "FrancescoCognome/termoose",
                "--token-file", "/tmp/private-token",
            ])
        result = json.loads(output.getvalue())
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["error"], "HTTP 403")
        self.assertEqual(result["github_mutations"], "none")

    def test_rejects_bad_repository_selector(self):
        output = io.StringIO()
        with redirect_stdout(output):
            status = pr_queue_cli.main([
                "--repository", "not-a-repository",
                "--token-file", "/tmp/private-token",
            ])
        result = json.loads(output.getvalue())
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        self.assertNotIn("pull_requests", result)


if __name__ == "__main__":
    unittest.main()
