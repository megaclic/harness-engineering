import hashlib
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
UV = shutil.which("uv") or "uv"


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


if __name__ == "__main__":
    unittest.main()
