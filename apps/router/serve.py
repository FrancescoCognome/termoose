"""Environment-backed entry point for the maintained Termoose router.

Secrets are supplied by the process environment; this module never reads
credential files, prints secret values, or writes configuration.
"""
from __future__ import annotations

import os
from collections.abc import Mapping
from .application import RouterApplication, RouterRuntimeConfig, build_application

AUTH_TOKEN_ENV = "KAI_ROUTER_KEY"
CLOUD_ENABLED_ENV = "KAI_CLOUD"
CLOUD_API_KEY_ENV = "GROQ_API_KEY"
CLOUD_UNPROTECTED_EGRESS_ENV = "KAI_ALLOW_UNPROTECTED_CLOUD_EGRESS"
MIN_AUTH_TOKEN_LENGTH = 32


def _required_auth_token(environ: Mapping[str, str]) -> str:
    token = environ.get(AUTH_TOKEN_ENV, "")
    if (
        not isinstance(token, str)
        or len(token) < MIN_AUTH_TOKEN_LENGTH
        or not token.isascii()
        or any(character.isspace() for character in token)
    ):
        raise ValueError(
            f"{AUTH_TOKEN_ENV} must contain at least {MIN_AUTH_TOKEN_LENGTH} "
            "ASCII characters without whitespace"
        )
    return token


def _parse_bool(name: str, value: str | None, *, default: bool) -> bool:
    if value is None or value == "":
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be one of: 1/0, true/false, yes/no, on/off")


def _parse_port(environ: Mapping[str, str]) -> int:
    raw = environ.get("KAI_ROUTER_PORT", "8080")
    try:
        port = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("KAI_ROUTER_PORT must be an integer") from exc
    if not 1 <= port <= 65535:
        raise ValueError("KAI_ROUTER_PORT must be between 1 and 65535")
    return port


def build_application_from_environment(
    environ: Mapping[str, str] | None = None,
) -> RouterApplication:
    """Compose the router from explicit environment variables.

    KAI_ROUTER_KEY is mandatory. Cloud routing is disabled unless KAI_CLOUD is
    explicitly enabled; when enabled, GROQ_API_KEY is mandatory. Unprotected
    cloud egress additionally requires the explicit
    KAI_ALLOW_UNPROTECTED_CLOUD_EGRESS compatibility flag until a trusted
    cloud PII gate is injected by the application.
    """
    env = os.environ if environ is None else environ
    _required_auth_token(env)
    cloud_enabled = _parse_bool(CLOUD_ENABLED_ENV, env.get(CLOUD_ENABLED_ENV), default=False)
    groq_key = env.get(CLOUD_API_KEY_ENV, "")
    if cloud_enabled and (not isinstance(groq_key, str) or not groq_key.strip()):
        raise ValueError(f"{CLOUD_API_KEY_ENV} is required when {CLOUD_ENABLED_ENV}=1")
    allow_unprotected_cloud_egress = _parse_bool(
        CLOUD_UNPROTECTED_EGRESS_ENV,
        env.get(CLOUD_UNPROTECTED_EGRESS_ENV),
        default=False,
    )

    host = env.get("KAI_ROUTER_HOST", "127.0.0.1")
    port = _parse_port(env)
    config = RouterRuntimeConfig(
        host=host,
        port=port,
        cloud_enabled=cloud_enabled,
        allow_unprotected_cloud_egress=allow_unprotected_cloud_egress,
    )
    return build_application(
        config,
        api_key_provider=lambda: env.get(CLOUD_API_KEY_ENV),
        router_auth_token_provider=lambda: env.get(AUTH_TOKEN_ENV),
    )


def main() -> int:
    """Start the maintained router; Ctrl-C performs an orderly shutdown."""
    app = build_application_from_environment()
    host, port = app.server.server_address[:2]
    print(
        f"Termoose router listening on {host}:{port}; cloud route enabled: "
        f"{app.dispatcher.cloud_enabled}; PII gate configured: "
        f"{app.dispatcher.cloud_pii_gate is not None}; unprotected bypass: "
        f"{app.dispatcher.allow_unprotected_cloud_egress}",
        flush=True,
    )
    try:
        app.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.shutdown()
    return 0
