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


def reject_duplicate_json_keys(pairs):
    """Reject duplicate keys instead of silently accepting the last JSON value."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def validate_json_and_yaml(files: list[Path]) -> None:
    import yaml
    from jsonschema import Draft202012Validator

    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
            if path.suffix == ".json":
                data = json.loads(text, object_pairs_hook=reject_duplicate_json_keys)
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
            schema = json.loads(schema_path.read_text(encoding="utf-8"), object_pairs_hook=reject_duplicate_json_keys)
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
                example = json.loads(example_path.read_text(encoding="utf-8"), object_pairs_hook=reject_duplicate_json_keys)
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
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"), object_pairs_hook=reject_duplicate_json_keys)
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


def validate_manifest_coverage(files: list[Path]) -> None:
    manifest_path = ROOT / "docs/manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"), object_pairs_hook=reject_duplicate_json_keys)
    except Exception:
        return  # validate_manifest reports the parse/read failure

    declared = set(manifest.get("documentation", []))
    actual = {
        path.relative_to(manifest_path.parent).as_posix()
        for path in files
        if path.is_file()
        and path.suffix.lower() == ".md"
        and path.is_relative_to(manifest_path.parent)
    }
    for path in sorted(actual - declared):
        fail(f"docs/manifest.json: documentation file is not indexed: {path}")
    for path in sorted(declared - actual):
        fail(f"docs/manifest.json: indexed documentation is not a tracked Markdown file: {path}")

    expected_statuses = {
        "documentation_consolidation": "complete",
        "knowledge_base_convergence": "complete",
        "code_migration": "partial",
        "implementation": "partial",
        "runtime_execution": "not_verified",
    }
    for key, expected in expected_statuses.items():
        actual_status = manifest.get(key)
        if actual_status != expected:
            fail(
                f"docs/manifest.json: {key} must be {expected!r}, "
                f"got {actual_status!r}"
            )
    semantics = manifest.get("status_semantics")
    if not isinstance(semantics, dict):
        fail("docs/manifest.json: status_semantics must be an object")
    else:
        for key in expected_statuses:
            if not isinstance(semantics.get(key), str) or not semantics[key].strip():
                fail(f"docs/manifest.json: status_semantics.{key} must be non-empty text")



def validate_documentation_catalog() -> None:
    """Validate catalog/manifest coverage and the provenance links between documents."""
    manifest_path = ROOT / "docs/manifest.json"
    catalog_path = ROOT / "docs/documentation_catalog.json"
    if not manifest_path.is_file():
        return  # validate_manifest reports the missing manifest
    if not catalog_path.is_file():
        fail("docs/documentation_catalog.json: missing")
        return
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"), object_pairs_hook=reject_duplicate_json_keys)
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"), object_pairs_hook=reject_duplicate_json_keys)
    except Exception as exc:
        fail(f"docs/documentation_catalog.json: cannot read catalog/manifest: {exc}")
        return
    if not isinstance(manifest, dict) or not isinstance(catalog, dict):
        fail("docs/documentation_catalog.json: manifest and catalog must be objects")
        return

    manifest_docs = manifest.get("documentation")
    if not isinstance(manifest_docs, list) or any(
        not isinstance(item, str) or not item for item in manifest_docs
    ):
        fail("docs/manifest.json: documentation must be an array of non-empty paths")
        return
    expected_paths = {f"docs/{item}" for item in manifest_docs}
    if len(expected_paths) != len(manifest_docs):
        fail("docs/manifest.json: documentation contains duplicate paths")

    catalog_ref = manifest.get("documentation_catalog")
    if catalog_ref != "documentation_catalog.json":
        fail("docs/manifest.json: documentation_catalog must point to documentation_catalog.json")

    vocabulary = catalog.get("status_vocabulary")
    if not isinstance(vocabulary, list) or not vocabulary or any(
        not isinstance(item, str) or not item for item in vocabulary
    ):
        fail("docs/documentation_catalog.json: status_vocabulary must be a non-empty string array")
        vocabulary = []

    supported_statuses = {
        "CANONICO", "DA_CLASSIFICARE", "EVIDENZA_STORICA",
        "SUPERATO_O_STORICO", "REGISTRO", "PROPOSTA",
    }
    for status in vocabulary:
        if status not in supported_statuses:
            fail(f"docs/documentation_catalog.json: unsupported status in status_vocabulary: {status}")

    review_vocabulary = catalog.get("content_review_vocabulary")
    if not isinstance(review_vocabulary, list) or not review_vocabulary or any(
        not isinstance(item, str) or not item for item in review_vocabulary
    ):
        fail("docs/documentation_catalog.json: content_review_vocabulary must be a non-empty string array")
        review_vocabulary = []

    entries = catalog.get("entries")
    if not isinstance(entries, list):
        fail("docs/documentation_catalog.json: entries must be an array")
        return

    docs_root = (ROOT / "docs").resolve()
    seen: set[str] = set()
    counts = {
        "canonical_entries": 0,
        "pending_entries": 0,
        "historical_entries": 0,
        "registry_entries": 0,
        "proposal_entries": 0,
        "unclassified_entries": 0,
        "content_review_pending_entries": 0,
        "content_reviewed_entries": 0,
        "authored_or_reconciled_entries": 0,
        "distilled_entries": 0,
        "superseded_entries": 0,
    }
    for index, entry in enumerate(entries):
        prefix = f"docs/documentation_catalog.json: entries[{index}]"
        if not isinstance(entry, dict):
            fail(f"{prefix} must be an object")
            continue
        path = entry.get("path")
        if not isinstance(path, str) or not path or path.startswith("/") or ".." in Path(path).parts:
            fail(f"{prefix}.path must be a safe repository-relative path")
            continue
        if path in seen:
            fail(f"docs/documentation_catalog.json: duplicate catalog path: {path}")
            continue
        seen.add(path)
        target = (ROOT / path).resolve()
        if not target.is_relative_to(docs_root):
            fail(f"docs/documentation_catalog.json: path escapes docs/: {path}")
        elif not target.is_file():
            fail(f"docs/documentation_catalog.json: indexed document does not exist: {path}")
        elif target.suffix.lower() != ".md":
            fail(f"docs/documentation_catalog.json: catalog entries must refer to Markdown: {path}")

        status = entry.get("status")
        if not isinstance(status, str) or status not in vocabulary:
            fail(f"{prefix}.status is not in status_vocabulary")
            continue
        if status == "CANONICO":
            counts["canonical_entries"] += 1
            if not isinstance(entry.get("canonical_source"), str) or not entry["canonical_source"]:
                fail(f"{prefix}: CANONICO entries require canonical_source")
        elif status == "DA_CLASSIFICARE":
            counts["pending_entries"] += 1
            counts["unclassified_entries"] += 1
        elif status in {"EVIDENZA_STORICA", "SUPERATO_O_STORICO"}:
            counts["historical_entries"] += 1
        elif status == "REGISTRO":
            counts["registry_entries"] += 1
        elif status == "PROPOSTA":
            counts["proposal_entries"] += 1
        else:
            fail(f"{prefix}.status has no coverage counter")

        for field in ("domain", "role", "distillation_status", "classified_at", "content_review_status"):
            value = entry.get(field)
            if not isinstance(value, str) or not value.strip():
                fail(f"{prefix}.{field} must be non-empty text")
        review_status = entry.get("content_review_status")
        if not isinstance(review_status, str) or review_status not in review_vocabulary:
            fail(f"{prefix}.content_review_status is not in content_review_vocabulary")
        elif review_status == "classification_only_content_review_pending":
            counts["content_review_pending_entries"] += 1
        elif review_status == "content_reviewed":
            counts["content_reviewed_entries"] += 1
        elif review_status == "authored_or_reconciled":
            counts["authored_or_reconciled_entries"] += 1
        elif review_status == "distilled":
            counts["distilled_entries"] += 1
        elif review_status == "superseded_by_canonical":
            counts["superseded_entries"] += 1
        else:
            fail(f"{prefix}.content_review_status has no coverage counter")

        status_recorded_at = entry.get("content_status_recorded_at")
        if review_status == "classification_only_content_review_pending":
            if status_recorded_at is not None:
                fail(f"{prefix}.content_status_recorded_at must be null while content review is pending")
        elif not isinstance(status_recorded_at, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", status_recorded_at):
            fail(f"{prefix}.content_status_recorded_at must use YYYY-MM-DD for completed content status")

        classified_at = entry.get("classified_at")
        if isinstance(classified_at, str) and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", classified_at):
            fail(f"{prefix}.classified_at must use YYYY-MM-DD")

        for field in ("canonical_source", "distilled_into"):
            reference = entry.get(field)
            if reference is None:
                continue
            if not isinstance(reference, str) or reference not in expected_paths:
                fail(f"{prefix}.{field} must reference a path in manifest.documentation")
                continue
            reference_path = (ROOT / reference).resolve()
            if not reference_path.is_relative_to(docs_root) or not reference_path.is_file():
                fail(f"{prefix}.{field} target does not exist: {reference}")

    for missing in sorted(expected_paths - seen):
        fail(f"docs/documentation_catalog.json: documentation missing from catalog: {missing}")
    for extra in sorted(seen - expected_paths):
        fail(f"docs/documentation_catalog.json: catalog path is not in manifest: {extra}")

    coverage = catalog.get("coverage")
    if not isinstance(coverage, dict):
        fail("docs/documentation_catalog.json: coverage must be an object")
        return
    expected_counts = {
        "manifest_document_count": len(expected_paths),
        "tracked_entries": len(entries),
        **counts,
    }
    for key, expected in expected_counts.items():
        if coverage.get(key) != expected:
            fail(
                f"docs/documentation_catalog.json: coverage.{key} must be {expected}, "
                f"got {coverage.get(key)!r}"
            )
    if coverage.get("catalog_self_excluded") is not True:
        fail("docs/documentation_catalog.json: coverage.catalog_self_excluded must be true")

    nominal_complete = catalog.get("nominal_classification_complete")
    if type(nominal_complete) is not bool:
        fail("docs/documentation_catalog.json: nominal_classification_complete must be boolean")
    elif nominal_complete != (counts["pending_entries"] == 0):
        fail("docs/documentation_catalog.json: nominal_classification_complete does not match unclassified entry count")

    content_complete = catalog.get("content_review_complete")
    if type(content_complete) is not bool:
        fail("docs/documentation_catalog.json: content_review_complete must be boolean")
    elif content_complete != (counts["content_review_pending_entries"] == 0):
        fail("docs/documentation_catalog.json: content_review_complete does not match pending content review count")


def markdown_heading_anchors(text: str) -> set[str]:
    anchors: set[str] = set()
    counts: dict[str, int] = {}
    for line in text.splitlines():
        match = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", line)
        if not match:
            continue
        heading = match.group(1).strip().lower()
        heading = re.sub(r"`([^`]*)`", r"\1", heading)
        slug = re.sub(r"[^\w\- ]", "", heading, flags=re.UNICODE)
        slug = re.sub(r"\s+", "-", slug.strip())
        count = counts.get(slug, 0)
        counts[slug] = count + 1
        anchors.add(slug if count == 0 else f"{slug}-{count}")
    return anchors


def validate_markdown_links(files: list[Path]) -> None:
    # Validate local file targets and heading fragments; external URLs are ignored.
    link_re = re.compile(r"!??\[[^\]]*\]\(([^)]+)\)")
    for path in files:
        if path.suffix.lower() != ".md":
            continue
        rel = path.relative_to(ROOT).as_posix()
        source = path.read_text(encoding="utf-8")
        for raw in link_re.findall(source):
            target = raw.strip().split(maxsplit=1)[0].strip("<>")
            if not target or target.startswith(("http://", "https://", "mailto:")):
                continue
            target_path, separator, fragment = target.partition("#")
            target_path = target_path.split("?", 1)[0]
            candidate = (path.parent / target_path).resolve() if target_path else path
            if not candidate.exists():
                fail(f"{rel}: broken local Markdown link: {raw}")
                continue
            if separator and fragment and candidate.is_file() and candidate.suffix.lower() == ".md":
                try:
                    anchors = markdown_heading_anchors(candidate.read_text(encoding="utf-8"))
                    if fragment not in anchors:
                        fail(f"{rel}: broken Markdown heading anchor: {raw}")
                except Exception as exc:
                    fail(f"{rel}: cannot inspect Markdown anchor target {raw}: {exc}")



def validate_repository_hygiene(files: list[Path]) -> None:
    """Enforce lightweight anti-recidive rules for maintained documentation."""
    docs_root = (ROOT / "docs").resolve()
    archive_root = (docs_root / "archive").resolve()
    decisions_path = docs_root / "DECISIONS.md"

    if decisions_path.is_file():
        decision_text = decisions_path.read_text(encoding="utf-8")
        headings = re.findall(
            r"(?m)^#{2,3}\s+(D-\d{3})\s*[—-]",
            decision_text,
        )
        seen_headings: set[str] = set()
        for decision_id in headings:
            if decision_id in seen_headings:
                fail(f"docs/DECISIONS.md: duplicate decision heading {decision_id}")
            seen_headings.add(decision_id)

        table_rows = re.findall(
            r"(?m)^\|\s*(D-\d{3})\s*\|",
            decision_text,
        )
        seen_table_ids: set[str] = set()
        for decision_id in table_rows:
            if decision_id in seen_table_ids:
                fail(f"docs/DECISIONS.md: duplicate decision table ID {decision_id}")
            seen_table_ids.add(decision_id)

    dated_name = re.compile(r"(?<!\d)20\d{2}(?:-\d{2}-\d{2}|\d{4})(?!\d)")
    volatile_patterns = (
        re.compile(r"(?im)\bhead corrente\b[^\n]{0,80}(?:\b[0-9a-f]{7,40}\b|#\d+)"),
        re.compile(r"(?im)\bDraft PR\s+#\d+\s+(?:is|è)\b"),
        re.compile(r"(?im)\brun\s+#?\d{8,}\b"),
        re.compile(r"(?im)\breview\s+Codex\b"),
    )

    for path in files:
        if not path.is_file() or path.suffix.lower() != ".md":
            continue
        resolved = path.resolve()
        if not resolved.is_relative_to(docs_root) or resolved.is_relative_to(archive_root):
            continue

        rel = path.relative_to(ROOT).as_posix()
        if dated_name.search(path.name):
            fail(f"{rel}: dated documentation filenames must be moved to docs/archive/")

        try:
            content = path.read_text(encoding="utf-8")
        except Exception as exc:
            fail(f"{rel}: cannot read documentation for hygiene checks: {exc}")
            continue

        lines = content.splitlines()
        if rel != "docs/README.md":
            header = "\n".join(lines[:12])
            if not re.search(r"(?im)^\s*(?:\*\*)?Stato(?:\*\*)?\s*:", header):
                fail(f"{rel}: required Stato header missing from the first 12 lines")

        if len(lines) > 900:
            fail(f"{rel}: maintained document exceeds 900 lines ({len(lines)})")

        for pattern in volatile_patterns:
            if pattern.search(content):
                fail(f"{rel}: volatile repository status must live in a PR or issue, not documentation")
                break


def main() -> int:
    files = tracked_files()
    validate_json_and_yaml([p for p in files if p.is_file() and p.suffix in {".json", ".yaml", ".yml"}])
    validate_manifest()
    validate_manifest_coverage(files)
    validate_documentation_catalog()
    validate_repository_hygiene(files)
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
