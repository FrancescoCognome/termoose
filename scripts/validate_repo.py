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
        except Exception as exc:
            fail(f"{rel}: {type(exc).__name__}: {exc}")


def validate_contract_examples() -> None:
    from jsonschema import Draft202012Validator, FormatChecker, ValidationError

    contract_dir = ROOT / "packages/contracts/v1"
    if not contract_dir.is_dir():
        return

    schema_count = 0
    example_count = 0
    for schema_path in sorted(contract_dir.glob("*-v1.schema.json")):
        schema_count += 1
        stem = schema_path.name.removesuffix("-v1.schema.json")
        try:
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            validator = Draft202012Validator(schema, format_checker=FormatChecker())
        except Exception as exc:
            fail(f"{schema_path.relative_to(ROOT)}: cannot initialize validator: {exc}")
            continue

        for kind in ("valid", "invalid"):
            example_path = contract_dir / "examples" / kind / f"{stem}.json"
            if not example_path.is_file():
                fail(f"{example_path.relative_to(ROOT)}: required {kind} example missing")
                continue
            try:
                example = json.loads(example_path.read_text(encoding="utf-8"))
                validator.validate(example)
                passed = True
            except ValidationError as exc:
                passed = False
                if kind == "valid":
                    fail(f"{example_path.relative_to(ROOT)}: valid example rejected: {exc.message}")
            except Exception as exc:
                passed = False
                fail(f"{example_path.relative_to(ROOT)}: cannot validate example: {exc}")

            if kind == "invalid" and passed:
                fail(f"{example_path.relative_to(ROOT)}: invalid example unexpectedly accepted")
            example_count += 1

    if schema_count == 0:
        fail("packages/contracts/v1: no versioned contract schemas found")
    print(f"Contract examples checked: {example_count}; schemas: {schema_count}.")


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

    for section in ("documentation", "configuration", "recovered_code", "application_code", "test_code"):
        entries = manifest.get(section, [])
        if not isinstance(entries, list):
            fail(f"docs/manifest.json: {section} must be an array")
            continue
        seen: set[str] = set()
        for entry in entries:
            if not isinstance(entry, str) or not entry:
                fail(f"docs/manifest.json: {section} contains a non-string or empty path")
                continue
            if entry in seen:
                fail(f"docs/manifest.json: duplicate {section} entry: {entry}")
                continue
            seen.add(entry)
            target = (manifest_path.parent / entry).resolve()
            if not target.is_relative_to(ROOT):
                fail(f"docs/manifest.json: {section} path escapes repository: {entry}")
            elif not target.is_file():
                fail(f"docs/manifest.json: {section} entry does not exist: {entry}")

    # These are provenance references, not repository-local paths. Validate
    # their shape and uniqueness without requiring the source artifacts in Git.
    for section in ("source_references", "external_audit_references"):
        entries = manifest.get(section, [])
        if not isinstance(entries, list):
            fail(f"docs/manifest.json: {section} must be an array")
            continue
        seen: set[str] = set()
        for entry in entries:
            if not isinstance(entry, str) or not entry.strip():
                fail(f"docs/manifest.json: {section} contains a non-string or empty reference")
                continue
            if entry in seen:
                fail(f"docs/manifest.json: duplicate {section} entry: {entry}")
                continue
            seen.add(entry)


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
    validate_contract_examples()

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
