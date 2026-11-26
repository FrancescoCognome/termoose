"""Offline tests for command-bound, one-shot approval challenges."""
from __future__ import annotations

import unittest

from apps.router.approvals import ApprovalRegistry


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


class ApprovalRegistryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.clock = Clock()
        self.tokens = iter(("token-one", "token-two"))
        self.registry = ApprovalRegistry(
            ttl_seconds=120,
            token_factory=lambda: next(self.tokens),
            clock=self.clock,
        )

    def test_exact_command_and_scope_are_required(self) -> None:
        challenge = self.registry.issue("rm -rf /tmp/demo", "conversation-A")
        self.assertFalse(self.registry.consume(challenge.token, "rm -rf /tmp/other", "conversation-A"))
        self.assertFalse(self.registry.consume(challenge.token, "rm -rf /tmp/demo", "conversation-B"))
        self.assertTrue(self.registry.consume(challenge.token, "rm -rf /tmp/demo", "conversation-A"))

    def test_approval_is_single_use(self) -> None:
        challenge = self.registry.issue("reboot", "conversation-A")
        self.assertTrue(self.registry.consume(challenge.token, "reboot", "conversation-A"))
        self.assertFalse(self.registry.consume(challenge.token, "reboot", "conversation-A"))

    def test_expired_approval_is_rejected(self) -> None:
        challenge = self.registry.issue("shutdown now", "conversation-A")
        self.clock.now += 120
        self.assertFalse(self.registry.consume(challenge.token, "shutdown now", "conversation-A"))

    def test_revoke_invalidates_pending_approval(self) -> None:
        challenge = self.registry.issue("mkfs.ext4 /dev/sda", "conversation-A")
        self.assertTrue(self.registry.revoke(challenge.token))
        self.assertFalse(self.registry.consume(challenge.token, "mkfs.ext4 /dev/sda", "conversation-A"))

    def test_empty_command_or_scope_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.registry.issue("", "conversation-A")
        with self.assertRaises(ValueError):
            self.registry.issue("reboot", " ")


if __name__ == "__main__":
    unittest.main()
