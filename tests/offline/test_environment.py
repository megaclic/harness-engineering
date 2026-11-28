import hashlib
import importlib.util
import io
import json
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
UV = shutil.which("uv") or "uv"
DIAGNOSTIC_PATH = ROOT / "tools" / "environment.py"


def load_diagnostic():
    spec = importlib.util.spec_from_file_location("environment_diagnostic", DIAGNOSTIC_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RuntimeContractTests(unittest.TestCase):
    def test_project_accepts_only_python_311(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(project["project"]["requires-python"], "==3.11.*")

    def test_uv_selects_python_311_without_a_global_python_path(self):
        selected = (ROOT / ".python-version").read_text(encoding="ascii").strip()
        self.assertEqual(selected, "3.11")


class LockContractTests(unittest.TestCase):
    def copy_project_contract(self, destination):
        for name in ("pyproject.toml", ".python-version", "uv.lock"):
            shutil.copy2(ROOT / name, destination / name)

    def run_uv(self, *args, cwd):
        return subprocess.run(
            [UV, *args], cwd=cwd, capture_output=True, text=True, check=False
        )

    def test_two_locked_preparations_preserve_lock_and_python(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            self.copy_project_contract(project)
            before = hashlib.sha256((project / "uv.lock").read_bytes()).hexdigest()
            versions = []
            for _ in range(2):
                sync = self.run_uv("sync", "--locked", "--no-install-project", cwd=project)
                self.assertEqual(sync.returncode, 0, sync.stderr)
                resolved = self.run_uv(
                    "run", "--locked", "--no-sync", "python", "-c",
                    "import sys; print('.'.join(map(str, sys.version_info[:3])))",
                    cwd=project,
                )
                self.assertEqual(resolved.returncode, 0, resolved.stderr)
                versions.append(resolved.stdout.strip())
            after = hashlib.sha256((project / "uv.lock").read_bytes()).hexdigest()
            self.assertEqual(after, before)
            self.assertEqual(versions[0], versions[1])
            self.assertTrue(versions[0].startswith("3.11."), versions[0])

    def test_missing_lock_fails_check(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            self.copy_project_contract(project)
            (project / "uv.lock").unlink()
            result = self.run_uv("lock", "--check", cwd=project)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("lockfile", result.stderr.lower())

    def test_stale_lock_fails_check(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            self.copy_project_contract(project)
            source = (project / "pyproject.toml").read_text(encoding="utf-8")
            (project / "pyproject.toml").write_text(
                source.replace("jsonschema==4.26.0", "jsonschema==4.25.1"), encoding="utf-8"
            )
            result = self.run_uv("lock", "--check", cwd=project)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("needs to be updated", result.stderr.lower())


class EnvironmentDiagnosticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.diagnostic = load_diagnostic()

    def test_reports_qualified_environment_and_canonical_test_command(self):
        result = self.diagnostic.diagnose(python_version=(3, 11, 14), lock_valid=True)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["pythonVersion"], "3.11.14")
        self.assertEqual(result["lockState"], "valid")
        self.assertEqual(
            result["testCommand"],
            "uv run --locked python -B -m unittest discover -s tests/offline",
        )

    def test_rejects_runtime_outside_python_311(self):
        result = self.diagnostic.diagnose(python_version=(3, 12, 0), lock_valid=True)
        self.assertEqual(result["status"], "fail")
        self.assertEqual(result["lockState"], "not-checked")
        self.assertEqual(result["error"], "expected Python 3.11, resolved 3.12.0")

    def test_rejects_invalid_lock(self):
        result = self.diagnostic.diagnose(python_version=(3, 11, 14), lock_valid=False)
        self.assertEqual(result["status"], "fail")
        self.assertEqual(result["lockState"], "invalid")
        self.assertEqual(result["error"], "uv.lock is missing or out of date")

    def test_main_emits_only_the_approved_diagnostic_fields(self):
        output = io.StringIO()
        with patch.object(self.diagnostic, "check_lock", return_value=True), redirect_stdout(output):
            exit_code = self.diagnostic.main(python_version=(3, 11, 14))
        payload = json.loads(output.getvalue())
        self.assertEqual(exit_code, 0)
        self.assertEqual(
            set(payload), {"expectedPython", "lockState", "pythonVersion", "status", "testCommand"}
        )

    def test_main_exits_nonzero_for_each_environment_mismatch(self):
        cases = (((3, 12, 0), True, "expected Python 3.11"),
                 ((3, 11, 14), False, "uv.lock is missing or out of date"))
        for version, lock_valid, expected_error in cases:
            with self.subTest(version=version, lock_valid=lock_valid):
                output = io.StringIO()
                with patch.object(
                    self.diagnostic, "check_lock", return_value=lock_valid
                ), redirect_stdout(output):
                    exit_code = self.diagnostic.main(python_version=version)
                self.assertEqual(exit_code, 1)
                self.assertIn(expected_error, json.loads(output.getvalue())["error"])


if __name__ == "__main__":
    unittest.main()
