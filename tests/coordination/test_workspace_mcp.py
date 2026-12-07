from __future__ import annotations

import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from coordination.worker.workspace_mcp import (
    WorkspaceCapability, WorkspaceMCPError, WorkspaceMCPServer, _load_config, serve_stdio,
)


class WorkspaceCapabilityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.root = self.base / "workspace"
        self.root.mkdir(mode=0o700)
        os.chmod(self.root, 0o700)
        (self.root / "src").mkdir(mode=0o700)
        (self.root / "src" / "private").mkdir(mode=0o700)
        (self.root / "src" / "main.py").write_text("print('ok')\n", encoding="utf-8")
        (self.root / "src" / "private" / "secret.py").write_text("hidden = True\n", encoding="utf-8")
        (self.root / "README.md").write_text("read only\n", encoding="utf-8")
        for path in self.root.rglob("*"):
            os.chmod(path, 0o700 if path.is_dir() else 0o600)
        self.capability = WorkspaceCapability(
            root=self.root, local_include=("src/*.py", "src/**/*.py", "README.md"),
            task_include=("src/*.py", "src/**/*.py"), denied_paths=("src/private/*.py",),
        )

    def tearDown(self) -> None:
        self.capability.close()
        self.temporary.cleanup()

    def test_reads_only_local_scope_and_lists_visible_files(self) -> None:
        self.assertEqual(self.capability.read_file("README.md")["content"], "read only\n")
        listing = self.capability.list_directory("src")
        names = {entry["name"] for entry in listing["entries"]}
        self.assertIn("main.py", names)
        self.assertNotIn("secret.py", names)
        exact = self.capability.list_directory("", limit=2)
        self.assertEqual(len(exact["entries"]), 2)
        self.assertFalse(exact["truncated"])
        limited = self.capability.list_directory("src", limit=1)
        self.assertEqual(len(limited["entries"]), 1)
        self.assertTrue(limited["truncated"])
        with self.assertRaises(WorkspaceMCPError):
            self.capability.read_file("src/private/secret.py")

    def test_write_scope_is_intersection_of_local_and_task_scope(self) -> None:
        result = self.capability.write_file("src/new.py", "value = 1\n")
        self.assertGreater(result["bytes_written"], 0)
        self.assertEqual((self.root / "src" / "new.py").read_text(encoding="utf-8"), "value = 1\n")
        with self.assertRaises(WorkspaceMCPError):
            self.capability.write_file("README.md", "changed\n")
        with self.assertRaises(WorkspaceMCPError):
            self.capability.write_file("src/private/secret.py", "changed\n")

    def test_rejects_traversal_absolute_backslash_and_git_metadata_paths(self) -> None:
        for path in ("../outside.py", "/etc/passwd", "src/../README.md", "src\\main.py", ".git/config"):
            with self.subTest(path=path), self.assertRaises(WorkspaceMCPError):
                self.capability.read_file(path)

    def test_rejects_symlink_target_and_parent(self) -> None:
        outside = self.base / "outside.py"
        outside.write_text("outside\n", encoding="utf-8")
        os.chmod(outside, 0o600)
        (self.root / "src" / "link.py").symlink_to(outside)
        (self.root / "src" / "linked-dir").symlink_to(self.base, target_is_directory=True)
        with self.assertRaises(WorkspaceMCPError):
            self.capability.read_file("src/link.py")
        with self.assertRaises(WorkspaceMCPError):
            self.capability.write_file("src/link.py", "overwrite")
        with self.assertRaises(WorkspaceMCPError):
            self.capability.read_file("src/linked-dir/outside.py")

    def test_rejects_hardlinks(self) -> None:
        os.link(self.root / "src" / "main.py", self.root / "src" / "alias.py")
        with self.assertRaises(WorkspaceMCPError):
            self.capability.read_file("src/alias.py")
        with self.assertRaises(WorkspaceMCPError):
            self.capability.write_file("src/new.py", "new")

    def test_enforces_per_file_total_byte_and_file_count_limits(self) -> None:
        small = WorkspaceCapability(
            root=self.root, local_include=("src/*.py", "src/**/*.py", "README.md"),
            task_include=("src/*.py", "src/**/*.py"), max_file_bytes=64,
            max_files=3, max_total_bytes=64,
        )
        try:
            with self.assertRaises(WorkspaceMCPError):
                small.write_file("src/large.py", "x" * 65)
            with self.assertRaises(WorkspaceMCPError):
                small.write_file("src/extra.py", "x")
        finally:
            small.close()

    def test_temporary_name_collision_does_not_delete_existing_workspace_file(self) -> None:
        collision = ".tab-mcp-tmp-" + (b"x" * 8).hex()
        target = self.root / "src" / collision
        target.write_text("preserve me", encoding="utf-8")
        os.chmod(target, 0o600)
        with patch("coordination.worker.workspace_mcp.os.urandom", return_value=b"x" * 8):
            with self.assertRaises(WorkspaceMCPError):
                self.capability.write_file("src/new.py", "new")
        self.assertEqual(target.read_text(encoding="utf-8"), "preserve me")

    def test_create_directory_and_delete_file_stay_in_scope(self) -> None:
        broad = WorkspaceCapability(root=self.root, local_include=("src/**",), task_include=("src/**",))
        try:
            self.assertTrue(broad.create_directory("src/generated")["created"])
            broad.write_file("src/generated/new.py", "pass\n")
            self.assertTrue(broad.delete_file("src/generated/new.py")["deleted"])
            self.assertFalse((self.root / "src" / "generated" / "new.py").exists())
        finally:
            broad.close()

    def test_rejects_reserved_internal_paths_and_excessive_depth(self) -> None:
        with self.assertRaises(WorkspaceMCPError):
            self.capability.read_file(".tab-mcp-internal")
        deep_path = "/".join(["src"] + ["nested"] * 64 + ["file.py"])
        with self.assertRaises(WorkspaceMCPError):
            self.capability.read_file(deep_path)

    def test_stdio_protocol_emits_jsonrpc_responses_and_suppresses_notifications(self) -> None:
        messages = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        ]
        payload = b"".join(json.dumps(message).encode("utf-8") + b"\n" for message in messages)

        class Input:
            buffer = io.BytesIO(payload)

        output = io.StringIO()
        with patch("coordination.worker.workspace_mcp.sys.stdin", Input()), \
             patch("coordination.worker.workspace_mcp.sys.stdout", output):
            self.assertEqual(serve_stdio(WorkspaceMCPServer(self.capability)), 0)
        responses = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual([item["id"] for item in responses], [1, 2])
        self.assertEqual(len(responses[1]["result"]["tools"]), 5)

    def test_rejects_workspace_root_symlink_and_non_private_root(self) -> None:
        alias = self.base / "workspace-link"
        alias.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(WorkspaceMCPError):
            WorkspaceCapability(root=alias, local_include=("**",), task_include=("**",))
        public = self.base / "public"
        public.mkdir(mode=0o755)
        os.chmod(public, 0o755)
        with self.assertRaises(WorkspaceMCPError):
            WorkspaceCapability(root=public, local_include=("**",), task_include=("**",))

    def test_mcp_initialize_tools_and_tool_call(self) -> None:
        server = WorkspaceMCPServer(self.capability)
        initialized = server.handle({
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2024-11-05"},
        })
        self.assertEqual(initialized["result"]["protocolVersion"], "2024-11-05")
        current = server.handle({
            "jsonrpc": "2.0", "id": 4, "method": "initialize",
            "params": {"protocolVersion": "2025-03-26"},
        })
        self.assertEqual(current["result"]["protocolVersion"], "2025-03-26")
        discovery = server.handle({"jsonrpc": "2.0", "id": 5, "method": "server/discover"})
        self.assertEqual(discovery["error"]["code"], -32601)
        tools = server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = {tool["name"] for tool in tools["result"]["tools"]}
        self.assertEqual(names, {"list_directory", "read_file", "write_file", "create_directory", "delete_file"})
        called = server.handle({
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {"name": "write_file", "arguments": {"path": "src/mcp.py", "content": "mcp = True\n"}},
        })
        self.assertNotIn("error", called)
        self.assertTrue((self.root / "src" / "mcp.py").exists())

    def test_tools_call_notification_cannot_mutate_workspace(self) -> None:
        server = WorkspaceMCPServer(self.capability)
        response = server.handle({
            "jsonrpc": "2.0", "method": "tools/call",
            "params": {"name": "write_file", "arguments": {"path": "src/nope.py", "content": "x"}},
        })
        self.assertIsNone(response)
        self.assertFalse((self.root / "src" / "nope.py").exists())
        progress = server.handle({
            "jsonrpc": "2.0", "method": "notifications/progress",
            "params": {"progress": 1, "total": 2},
        })
        self.assertIsNone(progress)

    def test_unknown_tool_fails_as_tool_error(self) -> None:
        server = WorkspaceMCPServer(self.capability)
        response = server.handle({
            "jsonrpc": "2.0", "id": 7, "method": "tools/call",
            "params": {"name": "shell", "arguments": {"command": "id"}},
        })
        self.assertTrue(response["result"]["isError"])

    def test_initialize_rejects_unhashable_protocol_version_without_crashing(self) -> None:
        server = WorkspaceMCPServer(self.capability)
        for version in ([], {}, 7, None):
            with self.subTest(version=version):
                response = server.handle({
                    "jsonrpc": "2.0", "id": 8, "method": "initialize",
                    "params": {"protocolVersion": version},
                })
                self.assertEqual(response["result"]["protocolVersion"], "2025-03-26")

    def test_tool_call_rejects_undeclared_argument_fields(self) -> None:
        server = WorkspaceMCPServer(self.capability)
        response = server.handle({
            "jsonrpc": "2.0", "id": 9, "method": "tools/call",
            "params": {
                "name": "write_file",
                "arguments": {"path": "src/ignored.py", "content": "x", "extra": True},
            },
        })
        self.assertTrue(response["result"]["isError"])
        self.assertFalse((self.root / "src" / "ignored.py").exists())

    def test_config_loader_requires_private_config_outside_workspace(self) -> None:
        config = self.base / "mcp.json"
        config.write_text(json.dumps({
            "workspace_root": str(self.root), "local_include": ["src/*.py"],
            "task_include": ["src/*.py"], "denied_paths": [],
        }), encoding="utf-8")
        os.chmod(config, 0o600)
        capability = _load_config(config)
        try:
            self.assertEqual(capability.read_file("src/main.py")["content"], "print('ok')\n")
        finally:
            capability.close()
        inside = self.root / "mcp.json"
        inside.write_text(config.read_text(encoding="utf-8"), encoding="utf-8")
        os.chmod(inside, 0o600)
        with self.assertRaises(WorkspaceMCPError):
            _load_config(inside)

    def test_config_loader_rejects_duplicate_keys_and_invalid_patterns(self) -> None:
        duplicate = self.base / "duplicate.json"
        duplicate.write_text(
            '{"workspace_root":"%s","local_include":["src/*.py"],'
            '"task_include":["src/*.py"],"task_include":["**"]}' % self.root,
            encoding="utf-8",
        )
        os.chmod(duplicate, 0o600)
        with self.assertRaises(WorkspaceMCPError):
            _load_config(duplicate)
        invalid = self.base / "invalid.json"
        invalid.write_text(json.dumps({
            "workspace_root": str(self.root), "local_include": ["../**"],
            "task_include": ["src/*.py"],
        }), encoding="utf-8")
        os.chmod(invalid, 0o600)
        with self.assertRaises(WorkspaceMCPError):
            _load_config(invalid)


if __name__ == "__main__":
    unittest.main()
