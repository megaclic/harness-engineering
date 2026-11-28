"""Report whether the local project environment matches the qualified state."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path


EXPECTED_PYTHON = (3, 11)
TEST_COMMAND = "uv run --locked python -B -m unittest discover -s tests/offline"
ROOT = Path(__file__).resolve().parents[1]


def check_lock() -> bool:
    uv = shutil.which("uv") or "uv"
    result = subprocess.run(
        [uv, "lock", "--check"], cwd=ROOT, capture_output=True, check=False
    )
    return result.returncode == 0


def diagnose(*, python_version: tuple[int, int, int], lock_valid: bool) -> dict:
    version = ".".join(map(str, python_version))
    result = {
        "status": "pass",
        "expectedPython": "3.11",
        "pythonVersion": version,
        "lockState": "valid",
        "testCommand": TEST_COMMAND,
    }
    if python_version[:2] != EXPECTED_PYTHON:
        result.update(
            status="fail",
            lockState="not-checked",
            error=f"expected Python 3.11, resolved {version}",
        )
    elif not lock_valid:
        result.update(
            status="fail",
            lockState="invalid",
            error="uv.lock is missing or out of date",
        )
    return result


def main(*, python_version: tuple[int, int, int] | None = None) -> int:
    version = python_version or sys.version_info[:3]
    lock_valid = check_lock() if version[:2] == EXPECTED_PYTHON else False
    result = diagnose(python_version=version, lock_valid=lock_valid)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
