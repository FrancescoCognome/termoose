"""Owned subprocess lifecycle for local model backends.

Commands are always argv arrays (never shell=True). The supervisor terminates
only Popen instances it created and refuses to start a route when another
known route is already healthy but unmanaged.
"""
from __future__ import annotations

import os
import subprocess
import threading
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any, Callable, Mapping

from .providers import build_local_opener


# Minimal Termux runtime environment for local model backends. In particular,
# never inherit KAI_ROUTER_KEY, GROQ_API_KEY or unrelated agent credentials.
PROCESS_ENV_ALLOWLIST = frozenset({
    "PATH", "HOME", "TMPDIR", "TMP", "TEMP", "PREFIX",
    "ANDROID_DATA", "ANDROID_ROOT", "LANG", "LC_ALL", "TERM",
})

# Health URLs are validated as loopback-only; do not let environment proxies
# redirect these local readiness probes to an external service.
_LOCAL_HEALTH_OPENER = build_local_opener()


@dataclass(frozen=True)
class ProcessSpec:
    route: str
    command: tuple[str, ...]
    health_url: str
    cwd: str | None = None
    env: Mapping[str, str] = field(default_factory=dict)
    log_path: str | None = None
    startup_timeout: float = 120.0
    poll_interval: float = 1.0
    stop_timeout: float = 5.0

    def __post_init__(self) -> None:
        # Frozen dataclasses do not recursively freeze caller-owned containers.
        # Snapshot argv and environment before the supervisor can launch them.
        if not isinstance(self.command, (tuple, list)):
            raise ValueError("process command must be a tuple or list of argv strings")
        command = tuple(self.command)
        if not self.route or not command or any(not isinstance(arg, str) or not arg for arg in command):
            raise ValueError("route and non-empty argv command are required")
        if not isinstance(self.env, Mapping):
            raise ValueError("process environment must be a mapping")
        environment = dict(self.env)
        if any(
            not isinstance(key, str) or not key or "=" in key or "\x00" in key
            or not isinstance(value, str) or "\x00" in value
            for key, value in environment.items()
        ):
            raise ValueError("process environment keys and values must be valid strings")
        object.__setattr__(self, "command", command)
        object.__setattr__(self, "env", MappingProxyType(environment))
        if self.startup_timeout <= 0 or self.poll_interval <= 0 or self.stop_timeout <= 0:
            raise ValueError("process timeouts must be positive")
        parsed = urllib.parse.urlparse(self.health_url)
        if parsed.scheme != "http" or not parsed.hostname or parsed.path != "/health":
            raise ValueError("health URL must be an HTTP loopback /health endpoint")
        hostname = parsed.hostname.lower()
        loopback = hostname == "localhost"
        try:
            import ipaddress
            loopback = loopback or ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            pass
        if not loopback or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("health URL must use loopback without credentials or query")


def default_health_check(url: str, timeout: float = 2.0) -> bool:
    request = urllib.request.Request(url, method="GET")
    response = None
    try:
        response = _LOCAL_HEALTH_OPENER.open(request, timeout=timeout)
        return 200 <= response.getcode() < 300
    except Exception:
        return False
    finally:
        if response is not None:
            response.close()


class ProcessSupervisor:
    """Serializes local model lifecycle and owns only its own child processes."""

    def __init__(
        self,
        specs: Mapping[str, ProcessSpec],
        *,
        health_check: Callable[[str], bool] = default_health_check,
        popen_factory: Callable[..., Any] = subprocess.Popen,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self.specs = dict(specs)
        if any(route != spec.route for route, spec in self.specs.items()):
            raise ValueError("process spec mapping keys must match spec.route")
        self.health_check = health_check
        self.popen_factory = popen_factory
        self.clock = clock
        self.sleeper = sleeper
        self._processes: dict[str, Any] = {}
        self._lock = threading.RLock()

    def _healthy(self, url: str) -> bool:
        try:
            return bool(self.health_check(url))
        except Exception:
            return False

    def _stop_process(self, route: str) -> None:
        process = self._processes.pop(route, None)
        if process is None or process.poll() is not None:
            return
        try:
            process.terminate()
            process.wait(timeout=self.specs[route].stop_timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            try:
                process.wait(timeout=self.specs[route].stop_timeout)
            except subprocess.TimeoutExpired:
                pass
        except OSError:
            pass

    def stop(self, route: str) -> bool:
        with self._lock:
            existed = route in self._processes
            self._stop_process(route)
            return existed

    def stop_all(self) -> None:
        with self._lock:
            for route in list(self._processes):
                self._stop_process(route)

    def ensure(self, route: str) -> bool:
        with self._lock:
            spec = self.specs.get(route)
            if spec is None:
                return False

            # Stop only processes owned by this supervisor.
            for other_route in list(self._processes):
                if other_route != route:
                    self._stop_process(other_route)

            # Never kill an unmanaged process. If another known model endpoint
            # is active, fail closed rather than starting a second heavy model.
            for other_route, other_spec in self.specs.items():
                if other_route != route and self._healthy(other_spec.health_url):
                    return False

            if self._healthy(spec.health_url):
                return True

            process = self._processes.get(route)
            if process is not None and process.poll() is not None:
                self._processes.pop(route, None)
                process = None

            if process is None:
                env = {
                    key: value for key, value in os.environ.items()
                    if key in PROCESS_ENV_ALLOWLIST
                }
                # ProcessSpec is trusted local configuration; its explicit
                # values override the small inherited runtime allowlist.
                env.update(dict(spec.env))
                stdout: Any = subprocess.DEVNULL
                log_handle = None
                try:
                    if spec.log_path:
                        log_path = Path(spec.log_path).expanduser()
                        log_path.parent.mkdir(parents=True, exist_ok=True)
                        log_handle = log_path.open("ab")
                        stdout = log_handle
                    process = self.popen_factory(
                        list(spec.command),
                        cwd=spec.cwd,
                        env=env,
                        stdout=stdout,
                        stderr=subprocess.STDOUT,
                        shell=False,
                        start_new_session=True,
                    )
                    self._processes[route] = process
                except Exception:
                    return False
                finally:
                    if log_handle is not None:
                        log_handle.close()

            deadline = self.clock() + spec.startup_timeout
            while self.clock() < deadline:
                if self._healthy(spec.health_url):
                    return True
                if process.poll() is not None:
                    self._processes.pop(route, None)
                    return False
                self.sleeper(spec.poll_interval)

            self._stop_process(route)
            return False
