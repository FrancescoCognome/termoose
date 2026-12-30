"""Offline tests for safe process supervision using fake processes."""
from __future__ import annotations

import os
import subprocess
import threading
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

from apps.router.processes import (
    _LOCAL_HEALTH_OPENER,
    ProcessSpec,
    ProcessSupervisor,
    default_health_check,
)


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class FakeProcess:
    next_pid = 100

    def __init__(self, *, terminate_exits=True) -> None:
        self.pid = FakeProcess.next_pid
        FakeProcess.next_pid += 1
        self.returncode = None
        self.terminate_exits = terminate_exits
        self.killed = False
        self.terminated = False

    def poll(self):
        return self.returncode

    def terminate(self):
        self.terminated = True
        if self.terminate_exits:
            self.returncode = -15

    def kill(self):
        self.killed = True
        self.returncode = -9

    def wait(self, timeout=None):
        if self.returncode is None:
            raise subprocess.TimeoutExpired("fake-process", timeout)
        return self.returncode


def spec(route: str, port: int, timeout: float = 3.0) -> ProcessSpec:
    return ProcessSpec(
        route=route,
        command=("/usr/bin/llama-server", "--port", str(port)),
        health_url=f"http://127.0.0.1:{port}/health",
        startup_timeout=timeout,
        poll_interval=1.0,
    )


