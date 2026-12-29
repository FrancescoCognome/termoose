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
    parse_pinned_pull_request,
    parse_pr_tree_snapshot,
    read_dedicated_token,
)


TOKEN = "github_pat_" + "A" * 40
BASE_SHA = "1" * 40
HEAD_SHA = "2" * 40


def make_pr(*, number=12, labels=None, draft=True, state="open",
            base_ref="main", head_ref="feat/chatgpt/add-feature",
            base_repo="FrancescoCognome/termoose",
            head_repo="FrancescoCognome/termoose",
            base_sha=BASE_SHA, head_sha=HEAD_SHA,
            base_repo_id=1473002773, head_repo_id=1473002773):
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
            "repo": {"full_name": base_repo, "id": base_repo_id},
        },
        "head": {
            "ref": head_ref,
            "sha": head_sha,
            "repo": {"full_name": head_repo, "id": head_repo_id},
        },
    }


def make_graphql_node(*, number=12, labels=None, draft=True, state="OPEN",
                      base_ref="main", head_ref="feat/chatgpt/add-feature",
                      base_repo="FrancescoCognome/termoose",
                      head_repo="FrancescoCognome/termoose",
                      base_sha=BASE_SHA, head_sha=HEAD_SHA,
             base_repo_id=1473002773, head_repo_id=1473002773):
    item = make_pr(
        number=number, labels=labels, draft=draft, state="open",
        base_ref=base_ref, head_ref=head_ref, base_repo=base_repo,
        head_repo=head_repo, base_sha=base_sha, head_sha=head_sha,
        base_repo_id=base_repo_id, head_repo_id=head_repo_id,
    )
    return {
        "number": item["number"],
        "title": item["title"],
        "url": item["html_url"],
        "state": state,
        "isDraft": draft,
        "labels": {
            "nodes": item["labels"],
            "pageInfo": {"hasNextPage": False},
        },
        "baseRefName": base_ref,
        "baseRefOid": base_sha,
        "headRefName": head_ref,
        "headRefOid": head_sha,
        "baseRepository": {"nameWithOwner": base_repo},
        "headRepository": {"nameWithOwner": head_repo},
    }


def make_graphql_response(nodes=None, *, has_next=False):
    return json.dumps({
        "data": {
            "search": {
                "nodes": list(nodes if nodes is not None else [make_graphql_node()]),
                "pageInfo": {"hasNextPage": has_next},
            }
        }
    }).encode("utf-8")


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

    @unittest.skipUnless(hasattr(os, "link"), "hard-link creation is unavailable on this platform")
    def test_rejects_hardlinked_token_file(self):
        linked = self.config / "second.token"
        os.link(self.token_path, linked)
        with self.assertRaises(TokenFileError):
            read_dedicated_token(self.token_path, home=self.home)


