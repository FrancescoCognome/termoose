from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest

from coordination.worker.pr_queue import (
    GitHubPrQueueClient,
    PrQueueError,
    TokenFileError,
    parse_ready_pull_requests,
    read_dedicated_token,
)


TOKEN = "github_pat_" + "A" * 40
BASE_SHA = "1" * 40
HEAD_SHA = "2" * 40


def make_pr(*, number=12, labels=None, draft=True, state="open",
            base_ref="main", head_ref="feat/chatgpt/add-feature",
            base_repo="FrancescoCognome/termoose",
            head_repo="FrancescoCognome/termoose",
            base_sha=BASE_SHA, head_sha=HEAD_SHA):
    return {
        "number": number,
        "title": "Add feature",
        "state": state,
        "draft": draft,
        "html_url": f"https://github.com/FrancescoCognome/termoose/pull/{number}",
        "labels": [{"name": name} for name in (labels or ["tab:ready"])],
        "base": {
            "ref": base_ref,
            "sha": base_sha,
            "repo": {"full_name": base_repo},
        },
        "head": {
            "ref": head_ref,
            "sha": head_sha,
            "repo": {"full_name": head_repo},
        },
    }


class TokenFileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.config = self.home / ".config" / "termoose"
        self.config.mkdir(parents=True)
        self.home.chmod(0o700)
        (self.home / ".config").chmod(0o700)
        self.config.chmod(0o700)
        self.token_path = self.config / "github-pr-verifier.token"
        self.token_path.write_text(TOKEN + "\n", encoding="ascii")
        self.token_path.chmod(0o600)

    def tearDown(self):
        self.temp.cleanup()

    def test_reads_fine_grained_pat_from_private_file(self):
        self.assertEqual(read_dedicated_token(self.token_path, home=self.home), TOKEN)

    def test_rejects_token_outside_home(self):
        outside = Path(self.temp.name) / "outside.token"
        outside.write_text(TOKEN, encoding="ascii")
        outside.chmod(0o600)
        with self.assertRaises(TokenFileError):
            read_dedicated_token(outside, home=self.home)

    def test_rejects_multiple_trailing_newlines(self):
        self.token_path.write_text(TOKEN + "\\n\\n", encoding="ascii")
        self.token_path.chmod(0o600)
        with self.assertRaises(TokenFileError):
            read_dedicated_token(self.token_path, home=self.home)

    def test_rejects_group_or_world_permissions(self):
        self.token_path.chmod(0o640)
        with self.assertRaises(TokenFileError):
            read_dedicated_token(self.token_path, home=self.home)

    def test_rejects_symlink_token_file(self):
        linked = self.config / "linked.token"
        linked.symlink_to(self.token_path)
        with self.assertRaises(TokenFileError):
            read_dedicated_token(linked, home=self.home)

    def test_rejects_hardlinked_token_file(self):
        linked = self.config / "second.token"
        os.link(self.token_path, linked)
        with self.assertRaises(TokenFileError):
            read_dedicated_token(self.token_path, home=self.home)


