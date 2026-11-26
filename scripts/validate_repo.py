#!/usr/bin/env python3
"""Static repository validation; deliberately does not execute Termux/runtime code."""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ERRORS: list[str] = []


def fail(message: str) -> None:
    ERRORS.append(message)


def tracked_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, check=True, text=True, capture_output=True
    )
    return [ROOT / line for line in result.stdout.splitlines() if line]


def validate_json_and_yaml(files: list[Path]) -> None:
    import yaml
    from jsonschema import Draft202012Validator

    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
            if path.suffix == ".json":
                data = json.loads(text)
                if path.name.endswith(".schema.json"):
                    Draft202012Validator.check_schema(data)
            elif path.suffix in {".yaml", ".yml"}:
                yaml.safe_load(text)
        except Exception as exc:  # report every malformed manifest in one run
            fail(f"{rel}: {type(exc).__name__}: {exc}")


def validate_manifest() -> None:
    manifest_path = ROOT / "docs/manifest.json"
    if not manifest_path.exists():
        fail("docs/manifest.json: missing")
        return
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"docs/manifest.json: {exc}")
        return

    for section in ("documentation", "configuration", "recovered_code"):
        for entry in manifest.get(section, []):
            target = (manifest_path.parent / entry).resolve()
            if not target.is_file():
                fail(f"docs/manifest.json: {section} entry does not exist: {entry}")


def validate_markdown_links(files: list[Path]) -> None:
    # Validate local file targets; external URLs and pure anchors are ignored.
    link_re = re.compile(r"!??\[[^\]]*\]\(([^)]+)\)")
    for path in files:
        if path.suffix.lower() != ".md":
            continue
        rel = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        for raw in link_re.findall(text):
            target = raw.strip().split(maxsplit=1)[0].strip("<>")
            if not target or target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target = target.split("#", 1)[0].split("?", 1)[0]
            if not target:
                continue
            candidate = (path.parent / target).resolve()
            if not candidate.exists():
                fail(f"{rel}: broken local Markdown link: {raw}")


def main() -> int:
    files = tracked_files()
    validate_json_and_yaml([p for p in files if p.is_file() and p.suffix in {".json", ".yaml", ".yml"}])
    validate_manifest()
    validate_markdown_links([p for p in files if p.is_file()])

    py_files = [p for p in files if p.is_file() and p.suffix == ".py"]
    for path in py_files:
        result = subprocess.run(
            [sys.executable, "-m", "py_compile", str(path)],
            cwd=ROOT, text=True, capture_output=True,
        )
        if result.returncode:
            fail(f"{path.relative_to(ROOT)}: Python syntax error: {result.stderr.strip()}")

    # Reconstructed historical router is stored compressed to keep the archive compact.
    for path in [p for p in files if p.is_file() and p.name.endswith(".py.gz")]:
        rel = path.relative_to(ROOT).as_posix()
        try:
            source = gzip.decompress(path.read_bytes()).decode("utf-8")
            compile(source, rel, "exec")
            hash_path = path.with_name("router-last-tested.sha256")
            expected = re.search(
                r"SHA256 \(decompressed Python source\): ([0-9a-f]{64})",
                hash_path.read_text(encoding="utf-8"),
            ).group(1)
            actual = hashlib.sha256(source.encode("utf-8")).hexdigest()
            if actual != expected:
                fail(f"{rel}: decompressed source SHA256 mismatch ({actual})")
        except Exception as exc:
            fail(f"{rel}: compressed Python source validation failed: {exc}")

    shell_files = [p for p in files if p.is_file() and p.suffix == ".sh"]
    for path in shell_files:
        result = subprocess.run(
            ["bash", "-n", str(path)], cwd=ROOT, text=True, capture_output=True
        )
        if result.returncode:
            fail(f"{path.relative_to(ROOT)}: shell syntax error: {result.stderr.strip()}")

    if ERRORS:
        print("Repository validation failed:")
        for error in ERRORS:
            print(f" - {error}")
        return 1
    print(
        f"Repository validation passed: {len(files)} tracked files; "
        f"{len(py_files)} Python files; {len(shell_files)} shell files."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
