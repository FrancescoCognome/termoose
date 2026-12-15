"""Read-only CLI for the Termux-to-Android isolated bridge probe."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
import sys

from .android_bridge import AndroidBridgeError, AndroidBridgeClient
from .android_bridge_transport import TermuxActivityTransport


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="TAB read-only Android bridge probe; never invokes Goose or runs tasks"
    )
    parser.add_argument(
        "operation",
        nargs="?",
        choices=("status", "isolated_probe"),
        default="isolated_probe",
        help="read-only probe operation (default: isolated_probe)",
    )
    args = parser.parse_args(argv)

    try:
        result = AndroidBridgeClient(TermuxActivityTransport()).request(args.operation)
    except (AndroidBridgeError, OSError, ValueError, TypeError) as exc:
        print(f"TAB BRIDGE ERROR: {exc}", file=sys.stderr)
        return 2

    payload = {
        "operation": result.operation,
        "status": "ok",
        "result": asdict(result),
        "execution": "not-performed",
        "goose": "not-invoked",
        "network": "not-used",
    }
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
