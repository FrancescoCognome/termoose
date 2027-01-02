"""Tests for the environment-backed router entry point."""
from __future__ import annotations

import unittest
from unittest.mock import patch

from apps.router.serve import (
    AUTH_TOKEN_ENV,
    CLOUD_API_KEY_ENV,
    CLOUD_ENABLED_ENV,
    CLOUD_UNPROTECTED_EGRESS_ENV,
    build_application_from_environment,
)


class RouterServeEnvironmentTests(unittest.TestCase):
    def test_auth_token_is_required_and_must_be_long_ascii_without_whitespace(self) -> None:
        for token in ("", "local", "x" * 31, "x" * 32 + " ", "é" * 40):
            with self.subTest(token_length=len(token)), self.assertRaises(ValueError):
                build_application_from_environment({AUTH_TOKEN_ENV: token})

    def test_cloud_is_disabled_by_default_and_auth_provider_is_injected(self) -> None:
        token = "a" * 43
        environment = {AUTH_TOKEN_ENV: token}
        with patch("apps.router.serve.build_application", return_value=object()) as builder:
            result = build_application_from_environment(environment)

        self.assertIsNotNone(result)
        config = builder.call_args.args[0]
        self.assertFalse(config.cloud_enabled)
        self.assertEqual(config.host, "127.0.0.1")
        self.assertEqual(config.port, 8080)
        self.assertEqual(builder.call_args.kwargs["router_auth_token_provider"](), token)
        self.assertIsNone(builder.call_args.kwargs["api_key_provider"]())

    def test_cloud_requires_explicit_flag_and_api_key(self) -> None:
        token = "b" * 43
        with self.assertRaisesRegex(ValueError, CLOUD_API_KEY_ENV):
            build_application_from_environment({
                AUTH_TOKEN_ENV: token,
                CLOUD_ENABLED_ENV: "true",
            })

        environment = {
            AUTH_TOKEN_ENV: token,
            CLOUD_ENABLED_ENV: "1",
            CLOUD_API_KEY_ENV: "test-groq-key",
        }
        with patch("apps.router.serve.build_application", return_value=object()) as builder:
            build_application_from_environment(environment)

        config = builder.call_args.args[0]
        self.assertTrue(config.cloud_enabled)
        self.assertFalse(config.allow_unprotected_cloud_egress)
        self.assertEqual(builder.call_args.kwargs["api_key_provider"](), "test-groq-key")

    def test_unprotected_cloud_egress_requires_explicit_compatibility_flag(self) -> None:
        environment = {
            AUTH_TOKEN_ENV: "f" * 43,
            CLOUD_ENABLED_ENV: "1",
            CLOUD_API_KEY_ENV: "test-groq-key",
            CLOUD_UNPROTECTED_EGRESS_ENV: "1",
        }
        with patch("apps.router.serve.build_application", return_value=object()) as builder:
            build_application_from_environment(environment)

        config = builder.call_args.args[0]
        self.assertTrue(config.allow_unprotected_cloud_egress)

    def test_invalid_unprotected_cloud_egress_flag_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, CLOUD_UNPROTECTED_EGRESS_ENV):
            build_application_from_environment({
                AUTH_TOKEN_ENV: "g" * 43,
                CLOUD_UNPROTECTED_EGRESS_ENV: "sometimes",
            })

    def test_invalid_cloud_flag_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, CLOUD_ENABLED_ENV):
            build_application_from_environment({
                AUTH_TOKEN_ENV: "c" * 43,
                CLOUD_ENABLED_ENV: "sometimes",
            })

    def test_non_loopback_host_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "loopback"):
            build_application_from_environment({
                AUTH_TOKEN_ENV: "d" * 43,
                "KAI_ROUTER_HOST": "0.0.0.0",
            })

    def test_invalid_port_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "KAI_ROUTER_PORT"):
            build_application_from_environment({
                AUTH_TOKEN_ENV: "e" * 43,
                "KAI_ROUTER_PORT": "not-a-port",
            })


if __name__ == "__main__":
    unittest.main()
