"""Deterministic, offline regression fixtures for the frozen router baseline.

These tests load the archived source; they do not start HTTP servers, launch
models, contact Groq, or access Termux. The 2026-11-26 live-source capture was
shown to normalize to this exact archived source hash after removing three
duplicate insertions and reversing audit redaction.
"""
from __future__ import annotations

import gzip
import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "archive/recovered-2026-11-22/router-last-tested.py.gz"
EXPECTED_SOURCE_SHA256 = (
    "ee2d868295fad35465548b08d233fd825e3081678cc2eeee48bbdc6028176b41"
)


class RouterBaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        source_bytes = gzip.decompress(ARCHIVE.read_bytes())
        cls.source_sha256 = hashlib.sha256(source_bytes).hexdigest()
        if cls.source_sha256 != EXPECTED_SOURCE_SHA256:
            raise AssertionError("Frozen router source hash does not match its provenance record")

        cls.temp_dir = tempfile.TemporaryDirectory(prefix="termoose-router-tests-")
        source_path = Path(cls.temp_dir.name) / "router_baseline.py"
        source_path.write_bytes(source_bytes)

        # Never let importing the archived module read a real user secret.
        cls.saved_env = {
            key: os.environ.get(key)
            for key in ("GROQ_API_KEY", "KAI_SECRETS", "KAI_CLOUD")
        }
        os.environ.pop("GROQ_API_KEY", None)
        os.environ["KAI_SECRETS"] = str(Path(cls.temp_dir.name) / "no-secrets-here")
        os.environ["KAI_CLOUD"] = "0"

        spec = importlib.util.spec_from_file_location("termoose_router_baseline", source_path)
        if spec is None or spec.loader is None:
            raise AssertionError("Could not load frozen router source")
        cls.router = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = cls.router
        spec.loader.exec_module(cls.router)

        for key, value in cls.saved_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp_dir.cleanup()
        sys.modules.pop("termoose_router_baseline", None)

    def test_frozen_source_hash(self) -> None:
        self.assertEqual(self.source_sha256, EXPECTED_SOURCE_SHA256)

    def test_coding_tool_diet_keeps_only_declared_tools(self) -> None:
        body = {
            "tools": [
                {"function": {"name": "developer__shell"}},
                {"function": {"name": "developer__text_editor"}},
                {"function": {"name": "unexpected__tool"}},
            ],
            "messages": [{"role": "user", "content": "inspect a file"}],
        }
        self.router.apply_diet("coding", body)
        self.assertEqual(
            [item["function"]["name"] for item in body["tools"]],
            ["developer__shell", "developer__text_editor"],
        )

    def test_agenda_intent_narrows_coding_tools_to_shell(self) -> None:
        body = {
            "tools": [
                {"function": {"name": "developer__shell"}},
                {"function": {"name": "developer__text_editor"}},
            ],
            "messages": [{"role": "user", "content": "create a task"}],
        }
        self.router.apply_diet("coding", body, intent="agenda")
        self.assertEqual(
            [item["function"]["name"] for item in body["tools"]],
            ["developer__shell"],
        )

    def test_cloud_tool_allowlist_contains_only_delegation_tools(self) -> None:
        self.assertEqual(
            self.router.CLOUD_DIET["keep_tools"],
            ["dynamic_task__create_task", "subagent__execute_task"],
        )

    def test_danger_patterns_match_documented_examples(self) -> None:
        dangerous = [
            'rm -rf /tmp/example',
            'mkfs.ext4 /dev/block/example',
            'dd if=/dev/zero of=/dev/sda',
            '> /dev/sda',
            'chmod -R 777 /tmp/example',
            ':(){ :|:& };:',
            'shutdown now',
            'reboot',
        ]
        for command in dangerous:
            with self.subTest(command=command):
                self.assertIsNotNone(self.router.DANGER.search(command))

    def test_safe_read_command_is_not_flagged(self) -> None:
        self.assertIsNone(self.router.DANGER.search("ls -la"))

    def test_agenda_wrapper_forces_json_and_removes_tools(self) -> None:
        body = {
            "messages": [{"role": "user", "content": "tomorrow at 10"}],
            "tools": [{"function": {"name": "developer__shell"}}],
            "tool_choice": "auto",
            "max_tokens": 100,
        }
        self.router.wrap_agenda(body, "tomorrow at 10", self.router.ROUTES["agenda"])
        self.assertNotIn("tools", body)
        self.assertNotIn("tool_choice", body)
        self.assertEqual(body["response_format"], {"type": "json_object"})
        self.assertEqual(body["temperature"], 0)
        self.assertGreaterEqual(body["max_tokens"], 1500)

    def test_last_user_text_handles_text_content_parts(self) -> None:
        messages = [
            {"role": "user", "content": "older"},
            {
                "role": "user",
                "content": [{"type": "text", "text": "latest"}, {"type": "image"}],
            },
        ]
        self.assertEqual(self.router.last_user_text(messages), "latest ")

    def test_sse_summary_accumulates_text_reasoning_tools_and_finish_reason(self) -> None:
        acc = {"c": "", "t": "", "r": 0, "f": None}
        event = {
            "choices": [{
                "delta": {
                    "content": "answer",
                    "reasoning_content": "thought",
                    "tool_calls": [{"function": {"name": "lookup", "arguments": "{}"}}],
                },
                "finish_reason": "tool_calls",
            }]
        }
        self.router.summarize_sse(acc, b"data: " + json.dumps(event).encode())
        self.assertEqual(acc["c"], "answer")
        self.assertEqual(acc["r"], len("thought"))
        self.assertIn("lookup", acc["t"])
        self.assertEqual(acc["f"], "tool_calls")


if __name__ == "__main__":
    unittest.main()
