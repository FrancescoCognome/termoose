"""Minimal stdio MCP server exposing only bounded operations in one TAB workspace.

This is an application-level capability boundary, not an OS sandbox. The
process retains the Termux UID; the server itself exposes no shell or network
tools and rejects paths outside the immutable workspace root and path policy.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
from pathlib import Path
import stat
import sys
import uuid
from typing import Any

MAX_MESSAGE_BYTES = 1024 * 1024
MAX_READ_BYTES = 64 * 1024
MAX_WRITE_BYTES = 256 * 1024
MAX_LIST_ENTRIES = 200
PROTOCOL_VERSIONS = {"2024-11-05", "2025-03-26", "2025-06-18"}
SENSITIVE_NAMES = {".netrc", ".npmrc", ".pypirc", ".ssh", "id_rsa", "id_ed25519"}


class WorkspaceToolError(ValueError):
    """A workspace operation violated its fixed local capability policy."""


def _safe_patterns(value: Any, name: str, *, allow_empty: bool = False) -> tuple[str, ...]:
    if (not isinstance(value, list) or (not value and not allow_empty) or len(value) > 100):
        raise WorkspaceToolError(f"{name} must be a {'list' if allow_empty else 'non-empty list'} of at most 100 patterns")
    result: list[str] = []
    for pattern in value:
        if (not isinstance(pattern, str) or not pattern or len(pattern) > 240
                or pattern.startswith(("/", "-", "\\")) or "\\" in pattern
                or any(ord(char) < 32 or ord(char) == 127 for char in pattern)
                or any(part in {"", ".", ".."} for part in pattern.split("/"))):
            raise WorkspaceToolError(f"{name} contains an unsafe path pattern")
        result.append(pattern)
    return tuple(result)


def _pattern_allows_directory(pattern: str, parts: tuple[str, ...]) -> bool:
    """Return whether a directory can contain a file matched by this glob."""
    segments = pattern.split("/")
    states = {0}
    for part in parts:
        next_states: set[int] = set()
        for index in states:
            if index >= len(segments):
                continue
            segment = segments[index]
            if segment == "**":
                next_states.add(index)
                next_states.add(index + 1)
            elif fnmatch.fnmatchcase(part, segment):
                next_states.add(index + 1)
        states = next_states
        if not states:
            return False
    # A directory is useful only when at least one pattern segment remains
    # for a descendant file; an exact directory-name match is not enough.
    return any(index < len(segments) for index in states)


def _sensitive(parts: tuple[str, ...]) -> bool:
    for part in parts:
        lower = part.lower()
        if (lower in SENSITIVE_NAMES or lower.startswith(".env")
                or lower.endswith((".pem", ".key", ".p12", ".pfx"))):
            return True
    return False


def _relative_parts(value: Any) -> tuple[str, ...]:
    if value == "":
        return ()
    if (not isinstance(value, str) or len(value) > 4096
            or value.startswith("/") or "\\" in value or "\x00" in value
            or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        raise WorkspaceToolError("path must be a safe workspace-relative path")
    parts = tuple(value.split("/"))
    if any(part in {"", ".", "..", ".git"} for part in parts):
        raise WorkspaceToolError("path traversal and Git metadata are not available")
    if _sensitive(parts):
        raise WorkspaceToolError("sensitive-looking paths are not available to the workspace tool")
    return parts


def _matches(path: str, patterns: tuple[str, ...]) -> bool:
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)


class Workspace:
    def __init__(self, root: str, policy_include: tuple[str, ...],
                 task_include: tuple[str, ...], denied: tuple[str, ...],
                 max_changed_files: int = 50, max_created_directories: int = 100):
        if type(max_changed_files) is not int or not 1 <= max_changed_files <= 500:
            raise WorkspaceToolError("max_changed_files must be an integer in 1..500")
        if type(max_created_directories) is not int or not 1 <= max_created_directories <= 500:
            raise WorkspaceToolError("max_created_directories must be an integer in 1..500")
        candidate = Path(root)
        try:
            info = candidate.lstat()
            if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
                    or not hasattr(os, "getuid") or info.st_uid != os.getuid()
                    or info.st_mode & 0o077):
                raise WorkspaceToolError("workspace root must be a private user-owned real directory")
            self.root = candidate.resolve(strict=True)
            self.root_fd = os.open(
                self.root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
                | getattr(os, "O_NOFOLLOW", 0),
            )
        except OSError as exc:
            raise WorkspaceToolError("workspace root is unavailable") from exc
        self.policy_include = policy_include
        self.task_include = task_include
        self.denied = denied
        self.max_changed_files = max_changed_files
        self.max_created_directories = max_created_directories
        self.changed_paths: set[str] = set()
        self.created_directories: set[str] = set()

    def close(self) -> None:
        try:
            os.close(self.root_fd)
        except OSError:
            pass

    def _file_allowed(self, parts: tuple[str, ...]) -> bool:
        path = "/".join(parts)
        return (bool(parts) and _matches(path, self.policy_include)
                and _matches(path, self.task_include)
                and not _matches(path, self.denied))

    def _directory_allowed(self, parts: tuple[str, ...]) -> bool:
        if not parts:
            return True
        path = "/".join(parts)
        if (_matches(path, self.denied)
                or _matches(path + "/__tab_scope_probe__", self.denied)):
            return False
        for patterns in (self.policy_include, self.task_include):
            if not any(_pattern_allows_directory(pattern, parts) for pattern in patterns):
                return False
        return True

    def _parent_fd(self, parts: tuple[str, ...]) -> int:
        current = os.dup(self.root_fd)
        try:
            prefix: tuple[str, ...] = ()
            for part in parts:
                prefix = (*prefix, part)
                if not self._directory_allowed(prefix):
                    raise WorkspaceToolError("parent directory is outside the task workspace scope")
                next_fd = os.open(
                    part, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
                    | getattr(os, "O_NOFOLLOW", 0), dir_fd=current,
                )
                os.close(current)
                current = next_fd
            return current
        except WorkspaceToolError:
            os.close(current)
            raise
        except OSError as exc:
            os.close(current)
            raise WorkspaceToolError("parent directory is missing or is not a real directory") from exc

    def list_files(self, path: str = "", max_entries: int = 100) -> str:
        parts = _relative_parts(path)
        if not self._directory_allowed(parts):
            raise WorkspaceToolError("directory is outside the task workspace scope")
        fd = self._parent_fd(parts)
        try:
            names = sorted(os.listdir(fd))
            visible: list[str] = []
            for name in names:
                try:
                    child = _relative_parts("/".join((*parts, name)))
                    info = os.stat(name, dir_fd=fd, follow_symlinks=False)
                except (OSError, WorkspaceToolError):
                    continue
                if stat.S_ISDIR(info.st_mode) and self._directory_allowed(child):
                    visible.append(name + "/")
                elif stat.S_ISREG(info.st_mode) and self._file_allowed(child):
                    visible.append(name)
                if len(visible) >= max_entries:
                    break
            return "\n".join(visible) if visible else "(empty)"
        finally:
            os.close(fd)

    def read_file(self, path: str) -> str:
        parts = _relative_parts(path)
        if not self._file_allowed(parts):
            raise WorkspaceToolError("file is outside the task workspace scope")
        parent = self._parent_fd(parts[:-1])
        try:
            fd = os.open(parts[-1], os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0), dir_fd=parent)
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_READ_BYTES:
                    raise WorkspaceToolError("file is not regular or exceeds the 64 KiB read limit")
                chunks = bytearray()
                while len(chunks) <= MAX_READ_BYTES:
                    chunk = os.read(fd, min(8192, MAX_READ_BYTES + 1 - len(chunks)))
                    if not chunk:
                        break
                    chunks.extend(chunk)
                if len(chunks) > MAX_READ_BYTES:
                    raise WorkspaceToolError("file exceeds the 64 KiB read limit")
                try:
                    return bytes(chunks).decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise WorkspaceToolError("only UTF-8 text files can be read") from exc
            finally:
                os.close(fd)
        except OSError as exc:
            raise WorkspaceToolError("file could not be opened safely") from exc
        finally:
            os.close(parent)

    def write_file(self, path: str, content: str) -> str:
        parts = _relative_parts(path)
        if not self._file_allowed(parts):
            raise WorkspaceToolError("file is outside the task workspace scope")
        relative = "/".join(parts)
        if (relative not in self.changed_paths
                and len(self.changed_paths) >= self.max_changed_files):
            raise WorkspaceToolError("maximum changed-file count reached")
        if not isinstance(content, str) or len(content.encode("utf-8")) > MAX_WRITE_BYTES:
            raise WorkspaceToolError("file content exceeds the 256 KiB write limit")
        parent = self._parent_fd(parts[:-1])
        temporary = ".tab-write-" + uuid.uuid4().hex
        try:
            try:
                existing = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
            except FileNotFoundError:
                existing = None
            if existing is not None and not stat.S_ISREG(existing.st_mode):
                raise WorkspaceToolError("only regular files can be replaced")
            fd = os.open(
                temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                | getattr(os, "O_NOFOLLOW", 0), 0o600, dir_fd=parent,
            )
            try:
                payload = content.encode("utf-8")
                offset = 0
                while offset < len(payload):
                    written = os.write(fd, payload[offset:])
                    if written <= 0:
                        raise WorkspaceToolError("short write while updating workspace file")
                    offset += written
                os.fsync(fd)
            finally:
                os.close(fd)
            os.replace(temporary, parts[-1], src_dir_fd=parent, dst_dir_fd=parent)
            self.changed_paths.add(relative)
            return "written"
        except OSError as exc:
            raise WorkspaceToolError("file could not be written safely") from exc
        finally:
            try:
                os.unlink(temporary, dir_fd=parent)
            except OSError:
                pass
            os.close(parent)

    def create_directory(self, path: str) -> str:
        parts = _relative_parts(path)
        if not parts or not self._directory_allowed(parts):
            raise WorkspaceToolError("directory is outside the task workspace scope")
        relative = "/".join(parts)
        if (relative not in self.created_directories
                and len(self.created_directories) >= self.max_created_directories):
            raise WorkspaceToolError("maximum created-directory count reached")
        parent = self._parent_fd(parts[:-1])
        try:
            os.mkdir(parts[-1], 0o700, dir_fd=parent)
            self.created_directories.add(relative)
            return "created"
        except FileExistsError:
            info = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
            if stat.S_ISDIR(info.st_mode):
                return "already-exists"
            raise WorkspaceToolError("target exists and is not a real directory")
        except OSError as exc:
            raise WorkspaceToolError("directory could not be created safely") from exc
        finally:
            os.close(parent)

    def delete_file(self, path: str) -> str:
        parts = _relative_parts(path)
        if not self._file_allowed(parts):
            raise WorkspaceToolError("file is outside the task workspace scope")
        relative = "/".join(parts)
        if (relative not in self.changed_paths
                and len(self.changed_paths) >= self.max_changed_files):
            raise WorkspaceToolError("maximum changed-file count reached")
        parent = self._parent_fd(parts[:-1])
        try:
            info = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode):
                raise WorkspaceToolError("only regular files can be deleted")
            os.unlink(parts[-1], dir_fd=parent)
            self.changed_paths.add(relative)
            return "deleted"
        except OSError as exc:
            raise WorkspaceToolError("file could not be deleted safely") from exc
        finally:
            os.close(parent)


TOOLS = [
    {
        "name": "list_files",
        "description": "List files and directories visible under the prepared TAB workspace. Directories are listed one level at a time.",
        "inputSchema": {"type": "object", "properties": {
            "path": {"type": "string", "description": "Workspace-relative directory; empty string is the root."},
            "max_entries": {"type": "integer", "minimum": 1, "maximum": MAX_LIST_ENTRIES},
        }, "additionalProperties": False},
    },
    {
        "name": "read_file",
        "description": "Read a UTF-8 text file within the task and local policy include scopes; maximum 64 KiB.",
        "inputSchema": {"type": "object", "properties": {
            "path": {"type": "string"},
        }, "required": ["path"], "additionalProperties": False},
    },
    {
        "name": "write_file",
        "description": "Create or replace a UTF-8 text file within the task and local policy include scopes; maximum 256 KiB.",
        "inputSchema": {"type": "object", "properties": {
            "path": {"type": "string"}, "content": {"type": "string"},
        }, "required": ["path", "content"], "additionalProperties": False},
    },
    {
        "name": "create_directory",
        "description": "Create one directory level inside the allowed workspace scope.",
        "inputSchema": {"type": "object", "properties": {
            "path": {"type": "string"},
        }, "required": ["path"], "additionalProperties": False},
    },
    {
        "name": "delete_file",
        "description": "Delete one regular file inside the allowed workspace scope.",
        "inputSchema": {"type": "object", "properties": {
            "path": {"type": "string"},
        }, "required": ["path"], "additionalProperties": False},
    },
]


def _tool_call(workspace: Workspace, name: str, arguments: Any) -> str:
    if not isinstance(arguments, dict):
        raise WorkspaceToolError("tool arguments must be an object")
    if name == "list_files":
        path = arguments.get("path", "")
        maximum = arguments.get("max_entries", 100)
        if type(maximum) is not int or not 1 <= maximum <= MAX_LIST_ENTRIES:
            raise WorkspaceToolError("max_entries must be an integer in 1..200")
        return workspace.list_files(path, maximum)
    if name == "read_file":
        return workspace.read_file(arguments.get("path"))
    if name == "write_file":
        return workspace.write_file(arguments.get("path"), arguments.get("content"))
    if name == "create_directory":
        return workspace.create_directory(arguments.get("path"))
    if name == "delete_file":
        return workspace.delete_file(arguments.get("path"))
    raise WorkspaceToolError("unknown workspace tool")


def _response(request_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def serve(workspace: Workspace) -> int:
    while True:
        line = sys.stdin.buffer.readline(MAX_MESSAGE_BYTES + 1)
        if not line:
            return 0
        if len(line) > MAX_MESSAGE_BYTES or not line.endswith(b"\n"):
            return 2
        try:
            request = json.loads(line)
        except (json.JSONDecodeError, UnicodeDecodeError):
            sys.stdout.write(json.dumps(_error(None, -32700, "parse error")) + "\n")
            sys.stdout.flush()
            continue
        if not isinstance(request, dict) or request.get("jsonrpc") != "2.0":
            sys.stdout.write(json.dumps(_error(None, -32600, "invalid request")) + "\n")
            sys.stdout.flush()
            continue
        method = request.get("method")
        request_id = request.get("id")
        if not isinstance(method, str):
            if request_id is not None:
                sys.stdout.write(json.dumps(_error(request_id, -32600, "method is required")) + "\n")
                sys.stdout.flush()
            continue
        if method.startswith("notifications/"):
            continue
        if method == "initialize":
            params = request.get("params") if isinstance(request.get("params"), dict) else {}
            version = params.get("protocolVersion")
            if version not in PROTOCOL_VERSIONS:
                version = "2024-11-05"
            result = {
                "protocolVersion": version,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "termoose-tab-workspace", "version": "0.1.0"},
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            params = request.get("params") if isinstance(request.get("params"), dict) else {}
            try:
                text = _tool_call(workspace, params.get("name"), params.get("arguments", {}))
                result = {"content": [{"type": "text", "text": text}], "isError": False}
            except WorkspaceToolError as exc:
                result = {"content": [{"type": "text", "text": str(exc)}], "isError": True}
            except Exception:
                result = {"content": [{"type": "text", "text": "workspace tool failed closed"}], "isError": True}
        else:
            if request_id is not None:
                sys.stdout.write(json.dumps(_error(request_id, -32601, "method not found")) + "\n")
                sys.stdout.flush()
            continue
        if request_id is not None:
            sys.stdout.write(json.dumps(_response(request_id, result), ensure_ascii=False) + "\n")
            sys.stdout.flush()


def main(argv: list[str] | None = None) -> int:
    # Goose needs this variable for the provider; the filesystem extension does not.
    os.environ.pop("KAI_ROUTER_KEY", None)
    parser = argparse.ArgumentParser(description="TAB workspace-only MCP stdio server")
    parser.add_argument("--root", required=True)
    parser.add_argument("--policy-include-json", required=True)
    parser.add_argument("--task-include-json", required=True)
    parser.add_argument("--denied-json", required=True)
    parser.add_argument("--max-changed-files", type=int, default=50)
    parser.add_argument("--max-created-directories", type=int, default=100)
    args = parser.parse_args(argv)
    try:
        policy_include = _safe_patterns(json.loads(args.policy_include_json), "policy include")
        task_include = _safe_patterns(json.loads(args.task_include_json), "task include")
        denied = _safe_patterns(json.loads(args.denied_json), "denied paths", allow_empty=True)
        workspace = Workspace(
            args.root, policy_include, task_include, denied,
            max_changed_files=args.max_changed_files,
            max_created_directories=args.max_created_directories,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        sys.stderr.write(f"TAB workspace MCP refused to start: {type(exc).__name__}\n")
        return 2
    try:
        return serve(workspace)
    finally:
        workspace.close()


if __name__ == "__main__":
    raise SystemExit(main())