class PullRequestParsingTests(unittest.TestCase):
    def test_accepts_bounded_recursive_tree_snapshot(self):
        payload = {
            "sha": "3" * 40,
            "truncated": False,
            "tree": [
                {"path": "src", "mode": "040000", "type": "tree", "sha": "4" * 40},
                {"path": "src/main.py", "mode": "100644", "type": "blob", "sha": "5" * 40, "size": 2048},
                {"path": "run.sh", "mode": "100755", "type": "blob", "sha": "6" * 40, "size": 128},
            ],
        }
        result = parse_pr_tree_snapshot(payload, commit_sha=HEAD_SHA)
        self.assertEqual(result.commit_sha, HEAD_SHA)
        self.assertEqual(result.tree_sha, "3" * 40)
        self.assertEqual(result.entry_count, 3)
        self.assertEqual(result.file_count, 2)
        self.assertEqual(result.total_file_bytes, 2176)
        self.assertEqual(result.max_path_depth, 2)

    def test_rejects_truncated_tree_snapshot(self):
        with self.assertRaisesRegex(PrQueueError, "truncated"):
            parse_pr_tree_snapshot(
                {"sha": "3" * 40, "truncated": True, "tree": []},
                commit_sha=HEAD_SHA,
            )

    def test_rejects_symlink_and_submodule_entries(self):
        for mode, entry_type in (("120000", "blob"), ("160000", "commit")):
            with self.subTest(mode=mode):
                with self.assertRaisesRegex(PrQueueError, "symlink, submodule"):
                    parse_pr_tree_snapshot(
                        {"sha": "3" * 40, "truncated": False, "tree": [
                            {"path": "unsafe", "mode": mode, "type": entry_type, "sha": "4" * 40, "size": 1},
                        ]},
                        commit_sha=HEAD_SHA,
                    )

    def test_rejects_unsafe_and_overdeep_paths(self):
        for path in ("../escape", "/absolute", "a//b", "a/./b", "a\\b",
                     ".git/config", "a/.git/index", "bad\\ud800",
                     "/".join(["d"] * 33 + ["file"])):
            with self.subTest(path=path):
                with self.assertRaises(PrQueueError):
                    parse_pr_tree_snapshot(
                        {"sha": "3" * 40, "truncated": False, "tree": [
                            {"path": path, "mode": "100644", "type": "blob", "sha": "4" * 40, "size": 1},
                        ]},
                        commit_sha=HEAD_SHA,
                    )

    def test_rejects_duplicate_tree_paths(self):
        entry = {"path": "same.txt", "mode": "100644", "type": "blob", "sha": "4" * 40, "size": 1}
        with self.assertRaisesRegex(PrQueueError, "duplicate"):
            parse_pr_tree_snapshot(
                {"sha": "3" * 40, "truncated": False, "tree": [entry, entry]},
                commit_sha=HEAD_SHA,
            )

    def test_rejects_per_file_and_aggregate_tree_budgets(self):
        from coordination.worker import pr_queue
        large = {"path": "large.bin", "mode": "100644", "type": "blob", "sha": "4" * 40,
                 "size": pr_queue._MAX_TREE_FILE_BYTES + 1}
        with self.assertRaisesRegex(PrQueueError, "per-file"):
            parse_pr_tree_snapshot(
                {"sha": "3" * 40, "truncated": False, "tree": [large]},
                commit_sha=HEAD_SHA,
            )
        aggregate = [
            {"path": f"f{index}.bin", "mode": "100644", "type": "blob",
             "sha": f"{index + 10:040x}", "size": pr_queue._MAX_TREE_FILE_BYTES}
            for index in range(11)
        ]
        with self.assertRaisesRegex(PrQueueError, "aggregate"):
            parse_pr_tree_snapshot(
                {"sha": "3" * 40, "truncated": False, "tree": aggregate},
                commit_sha=HEAD_SHA,
            )

    def test_accepts_exact_pinned_pr_without_ready_label(self):
        item = make_pr(labels=["triage"])
        result = parse_pinned_pull_request(
            item, owner="FrancescoCognome", repo="termoose",
            repository_id=1473002773, number=12,
            expected_base_sha=BASE_SHA, expected_head_sha=HEAD_SHA,
        )
        self.assertEqual(result.number, 12)
        self.assertEqual(result.labels, ("triage",))

    def test_accepts_task_pipeline_branch_only_for_explicit_pinned_selection(self):
        item = make_pr(head_ref="agent/goose/TAB-20261229-001", labels=["triage"])
        result = parse_pinned_pull_request(
            item, owner="FrancescoCognome", repo="termoose",
            repository_id=1473002773, number=12,
            expected_base_sha=BASE_SHA, expected_head_sha=HEAD_SHA,
        )
        self.assertEqual(result.head_ref, "agent/goose/TAB-20261229-001")
        self.assertEqual(
            parse_ready_pull_requests(
                [item], owner="FrancescoCognome", repo="termoose",
                require_ready_label=False,
            ),
            (),
        )

    def test_rejects_malformed_task_publisher_branch_for_pinned_selection(self):
        item = make_pr(head_ref="agent/goose/not-a-task", labels=["triage"])
        with self.assertRaisesRegex(PrQueueError, "fixed task ID format"):
            parse_pinned_pull_request(
                item, owner="FrancescoCognome", repo="termoose",
                repository_id=1473002773, number=12,
                expected_base_sha=BASE_SHA, expected_head_sha=HEAD_SHA,
            )

    def test_rejects_wrong_numeric_repository_id_even_when_name_matches(self):
        for kwargs in (
            {"base_repo_id": 1473002774},
            {"head_repo_id": 1473002774},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaisesRegex(PrQueueError, "numeric repository ID"):
                    parse_pinned_pull_request(
                        make_pr(**kwargs), owner="FrancescoCognome", repo="termoose",
                        repository_id=1473002773, number=12,
                        expected_base_sha=BASE_SHA, expected_head_sha=HEAD_SHA,
                    )

    def test_rejects_mismatched_expected_base_or_head_sha(self):
        for expected_base, expected_head in (
            ("3" * 40, HEAD_SHA),
            (BASE_SHA, "4" * 40),
        ):
            with self.subTest(expected_base=expected_base, expected_head=expected_head):
                with self.assertRaisesRegex(PrQueueError, "does not match"):
                    parse_pinned_pull_request(
                        make_pr(), owner="FrancescoCognome", repo="termoose",
                        repository_id=1473002773, number=12,
                        expected_base_sha=expected_base, expected_head_sha=expected_head,
                    )

    def test_rejects_closed_or_non_draft_pinned_pr(self):
        for kwargs in ({"state": "closed"}, {"draft": False}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(PrQueueError):
                    parse_pinned_pull_request(
                        make_pr(**kwargs), owner="FrancescoCognome", repo="termoose",
                        repository_id=1473002773, number=12,
                        expected_base_sha=BASE_SHA, expected_head_sha=HEAD_SHA,
                    )

    def test_rejects_fork_even_if_expected_numeric_id_is_supplied(self):
        with self.assertRaises(PrQueueError):
            parse_pinned_pull_request(
                make_pr(head_repo="attacker/termoose", head_repo_id=998877),
                owner="FrancescoCognome", repo="termoose",
                repository_id=1473002773, number=12,
                expected_base_sha=BASE_SHA, expected_head_sha=HEAD_SHA,
            )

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


class FakeSequenceOpener:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.timeouts = []

    def open(self, request, timeout):
        self.requests.append(request)
        self.timeouts.append(timeout)
        if not self.responses:
            raise AssertionError("unexpected additional HTTP request")
        return self.responses.pop(0)


class GitHubClientTests(unittest.TestCase):
    def make_client(self, response):
        opener = FakeOpener(response)
        client = GitHubPrQueueClient(
            owner="FrancescoCognome", repo="termoose", token=TOKEN, opener=opener,
        )
        return client, opener

    def make_public_client(self, response):
        opener = FakeOpener(response)
        client = GitHubPrQueueClient(
            owner="FrancescoCognome", repo="termoose", opener=opener,
        )
        return client, opener

    def test_uses_minimal_read_only_graphql_request_and_reports_candidates(self):
        client, opener = self.make_client(FakeResponse(make_graphql_response()))
        result = client.list_ready()
        self.assertEqual(result.repository, "FrancescoCognome/termoose")
        self.assertEqual([item.number for item in result.candidates], [12])
        self.assertEqual(result.candidates[0].head_sha, HEAD_SHA)
        self.assertEqual(result.candidates[0].base_ref, "main")
        self.assertFalse(result.truncated)
        self.assertEqual(opener.timeout, 10)
        self.assertEqual(opener.request.get_method(), "POST")
        self.assertEqual(opener.request.full_url, "https://api.github.com/graphql")
        self.assertEqual(opener.request.get_header("Authorization"), f"Bearer {TOKEN}")
        request_body = json.loads(opener.request.data.decode("utf-8"))
        self.assertIn("search(query: $query, type: ISSUE, first: 4)", request_body["query"])
        self.assertIn("labels(first: 20)", request_body["query"])
        self.assertIn("repo:FrancescoCognome/termoose is:pr is:open draft:true label:tab:ready", request_body["variables"]["query"])
        self.assertNotIn("body", request_body["query"].lower())

    def test_anonymous_ready_discovery_uses_bounded_gets_and_no_token(self):
        search_payload = {
            "total_count": 1,
            "incomplete_results": False,
            "items": [{
                "number": 12,
                "html_url": "https://github.com/FrancescoCognome/termoose/pull/12",
                "pull_request": {
                    "url": "https://api.github.com/repos/FrancescoCognome/termoose/pulls/12",
                },
            }],
        }
        opener = FakeSequenceOpener([
            FakeResponse(json.dumps(search_payload).encode("utf-8")),
            FakeResponse(json.dumps(make_pr()).encode("utf-8")),
        ])
        client = GitHubPrQueueClient(
            owner="FrancescoCognome", repo="termoose", opener=opener,
        )
        result = client.list_ready_anonymous(repository_id=1473002773)
        self.assertEqual([item.number for item in result.candidates], [12])
        self.assertEqual(result.candidates[0].head_sha, HEAD_SHA)
        self.assertFalse(result.truncated)
        self.assertEqual(len(opener.requests), 2)
        self.assertTrue(all(request.get_method() == "GET" for request in opener.requests))
        self.assertTrue(all(request.get_header("Authorization") is None
                            for request in opener.requests))
        self.assertIn("/search/issues?", opener.requests[0].full_url)
        self.assertIn("label%3Atab%3Aready", opener.requests[0].full_url)
        self.assertEqual(
            opener.requests[1].full_url,
            "https://api.github.com/repos/FrancescoCognome/termoose/pulls/12",
        )
        self.assertEqual(opener.timeouts, [10, 10])

    def test_anonymous_ready_discovery_blocks_more_than_four_candidates(self):
        search_payload = {
            "total_count": 5,
            "incomplete_results": False,
            "items": [{"number": index} for index in range(1, 6)],
        }
        opener = FakeOpener(FakeResponse(json.dumps(search_payload).encode("utf-8")))
        client = GitHubPrQueueClient(
            owner="FrancescoCognome", repo="termoose", opener=opener,
        )
        result = client.list_ready_anonymous(repository_id=1473002773)
        self.assertTrue(result.truncated)
        self.assertEqual(result.candidates, ())
        self.assertEqual(opener.request.get_method(), "GET")

    def test_anonymous_ready_discovery_rejects_incomplete_search_results(self):
        search_payload = {
            "total_count": 1, "incomplete_results": True,
            "items": [],
        }
        client, _ = self.make_public_client(
            FakeResponse(json.dumps(search_payload).encode("utf-8"))
        )
        with self.assertRaisesRegex(PrQueueError, "incomplete shape"):
            client.list_ready_anonymous(repository_id=1473002773)

    def test_anonymous_ready_discovery_rejects_detail_number_mismatch(self):
        search_payload = {
            "total_count": 1, "incomplete_results": False,
            "items": [{
                "number": 12,
                "html_url": "https://github.com/FrancescoCognome/termoose/pull/12",
                "pull_request": {
                    "url": "https://api.github.com/repos/FrancescoCognome/termoose/pulls/12",
                },
            }],
        }
        opener = FakeSequenceOpener([
            FakeResponse(json.dumps(search_payload).encode("utf-8")),
            FakeResponse(json.dumps(make_pr(number=13)).encode("utf-8")),
        ])
        client = GitHubPrQueueClient(
            owner="FrancescoCognome", repo="termoose", opener=opener,
        )
        with self.assertRaisesRegex(PrQueueError, "does not match the discovered PR number"):
            client.list_ready_anonymous(repository_id=1473002773)
        self.assertEqual(len(opener.requests), 2)

    def test_anonymous_ready_discovery_refuses_authenticated_client(self):
        client, _ = self.make_client(FakeResponse(b"{}"))
        with self.assertRaisesRegex(PrQueueError, "refuses an authenticated"):
            client.list_ready_anonymous(repository_id=1473002773)

    def test_anonymous_ready_discovery_rechecks_label_and_draft_state(self):
        search_payload = {
            "total_count": 1, "incomplete_results": False,
            "items": [{
                "number": 12,
                "html_url": "https://github.com/FrancescoCognome/termoose/pull/12",
                "pull_request": {
                    "url": "https://api.github.com/repos/FrancescoCognome/termoose/pulls/12",
                },
            }],
        }
        opener = FakeSequenceOpener([
            FakeResponse(json.dumps(search_payload).encode("utf-8")),
            FakeResponse(json.dumps(make_pr(labels=["triage"])).encode("utf-8")),
        ])
        client = GitHubPrQueueClient(
            owner="FrancescoCognome", repo="termoose", opener=opener,
        )
        result = client.list_ready_anonymous(repository_id=1473002773)
        self.assertEqual(result.candidates, ())
        self.assertFalse(result.truncated)

    def test_get_pinned_pr_uses_one_read_only_rest_get(self):
        response = json.dumps(make_pr(labels=["triage"])).encode("utf-8")
        client, opener = self.make_client(FakeResponse(response))
        result = client.get_pinned_pr(
            number=12, repository_id=1473002773,
            expected_base_sha=BASE_SHA, expected_head_sha=HEAD_SHA,
        )
        self.assertEqual(result.number, 12)
        self.assertEqual(opener.request.get_method(), "GET")
        self.assertEqual(
            opener.request.full_url,
            "https://api.github.com/repos/FrancescoCognome/termoose/pulls/12",
        )
        self.assertEqual(opener.request.get_header("Authorization"), f"Bearer {TOKEN}")
        self.assertEqual(opener.timeout, 10)

    def test_get_tree_snapshot_resolves_commit_then_uses_bounded_tree_get(self):
        tree_sha = "3" * 40
        commit_payload = {"sha": HEAD_SHA, "tree": {"sha": tree_sha}}
        tree_payload = {"sha": tree_sha, "truncated": False, "tree": []}
        opener = FakeSequenceOpener([
            FakeResponse(json.dumps(commit_payload).encode("utf-8")),
            FakeResponse(json.dumps(tree_payload).encode("utf-8")),
        ])
        client = GitHubPrQueueClient(
            owner="FrancescoCognome", repo="termoose", token=TOKEN, opener=opener,
        )
        result = client.get_tree_snapshot(commit_sha=HEAD_SHA)
        self.assertEqual(result.commit_sha, HEAD_SHA)
        self.assertEqual(result.tree_sha, tree_sha)
        self.assertEqual(len(opener.requests), 2)
        self.assertEqual(
            opener.requests[0].full_url,
            f"https://api.github.com/repos/FrancescoCognome/termoose/git/commits/{HEAD_SHA}",
        )
        self.assertEqual(
            opener.requests[1].full_url,
            f"https://api.github.com/repos/FrancescoCognome/termoose/git/trees/{tree_sha}?recursive=1",
        )
        self.assertTrue(all(request.get_method() == "GET" for request in opener.requests))
        self.assertTrue(all(request.get_header("Authorization") == f"Bearer {TOKEN}"
                            for request in opener.requests))
        self.assertEqual(opener.timeouts, [10, 10])

    def test_get_tree_snapshot_rejects_commit_response_identity_mismatch(self):
        commit_payload = {"sha": "4" * 40, "tree": {"sha": "3" * 40}}
        opener = FakeSequenceOpener([FakeResponse(json.dumps(commit_payload).encode("utf-8"))])
        client = GitHubPrQueueClient(
            owner="FrancescoCognome", repo="termoose", token=TOKEN, opener=opener,
        )
        with self.assertRaisesRegex(PrQueueError, "does not identify"):
            client.get_tree_snapshot(commit_sha=HEAD_SHA)
        self.assertEqual(len(opener.requests), 1)

    def test_get_pinned_pr_supports_unauthenticated_public_rest_get(self):
        response = json.dumps(make_pr(labels=["triage"])).encode("utf-8")
        client, opener = self.make_public_client(FakeResponse(response))
        result = client.get_pinned_pr(
            number=12, repository_id=1473002773,
            expected_base_sha=BASE_SHA, expected_head_sha=HEAD_SHA,
        )
        self.assertEqual(result.number, 12)
        self.assertIsNone(opener.request.get_header("Authorization"))

    def test_get_tree_snapshot_rejects_tree_response_identity_mismatch(self):
        tree_sha = "3" * 40
        commit_payload = {"sha": HEAD_SHA, "tree": {"sha": tree_sha}}
        tree_payload = {"sha": "4" * 40, "truncated": False, "tree": []}
        opener = FakeSequenceOpener([
            FakeResponse(json.dumps(commit_payload).encode("utf-8")),
            FakeResponse(json.dumps(tree_payload).encode("utf-8")),
        ])
        client = GitHubPrQueueClient(
            owner="FrancescoCognome", repo="termoose", token=TOKEN, opener=opener,
        )
        with self.assertRaisesRegex(PrQueueError, "does not match"):
            client.get_tree_snapshot(commit_sha=HEAD_SHA)
        self.assertEqual(len(opener.requests), 2)

    def test_get_tree_snapshot_supports_unauthenticated_public_rest_get(self):
        tree_sha = "3" * 40
        commit_payload = {"sha": HEAD_SHA, "tree": {"sha": tree_sha}}
        tree_payload = {"sha": tree_sha, "truncated": False, "tree": []}
        opener = FakeSequenceOpener([
            FakeResponse(json.dumps(commit_payload).encode("utf-8")),
            FakeResponse(json.dumps(tree_payload).encode("utf-8")),
        ])
        client = GitHubPrQueueClient(
            owner="FrancescoCognome", repo="termoose", opener=opener,
        )
        result = client.get_tree_snapshot(commit_sha=HEAD_SHA)
        self.assertEqual(result.tree_sha, tree_sha)
        self.assertEqual(len(opener.requests), 2)
        self.assertTrue(all(request.get_header("Authorization") is None
                            for request in opener.requests))

    def test_legacy_graphql_queue_requires_authenticated_token(self):
        client, opener = self.make_public_client(FakeResponse(make_graphql_response()))
        with self.assertRaisesRegex(PrQueueError, "READ token"):
            client.list_ready()
        self.assertIsNone(opener.request)

    def test_marks_graphql_page_truncated_when_more_prs_exist(self):
        client, _ = self.make_client(FakeResponse(make_graphql_response(has_next=True)))
        self.assertTrue(client.list_ready().truncated)

    def test_rejects_truncated_label_connection(self):
        node = make_graphql_node()
        node["labels"]["pageInfo"]["hasNextPage"] = True
        client, _ = self.make_client(FakeResponse(make_graphql_response([node])))
        with self.assertRaisesRegex(PrQueueError, "labels are truncated"):
            client.list_ready()

    def test_rejects_graphql_errors_even_when_data_is_present(self):
        payload = json.loads(make_graphql_response())
        payload["errors"] = [{"message": "synthetic"}]
        client, _ = self.make_client(FakeResponse(json.dumps(payload).encode("utf-8")))
        with self.assertRaisesRegex(PrQueueError, "contains errors"):
            client.list_ready()

    def test_rejects_oversized_graphql_response_before_json_parse(self):
        client, _ = self.make_client(FakeResponse(b"x" * (1024 * 1024 + 1)))
        with self.assertRaisesRegex(PrQueueError, "exceeded the local size limit"):
            client.list_ready()

    def test_rejects_invalid_json_response(self):
        client, _ = self.make_client(FakeResponse(b"not-json"))
        with self.assertRaisesRegex(PrQueueError, "not valid bounded"):
            client.list_ready()

    def test_rejects_invalid_token_before_network(self):
        opener = FakeOpener(FakeResponse(b"{}"))
        with self.assertRaises(PrQueueError):
            GitHubPrQueueClient(
                owner="FrancescoCognome", repo="termoose", token="not-a-token", opener=opener,
            )
        self.assertIsNone(opener.request)


if __name__ == "__main__":
    unittest.main()
