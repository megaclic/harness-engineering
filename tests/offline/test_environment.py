import tomllib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class RuntimeContractTests(unittest.TestCase):
    def test_project_accepts_only_python_311(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(project["project"]["requires-python"], "==3.11.*")

    def test_uv_selects_python_311_without_a_global_python_path(self):
        selected = (ROOT / ".python-version").read_text(encoding="ascii").strip()
        self.assertEqual(selected, "3.11")


if __name__ == "__main__":
    unittest.main()
