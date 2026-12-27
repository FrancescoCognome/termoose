from __future__ import annotations

import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from coordination.worker.workspace_mcp import (
    TOOLS,
    Workspace,
    WorkspaceToolError,
    _tool_call,
    main,
)


class WorkspaceMcpTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name) / "workspace"
        self.root.mkdir(mode=0o700)
        os.chmod(self.root, 0o700)
        (self.root / "docs").mkdir(mode=0o700)
        (self.root / "src").mkdir(mode=0o700)
        (self.root / "docs" / "readme.md").write_text("original", encoding="utf-8")
        (self.root / "src" / "main.py").write_text("print('no')", encoding="utf-8")
        os.chmod(self.root / "docs", 0o700)
        os.chmod(self.root / "src", 0o700)
        self.workspace = Workspace(
            str(self.root),
            ("docs/**",),
            ("docs/**",),
            (),
        )

    def tearDown(self):
        self.workspace.close()
        self.temporary.cleanup()

    def test_only_workspace_scope_is_listed_and_readable(self):
        self.assertEqual(self.workspace.list_files(""), "docs/")
        self.assertEqual(self.workspace.list_files("docs"), "readme.md")
        self.assertEqual(self.workspace.read_file("docs/readme.md"), "original")
        with self.assertRaisesRegex(WorkspaceToolError, "outside the task workspace scope"):
            self.workspace.read_file("src/main.py")

    def test_write_and_delete_are_limited_to_allowed_regular_files(self):
        self.assertEqual(self.workspace.write_file("docs/readme.md", "updated"), "written")
        self.assertEqual(self.workspace.read_file("docs/readme.md"), "updated")
        self.assertEqual(self.workspace.write_file("docs/new.md", "new"), "written")
        self.assertEqual(self.workspace.delete_file("docs/new.md"), "deleted")
        with self.assertRaisesRegex(WorkspaceToolError, "outside the task workspace scope"):
            self.workspace.write_file("src/new.py", "no")

    def test_directory_creation_respects_task_scope(self):
        self.assertEqual(self.workspace.create_directory("docs/new"), "created")
        self.assertEqual(self.workspace.create_directory("docs/new"), "already-exists")
        with self.assertRaisesRegex(WorkspaceToolError, "outside the task workspace scope"):
            self.workspace.create_directory("src/new")

    def test_rejects_traversal_absolute_paths_and_git_metadata(self):
        for path in ("../outside", "/tmp/file", "docs/../src/main.py", ".git/config"):
            with self.subTest(path=path):
                with self.assertRaises(WorkspaceToolError):
                    self.workspace.read_file(path)

    def test_rejects_sensitive_looking_paths(self):
        for path in ("docs/.env", "docs/token.pem", "docs/private.key", "docs/.netrc"):
            with self.subTest(path=path):
                with self.assertRaises(WorkspaceToolError):
                    self.workspace.read_file(path)

    def test_symlink_cannot_escape_workspace(self):
        outside = Path(self.temporary.name) / "outside.txt"
        outside.write_text("outside", encoding="utf-8")
        (self.root / "docs" / "link.txt").symlink_to(outside)
        self.assertEqual(self.workspace.list_files("docs"), "readme.md")
        with self.assertRaises(WorkspaceToolError):
            self.workspace.read_file("docs/link.txt")

    def test_denied_patterns_apply_to_files_and_directory_subtrees(self):
        workspace = Workspace(
            str(self.root), ("docs/**",), ("docs/**",), ("docs/private/**",)
        )
        try:
            (self.root / "docs" / "private").mkdir(mode=0o700)
            (self.root / "docs" / "private" / "notes.md").write_text("secret", encoding="utf-8")
            self.assertEqual(workspace.list_files("docs"), "readme.md")
            with self.assertRaises(WorkspaceToolError):
                workspace.read_file("docs/private/notes.md")
        finally:
            workspace.close()



    def test_exact_denied_directory_blocks_descendant_file_operations(self):
        private_dir = self.root / "docs" / "private"
        private_dir.mkdir(mode=0o700)
        (private_dir / "notes.md").write_text("private", encoding="utf-8")
        workspace = Workspace(
            str(self.root), ("docs/**",), ("docs/**",), ("docs/private",)
        )
        try:
            self.assertEqual(workspace.list_files("docs"), "readme.md")
            with self.assertRaises(WorkspaceToolError):
                workspace.read_file("docs/private/notes.md")
            with self.assertRaises(WorkspaceToolError):
                workspace.write_file("docs/private/new.md", "blocked")
        finally:
            workspace.close()





    def test_directory_listing_does_not_reveal_out_of_pattern_subtrees(self):
        nested = self.root / "docs" / "sub"
        nested.mkdir(mode=0o700)
        (nested / "nested.md").write_text("not in one-level glob", encoding="utf-8")
        workspace = Workspace(
            str(self.root), ("docs/*.md",), ("docs/*.md",), ()
        )
        try:
            self.assertEqual(workspace.list_files(""), "docs/")
            self.assertEqual(workspace.list_files("docs"), "readme.md")
            with self.assertRaises(WorkspaceToolError):
                workspace.list_files("docs/sub")
            with self.assertRaises(WorkspaceToolError):
                workspace.read_file("docs/sub/nested.md")
        finally:
            workspace.close()

    def test_changed_file_and_created_directory_limits_are_enforced(self):
        workspace = Workspace(
            str(self.root), ("docs/**",), ("docs/**",), (),
            max_changed_files=1, max_created_directories=1,
        )
        try:
            self.assertEqual(workspace.write_file("docs/new.md", "one"), "written")
            self.assertEqual(workspace.write_file("docs/new.md", "two"), "written")
            with self.assertRaisesRegex(WorkspaceToolError, "maximum changed-file count"):
                workspace.write_file("docs/second.md", "blocked")
            self.assertEqual(workspace.create_directory("docs/one"), "created")
            with self.assertRaisesRegex(WorkspaceToolError, "maximum created-directory count"):
                workspace.create_directory("docs/two")
        finally:
            workspace.close()

    def test_mcp_surface_contains_only_workspace_file_tools(self):
        names = {tool["name"] for tool in TOOLS}
        self.assertEqual(
            names,
            {"list_files", "read_file", "write_file", "create_directory", "delete_file"},
        )
        self.assertNotIn("execute", names)
        self.assertNotIn("shell", names)
        self.assertNotIn("network", names)



    def test_stdio_mcp_handshake_and_tool_call_are_json_rpc_only(self):
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2024-11-05"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "read_file", "arguments": {"path": "docs/readme.md"}}},
        ]
        input_stream = io.BytesIO(
            b"".join(json.dumps(item).encode("utf-8") + b"\n" for item in requests)
        )
        output_stream = io.StringIO()
        with patch.dict(os.environ, {"KAI_ROUTER_KEY": "x" * 40}, clear=False):
            with (
                patch("sys.stdin", SimpleNamespace(buffer=input_stream)),
                patch("sys.stdout", output_stream),
            ):
                result = main([
                    "--root", str(self.root),
                    "--policy-include-json", '["docs/**"]',
                    "--task-include-json", '["docs/**"]',
                    "--denied-json", "[]",
                ])
            self.assertEqual(result, 0)
            self.assertNotIn("KAI_ROUTER_KEY", os.environ)
        messages = [json.loads(line) for line in output_stream.getvalue().splitlines()]
        self.assertEqual([item["id"] for item in messages], [1, 2, 3])
        self.assertEqual(messages[0]["result"]["protocolVersion"], "2024-11-05")
        self.assertEqual(
            {tool["name"] for tool in messages[1]["result"]["tools"]},
            {"list_files", "read_file", "write_file", "create_directory", "delete_file"},
        )
        self.assertEqual(messages[2]["result"]["content"][0]["text"], "original")

    def test_tool_dispatch_uses_fixed_workspace_instance(self):
        self.assertEqual(
            _tool_call(self.workspace, "read_file", {"path": "docs/readme.md"}),
            "original",
        )
        with self.assertRaisesRegex(WorkspaceToolError, "unknown workspace tool"):
            _tool_call(self.workspace, "run_command", {"command": "id"})


if __name__ == "__main__":
    unittest.main()