class ProcessSupervisorTests(unittest.TestCase):
    def test_default_health_check_opener_bypasses_environment_proxies(self) -> None:
        proxy_handlers = [
            handler for handler in _LOCAL_HEALTH_OPENER.handlers
            if isinstance(handler, urllib.request.ProxyHandler)
        ]
        # An empty ProxyHandler suppresses urllib's environment-derived
        # default handler, so the resulting opener has no proxy handler.
        self.assertEqual(proxy_handlers, [])
        redirect_handlers = [
            handler for handler in _LOCAL_HEALTH_OPENER.handlers
            if isinstance(handler, urllib.request.HTTPRedirectHandler)
        ]
        self.assertEqual(len(redirect_handlers), 1)
        self.assertIsNot(type(redirect_handlers[0]), urllib.request.HTTPRedirectHandler)

    def test_default_health_check_rejects_redirect_without_forwarding_request(self) -> None:
        target_hits = []
        redirect_hits = []

        class TargetHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                target_hits.append(self.path)
                self.send_response(200)
                self.end_headers()

            def log_message(self, *_args):
                pass

        class RedirectHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                redirect_hits.append(self.path)
                self.send_response(302)
                self.send_header(
                    "Location",
                    f"http://127.0.0.1:{target.server_port}/health",
                )
                self.end_headers()

            def log_message(self, *_args):
                pass

        target = HTTPServer(("127.0.0.1", 0), TargetHandler)
        redirect = HTTPServer(("127.0.0.1", 0), RedirectHandler)
        threads = [
            threading.Thread(target=server.serve_forever, daemon=True)
            for server in (target, redirect)
        ]
        for thread in threads:
            thread.start()
        try:
            self.assertFalse(
                default_health_check(
                    f"http://127.0.0.1:{redirect.server_port}/health"
                )
            )
            self.assertEqual(redirect_hits, ["/health"])
            self.assertEqual(target_hits, [])
        finally:
            for server in (redirect, target):
                server.shutdown()
                server.server_close()
            for thread in threads:
                thread.join(timeout=2)

    def test_process_spec_freezes_caller_owned_argv_and_environment(self) -> None:
        command = ["/usr/bin/llama-server", "--port", "8086"]
        environment = {"LD_LIBRARY_PATH": "/vendor/lib64"}
        process_spec = ProcessSpec(
            route="coding",
            command=command,
            health_url="http://127.0.0.1:8086/health",
            env=environment,
        )

        command[0] = "/tmp/untrusted"
        environment["LD_PRELOAD"] = "/tmp/untrusted.so"

        self.assertEqual(
            process_spec.command,
            ("/usr/bin/llama-server", "--port", "8086"),
        )
        self.assertEqual(dict(process_spec.env), {"LD_LIBRARY_PATH": "/vendor/lib64"})
        with self.assertRaises(TypeError):
            process_spec.env["LD_PRELOAD"] = "/tmp/untrusted.so"

    def test_starts_direct_argv_without_shell(self) -> None:
        clock = FakeClock()
        calls = []
        checks = iter((False, False, True))

        def health(_url):
            return next(checks, True)

        def popen(command, **kwargs):
            calls.append((command, kwargs))
            return FakeProcess()

        supervisor = ProcessSupervisor(
            {"coding": spec("coding", 8086)},
            health_check=health,
            popen_factory=popen,
            clock=clock,
            sleeper=clock.sleep,
        )
        self.assertTrue(supervisor.ensure("coding"))
        command, kwargs = calls[0]
        self.assertEqual(command, ["/usr/bin/llama-server", "--port", "8086"])
        self.assertFalse(kwargs["shell"])
        self.assertTrue(kwargs["start_new_session"])
        self.assertEqual(kwargs["stderr"], subprocess.STDOUT)

    def test_child_process_receives_only_allowlisted_environment(self) -> None:
        clock = FakeClock()
        calls = []
        checks = iter((False, False, True))

        def health(_url):
            return next(checks, True)

        def popen(command, **kwargs):
            calls.append((command, kwargs))
            return FakeProcess()

        process_spec = ProcessSpec(
            route="coding",
            command=("/usr/bin/llama-server", "--port", "8086"),
            health_url="http://127.0.0.1:8086/health",
            env={"LD_LIBRARY_PATH": "/vendor/lib64"},
            startup_timeout=3.0,
            poll_interval=1.0,
        )
        parent_env = {
            "PATH": "/system/bin",
            "HOME": "/data/user/0/com.termux/files/home",
            "TMPDIR": "/tmp",
            "KAI_ROUTER_KEY": "router-secret",
            "GROQ_API_KEY": "groq-secret",
            "GOOSE_PROVIDER": "unrelated-agent-setting",
        }
        with patch.dict(os.environ, parent_env, clear=True):
            supervisor = ProcessSupervisor(
                {"coding": process_spec}, health_check=health,
                popen_factory=popen, clock=clock, sleeper=clock.sleep,
            )
            self.assertTrue(supervisor.ensure("coding"))

        child_env = calls[0][1]["env"]
        self.assertEqual(child_env["PATH"], "/system/bin")
        self.assertEqual(child_env["HOME"], parent_env["HOME"])
        self.assertEqual(child_env["TMPDIR"], "/tmp")
        self.assertEqual(child_env["LD_LIBRARY_PATH"], "/vendor/lib64")
        self.assertNotIn("KAI_ROUTER_KEY", child_env)
        self.assertNotIn("GROQ_API_KEY", child_env)
        self.assertNotIn("GOOSE_PROVIDER", child_env)
        self.assertEqual(set(child_env), {"PATH", "HOME", "TMPDIR", "LD_LIBRARY_PATH"})

    def test_refuses_to_start_when_another_unmanaged_route_is_healthy(self) -> None:
        calls = []
        supervisor = ProcessSupervisor(
            {"agenda": spec("agenda", 8090), "coding": spec("coding", 8086)},
            health_check=lambda url: url.endswith(":8090/health"),
            popen_factory=lambda *args, **kwargs: calls.append(args),
        )
        self.assertFalse(supervisor.ensure("coding"))
        self.assertEqual(calls, [])

    def test_stops_owned_other_route_before_starting_new_route(self) -> None:
        clock = FakeClock()
        processes = {}
        def health(url):
            route = "agenda" if ":8090/" in url else "coding"
            process = processes.get(route)
            return process is not None and process.poll() is None

        def popen(command, **kwargs):
            route = "agenda" if "8090" in command else "coding"
            process = FakeProcess()
            processes[route] = process
            return process

        supervisor = ProcessSupervisor(
            {"agenda": spec("agenda", 8090), "coding": spec("coding", 8086)},
            health_check=health,
            popen_factory=popen,
            clock=clock,
            sleeper=clock.sleep,
        )
        self.assertTrue(supervisor.ensure("agenda"))
        self.assertTrue(supervisor.ensure("coding"))
        self.assertTrue(processes["agenda"].terminated)
        self.assertFalse(processes["agenda"].poll() is None)

    def test_startup_timeout_stops_only_owned_process(self) -> None:
        clock = FakeClock()
        processes = []

        def popen(command, **kwargs):
            process = FakeProcess()
            processes.append(process)
            return process

        supervisor = ProcessSupervisor(
            {"coding": spec("coding", 8086, timeout=2.0)},
            health_check=lambda _url: False,
            popen_factory=popen,
            clock=clock,
            sleeper=clock.sleep,
        )
        self.assertFalse(supervisor.ensure("coding"))
        self.assertEqual(len(processes), 1)
        self.assertTrue(processes[0].terminated)

    def test_kills_owned_process_after_terminate_timeout(self) -> None:
        process = FakeProcess(terminate_exits=False)
        supervisor = ProcessSupervisor(
            {"coding": spec("coding", 8086)},
            health_check=lambda _url: False,
            popen_factory=lambda *args, **kwargs: process,
        )
        supervisor._processes["coding"] = process
        self.assertTrue(supervisor.stop("coding"))
        self.assertTrue(process.terminated)
        self.assertTrue(process.killed)

    def test_rejects_non_loopback_health_url(self) -> None:
        with self.assertRaises(ValueError):
            ProcessSpec("bad", ("/bin/true",), "http://example.com/health")

    def test_unknown_route_is_not_started(self) -> None:
        supervisor = ProcessSupervisor({"coding": spec("coding", 8086)})
        self.assertFalse(supervisor.ensure("unknown"))


if __name__ == "__main__":
    unittest.main()
