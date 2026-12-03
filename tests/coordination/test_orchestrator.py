from __future__ import annotations

from dataclasses import replace
import unittest

from coordination.worker.core import validate_task
from coordination.worker.orchestrator import PlanningError, plan_digest, plan_task, validate_changed_paths
from coordination.worker.policy import LocalPolicy


def task():
    return {
        "schema_version": "1.0",
        "task_id": "TAB-20261129-001",
        "status": "pending",
        "created_at": "2026-11-29T08:00:00+01:00",
        "created_by": "chatgpt",
        "assigned_to": "goose",
        "priority": "normal",
        "title": "Local policy planner test",
        "objective": "Verify local policy is independent from remote task instructions.",
        "scope": {"include": ["docs/**"], "exclude": ["docs/safe/private/**"]},
        "acceptance_criteria": ["Planning remains fail-closed."],
        "constraints": [],
        "requested_checks": ["repository-validation"],
        "publication": "pull_request",
        "runtime_changes": False,
    }


def policy():
    return LocalPolicy(
        policy_id="ci-default-v1",
        allowed_checks=("repository-validation", "coordination-tests"),
        allowed_include=("docs/safe/**",),
        required_checks=("repository-validation",),
        denied_paths=("docs/safe/credentials/**",),
        max_changed_files=8,
        max_runtime_seconds=90,
        max_output_bytes=4096,
    )


