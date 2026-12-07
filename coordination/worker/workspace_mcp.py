"""Narrow MCP filesystem capability for a single prepared TAB workspace.

This server deliberately exposes no shell, subprocess, Git, network, HOME,
policy-file, or Android/ADB operations. It is not an OS sandbox: the server
process still runs with the Termux app UID. The executor must supply a trusted
configuration file outside the workspace before enabling this extension.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from typing import Any


MAX_CONFIG_BYTES = 16 * 1024
MAX_PROTOCOL_LINE_BYTES = 1024 * 1024
MAX_READ_BYTES = 64 * 1024
MAX_DIRECTORY_ENTRIES = 500
MAX_DIRECTORY_DEPTH = 64
MAX_WORKSPACE_DIRECTORIES = 5000
MAX_FILE_BYTES_HARD = 10 * 1024 * 1024
MAX_FILES_HARD = 10_000
MAX_TOTAL_BYTES_HARD = 512 * 1024 * 1024
_PROTOCOL_VERSION = "2025-03-26"
_SUPPORTED_PROTOCOL_VERSIONS = {"2024-11-05", "2025-03-26"}


class WorkspaceMCPError(RuntimeError):
    """A workspace capability request was invalid or could not be completed."""


def _no_duplicate_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _validate_patterns(value: Any, name: str, *, required: bool) -> tuple[str, ...]:
    if not isinstance(value, list) or len(value) > 100:
        raise WorkspaceMCPError(f"{name} must be a JSON array with at most 100 patterns")
    if required and not value:
        raise WorkspaceMCPError(f"{name} must not be empty")
    patterns: list[str] = []
    for pattern in value:
        if (not isinstance(pattern, str) or not pattern or len(pattern) > 256
                or pattern.startswith("/") or "\\" in pattern
                or any(ord(char) < 32 or ord(char) == 127 for char in pattern)
                or any(part in {"", ".", "..", ".git"} for part in pattern.split("/"))):
            raise WorkspaceMCPError(f"{name} contains an unsafe path pattern")
        patterns.append(pattern)
    if len(set(patterns)) != len(patterns):
        raise WorkspaceMCPError(f"{name} contains duplicate patterns")
    return tuple(patterns)


def _validate_relative_path(value: Any, *, allow_root: bool = False) -> tuple[str, ...]:
    if not isinstance(value, str) or len(value.encode("utf-8")) > 1024:
        raise WorkspaceMCPError("path must be a UTF-8 string of at most 1024 bytes")
    if allow_root and value == "":
        return ()
    if (not value or value.startswith("/") or "\\" in value
            or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        raise WorkspaceMCPError("path must be relative and contain no control characters")
    parts = value.split("/")
    if (len(parts) > MAX_DIRECTORY_DEPTH
            or any(part in {"", ".", "..", ".git"} or part.startswith(".tab-mcp-") for part in parts)):
        raise WorkspaceMCPError("path contains a reserved, traversal or over-deep component")
    return tuple(parts)


def _matches(path: str, patterns: tuple[str, ...]) -> bool:
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)


def _may_contain(directory: str, patterns: tuple[str, ...]) -> bool:
    """Conservative directory visibility check for glob patterns."""
    for pattern in patterns:
        if fnmatch.fnmatchcase(directory, pattern):
            return True
        prefix = pattern.split("*", 1)[0].split("?", 1)[0].rstrip("/")
        if not prefix or prefix.startswith(directory + "/") or directory.startswith(prefix):
            return True
    return False


class WorkspaceCapability:
    """Filesystem-only capability constrained by local and task path scopes."""

    def __init__(
        self,
        *,
        root: str | Path,
        local_include: tuple[str, ...],
        task_include: tuple[str, ...],
        denied_paths: tuple[str, ...] = (),
        max_file_bytes: int = 1_048_576,
        max_files: int = 5000,
        max_total_bytes: int = 50 * 1024 * 1024,
    ) -> None:
        self.root_input = Path(root)
        self.local_include = _validate_patterns(list(local_include), "local_include", required=True)
        self.task_include = _validate_patterns(list(task_include), "task_include", required=True)
        self.denied_paths = _validate_patterns(list(denied_paths), "denied_paths", required=False)
        self.max_file_bytes = max_file_bytes
        self.max_files = max_files
        self.max_total_bytes = max_total_bytes
        self._root_fd: int | None = None
        self._root_dev: int | None = None
        self._validate_configuration()
        self._open_root()

    def _validate_configuration(self) -> None:
        if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
            raise WorkspaceMCPError("platform lacks required no-follow directory-open flags")
        if not self.root_input.is_absolute():
            raise WorkspaceMCPError("workspace root must be an absolute path")
        if not self.local_include or not self.task_include:
            raise WorkspaceMCPError("local and task path scopes must both be non-empty")
        for patterns in (self.local_include, self.task_include, self.denied_paths):
            if (not isinstance(patterns, tuple) or len(patterns) > 100
                    or any(not isinstance(item, str) or not item or len(item) > 256 for item in patterns)):
                raise WorkspaceMCPError("path-scope configuration is invalid")
        if (type(self.max_file_bytes) is not int
                or not 1 <= self.max_file_bytes <= MAX_FILE_BYTES_HARD
                or type(self.max_files) is not int or not 1 <= self.max_files <= MAX_FILES_HARD
                or type(self.max_total_bytes) is not int
                or not 1 <= self.max_total_bytes <= MAX_TOTAL_BYTES_HARD):
            raise WorkspaceMCPError("workspace resource limits are invalid")
        # Reject symlinks in every lexical component before resolving the root.
        current = Path(self.root_input.anchor)
        for part in self.root_input.parts[1:]:
            current = current / part
            try:
                info = current.lstat()
            except OSError as exc:
                raise WorkspaceMCPError("workspace root is unavailable") from exc
            if stat.S_ISLNK(info.st_mode):
                raise WorkspaceMCPError("workspace root path must not contain symlinks")
        try:
            root_info = self.root_input.lstat()
        except OSError as exc:
            raise WorkspaceMCPError("workspace root is unavailable") from exc
        if (not stat.S_ISDIR(root_info.st_mode) or stat.S_ISLNK(root_info.st_mode)
                or root_info.st_uid != os.getuid() or root_info.st_mode & 0o077):
            raise WorkspaceMCPError("workspace root must be a private directory owned by this user")

    def _open_root(self) -> None:
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        descriptor: int | None = None
        try:
            descriptor = os.open(self.root_input.anchor, flags)
            for part in self.root_input.parts[1:]:
                next_fd = os.open(part, flags, dir_fd=descriptor)
                os.close(descriptor)
                descriptor = next_fd
            info = os.fstat(descriptor)
        except OSError as exc:
            if descriptor is not None:
                os.close(descriptor)
            raise WorkspaceMCPError("workspace root could not be opened safely") from exc
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
                or info.st_mode & 0o077):
            os.close(descriptor)
            raise WorkspaceMCPError("workspace root failed ownership or permission checks")
        self._root_fd = descriptor
        self._root_dev = info.st_dev

    def close(self) -> None:
        if self._root_fd is not None:
            os.close(self._root_fd)
            self._root_fd = None

    def __enter__(self) -> "WorkspaceCapability":
        return self

    def __exit__(self, *_args: Any) -> None:
        self.close()

    def _fd(self) -> int:
        if self._root_fd is None:
            raise WorkspaceMCPError("workspace capability is closed")
        return os.dup(self._root_fd)

    def _open_directory(self, parts: tuple[str, ...]) -> int:
        descriptor = self._fd()
        try:
            for part in parts:
                flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
                next_fd = os.open(part, flags, dir_fd=descriptor)
                os.close(descriptor)
                descriptor = next_fd
                info = os.fstat(descriptor)
                if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
                        or info.st_mode & 0o077 or info.st_dev != self._root_dev):
                    raise WorkspaceMCPError("workspace directory failed safety checks")
            return descriptor
        except OSError as exc:
            os.close(descriptor)
            raise WorkspaceMCPError("workspace directory is unavailable or unsafe") from exc
        except Exception:
            os.close(descriptor)
            raise

    def _parent(self, parts: tuple[str, ...]) -> tuple[int, str]:
        if not parts:
            raise WorkspaceMCPError("operation requires a file path")
        return self._open_directory(parts[:-1]), parts[-1]

    def _can_read(self, path: str) -> bool:
        return (_matches(path, self.local_include)
                and not _matches(path, self.denied_paths))

    def _can_write(self, path: str) -> bool:
        return (_matches(path, self.local_include)
                and _matches(path, self.task_include)
                and not _matches(path, self.denied_paths))

    def _may_read_directory(self, path: str) -> bool:
        return _may_contain(path, self.local_include) and not _matches(path, self.denied_paths)

    def _may_write_directory(self, path: str) -> bool:
        return (_may_contain(path, self.local_include)
                and _may_contain(path, self.task_include)
                and not _matches(path, self.denied_paths))

    def _scan_tree(self) -> tuple[int, int, int]:
        count = 0
        total = 0
        directory_count = 0

        def walk(directory_fd: int, prefix: str, depth: int) -> None:
            nonlocal count, total, directory_count
            if depth > MAX_DIRECTORY_DEPTH:
                raise WorkspaceMCPError("workspace directory nesting exceeds the hard depth limit")
            try:
                names = os.listdir(directory_fd)
            except OSError as exc:
                raise WorkspaceMCPError("workspace could not be inspected safely") from exc
            for name in names:
                if name in {"", ".", "..", ".git"} or "/" in name or "\\" in name:
                    raise WorkspaceMCPError("workspace contains an unsafe entry")
                try:
                    info = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
                except OSError as exc:
                    raise WorkspaceMCPError("workspace entry changed during inspection") from exc
                relative = f"{prefix}/{name}" if prefix else name
                if stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode):
                    if (info.st_uid != os.getuid() or info.st_mode & 0o077
                            or info.st_dev != self._root_dev):
                        raise WorkspaceMCPError("workspace directory failed safety checks")
                    directory_count += 1
                    if directory_count > MAX_WORKSPACE_DIRECTORIES:
                        raise WorkspaceMCPError("workspace exceeds the hard directory-count limit")
                    child = self._open_directory(tuple(relative.split("/")))
                    try:
                        walk(child, relative, depth + 1)
                    finally:
                        os.close(child)
                elif stat.S_ISREG(info.st_mode) and not stat.S_ISLNK(info.st_mode):
                    if (info.st_uid != os.getuid() or info.st_nlink != 1
                            or info.st_mode & 0o077 or info.st_dev != self._root_dev):
                        raise WorkspaceMCPError("workspace file failed ownership, link or permission checks")
                    count += 1
                    total += info.st_size
                    if count > self.max_files or total > self.max_total_bytes:
                        raise WorkspaceMCPError("workspace exceeds the local file-count or byte limit")
                else:
                    raise WorkspaceMCPError("workspace contains a symlink or special file")

        root = self._fd()
        try:
            walk(root, "", 0)
        finally:
            os.close(root)
        return count, total, directory_count

    def list_directory(self, path: str = "", *, limit: int = 200) -> dict[str, Any]:
        parts = _validate_relative_path(path, allow_root=True)
        if type(limit) is not int or not 1 <= limit <= MAX_DIRECTORY_ENTRIES:
            raise WorkspaceMCPError("directory entry limit must be in 1..500")
        normalized = "/".join(parts)
        if normalized and not self._may_read_directory(normalized):
            raise WorkspaceMCPError("directory is outside the readable workspace scope")
        descriptor = self._open_directory(parts)
        entries: list[dict[str, Any]] = []
        try:
            for name in sorted(os.listdir(descriptor)):
                relative = f"{normalized}/{name}" if normalized else name
                info = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
                if (name == ".git" or name.startswith(".tab-mcp-")
                        or any(ord(char) < 32 or ord(char) == 127 for char in name)):
                    continue
                try:
                    name.encode("utf-8", errors="strict")
                except UnicodeError:
                    continue
                if stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode):
                    if (info.st_uid != os.getuid() or info.st_mode & 0o077
                            or info.st_dev != self._root_dev or not self._may_read_directory(relative)):
                        continue
                    kind = "directory"
                    size = None
                elif stat.S_ISREG(info.st_mode) and not stat.S_ISLNK(info.st_mode):
                    if (info.st_uid != os.getuid() or info.st_nlink != 1
                            or info.st_mode & 0o077 or info.st_dev != self._root_dev
                            or info.st_size > self.max_file_bytes or not self._can_read(relative)):
                        continue
                    kind = "file"
                    size = info.st_size
                else:
                    # Do not expose or follow links and special files.
                    continue
                entries.append({"name": name, "path": relative, "kind": kind, "size": size})
                if len(entries) > limit:
                    break
        except OSError as exc:
            raise WorkspaceMCPError("directory listing failed") from exc
        finally:
            os.close(descriptor)
        truncated = len(entries) > limit
        return {"path": normalized, "entries": entries[:limit], "truncated": truncated}

    def read_file(self, path: str, *, offset: int = 0, max_bytes: int = MAX_READ_BYTES) -> dict[str, Any]:
        parts = _validate_relative_path(path)
        if not self._can_read(path):
            raise WorkspaceMCPError("file is outside the readable workspace scope")
        if type(offset) is not int or offset < 0:
            raise WorkspaceMCPError("offset must be a non-negative integer")
        if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_READ_BYTES:
            raise WorkspaceMCPError("max_bytes must be in 1..65536")
        parent, name = self._parent(parts)
        try:
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(name, flags, dir_fd=parent)
            try:
                info = os.fstat(descriptor)
                if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                        or info.st_nlink != 1 or info.st_mode & 0o077
                        or info.st_dev != self._root_dev or info.st_size > self.max_file_bytes):
                    raise WorkspaceMCPError("file failed ownership, link, type or size checks")
                os.lseek(descriptor, offset, os.SEEK_SET)
                payload = os.read(descriptor, max_bytes + 1)
                after = os.fstat(descriptor)
                if (info.st_dev != after.st_dev or info.st_ino != after.st_ino
                        or info.st_size != after.st_size or info.st_mtime_ns != after.st_mtime_ns):
                    raise WorkspaceMCPError("file changed while being read")
                if len(payload) > max_bytes:
                    raise WorkspaceMCPError("file read exceeded the requested byte limit")
                try:
                    content = payload.decode("utf-8", errors="strict")
                except UnicodeError as exc:
                    raise WorkspaceMCPError("only UTF-8 text files are supported") from exc
                return {
                    "path": path, "offset": offset, "content": content,
                    "bytes_read": len(payload), "file_bytes": info.st_size,
                    "eof": offset + len(payload) >= info.st_size,
                }
            finally:
                os.close(descriptor)
        except OSError as exc:
            raise WorkspaceMCPError("file could not be read safely") from exc
        finally:
            os.close(parent)

    def write_file(self, path: str, content: str) -> dict[str, Any]:
        parts = _validate_relative_path(path)
        if not self._can_write(path):
            raise WorkspaceMCPError("file is outside the effective local/task write scope")
        if not isinstance(content, str):
            raise WorkspaceMCPError("file content must be a UTF-8 string")
        payload = content.encode("utf-8")
        if len(payload) > self.max_file_bytes:
            raise WorkspaceMCPError("file content exceeds the local per-file byte limit")
        parent, name = self._parent(parts)
        temporary_name = f".tab-mcp-tmp-{os.urandom(8).hex()}"
        temporary_fd: int | None = None
        temporary_created = False
        try:
            try:
                previous = os.stat(name, dir_fd=parent, follow_symlinks=False)
            except FileNotFoundError:
                previous = None
            except OSError as exc:
                raise WorkspaceMCPError("target file could not be inspected") from exc
            if previous is not None and (
                not stat.S_ISREG(previous.st_mode) or stat.S_ISLNK(previous.st_mode)
                or previous.st_uid != os.getuid() or previous.st_nlink != 1
                or previous.st_mode & 0o077 or previous.st_dev != self._root_dev
                or previous.st_size > self.max_file_bytes
            ):
                raise WorkspaceMCPError("existing target is not a safe private regular file")

            count, total, _directory_count = self._scan_tree()
            next_count = count + (1 if previous is None else 0)
            next_total = total - (previous.st_size if previous is not None else 0) + len(payload)
            if next_count > self.max_files or next_total > self.max_total_bytes:
                raise WorkspaceMCPError("write would exceed the local workspace file or byte limit")

            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
            temporary_fd = os.open(temporary_name, flags, 0o600, dir_fd=parent)
            temporary_created = True
            view = memoryview(payload)
            while view:
                written = os.write(temporary_fd, view)
                if written <= 0:
                    raise WorkspaceMCPError("short write while creating workspace file")
                view = view[written:]
            os.fsync(temporary_fd)
            os.close(temporary_fd)
            temporary_fd = None
            # rename replaces a target symlink itself; it never follows it.
            os.replace(temporary_name, name, src_dir_fd=parent, dst_dir_fd=parent)
            os.fsync(parent)
            result = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if (not stat.S_ISREG(result.st_mode) or result.st_uid != os.getuid()
                    or result.st_nlink != 1 or result.st_mode & 0o077
                    or result.st_dev != self._root_dev):
                raise WorkspaceMCPError("written file failed final safety checks")
            return {"path": path, "bytes_written": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
        except OSError as exc:
            raise WorkspaceMCPError("file could not be written safely") from exc
        finally:
            if temporary_fd is not None:
                os.close(temporary_fd)
            if temporary_created:
                try:
                    os.unlink(temporary_name, dir_fd=parent)
                except FileNotFoundError:
                    pass
                except OSError:
                    pass
            os.close(parent)

    def create_directory(self, path: str) -> dict[str, Any]:
        parts = _validate_relative_path(path)
        if not self._may_write_directory(path):
            raise WorkspaceMCPError("directory is outside the effective local/task write scope")
        _file_count, _total_bytes, directory_count = self._scan_tree()
        if directory_count >= MAX_WORKSPACE_DIRECTORIES:
            raise WorkspaceMCPError("workspace exceeds the hard directory-count limit")
        parent, name = self._parent(parts)
        try:
            try:
                os.mkdir(name, mode=0o700, dir_fd=parent)
                created = True
            except FileExistsError:
                created = False
            info = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
                    or info.st_uid != os.getuid() or info.st_mode & 0o077
                    or info.st_dev != self._root_dev):
                raise WorkspaceMCPError("directory failed final safety checks")
            return {"path": path, "created": created}
        except OSError as exc:
            raise WorkspaceMCPError("directory could not be created safely") from exc
        finally:
            os.close(parent)

    def delete_file(self, path: str) -> dict[str, Any]:
        parts = _validate_relative_path(path)
        if not self._can_write(path):
            raise WorkspaceMCPError("file is outside the effective local/task write scope")
        parent, name = self._parent(parts)
        try:
            info = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if (not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)
                    or info.st_uid != os.getuid() or info.st_nlink != 1
                    or info.st_mode & 0o077 or info.st_dev != self._root_dev):
                raise WorkspaceMCPError("target is not a safe private regular file")
            os.unlink(name, dir_fd=parent)
            os.fsync(parent)
            return {"path": path, "deleted": True}
        except OSError as exc:
            raise WorkspaceMCPError("file could not be deleted safely") from exc
        finally:
            os.close(parent)


_TOOL_DEFINITIONS = [
    {
        "name": "list_directory",
        "description": "List only files and directories visible under the configured workspace read scope.",
        "inputSchema": {"type": "object", "properties": {
            "path": {"type": "string", "description": "Workspace-relative directory; empty string means workspace root."},
            "limit": {"type": "integer", "minimum": 1, "maximum": MAX_DIRECTORY_ENTRIES},
        }, "additionalProperties": False},
    },
    {
        "name": "read_file",
        "description": "Read a bounded UTF-8 text file inside the local workspace read scope.",
        "inputSchema": {"type": "object", "properties": {
            "path": {"type": "string"},
            "offset": {"type": "integer", "minimum": 0},
            "max_bytes": {"type": "integer", "minimum": 1, "maximum": MAX_READ_BYTES},
        }, "required": ["path"], "additionalProperties": False},
    },
    {
        "name": "write_file",
        "description": "Create or atomically replace a UTF-8 text file inside the effective local and task write scope.",
        "inputSchema": {"type": "object", "properties": {
            "path": {"type": "string"},
            "content": {"type": "string"},
        }, "required": ["path", "content"], "additionalProperties": False},
    },
    {
        "name": "create_directory",
        "description": "Create one private directory inside the effective local and task write scope.",
        "inputSchema": {"type": "object", "properties": {
            "path": {"type": "string"},
        }, "required": ["path"], "additionalProperties": False},
    },
    {
        "name": "delete_file",
        "description": "Delete one regular file inside the effective local and task write scope.",
        "inputSchema": {"type": "object", "properties": {
            "path": {"type": "string"},
        }, "required": ["path"], "additionalProperties": False},
    },
]


class WorkspaceMCPServer:
    def __init__(self, capability: WorkspaceCapability) -> None:
        self.capability = capability

    def _tool_call(self, params: dict[str, Any]) -> dict[str, Any]:
        name = params.get("name")
        arguments = params.get("arguments", {})
        if not isinstance(arguments, dict):
            raise WorkspaceMCPError("tool arguments must be an object")
        allowed_arguments = {
            "list_directory": {"path", "limit"},
            "read_file": {"path", "offset", "max_bytes"},
            "write_file": {"path", "content"},
            "create_directory": {"path"},
            "delete_file": {"path"},
        }
        if not isinstance(name, str) or name not in allowed_arguments:
            raise WorkspaceMCPError("unknown workspace tool")
        if set(arguments) - allowed_arguments[name]:
            raise WorkspaceMCPError("tool arguments contain unsupported fields")
        if name == "list_directory":
            result = self.capability.list_directory(
                arguments.get("path", ""), limit=arguments.get("limit", 200)
            )
        elif name == "read_file":
            result = self.capability.read_file(
                arguments.get("path"), offset=arguments.get("offset", 0),
                max_bytes=arguments.get("max_bytes", MAX_READ_BYTES),
            )
        elif name == "write_file":
            result = self.capability.write_file(arguments.get("path"), arguments.get("content"))
        elif name == "create_directory":
            result = self.capability.create_directory(arguments.get("path"))
        else:
            result = self.capability.delete_file(arguments.get("path"))
        return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False, sort_keys=True)}]}

    def handle(self, message: Any) -> dict[str, Any] | None:
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid JSON-RPC request"}}
        method = message.get("method")
        request_id = message.get("id")
        # JSON-RPC notifications have no id and must never receive a response
        # or perform a tool call (including mutating tools/call).
        if "id" not in message:
            return None
        if (isinstance(request_id, bool) or not isinstance(request_id, (str, int))):
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "request id must be a string or integer"}}
        if not isinstance(method, str):
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32600, "message": "method is required"}}
        params = message.get("params", {})
        if not isinstance(params, dict):
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32602, "message": "params must be an object"}}
        if method == "initialize":
            requested = params.get("protocolVersion")
            version = (
                requested
                if isinstance(requested, str) and requested in _SUPPORTED_PROTOCOL_VERSIONS
                else _PROTOCOL_VERSION
            )
            result = {
                "protocolVersion": version,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "termoose-tab-workspace", "version": "0.1.0"},
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": _TOOL_DEFINITIONS}
        elif method == "tools/call":
            try:
                result = self._tool_call(params)
            except (WorkspaceMCPError, TypeError, ValueError, OSError) as exc:
                result = {"content": [{"type": "text", "text": str(exc)}], "isError": True}
        else:
            return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": "method not found"}}
        if "id" not in message:
            return None
        return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _load_config(path: str | Path) -> WorkspaceCapability:
    config_path = Path(path)
    if not config_path.is_absolute():
        raise WorkspaceMCPError("configuration path must be absolute")
    try:
        current = Path(config_path.anchor)
        for part in config_path.parts[1:]:
            current = current / part
            component_info = current.lstat()
            if stat.S_ISLNK(component_info.st_mode):
                raise WorkspaceMCPError("configuration path must not contain symlinks")
        info = config_path.lstat()
        if (not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)
                or info.st_uid != os.getuid() or info.st_nlink != 1
                or info.st_mode & 0o077 or info.st_size > MAX_CONFIG_BYTES):
            raise WorkspaceMCPError("configuration must be a private, bounded regular file")
        directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        parent_fd = os.open(config_path.anchor, directory_flags)
        try:
            for part in config_path.parts[1:-1]:
                next_fd = os.open(part, directory_flags, dir_fd=parent_fd)
                os.close(parent_fd)
                parent_fd = next_fd
            descriptor = os.open(config_path.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent_fd)
        finally:
            os.close(parent_fd)
        with os.fdopen(descriptor, "rb") as stream:
            before = os.fstat(stream.fileno())
            if (before.st_dev != info.st_dev or before.st_ino != info.st_ino
                    or before.st_uid != os.getuid() or before.st_nlink != 1
                    or before.st_mode & 0o077):
                raise WorkspaceMCPError("configuration changed before it could be read")
            raw = stream.read(MAX_CONFIG_BYTES + 1)
            after = os.fstat(stream.fileno())
        if (len(raw) > MAX_CONFIG_BYTES or before.st_ino != after.st_ino
                or before.st_dev != after.st_dev or before.st_size != after.st_size
                or before.st_mtime_ns != after.st_mtime_ns):
            raise WorkspaceMCPError("configuration changed while being read")
        value = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_no_duplicate_pairs)
    except WorkspaceMCPError:
        raise
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise WorkspaceMCPError("configuration could not be loaded safely") from exc
    if (not isinstance(value, dict) or set(value) - {
        "workspace_root", "local_include", "task_include", "denied_paths",
        "max_file_bytes", "max_files", "max_total_bytes",
    } or not isinstance(value.get("workspace_root"), str)):
        raise WorkspaceMCPError("configuration contains unknown or missing fields")
    local_include = _validate_patterns(value.get("local_include"), "local_include", required=True)
    task_include = _validate_patterns(value.get("task_include"), "task_include", required=True)
    denied_paths = _validate_patterns(value.get("denied_paths", []), "denied_paths", required=False)
    capability = WorkspaceCapability(
        root=value["workspace_root"],
        local_include=local_include,
        task_include=task_include,
        denied_paths=denied_paths,
        max_file_bytes=value.get("max_file_bytes", 1_048_576),
        max_files=value.get("max_files", 5000),
        max_total_bytes=value.get("max_total_bytes", 50 * 1024 * 1024),
    )
    try:
        config_real = config_path.resolve(strict=True)
        config_real.relative_to(capability.root_input.resolve(strict=True))
    except ValueError:
        pass
    except OSError as exc:
        capability.close()
        raise WorkspaceMCPError("configuration path could not be resolved safely") from exc
    else:
        capability.close()
        raise WorkspaceMCPError("configuration must be stored outside the workspace")
    return capability


def serve_stdio(server: WorkspaceMCPServer) -> int:
    while True:
        raw_line = sys.stdin.buffer.readline(MAX_PROTOCOL_LINE_BYTES + 1)
        if not raw_line:
            return 0
        if len(raw_line) > MAX_PROTOCOL_LINE_BYTES:
            print("MCP protocol line exceeded the 1 MiB limit", file=sys.stderr)
            return 2
        try:
            message = json.loads(
                raw_line.decode("utf-8", errors="strict"),
                object_pairs_hook=_no_duplicate_pairs,
            )
        except (UnicodeError, json.JSONDecodeError, ValueError):
            response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            response = server.handle(message)
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False, separators=(",", ":")) + "\n")
            sys.stdout.flush()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TAB workspace-only MCP extension for Goose.")
    parser.add_argument("--config", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        capability = _load_config(args.config)
        with capability:
            return serve_stdio(WorkspaceMCPServer(capability))
    except WorkspaceMCPError as exc:
        print(f"TAB workspace MCP error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
