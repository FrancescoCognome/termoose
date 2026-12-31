"""Offline tests for maintained router policy primitives."""
from __future__ import annotations

import unittest

from apps.router.policy import (
    apply_tool_policy,
    dangerous_reasons,
    filter_tool_definitions,
    inspect_tool_calls,
)


def tool(name: str) -> dict:
    return {"type": "function", "function": {"name": name, "parameters": {"type": "object"}}}


class ToolDietTests(unittest.TestCase):
    def test_allowlist_keeps_only_explicitly_allowed_tools(self) -> None:
        source = [tool("developer__shell"), tool("developer__text_editor"), tool("other__tool")]
        result = filter_tool_definitions(source, {"developer__shell", "developer__text_editor"})
        self.assertEqual([x["function"]["name"] for x in result.tools],
                         ["developer__shell", "developer__text_editor"])
        self.assertEqual(result.removed_names, ("other__tool",))

    def test_no_allowlist_match_fails_closed(self) -> None:
        body = {"tools": [tool("unexpected__tool")], "tool_choice": "auto"}
        result = apply_tool_policy(body, {"developer__shell"})
        self.assertEqual(result.tools, [])
        self.assertEqual(body["tools"], [])
        self.assertEqual(body["tool_choice"], "none")

    def test_agenda_intent_intersection_can_be_empty(self) -> None:
        body = {"tools": [tool("developer__text_editor")], "tool_choice": "auto"}
        apply_tool_policy(
            body,
            {"developer__shell", "developer__text_editor"},
            intent_allowed_names={"developer__shell"},
        )
        self.assertEqual(body["tools"], [])
        self.assertEqual(body["tool_choice"], "none")

    def test_malformed_tool_definitions_are_removed(self) -> None:
        result = filter_tool_definitions([None, {}, {"function": {"name": ""}}, tool("ok")], {"ok"})
        self.assertEqual([x["function"]["name"] for x in result.tools], ["ok"])
        self.assertEqual(len(result.removed_names), 3)

    def test_named_tool_choice_removed_by_policy_is_disabled(self) -> None:
        body = {
            "tools": [tool("developer__shell")],
            "tool_choice": {"type": "function", "function": {"name": "other__tool"}},
        }
        apply_tool_policy(body, {"developer__shell"})
        self.assertEqual(body["tool_choice"], "none")


class DestructiveCommandTests(unittest.TestCase):
    def test_documented_destructive_families_are_detected(self) -> None:
        examples = [
            ("rm -rf /tmp/example", "recursive_or_force_remove"),
            ("sudo rm --recursive /home/user", "recursive_or_force_remove"),
            ("mkfs.ext4 /dev/block/example", "filesystem_format"),
            ("dd if=/dev/zero of=/dev/sda", "raw_disk_write"),
            ("> /dev/sda", "device_redirection"),
            ("chmod -R 777 /tmp/example", "recursive_permissive_chmod"),
            (":(){ :|:& };:", "fork_bomb"),
            ("shutdown now", "shutdown"),
            ("reboot", "reboot"),
        ]
        for command, expected in examples:
            with self.subTest(command=command):
                self.assertIn(expected, dangerous_reasons(command))

    def test_safe_read_commands_are_not_flagged(self) -> None:
        for command in ("ls -la", "cat README.md", "wc -l file.txt", "git status --short"):
            with self.subTest(command=command):
                self.assertEqual(dangerous_reasons(command), ())

    def test_tool_call_arguments_are_inspected(self) -> None:
        calls = [
            {"id": "1", "function": {"name": "developer__shell", "arguments": '{"command":"rm -rf /tmp/x"}'}},
            {"id": "2", "function": {"name": "developer__shell", "arguments": '{"command":"ls -la"}'}},
        ]
        findings = inspect_tool_calls(calls)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].index, 0)
        self.assertIn("recursive_or_force_remove", findings[0].reasons)

    def test_json_escaped_tool_arguments_are_inspected_after_decoding(self) -> None:
        calls = [
            {
                "id": "escaped-dangerous",
                "function": {
                    "name": "developer__shell",
                    "arguments": r'{"command":"r\u006d\u0020-rf\u0020/tmp/x"}',
                },
            },
            {
                "id": "escaped-safe",
                "function": {
                    "name": "developer__shell",
                    "arguments": r'{"command":"ls\u0020-la"}',
                },
            },
        ]
        findings = inspect_tool_calls(calls)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].index, 0)
        self.assertIn("recursive_or_force_remove", findings[0].reasons)

    def test_deeply_nested_json_arguments_are_inspected_iteratively(self) -> None:
        arguments = (
            "[" * 3000
            + r'{"command":"r\u006d\u0020-rf\u0020/tmp/deep"}'
            + "]" * 3000
        )
        findings = inspect_tool_calls([{
            "function": {"name": "developer__shell", "arguments": arguments},
        }])
        self.assertEqual(len(findings), 1)
        self.assertIn("recursive_or_force_remove", findings[0].reasons)

    def test_json_parser_recursion_limit_fails_closed(self) -> None:
        from apps.router.policy import ToolArgumentInspectionError

        arguments = (
            "[" * 10000
            + r'"r\u006d\u0020-rf\u0020/tmp/deep"'
            + "]" * 10000
        )
        with self.assertRaises(ToolArgumentInspectionError):
            inspect_tool_calls([{
                "function": {"name": "developer__shell", "arguments": arguments},
            }])


if __name__ == "__main__":
    unittest.main()
