"""One-shot provider-backed Goose smoke through a temporary maintained Kai Router."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
from typing import Any

from apps.router.application import RouterRuntimeConfig, build_application
from apps.router.providers import DEFAULT_LOCAL_ENDPOINTS
from apps.router.serve import _required_auth_token
from .goose_executor import (
    GooseExecutionError, _run_goose_process, _validate_home_and_binary,
    android_user_id, preflight_goose_metadata, require_goose_invocation_gate,
)
from .provider_broker import ProviderBrokerError, ProviderSessionBroker

PROVIDER_SMOKE_MARKER = "TERMoose provider-backed smoke passed."
PROVIDER_SMOKE_PROMPT = (
    "This is one fixed synthetic connectivity check, not a task. "
    "Do not call tools, inspect files, or perform actions. "
    "Reply with exactly this text and nothing else: " + PROVIDER_SMOKE_MARKER
)
PROVIDER_MODEL = "kai-router"
MAX_RUNTIME_SECONDS = 180
MAX_OUTPUT_BYTES = 64 * 1024


def run_provider_backed_synthetic_smoke(
    *, goose_bin: str | Path, upstream_base_url: str, upstream_token: str,
    authorize_provider_smoke: bool, acknowledge_unconfined_risk: bool,
) -> dict[str, Any]:
    """Run one fixed completion through the trusted broker to a loopback router."""
    require_goose_invocation_gate(
        supervisor_authorized=authorize_provider_smoke,
        acknowledge_unconfined_risk=acknowledge_unconfined_risk,
    )
    if android_user_id() != 0:
        raise GooseExecutionError("provider-backed Goose smoke is restricted to Android user ID 0")
    version, help_output = preflight_goose_metadata(
        goose_bin=goose_bin, expected_android_user_id=0,
        supervisor_authorized=authorize_provider_smoke,
        acknowledge_unconfined_risk=acknowledge_unconfined_risk,
    )
    home, prefix, binary = _validate_home_and_binary(goose_bin)
    expected_binary = home / "goose-official-staging-v1.60.2-retry" / "payload" / "goose"
    if binary != expected_binary:
        raise GooseExecutionError("provider-backed smoke accepts only the hash-pinned staged Goose v1.60.2 binary")
    command = [str(binary), "run"]
    if "--no-session" in help_output:
        command.append("--no-session")
    if "--max-turns" in help_output:
        command.extend(["--max-turns", "1"])
    command.extend(["-i", "-"])
    with tempfile.TemporaryDirectory(prefix=".tab-provider-smoke-", dir=str(home)) as raw_workspace:
        workspace = Path(raw_workspace)
        os.chmod(workspace, 0o700)
        try:
            broker = ProviderSessionBroker(
                upstream_base_url=upstream_base_url, upstream_token=upstream_token,
                model=PROVIDER_MODEL, timeout_seconds=MAX_RUNTIME_SECONDS,
            )
        except ProviderBrokerError as exc:
            raise GooseExecutionError("trusted Kai Router provider configuration was rejected") from exc
        try:
            with broker:
                exit_code, elapsed_ms, output_bytes, output = _run_goose_process(
                    binary=binary, prefix=prefix, home=home, workspace=workspace,
                    command=command, prompt=PROVIDER_SMOKE_PROMPT, max_turns=1,
                    max_runtime_seconds=MAX_RUNTIME_SECONDS, max_output_bytes=MAX_OUTPUT_BYTES,
                    provider_broker=broker,
                )
        except ProviderBrokerError as exc:
            raise GooseExecutionError("trusted Kai Router provider broker failed") from exc
    if not broker._closed or broker.session_token or broker.upstream_token:
        raise GooseExecutionError("provider broker did not release its session after the smoke")
    if broker.completion_requests != 1:
        diagnostics = json.dumps(broker.diagnostics, sort_keys=True, separators=(",", ":"))
        raise GooseExecutionError(
            "provider-backed smoke did not produce exactly one completion request; "
            f"goose_exit_code={exit_code}; goose_elapsed_ms={elapsed_ms}; "
            f"goose_output_bytes={output_bytes}; "
            f"goose_output_sha256={hashlib.sha256(output).hexdigest()}; broker={diagnostics}"
        )
    if exit_code != 0:
        raise GooseExecutionError(
            f"provider-backed Goose process returned exit code {exit_code}; "
            f"captured_output_sha256={hashlib.sha256(output).hexdigest()}"
        )
    if PROVIDER_SMOKE_MARKER.encode("utf-8") not in output:
        raise GooseExecutionError("Goose output did not contain the expected provider smoke marker")
    return {
        "status": "passed", "goose_version": version,
        "provider": "maintained-kai-router-via-loopback-session-broker",
        "model": PROVIDER_MODEL, "completion_requests": broker.completion_requests,
        "exit_code": exit_code, "elapsed_ms": elapsed_ms, "output_bytes": output_bytes,
        "output_sha256": hashlib.sha256(output).hexdigest(),
        "response_marker": PROVIDER_SMOKE_MARKER,
        "execution_gate_opened": False, "task_fetched_or_executed": False,
        "workspace_modified": False, "cloud_provider_enabled": False,
        "upstream_credential_passed_to_goose": False, "broker_closed": broker._closed,
    }


def run_smoke_on_application(
    app: Any, *, goose_bin: str | Path, authorize_provider_smoke: bool,
    acknowledge_unconfined_risk: bool,
) -> dict[str, Any]:
    """Trusted in-process launcher; gate and backend checks precede credential access."""
    require_goose_invocation_gate(
        supervisor_authorized=authorize_provider_smoke,
        acknowledge_unconfined_risk=acknowledge_unconfined_risk,
    )
    with app._state_lock:
        if app._closed or not app._serving:
            raise GooseExecutionError("provider smoke requires an active temporary router")
    host, port = app.server.server_address[:2]
    if host != "127.0.0.1":
        raise GooseExecutionError("provider smoke requires the router on IPv4 loopback")
    if not app.backends.ensure("chat"):
        raise GooseExecutionError("local chat backend is not ready; Goose was not invoked")
    provider = app._trusted_router_credential_provider
    if provider is None:
        raise GooseExecutionError("trusted Kai Router credential provider is unavailable")
    try:
        credential = provider()
    except Exception as exc:
        raise GooseExecutionError("trusted Kai Router credential lookup failed") from exc
    if (not isinstance(credential, str) or len(credential) < 32 or not credential.isascii()
            or any(character.isspace() for character in credential)):
        raise GooseExecutionError("trusted Kai Router credential is invalid")
    return run_provider_backed_synthetic_smoke(
        goose_bin=goose_bin, upstream_base_url=f"http://127.0.0.1:{port}",
        upstream_token=credential, authorize_provider_smoke=authorize_provider_smoke,
        acknowledge_unconfined_risk=acknowledge_unconfined_risk,
    )


def provider_smoke_router_config() -> RouterRuntimeConfig:
    """Use the already-preflighted chat backend for tool-bearing smoke requests.

    Goose may include a tool declaration even though the fixed smoke prompt
    forbids tool use. The router's normal planner sends any tool-bearing
    request to the coding route, so the smoke-only app aliases that route to
    the chat endpoint rather than silently depending on a second backend.
    """
    endpoints = dict(DEFAULT_LOCAL_ENDPOINTS)
    endpoints["coding"] = endpoints["chat"]
    return RouterRuntimeConfig(
        host="127.0.0.1", port=0, local_endpoints=endpoints,
        cloud_enabled=False, d1_timeout=2.0, local_timeout=180.0,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="One fixed Goose completion through the maintained loopback Kai Router.")
    parser.add_argument("--goose-bin", required=True)
    parser.add_argument("--authorize-provider-backed-smoke", action="store_true", required=True)
    parser.add_argument("--acknowledge-unconfined-risk", action="store_true", required=True)
    args = parser.parse_args(argv)
    environ = os.environ
    credential_cache: list[str] = []
    def trusted_credential_provider() -> str:
        if not credential_cache:
            credential_cache.append(_required_auth_token(environ))
        return credential_cache[0]
    app = build_application(
        provider_smoke_router_config(),
        router_auth_token_provider=trusted_credential_provider,
    )
    server_thread = threading.Thread(target=app.serve_forever, name="termoose-provider-smoke-router", daemon=True)
    try:
        server_thread.start()
        for _ in range(200):
            with app._state_lock:
                if app._serving:
                    break
            time.sleep(0.01)
        with app._state_lock:
            if not app._serving:
                raise GooseExecutionError("temporary loopback router did not start")
        result = run_smoke_on_application(
            app, goose_bin=args.goose_bin,
            authorize_provider_smoke=args.authorize_provider_backed_smoke,
            acknowledge_unconfined_risk=args.acknowledge_unconfined_risk,
        )
    except Exception as exc:
        print(f"PROVIDER-BACKED GOOSE SMOKE ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    finally:
        app.shutdown()
        server_thread.join(timeout=5)
        credential_cache.clear()
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
