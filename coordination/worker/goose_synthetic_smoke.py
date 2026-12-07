"""One-shot synthetic Goose smoke test against an in-process loopback OpenAI stub.

This path accepts no task, prompt, provider URL, credentials, or workspace from
the caller. It is separate from TAB task execution and never changes its gate.
"""
from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
from typing import Any

from .goose_executor import (
    GooseExecutionError,
    _run_goose_process,
    _validate_home_and_binary,
    android_user_id,
    preflight_goose_metadata,
    require_goose_invocation_gate,
)

SMOKE_MARKER = "TERMoose synthetic smoke passed."
SYNTHETIC_PROMPT = (
    "This is a fixed synthetic connectivity check, not a task. "
    "Reply with exactly this text and nothing else: " + SMOKE_MARKER
)
SYNTHETIC_RESPONSE = SMOKE_MARKER
MAX_REQUEST_BYTES = 64 * 1024
MAX_OUTPUT_BYTES = 64 * 1024
MAX_RUNTIME_SECONDS = 45


class _SyntheticHandler(BaseHTTPRequestHandler):
    server_version = "TermooseSynthetic/1"

    def log_message(self, _format: str, *_args: Any) -> None:
        return

    def _json_error(self, status: int, message: str) -> None:
        payload = json.dumps({"error": message}).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self) -> None:
        if self.path != "/chat/completions":
            self._json_error(404, "only /chat/completions is available")
            return
        if self.headers.get("Authorization") != "Bearer termoose-synthetic-no-secret":
            self._json_error(401, "synthetic key required")
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self._json_error(400, "content length required")
            return
        if not 0 < length <= MAX_REQUEST_BYTES:
            self._json_error(413, "request body outside synthetic limit")
            return
        try:
            body = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._json_error(400, "invalid JSON")
            return
        if not isinstance(body, dict) or body.get("model") != "tab-synthetic":
            self._json_error(400, "unexpected synthetic model")
            return
        messages = body.get("messages")
        if not isinstance(messages, list) or not any(
            isinstance(item, dict)
            and item.get("role") == "user"
            and SMOKE_MARKER in str(item.get("content", ""))
            for item in messages
        ):
            self._json_error(400, "fixed smoke prompt not found")
            return

        self.server.synthetic_calls += 1  # type: ignore[attr-defined]
        if body.get("stream") is True:
            chunks = [
                {"role": "assistant"},
                {"content": SYNTHETIC_RESPONSE},
            ]
            events = []
            for index, delta in enumerate(chunks):
                event = {
                    "id": "chatcmpl-termoose-synthetic",
                    "object": "chat.completion.chunk",
                    "created": 1,
                    "model": "tab-synthetic",
                    "choices": [{"index": 0, "delta": delta, "finish_reason": None}],
                }
                events.append("data: " + json.dumps(event, separators=(",", ":")) + "\n\n")
            final = {
                "id": "chatcmpl-termoose-synthetic",
                "object": "chat.completion.chunk",
                "created": 1,
                "model": "tab-synthetic",
                "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            }
            events.append("data: " + json.dumps(final, separators=(",", ":")) + "\n\n")
            events.append("data: [DONE]\n\n")
            payload = "".join(events).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(payload)
            return

        payload = json.dumps({
            "id": "chatcmpl-termoose-synthetic",
            "object": "chat.completion",
            "created": 1,
            "model": "tab-synthetic",
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": SYNTHETIC_RESPONSE},
                "finish_reason": "stop",
            }],
        }).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(payload)


