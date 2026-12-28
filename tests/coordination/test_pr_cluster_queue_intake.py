from __future__ import annotations

import json
import unittest
from urllib.error import HTTPError

from coordination.worker.pr_cluster_queue_intake import (
    AnonymousPrQueueIntake,
    QueueIntakeError,
    QueueIntakeResult,
    ReadyPrCandidate,
)
from coordination.worker.pr_cluster_queue_cli import main as queue_cli_main


_REPOSITORY = "FrancescoCognome/termoose"
_BASE_SHA = "a" * 40
_HEAD_SHA = "b" * 40


class FakeResponse:
    def __init__(self, payload, *, link=None, status=200):
        self.payload = (
            payload if isinstance(payload, bytes)
            else json.dumps(payload).encode("utf-8")
        )
        self.headers = {} if link is None else {"Link": link}
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, limit=-1):
        return self.payload if limit < 0 else self.payload[:limit]


class FakeOpener:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def _issue(number=311):
    return {
        "number": number,
        "labels": [{"name": "tab:ready"}],
        "pull_request": {"url": f"https://api.github.com/repos/{_REPOSITORY}/pulls/{number}"},
    }


def _detail(number=311, **changes):
    value = {
        "number": number,
        "state": "open",
        "draft": True,
        "title": "TAB bridge fixture",
        "html_url": f"https://github.com/{_REPOSITORY}/pull/{number}",
        "base": {
            "ref": "main",
            "sha": _BASE_SHA,
            "repo": {"full_name": _REPOSITORY},
        },
        "head": {
            "ref": "chore/tab-bridge-fixture",
            "sha": _HEAD_SHA,
            "repo": {"full_name": _REPOSITORY},
        },
    }
    value.update(changes)
    return value


class AnonymousPrQueueIntakeTests(unittest.TestCase):
    def test_reads_fixed_queue_and_pr_endpoints_without_authorization(self):
        opener = FakeOpener([FakeResponse([_issue()]), FakeResponse(_detail())])
        result = AnonymousPrQueueIntake(opener=opener).list_ready()

        self.assertEqual(result.status, "ready")
        self.assertEqual(result.scanned, 1)
        self.assertEqual(len(result.candidates), 1)
        candidate = result.candidates[0]
        self.assertEqual(candidate.number, 311)
        self.assertEqual(candidate.base_sha, _BASE_SHA)
        self.assertEqual(candidate.head_sha, _HEAD_SHA)
        self.assertEqual(
            opener.requests[0][0].full_url,
            "https://api.github.com/repos/FrancescoCognome/termoose/issues?state=open&labels=tab%3Aready&per_page=4",
        )
        self.assertTrue(opener.requests[1][0].full_url.endswith("/pulls/311"))
        for request, timeout in opener.requests:
            self.assertIsNone(request.get_header("Authorization"))
            self.assertEqual(request.get_method(), "GET")
            self.assertEqual(timeout, 10)

    def test_empty_queue_is_a_successful_read_only_result(self):
        opener = FakeOpener([FakeResponse([])])
        result = AnonymousPrQueueIntake(opener=opener).list_ready()
        self.assertEqual(result.status, "empty")
        self.assertEqual(result.candidates, ())

    def test_next_page_blocks_before_resolving_any_pull_request(self):
        opener = FakeOpener([
            FakeResponse([_issue()], link='<https://api.github.com/next>; rel="next"')
        ])
        result = AnonymousPrQueueIntake(opener=opener).list_ready()
        self.assertEqual(result.status, "blocked")
        self.assertTrue(result.truncated)
        self.assertEqual(len(opener.requests), 1)

    def test_fourth_queue_item_is_a_truncation_sentinel(self):
        opener = FakeOpener([FakeResponse([_issue(n) for n in (1, 2, 3, 4)])])
        result = AnonymousPrQueueIntake(opener=opener).list_ready()
        self.assertEqual(result.status, "blocked")
        self.assertTrue(result.truncated)
        self.assertEqual(len(opener.requests), 1)

    def test_foreign_head_repository_is_rejected(self):
        detail = _detail()
        detail["head"]["repo"]["full_name"] = "attacker/other"
        opener = FakeOpener([FakeResponse([_issue()]), FakeResponse(detail)])
        result = AnonymousPrQueueIntake(opener=opener).list_ready()
        self.assertEqual(result.status, "blocked")
        self.assertIn("outside the fixed repository", result.reason)

    def test_invalid_branch_ref_is_rejected(self):
        detail = _detail()
        detail["head"]["ref"] = "feat/../escape"
        opener = FakeOpener([FakeResponse([_issue()]), FakeResponse(detail)])
        result = AnonymousPrQueueIntake(opener=opener).list_ready()
        self.assertEqual(result.status, "blocked")
        self.assertIn("branch allowlist", result.reason)

    def test_non_draft_pr_is_not_a_candidate(self):
        detail = _detail(draft=False)
        opener = FakeOpener([FakeResponse([_issue()]), FakeResponse(detail)])
        result = AnonymousPrQueueIntake(opener=opener).list_ready()
        self.assertEqual(result.status, "empty")

    def test_duplicate_json_keys_are_rejected(self):
        opener = FakeOpener([FakeResponse(b'[{"number":1,"number":2}]')])
        result = AnonymousPrQueueIntake(opener=opener).list_ready()
        self.assertEqual(result.status, "blocked")
        self.assertIn("duplicate", result.reason)

    def test_redirect_is_not_followed(self):
        opener = FakeOpener([
            HTTPError("https://api.github.com/queue", 302, "redirect", {}, None)
        ])
        result = AnonymousPrQueueIntake(opener=opener).list_ready()
        self.assertEqual(result.status, "blocked")
        self.assertIn("redirected", result.reason)

    def test_timeout_bounds_are_enforced(self):
        with self.assertRaises(QueueIntakeError):
            AnonymousPrQueueIntake(timeout_seconds=31)


