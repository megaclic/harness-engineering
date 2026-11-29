"""Report whether the local project environment matches the qualified state."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


EXPECTED_PYTHON = (3, 11)
TEST_COMMAND = "uv run --locked python -B -m unittest discover -s tests/offline"
ROOT = Path(__file__).resolve().parents[1]
DEVELOPMENT_ACTION_PINS = {
    "actions/checkout": "11bd71901bbe5b1630ceea73d27597364c9af683",
    "astral-sh/setup-uv": "c771a70e6277c0a99b617c7a806ffedaca235ff9",
}


def check_lock() -> bool:
    uv = shutil.which("uv") or "uv"
    result = subprocess.run(
        [uv, "lock", "--check"], cwd=ROOT, capture_output=True, check=False
    )
    return result.returncode == 0


def validate_development_workflow(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    lowered = text.lower()
    forbidden = ("pull_request_target", "self-hosted", "secrets.", "github.token", "upload-artifact")
    if any(value in lowered for value in forbidden):
        raise ValueError("development workflow crosses a forbidden boundary")
    if "continue-on-error" in lowered:
        raise ValueError("development workflow must fail closed")
    if not re.search(r"(?m)^permissions:\s*\n\s{2}contents:\s*read\s*$", text):
        raise ValueError("development workflow permissions must be contents: read")
    if "persist-credentials: false" not in text or "persist-credentials: true" in text:
        raise ValueError("checkout credentials must not persist")
    if "os: [windows-2025, ubuntu-24.04]" not in text:
        raise ValueError("development workflow must use the approved hosted images")
    for action, commit in DEVELOPMENT_ACTION_PINS.items():
        if f"uses: {action}@{commit}" not in text:
            raise ValueError(f"development workflow does not pin {action}")
    if 'version: "0.10.6"' not in text:
        raise ValueError("development workflow must pin uv 0.10.6")
    lock_position = text.find("uv lock --check")
    sync_position = text.find("uv sync --locked")
    test_position = text.find(TEST_COMMAND)
    if min(lock_position, sync_position) < 0:
        raise ValueError("development workflow must fail closed on the lock")
    if test_position < 0:
        raise ValueError("development workflow must use the canonical offline gate")
    if not lock_position < sync_position < test_position:
        raise ValueError("development workflow must prepare before running tests")
    if "--repeat-termination 20" not in text or "matrix.os == 'windows-2025'" not in text:
        raise ValueError("development workflow must stress termination 20 times on Windows")
    return {
        "images": ["ubuntu-24.04", "windows-2025"],
        "permissions": "contents: read",
        "uvVersion": "0.10.6",
        "testCommand": TEST_COMMAND,
        "windowsTerminationIterations": 20,
        "preparationBeforeTests": True,
        "failClosed": True,
        "checkoutCredentialsPersisted": False,
        "secretsReferenced": False,
        "publishesArtifacts": False,
    }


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
