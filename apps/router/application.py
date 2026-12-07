"""Composition root for the maintained Termoose router application.

This module wires the HTTP adapter, dispatcher, provider clients and optional
owned process supervisor. It does not read secrets or ship device-specific
process specifications.
"""
from __future__ import annotations

import ipaddress
import threading
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

from .classifier import DEFAULT_D1_ENDPOINT, D1Classifier
from .dispatcher import CLOUD_MODEL, RouterDispatcher
from .http import create_server
from .processes import ProcessSpec, ProcessSupervisor, default_health_check
from .providers import (
    DEFAULT_LOCAL_ENDPOINTS,
    GROQ_CHAT_COMPLETIONS_ENDPOINT,
    GroqChatDispatcher,
    LocalBackendManager,
    OpenAIChatClient,
)

ROUTER_TAB_PROVIDER_MODEL = "kai-router"


@dataclass(frozen=True)
class RouterRuntimeConfig:
    host: str = "127.0.0.1"
    port: int = 8080
    local_endpoints: Mapping[str, str] = field(default_factory=lambda: dict(DEFAULT_LOCAL_ENDPOINTS))
    process_specs: Mapping[str, ProcessSpec] = field(default_factory=dict)
    d1_endpoint: str = DEFAULT_D1_ENDPOINT
    d1_timeout: float = 120.0
    local_timeout: float = 3600.0
    cloud_enabled: bool = False
    cloud_endpoint: str = GROQ_CHAT_COMPLETIONS_ENDPOINT
    cloud_model: str = CLOUD_MODEL
    cloud_timeout: float = 300.0
    cloud_tpm_limit: int = 8000
    max_body_bytes: int = 1_048_576
    max_sse_bytes: int = 8 * 1024 * 1024
    max_response_bytes: int = 8 * 1024 * 1024

    def __post_init__(self) -> None:
        hostname = self.host.lower()
        loopback = hostname == "localhost"
        try:
            loopback = loopback or ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            pass
        if not loopback:
            raise ValueError("router HTTP bind must be loopback")
        if not 0 <= self.port <= 65535:
            raise ValueError("router port must be between 0 and 65535")
        if self.cloud_tpm_limit <= 0:
            raise ValueError("cloud TPM limit must be positive")
        if min(self.max_body_bytes, self.max_sse_bytes, self.max_response_bytes) <= 0:
            raise ValueError("HTTP byte limits must be positive")
        if set(self.local_endpoints) != {"agenda", "coding", "chat"}:
            raise ValueError("local endpoint map must define agenda, coding and chat")
        if not isinstance(self.cloud_model, str) or not self.cloud_model.strip():
            raise ValueError("cloud model must be a non-empty string")
        if not set(self.process_specs).issubset(set(self.local_endpoints)):
            raise ValueError("process specs must refer to configured local routes")