def run_synthetic_smoke(
    *,
    goose_bin: str | Path,
    authorize_synthetic_smoke: bool,
    acknowledge_unconfined_risk: bool,
) -> dict[str, Any]:
    """Run one fixed prompt against a fake local OpenAI-compatible responder."""
    require_goose_invocation_gate(
        supervisor_authorized=authorize_synthetic_smoke,
        acknowledge_unconfined_risk=acknowledge_unconfined_risk,
    )
    if android_user_id() != 0:
        raise GooseExecutionError("synthetic Goose smoke is restricted to Android user ID 0")

    version, help_output = preflight_goose_metadata(
        goose_bin=goose_bin,
        expected_android_user_id=0,
        supervisor_authorized=authorize_synthetic_smoke,
        acknowledge_unconfined_risk=acknowledge_unconfined_risk,
    )
    home, prefix, binary = _validate_home_and_binary(goose_bin)
    expected_binary = home / "goose-official-staging-v1.60.2-retry" / "payload" / "goose"
    if binary != expected_binary:
        raise GooseExecutionError("synthetic smoke accepts only the hash-pinned staged Goose v1.60.2 binary")

    server = ThreadingHTTPServer(("127.0.0.1", 0), _SyntheticHandler)
    server.daemon_threads = True
    server.synthetic_calls = 0  # type: ignore[attr-defined]
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    host = f"http://127.0.0.1:{server.server_port}"
    try:
        with tempfile.TemporaryDirectory(prefix=".tab-synthetic-workspace-", dir=str(home)) as raw_workspace:
            workspace = Path(raw_workspace)
            os.chmod(workspace, 0o700)
            command = [
                str(binary), "run",
                "--provider", "openai",
                "--model", "tab-synthetic",
            ]
            if "--no-session" in help_output:
                command.append("--no-session")
            if "--max-turns" in help_output:
                command.extend(["--max-turns", "1"])
            command.extend(["-i", "-"])
            exit_code, elapsed_ms, output_bytes, output = _run_goose_process(
                binary=binary,
                prefix=prefix,
                home=home,
                workspace=workspace,
                command=command,
                prompt=SYNTHETIC_PROMPT,
                max_turns=1,
                max_runtime_seconds=MAX_RUNTIME_SECONDS,
                max_output_bytes=MAX_OUTPUT_BYTES,
                synthetic_openai_host=host,
            )
    finally:
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=2)

    if exit_code != 0:
        # The runner captures bounded stdout/stderr. Surface a bounded,
        # control-character-sanitized tail so device-specific CLI failures
        # can be diagnosed without an unbounded log dump.
        diagnostic = output.decode("utf-8", errors="replace")
        diagnostic = "".join(
            char if char.isprintable() or char in "\n\t" else "?"
            for char in diagnostic
        ).strip()
        detail = diagnostic[-4096:] if diagnostic else "(Goose produced no captured output)"
        raise GooseExecutionError(
            f"synthetic Goose process returned exit code {exit_code}; "
            f"captured output tail:\n{detail}"
        )
    if server.synthetic_calls != 1:
        raise GooseExecutionError("synthetic provider did not receive exactly one completion request")
    if SMOKE_MARKER.encode("utf-8") not in output:
        raise GooseExecutionError("Goose output did not contain the expected synthetic response")
    return {
        "status": "passed",
        "goose_version": version,
        "provider": "openai-compatible-loopback",
        "requests_received": server.synthetic_calls,
        "exit_code": exit_code,
        "elapsed_ms": elapsed_ms,
        "output_bytes": output_bytes,
        "response_marker": SMOKE_MARKER,
        "execution_gate_opened": False,
        "task_fetched_or_executed": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the fixed loopback-only Goose synthetic smoke test.")
    parser.add_argument("--goose-bin", required=True, type=Path)
    parser.add_argument("--authorize-synthetic-smoke", action="store_true", required=True)
    parser.add_argument("--acknowledge-unconfined-risk", action="store_true", required=True)
    args = parser.parse_args(argv)
    try:
        result = run_synthetic_smoke(
            goose_bin=args.goose_bin,
            authorize_synthetic_smoke=args.authorize_synthetic_smoke,
            acknowledge_unconfined_risk=args.acknowledge_unconfined_risk,
        )
    except GooseExecutionError as exc:
        print(f"SYNTHETIC GOOSE SMOKE ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