class LocalPolicyPlannerTests(unittest.TestCase):
    def test_task_cannot_select_unapproved_base_ref(self):
        value = task()
        value["base_ref"] = "release/unapproved"
        with self.assertRaises(PlanningError):
            plan_task(value, task_sha256="a" * 64, policy=policy())

    def test_locally_allowlisted_base_ref_is_bound_to_plan(self):
        value = task()
        value["base_ref"] = "release/2026"
        local = LocalPolicy(
            policy_id="ci-default-v1",
            allowed_checks=("repository-validation", "coordination-tests"),
            allowed_include=("docs/safe/**",),
            required_checks=("repository-validation",),
            allowed_base_refs=("main", "release/2026"),
        )
        plan = plan_task(value, task_sha256="a" * 64, policy=local)
        self.assertEqual(plan.base_ref, "release/2026")

    def test_changed_path_validation_rejects_plan_base_ref_mutation(self):
        plan = plan_task(task(), task_sha256="a" * 64, policy=policy())
        altered = replace(plan, base_ref="release/unapproved")
        with self.assertRaises(PlanningError):
            validate_changed_paths(
                ["docs/safe/readme.md"], plan=altered, policy=policy(),
                task=task(), task_sha256="a" * 64,
            )

    def test_plan_is_bound_to_local_policy_and_task_hash(self):
        plan = plan_task(task(), task_sha256="a" * 64, policy=policy())
        self.assertEqual(plan.approved_checks, ("repository-validation",))
        self.assertEqual(plan.policy_id, "ci-default-v1")
        self.assertEqual(plan.execution, "not-performed")
        self.assertEqual(plan.goose, "not-invoked")
        self.assertEqual(plan.publication, "not-authorized")
        self.assertEqual(len(plan_digest(plan)), 64)

    def test_task_cannot_suppress_mandatory_local_check(self):
        value = task()
        value["requested_checks"] = []
        plan = plan_task(value, task_sha256="a" * 64, policy=policy())
        self.assertEqual(plan.approved_checks, ("repository-validation",))

    def test_remote_task_cannot_add_check(self):
        value = task()
        value["requested_checks"] = ["repository-validation", "arbitrary-shell"]
        with self.assertRaises(PlanningError):
            plan_task(value, task_sha256="a" * 64, policy=policy())

    def test_invalid_task_hash_rejected(self):
        with self.assertRaises(PlanningError):
            plan_task(task(), task_sha256="short", policy=policy())

    def test_remote_include_does_not_expand_local_include(self):
        value = task()
        plan = plan_task(value, task_sha256="a" * 64, policy=policy())
        with self.assertRaises(PlanningError):
            validate_changed_paths(["docs/private/secret.md"], plan=plan, policy=policy(), task=value, task_sha256='a' * 64)
        with self.assertRaises(PlanningError):
            validate_changed_paths(["docs/ordinary.md"], plan=plan, policy=policy(), task=value, task_sha256="a" * 64)

    def test_empty_changed_paths_require_explicit_opt_in(self):
        value = task()
        plan = plan_task(value, task_sha256="a" * 64, policy=policy())
        with self.assertRaises(PlanningError):
            validate_changed_paths([], plan=plan, policy=policy(), task=value, task_sha256="a" * 64)
        validate_changed_paths(
            [], plan=plan, policy=policy(), task=value,
            task_sha256="a" * 64, allow_empty=True,
        )

    def test_allow_empty_does_not_bypass_nonempty_path_scope(self):
        value = task()
        plan = plan_task(value, task_sha256="a" * 64, policy=policy())
        with self.assertRaises(PlanningError):
            validate_changed_paths(
                ["docs/ordinary.md"], plan=plan, policy=policy(), task=value,
                task_sha256="a" * 64, allow_empty=True,
            )

    def test_path_must_satisfy_both_include_sets(self):
        value = task()
        plan = plan_task(value, task_sha256="a" * 64, policy=policy())
        validate_changed_paths(["docs/safe/readme.md"], plan=plan, policy=policy(), task=value, task_sha256="a" * 64)

    def test_either_exclusion_denies_path(self):
        value = task()
        plan = plan_task(value, task_sha256="a" * 64, policy=policy())
        with self.assertRaises(PlanningError):
            validate_changed_paths(["docs/safe/private/file.md"], plan=plan, policy=policy(), task=value, task_sha256="a" * 64)

    def test_local_exclusion_denies_path(self):
        value = task()
        plan = plan_task(value, task_sha256="a" * 64, policy=policy())
        with self.assertRaises(PlanningError):
            validate_changed_paths(["docs/safe/credentials/token.txt"], plan=plan, policy=policy(), task=value, task_sha256="a" * 64)

    def test_plan_cannot_be_reused_with_different_policy(self):
        value = task()
        plan = plan_task(value, task_sha256="a" * 64, policy=policy())
        other = LocalPolicy("other", ("repository-validation",), ("docs/**",), ("repository-validation",))
        with self.assertRaises(PlanningError):
            validate_changed_paths(["docs/safe/readme.md"], plan=plan, policy=other, task=value, task_sha256="a" * 64)

    def test_task_scope_mutation_after_planning_is_rejected(self):
        value = task()
        plan = plan_task(value, task_sha256="a" * 64, policy=policy())
        value["scope"]["include"] = ["**"]
        with self.assertRaises(PlanningError):
            validate_changed_paths(["docs/safe/readme.md"], plan=plan, policy=policy(), task=value, task_sha256="a" * 64)

    def test_changed_file_limit_is_local(self):
        value = task()
        plan = plan_task(value, task_sha256="a" * 64, policy=policy())
        with self.assertRaises(PlanningError):
            validate_changed_paths([f"docs/safe/{i}.md" for i in range(9)], plan=plan, policy=policy(), task=value, task_sha256="a" * 64)

    def test_task_digest_must_match_plan(self):
        value = task()
        plan = plan_task(value, task_sha256="a" * 64, policy=policy())
        with self.assertRaises(PlanningError):
            validate_changed_paths(["docs/safe/readme.md"], plan=plan, policy=policy(), task=value, task_sha256="b" * 64)

    def test_boolean_policy_limit_rejected(self):
        with self.assertRaises(ValueError):
            LocalPolicy("bad", ("repository-validation",), ("docs/**",), ("repository-validation",), max_runtime_seconds=True)

    def test_local_policy_rejects_unsafe_patterns(self):
        with self.assertRaises(ValueError):
            LocalPolicy("bad", ("repository-validation",), ("../**",), ("repository-validation",))

    def test_required_check_must_be_in_local_allowlist(self):
        with self.assertRaises(ValueError):
            LocalPolicy("bad", ("repository-validation",), ("docs/**",), ("arbitrary-shell",))

    def test_task_validation_remains_separate(self):
        self.assertEqual(validate_task(task())["task_id"], "TAB-20261129-001")

    def test_disjoint_task_include_is_blocked_during_planning(self):
        value = task()
        value["scope"]["include"] = ["src/**"]
        with self.assertRaisesRegex(PlanningError, "no possible overlap"):
            plan_task(value, task_sha256="a" * 64, policy=policy())


if __name__ == "__main__":
    unittest.main()
