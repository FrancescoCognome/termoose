from __future__ import annotations
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from coordination.worker.core import MAX_TASK_BYTES, StateStore, TaskValidationError, WorkerLock, WorkerLockError, load_task, transition, validate_task

def valid_task():
    return {"schema_version":"1.0","task_id":"TAB-20261128-001","status":"pending","created_at":"2026-11-28T12:00:00+01:00","created_by":"chatgpt","assigned_to":"goose","priority":"normal","title":"Task di prova","objective":"Validare il comportamento offline del worker TAB.","scope":{"include":["docs/example.md"],"exclude":["data/"]},"acceptance_criteria":["Il test passa."],"constraints":[],"requested_checks":[],"publication":"pull_request","runtime_changes":False}

class FakeGoose:
    """Test double only: records a request; it never starts a process."""
    def __init__(self): self.calls=[]
    def run(self,task): self.calls.append(task["task_id"]); return {"status":"review"}

class WorkerCoreTests(unittest.TestCase):
    def test_valid_task(self): self.assertEqual(validate_task(valid_task())["status"],"pending")
    def test_requested_checks_reject_command_strings(self):
        task=valid_task(); task["requested_checks"]=["python scripts/validate_repo.py"]
        with self.assertRaises(TaskValidationError): validate_task(task)
    def test_unknown_property_rejected(self):
        task=valid_task(); task["shell"]="echo unsafe"
        with self.assertRaises(TaskValidationError): validate_task(task)
    def test_runtime_changes_rejected(self):
        task=valid_task(); task["runtime_changes"]=True
        with self.assertRaises(TaskValidationError): validate_task(task)
    def test_path_traversal_rejected(self):
        task=valid_task(); task["scope"]["include"]=["../outside"]
        with self.assertRaises(TaskValidationError): validate_task(task)
    def test_naive_datetime_rejected(self):
        task=valid_task(); task["created_at"]="2026-11-28T12:00:00"
        with self.assertRaises(TaskValidationError): validate_task(task)
    def test_windows_path_separator_rejected(self):
        task=valid_task(); task["scope"]["include"]=["docs\\\\secret.md"]
        with self.assertRaises(TaskValidationError): validate_task(task)
    def test_only_legal_transitions(self):
        self.assertEqual(transition("pending","claimed"),"claimed")
        with self.assertRaises(ValueError): transition("review","running")
    def test_duplicate_json_keys_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"task.json"; path.write_text('{"schema_version":"1.0","schema_version":"1.0"}',encoding="utf-8")
            with self.assertRaises(TaskValidationError): load_task(path)
    def test_task_size_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"large.json"
            with path.open("wb") as stream: stream.truncate(MAX_TASK_BYTES * 128)
            with self.assertRaises(TaskValidationError): load_task(path)
    def test_lock_exclusive_and_not_stolen(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"worker.lock"
            with WorkerLock(path,"test"):
                with self.assertRaises(RuntimeError):
                    with WorkerLock(path,"other"): pass
            self.assertFalse(path.exists())
    def test_lock_acquisition_oserror_has_lock_specific_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "worker.lock"
            with patch("coordination.worker.core.os.open", side_effect=PermissionError("denied")):
                with self.assertRaises(WorkerLockError):
                    WorkerLock(path, "test").__enter__()

    def test_lock_cleanup_oserror_is_reported_and_descriptor_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "worker.lock"
            with patch("coordination.worker.core.os.unlink", side_effect=PermissionError("denied")):
                with self.assertRaises(WorkerLockError):
                    with WorkerLock(path, "test"):
                        pass
            self.assertTrue(path.exists(), "failed cleanup must not pretend the lock was removed")

    def test_lock_cleanup_does_not_remove_replacement_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"worker.lock"
            with WorkerLock(path,"test"):
                path.unlink()
                path.write_text("replacement",encoding="utf-8")
            self.assertEqual(path.read_text(encoding="utf-8"),"replacement")

    def test_state_store_atomic_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=StateStore(Path(tmp)/"state.json"); store.write({"task_id":"TAB-20261128-001","status":"claimed"})
            self.assertEqual(store.read()["status"],"claimed")
    def test_fake_goose_is_only_a_test_double(self):
        fake=FakeGoose(); self.assertEqual(fake.run(valid_task())["status"],"review")
        self.assertEqual(fake.calls,["TAB-20261128-001"])

if __name__ == "__main__": unittest.main()
