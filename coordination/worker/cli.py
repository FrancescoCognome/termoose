"""Offline inspection CLI. It validates a task but never executes it."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from .core import TaskValidationError, load_task

def main(argv: list[str] | None = None) -> int:
    parser=argparse.ArgumentParser(description="TAB V1-B offline task validator (no execution)")
    sub=parser.add_subparsers(dest="command",required=True)
    validate=sub.add_parser("validate",help="validate a pending task JSON file")
    validate.add_argument("task",type=Path)
    args=parser.parse_args(argv)
    try: task,digest=load_task(args.task)
    except (OSError,TaskValidationError) as exc:
        print(f"INVALID: {exc}",file=sys.stderr); return 2
    print(json.dumps({"valid":True,"task_id":task["task_id"],"sha256":digest,"execution":"not-performed","network":"not-used","goose":"not-invoked"},indent=2))
    return 0

if __name__ == "__main__": raise SystemExit(main())
