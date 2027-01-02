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
from types import MappingProxyType
from typing import Any, Callable, Mapping

from .classifier import DEFAULT_D1_ENDPOINT, D1Classifier
from .dispatcher import CLOUD_MODEL, CloudPIIGate, RouterDispatcher
from .http import create_server
from .processes import ProcessSpec, ProcessSupervisor, default_health_check
from .providers import (
    DEFAULT_LOCAL_ENDPOINTS,
    GROQ_CHAT_COMPLETIONS_ENDPOINT,
    GroqChatDispatcher,
    LocalBackendManager,
    OpenAIChatClient,
    build_local_opener,
    validate_chat_endpoint,
    validate_local_chat_endpoint,
)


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
    allow_non_loopback_local_endpoints: bool = False
    allow_unprotected_cloud_egress: bool = False

    def __post_init__(self) -> None:
        # A frozen dataclass does not freeze caller-owned mappings. Copy and
        # expose immutable snapshots so later mutations cannot bypass the
        # endpoint and process-spec validation performed below.
        object.__setattr__(
            self, "local_endpoints",
            MappingProxyType(dict(self.local_endpoints)),
        )
        object.__setattr__(
            self, "process_specs",
            MappingProxyType(dict(self.process_specs)),
        )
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
        if type(self.allow_unprotected_cloud_egress) is not bool:
            raise ValueError("allow_unprotected_cloud_egress must be a boolean")
        if self.cloud_tpm_limit <= 0:
            raise ValueError("cloud TPM limit must be positive")
        if min(self.max_body_bytes, self.max_sse_bytes, self.max_response_bytes) <= 0:
            raise ValueError("HTTP byte limits must be positive")
        if set(self.local_endpoints) != {"agenda", "coding", "chat"}:
            raise ValueError("local endpoint map must define agenda, coding and chat")
        if type(self.allow_non_loopback_local_endpoints) is not bool:
            raise ValueError("allow_non_loopback_local_endpoints must be a boolean")
        endpoint_validator = (
            validate_chat_endpoint
            if self.allow_non_loopback_local_endpoints
            else validate_local_chat_endpoint
        )
        for endpoint in self.local_endpoints.values():
            endpoint_validator(endpoint)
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


def build_application(
    config: RouterRuntimeConfig | None = None,
    *,
    api_key_provider: Callable[[], str | None] | None = None,
    cloud_pii_gate: CloudPIIGate | None = None,
    router_auth_token_provider: Callable[[], str | None] | None = None,
    ensure_classifier: Callable[[], bool] | None = None,
    opener: Callable[..., Any] | None = None,
    local_opener: Callable[..., Any] | None = None,
    health_check: Callable[[str], bool] = default_health_check,
    popen_factory: Callable[..., Any] | None = None,
) -> RouterApplication:
    """Build the HTTP/router composition without starting it.

    ``local_opener`` overrides the local default explicitly. For backwards
    compatibility, injecting ``opener`` without ``local_opener`` also reuses
    that trusted opener for local backends and D1, opting those transports out
    of the default proxy-free, no-redirect hardening.
    """
    config = config or RouterRuntimeConfig()
    if config.cloud_enabled and api_key_provider is None:
        raise ValueError("cloud is enabled but no credential provider was supplied")

    external_opener = opener if opener is not None else urllib.request.urlopen
    if local_opener is not None:
        local_transport_opener = local_opener
    elif opener is not None:
        # Preserve the existing injected transport seam for tests and trusted
        # embedders; the production default below is explicitly proxy-free.
        local_transport_opener = opener
    else:
        # Loopback URL validation is not sufficient if urllib sends the request
        # through HTTP_PROXY/HTTPS_PROXY. Local backends must connect directly.
        local_transport_opener = build_local_opener().open

    local_clients = {
        route: OpenAIChatClient(
            endpoint, timeout=config.local_timeout, opener=local_transport_opener
        )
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
        opener=local_transport_opener,
    )
    cloud_dispatcher = None
    if config.cloud_enabled:
        cloud_dispatcher = GroqChatDispatcher(
            api_key_provider,
            endpoint=config.cloud_endpoint,
            timeout=config.cloud_timeout,
            opener=external_opener,
            tpm_limit=config.cloud_tpm_limit,
        )

    dispatcher = RouterDispatcher(
        classifier,
        backends,
        cloud_enabled=config.cloud_enabled,
        cloud_dispatcher=cloud_dispatcher,
        cloud_model=config.cloud_model,
        cloud_pii_gate=cloud_pii_gate,
        allow_unprotected_cloud_egress=config.allow_unprotected_cloud_egress,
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
    return RouterApplication(server, dispatcher, backends, supervisor)