class PullRequestParsingTests(unittest.TestCase):
    def test_accepts_only_open_draft_ready_same_repository_pr(self):
        payload = [
            make_pr(number=12),
            make_pr(number=13, labels=["bug"]),
            make_pr(number=14, draft=False),
            make_pr(number=15, state="closed"),
        ]
        result = parse_ready_pull_requests(payload, owner="FrancescoCognome", repo="termoose")
        self.assertEqual([item.number for item in result], [12])
        self.assertEqual(result[0].head_sha, HEAD_SHA)
        self.assertEqual(result[0].base_ref, "main")

    def test_rejects_fork_based_ready_pr(self):
        with self.assertRaises(PrQueueError):
            parse_ready_pull_requests(
                [make_pr(head_repo="attacker/termoose")],
                owner="FrancescoCognome", repo="termoose",
            )

    def test_rejects_unallowlisted_base(self):
        with self.assertRaises(PrQueueError):
            parse_ready_pull_requests(
                [make_pr(base_ref="release")],
                owner="FrancescoCognome", repo="termoose",
            )

    def test_rejects_unallowlisted_head_prefix(self):
        with self.assertRaises(PrQueueError):
            parse_ready_pull_requests(
                [make_pr(head_ref="main")],
                owner="FrancescoCognome", repo="termoose",
            )

    def test_rejects_traversal_in_head_branch(self):
        with self.assertRaises(PrQueueError):
            parse_ready_pull_requests(
                [make_pr(head_ref="feat/../../main")],
                owner="FrancescoCognome", repo="termoose",
            )

    def test_rejects_invalid_head_sha(self):
        with self.assertRaises(PrQueueError):
            parse_ready_pull_requests(
                [make_pr(head_sha="not-a-sha")],
                owner="FrancescoCognome", repo="termoose",
            )

    def test_rejects_mismatched_pr_url(self):
        item = make_pr()
        item["html_url"] = "https://github.com/attacker/termoose/pull/12"
        with self.assertRaises(PrQueueError):
            parse_ready_pull_requests(
                [item], owner="FrancescoCognome", repo="termoose",
            )

    def test_rejects_oversized_page(self):
        with self.assertRaises(PrQueueError):
            parse_ready_pull_requests(
                [make_pr(number=index + 1) for index in range(101)],
                owner="FrancescoCognome", repo="termoose",
            )


class FakeResponse:
    def __init__(self, body, headers=None):
        self.body = body
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.body[:size]


class FakeOpener:
    def __init__(self, response):
        self.response = response
        self.request = None
        self.timeout = None

    def open(self, request, timeout):
        self.request = request
        self.timeout = timeout
        return self.response


class GitHubClientTests(unittest.TestCase):
    def test_uses_fixed_read_only_api_request_and_reports_candidates(self):
        body = json.dumps([make_pr()]).encode("utf-8")
        opener = FakeOpener(FakeResponse(body, {"Link": ""}))
        client = GitHubPrQueueClient(
            owner="FrancescoCognome", repo="termoose", token=TOKEN, opener=opener,
        )
        result = client.list_ready()
        self.assertEqual(result.repository, "FrancescoCognome/termoose")
        self.assertEqual([item.number for item in result.candidates], [12])
        self.assertFalse(result.truncated)
        self.assertEqual(opener.timeout, 10)
        self.assertEqual(opener.request.get_method(), "GET")
        self.assertEqual(opener.request.full_url,
                         "https://api.github.com/repos/FrancescoCognome/termoose/pulls?state=open&per_page=100")
        self.assertEqual(opener.request.get_header("Authorization"), f"Bearer {TOKEN}")

    def test_marks_single_page_result_truncated_when_next_page_exists(self):
        body = json.dumps([make_pr()]).encode("utf-8")
        opener = FakeOpener(FakeResponse(body, {"Link": '<https://api.github.com/page=2>; rel="next"'}))
        client = GitHubPrQueueClient(
            owner="FrancescoCognome", repo="termoose", token=TOKEN, opener=opener,
        )
        self.assertTrue(client.list_ready().truncated)

    def test_rejects_invalid_token_before_network(self):
        opener = FakeOpener(FakeResponse(b"[]"))
        with self.assertRaises(PrQueueError):
            GitHubPrQueueClient(
                owner="FrancescoCognome", repo="termoose", token="not-a-token", opener=opener,
            )
        self.assertIsNone(opener.request)

    def test_rejects_invalid_json_response(self):
        opener = FakeOpener(FakeResponse(b"not-json"))
        client = GitHubPrQueueClient(
            owner="FrancescoCognome", repo="termoose", token=TOKEN, opener=opener,
        )
        with self.assertRaises(PrQueueError):
            client.list_ready()


if __name__ == "__main__":
    unittest.main()
