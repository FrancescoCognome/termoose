"""Conservative ProcessSpec definitions derived from the 2026-11-26 Termux capture.

Only single-process routes are represented here. Chat (llama-server + proxy)
and the d1 classifier are deliberately excluded until their multi-process
lifecycle is modelled explicitly. This module is configuration only: importing
it does not inspect the device, start a process, or modify runtime state.
"""
from __future__ import annotations

from pathlib import Path

from .processes import ProcessSpec


def build_termux_process_specs(home: str | Path | None = None) -> dict[str, ProcessSpec]:
    """Build the verified-shape Agenda and Coding argv specs for Termux.

    Paths and flags mirror the captured start-gemma-cal.sh and
    start-minicpm.sh. Model file existence and llama.cpp build compatibility
    must still be checked on the target device before deployment.
    """
    root = Path(home).expanduser() if home is not None else Path.home()
    llama = root / "llama.cpp"
    scripts = root / "kai-ecosystem" / "scripts"
    logs = root / "kai-ecosystem" / "logs"

    agenda = ProcessSpec(
        route="agenda",
        command=(
            str(llama / "build" / "bin" / "llama-server"),
            "-m", str(llama / "models" / "agenda" / "gemma-cal-e4b-Q4_K_M.gguf"),
            "-ngl", "99", "-c", "4096", "-t", "4", "--jinja",
            "--port", "8090", "--host", "127.0.0.1",
        ),
        cwd=str(llama),
        env={"LD_LIBRARY_PATH": ""},
        health_url="http://127.0.0.1:8090/health",
        log_path=str(logs / "gemma-cal.log"),
        startup_timeout=300.0,
        poll_interval=2.0,
        stop_timeout=10.0,
    )
    coding = ProcessSpec(
        route="coding",
        command=(
            str(llama / "build" / "bin" / "llama-server"),
            "-m", str(llama / "models" / "gpu-termux" / "coding" / "MiniCPM5-2B-Q8_0.gguf"),
            "-ngl", "99", "--load-mode", "none",
            "-c", "8192", "-t", "4",
            "-ctk", "f16", "-ctv", "f16", "-fa", "off",
            "--temp", "0.9", "--top-p", "0.95", "--min-p", "0.0",
            "--repeat-penalty", "1.1", "--jinja",
            "--port", "8086", "--host", "127.0.0.1",
        ),
        cwd=str(llama),
        env={"LD_LIBRARY_PATH": "/vendor/lib64"},
        health_url="http://127.0.0.1:8086/health",
        log_path=str(logs / "minicpm.log"),
        startup_timeout=200.0,
        poll_interval=2.0,
        stop_timeout=10.0,
    )
    return {"agenda": agenda, "coding": coding}
