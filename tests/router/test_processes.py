"""Offline tests for safe process supervision using fake processes."""
from __future__ import annotations

import subprocess
import unittest

from apps.router.processes import ProcessSpec, ProcessSupervisor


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