class QueueCliTests(unittest.TestCase):
    def setUp(self):
        self.candidate = ReadyPrCandidate(
            number=311,
            title="TAB bridge fixture",
            url=f"https://github.com/{_REPOSITORY}/pull/311",
            base_ref="main",
            base_sha=_BASE_SHA,
            head_ref="chore/tab-bridge-fixture",
            head_sha=_HEAD_SHA,
        )
        self.output = []

    def _factory(self, result):
        class FakeIntake:
            def __init__(self, **_kwargs):
                pass

            def list_ready(self):
                return result
        return FakeIntake

    def test_list_emits_only_sanitized_read_only_queue_data(self):
        result = QueueIntakeResult("ready", (self.candidate,), 1, False)
        code = queue_cli_main(
            ["list"], intake_factory=self._factory(result), emit=self.output.append
        )
        document = json.loads(self.output[0])
        self.assertEqual(code, 0)
        self.assertEqual(document["candidate_count"], 1)
        self.assertEqual(document["authentication"], "anonymous")
        self.assertEqual(document["github_mutations"], "none")
        self.assertEqual(document["dispatch"], "none")

    def test_audit_routes_only_the_explicit_current_queue_selection_to_v1a(self):
        result = QueueIntakeResult("ready", (self.candidate,), 1, False)
        calls = []

        def runner(args):
            calls.append(args)
            return 7

        code = queue_cli_main(
            ["audit", "--pr-number", "311"],
            intake_factory=self._factory(result),
            audit_cli_runner=runner,
            emit=self.output.append,
        )
        self.assertEqual(code, 7)
        self.assertEqual(len(calls), 1)
        args = calls[0]
        self.assertEqual(args[args.index("--pr-number") + 1], "311")
        self.assertEqual(args[args.index("--expected-base-sha") + 1], _BASE_SHA)
        self.assertEqual(args[args.index("--expected-head-sha") + 1], _HEAD_SHA)
        self.assertIn("--anonymous-fetch", args)
        self.assertIn("--no-report-persistence", args)
        self.assertNotIn("--publish-receipt", args)
        self.assertNotIn("--token-file", args)

    def test_audit_refuses_pr_not_in_current_queue(self):
        result = QueueIntakeResult("ready", (self.candidate,), 1, False)
        calls = []
        code = queue_cli_main(
            ["audit", "--pr-number", "312"],
            intake_factory=self._factory(result),
            audit_cli_runner=lambda args: calls.append(args) or 0,
            emit=self.output.append,
        )
        self.assertEqual(code, 2)
        self.assertEqual(calls, [])
        self.assertEqual(json.loads(self.output[0])["status"], "blocked")

    def test_audit_refuses_incomplete_queue(self):
        result = QueueIntakeResult("blocked", (), 4, True, "truncated")
        calls = []
        code = queue_cli_main(
            ["audit", "--pr-number", "311"],
            intake_factory=self._factory(result),
            audit_cli_runner=lambda args: calls.append(args) or 0,
            emit=self.output.append,
        )
        self.assertEqual(code, 2)
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
