from __future__ import annotations

import unittest

from coordination.worker.pr_cluster_snapshot import snapshot_pinned_pr
from coordination.worker.pr_queue import PrQueueError, ReadyPullRequest


class FakeSnapshotClient:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = []

    def get_pinned_pr(self, **kwargs):
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        return self.result


class PinnedPrSnapshotStageTests(unittest.TestCase):
    def setUp(self):
        self.candidate = ReadyPullRequest(
            number=12,
            title="Test feature",
            url="https://github.com/FrancescoCognome/termoose/pull/12",
            head_ref="feat/chatgpt/test-feature",
            head_sha="a" * 40,
            base_ref="main",
            base_sha="b" * 40,
            labels=(),
        )

    def test_reads_only_the_explicitly_pinned_pr(self):
        client = FakeSnapshotClient(result=self.candidate)
        result = snapshot_pinned_pr(
            client=client,
            number=12,
            repository_id=1473002773,
            expected_base_sha="b" * 40,
            expected_head_sha="a" * 40,
            allowed_base_refs=("main",),
        )
        self.assertIs(result, self.candidate)
        self.assertEqual(client.calls, [{
            "number": 12,
            "repository_id": 1473002773,
            "expected_base_sha": "b" * 40,
            "expected_head_sha": "a" * 40,
            "allowed_base_refs": ("main",),
        }])

    def test_uses_the_local_default_base_ref_when_not_overridden(self):
        client = FakeSnapshotClient(result=self.candidate)
        snapshot_pinned_pr(
            client=client,
            number=12,
            repository_id=1473002773,
            expected_base_sha="b" * 40,
            expected_head_sha="a" * 40,
        )
        self.assertEqual(client.calls[0]["allowed_base_refs"], ("main",))

    def test_does_not_swallow_identity_or_transport_rejections(self):
        error = PrQueueError("pinned PR rejected")
        client = FakeSnapshotClient(error=error)
        with self.assertRaisesRegex(PrQueueError, "pinned PR rejected"):
            snapshot_pinned_pr(
                client=client,
                number=12,
                repository_id=1473002773,
                expected_base_sha="b" * 40,
                expected_head_sha="a" * 40,
            )

    def test_does_not_make_a_tree_request_or_any_other_client_call(self):
        client = FakeSnapshotClient(result=self.candidate)
        snapshot_pinned_pr(
            client=client,
            number=12,
            repository_id=1473002773,
            expected_base_sha="b" * 40,
            expected_head_sha="a" * 40,
        )
        self.assertEqual(len(client.calls), 1)


if __name__ == "__main__":
    unittest.main()