@dataclass
class RouterApplication:
    server: Any
    dispatcher: RouterDispatcher
    backends: LocalBackendManager
    supervisor: ProcessSupervisor | None
    _trusted_router_credential_provider: Callable[[], str | None] | None = field(
        default=None, repr=False
    )
    _state_lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    _serving: bool = field(default=False, init=False, repr=False)
    _closed: bool = field(default=False, init=False, repr=False)

    def serve_forever(self) -> None:
        with self._state_lock:
            if self._closed:
                raise RuntimeError("router application is closed")
            if self._serving:
                raise RuntimeError("router application is already serving")
            self._serving = True
        try:
            self.server.serve_forever()
        finally:
            with self._state_lock:
                self._serving = False
            if self.supervisor is not None:
                self.supervisor.stop_all()

    def shutdown(self) -> None:
        with self._state_lock:
            serving = self._serving
            self._closed = True
        if serving:
            self.server.shutdown()
        self.server.server_close()
        if self.supervisor is not None:
            self.supervisor.stop_all()

    def execute_tab_task(
        self,
        transport: Any,
        *,
        policy: Any,
        policy_path: str,
        task_id: str,
        goose_bin: str,
        task_ref: str = "main",
        supervisor_authorized: bool = False,
        acknowledge_unconfined_risk: bool = False,
    ) -> dict[str, Any]:
        """Trusted in-process TAB launcher; never exposed through the router HTTP API."""
        from coordination.worker.execution import execute_task_once
        from coordination.worker.goose_executor import (
            GooseExecutionError, require_goose_execution_gate,
        )

        require_goose_execution_gate(
            supervisor_authorized=supervisor_authorized,
            acknowledge_unconfined_risk=acknowledge_unconfined_risk,
        )
        from coordination.worker.policy import LocalPolicy
        if (not isinstance(policy, LocalPolicy)
                or policy.allow_goose_execution is not True
                or policy.expected_android_user_id != 0):
            raise GooseExecutionError(
                "trusted TAB launch requires an enabled primary-user LocalPolicy"
            )
        with self._state_lock:
            if self._closed or not self._serving:
                raise RuntimeError("TAB launch requires an active router application")
        provider = self._trusted_router_credential_provider
        if provider is None:
            raise GooseExecutionError("trusted Kai Router credential provider is unavailable")
        try:
            credential = provider()
        except Exception as exc:
            raise GooseExecutionError("trusted Kai Router credential lookup failed") from exc
        if (not isinstance(credential, str) or len(credential) < 32
                or not credential.isascii()
                or any(character.isspace() for character in credential)):
            raise GooseExecutionError("trusted Kai Router credential is invalid")
        host, port = self.server.server_address[:2]
        if host != "127.0.0.1":
            raise GooseExecutionError("trusted TAB provider requires the router on IPv4 loopback")
        return execute_task_once(
            transport,
            policy=policy,
            policy_path=policy_path,
            task_id=task_id,
            goose_bin=goose_bin,
            task_ref=task_ref,
            supervisor_authorized=supervisor_authorized,
            acknowledge_unconfined_risk=acknowledge_unconfined_risk,
            provider_credential=credential,
            provider_base_url=f"http://127.0.0.1:{port}",
            provider_model=ROUTER_TAB_PROVIDER_MODEL,
        )


def build_application(
    config: RouterRuntimeConfig | None = None,
    *,
    api_key_provider: Callable[[], str | None] | None = None,
    router_auth_token_provider: Callable[[], str | None] | None = None,
    ensure_classifier: Callable[[], bool] | None = None,
    opener: Callable[..., Any] = urllib.request.urlopen,
    health_check: Callable[[str], bool] = default_health_check,
    popen_factory: Callable[..., Any] | None = None,
) -> RouterApplication:
    """Build the complete HTTP/router composition without starting it."""
    config = config or RouterRuntimeConfig()
    if config.cloud_enabled and api_key_provider is None:
        raise ValueError("cloud is enabled but no credential provider was supplied")

    local_clients = {
        route: OpenAIChatClient(endpoint, timeout=config.local_timeout, opener=opener)
        for route, endpoint in config.local_endpoints.items()
    }

    supervisor = None
    ensure_callback = None
    if config.process_specs:
        supervisor_kwargs = {"health_check": health_check}
        if popen_factory is not None:
            supervisor_kwargs["popen_factory"] = popen_factory
        supervisor = ProcessSupervisor(config.process_specs, **supervisor_kwargs)

        def ensure_route(route: str) -> bool:
            if route in supervisor.specs:
                return supervisor.ensure(route)
            client = local_clients.get(route)
            return client.health() if client is not None else False

        ensure_callback = ensure_route

    backends = LocalBackendManager(local_clients, ensure_callback=ensure_callback)
    classifier = D1Classifier(
        config.d1_endpoint,
        timeout=config.d1_timeout,
        opener=opener,
    )
    cloud_dispatcher = None
    if config.cloud_enabled:
        cloud_dispatcher = GroqChatDispatcher(
            api_key_provider,
            endpoint=config.cloud_endpoint,
            timeout=config.cloud_timeout,
            opener=opener,
            tpm_limit=config.cloud_tpm_limit,
        )

    dispatcher = RouterDispatcher(
        classifier,
        backends,
        cloud_enabled=config.cloud_enabled,
        cloud_dispatcher=cloud_dispatcher,
        cloud_model=config.cloud_model,
        ensure_classifier=ensure_classifier,
    )
    server = create_server(
        dispatcher,
        host=config.host,
        port=config.port,
        max_body_bytes=config.max_body_bytes,
        max_sse_bytes=config.max_sse_bytes,
        max_response_bytes=config.max_response_bytes,
        auth_token_provider=router_auth_token_provider,
    )
    return RouterApplication(
        server, dispatcher, backends, supervisor,
        _trusted_router_credential_provider=router_auth_token_provider,
    )
