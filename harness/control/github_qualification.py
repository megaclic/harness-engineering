"""Deterministic qualification sensor for GitHub-hosted runner jobs."""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


class QualificationError(RuntimeError):
    """A required runner property or behavioral check failed."""


ACTION_PINS = {
    "actions/checkout": "11bd71901bbe5b1630ceea73d27597364c9af683",
    "actions/setup-python": "a26af69be951a213d495a4c3e4e4022e16d87065",
    "actions/upload-artifact": "ea165f8d65b6e75b540449e92b4886f43607fa02",
}


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


@dataclass(frozen=True)
class Captured:
    command: tuple[str, ...]
    termination: str
    exit_code: int | None
    stdout: bytes
    stderr: bytes

    def evidence(self) -> dict:
        return {
            "command": list(self.command),
            "termination": self.termination,
            "exitCode": self.exit_code,
            "stdoutSha256": sha256_bytes(self.stdout),
            "stderrSha256": sha256_bytes(self.stderr),
        }


def run_captured(command: list[str], *, timeout: int = 20, cwd: Path | None = None) -> Captured:
    try:
        result = subprocess.run(command, cwd=cwd, capture_output=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired as error:
        return Captured(tuple(command), "timeout", None, error.stdout or b"", error.stderr or b"")
    except OSError as error:
        return Captured(tuple(command), "start-failed", None, b"", str(error).encode("utf-8"))
    return Captured(tuple(command), "exited", result.returncode, result.stdout, result.stderr)


def validate_workflow_policy(workflow: Path, expected_os: str) -> dict:
    text = workflow.read_text(encoding="utf-8")
    lowered = text.lower()
    if "pull_request_target" in lowered:
        raise QualificationError("pull_request_target is forbidden")
    if "self-hosted" in lowered:
        raise QualificationError("self-hosted runners are forbidden")
    if "secrets." in lowered or "github.token" in lowered:
        raise QualificationError("workflow injects a repository secret or token")
    if not re.search(r"(?m)^permissions:\s*\n\s{2}contents:\s*read\s*$", text):
        raise QualificationError("workflow permissions must be contents: read")
    if "persist-credentials: false" not in text:
        raise QualificationError("checkout credentials must not persist")
    expected_image = "windows-2025" if expected_os == "Windows" else "ubuntu-24.04"
    if f"runs-on: {expected_image}" not in text:
        raise QualificationError(f"workflow does not pin {expected_image}")
    for action, commit in ACTION_PINS.items():
        if f"uses: {action}@{commit}" not in text:
            raise QualificationError(f"workflow does not pin {action}")
    return {
        "sha256": sha256_file(workflow),
        "expectedImage": expected_image,
        "permissions": "contents: read",
        "checkoutCredentialsPersisted": False,
        "repositorySecretsReferenced": False,
        "selfHostedRunnerReferenced": False,
    }


def github_context(expected_os: str) -> dict:
    required = (
        "GITHUB_ACTIONS",
        "GITHUB_JOB",
        "GITHUB_REPOSITORY",
        "GITHUB_RUN_ATTEMPT",
        "GITHUB_RUN_ID",
        "GITHUB_SHA",
        "GITHUB_WORKFLOW",
        "RUNNER_ARCH",
        "RUNNER_NAME",
        "RUNNER_OS",
    )
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        raise QualificationError("missing GitHub runner context: " + ", ".join(missing))
    if os.environ["GITHUB_ACTIONS"].lower() != "true":
        raise QualificationError("GITHUB_ACTIONS is not true")
    if os.environ["RUNNER_OS"] != expected_os:
        raise QualificationError(
            f"runner OS mismatch: expected {expected_os}, got {os.environ['RUNNER_OS']}"
        )
    if "GITHUB_TOKEN" in os.environ:
        raise QualificationError("GITHUB_TOKEN was injected into the command environment")
    return {key: os.environ[key] for key in required if key != "GITHUB_ACTIONS"}


def verify_commit(expected_sha: str, repository: Path) -> dict:
    result = run_captured(["git", "rev-parse", "HEAD"], cwd=repository)
    actual = result.stdout.decode("ascii", errors="strict").strip() if result.exit_code == 0 else ""
    if result.termination != "exited" or result.exit_code != 0 or actual != expected_sha:
        raise QualificationError("checked-out commit does not match GITHUB_SHA")
    return {"expected": expected_sha, "actual": actual, "matched": True}


def exercise_capture() -> dict:
    command = [
        sys.executable,
        "-c",
        "import sys; print('capture-out'); print('capture-err', file=sys.stderr)",
    ]
    result = run_captured(command)
    expected_stdout = f"capture-out{os.linesep}".encode("utf-8")
    expected_stderr = f"capture-err{os.linesep}".encode("utf-8")
    if result.termination != "exited" or result.exit_code != 0:
        raise QualificationError("capture command did not exit successfully")
    if result.stdout != expected_stdout or result.stderr != expected_stderr:
        raise QualificationError("captured streams did not match expected bytes")
    return result.evidence()


def _process_alive(pid: int) -> bool:
    if os.name == "nt":
        synchronize = 0x00100000
        wait_timeout = 0x00000102
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.OpenProcess(synchronize, False, pid)
        if not handle:
            return False
        try:
            return kernel32.WaitForSingleObject(handle, 0) == wait_timeout
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _wait_for_child_pid(
    pid_file: Path,
    parent: subprocess.Popen,
    *,
    timeout: float = 10,
    clock=time.monotonic,
    sleep=time.sleep,
) -> int:
    deadline = clock() + timeout
    while clock() < deadline:
        if pid_file.exists():
            content = pid_file.read_text(encoding="ascii")
            if re.fullmatch(r"[1-9][0-9]*\n", content):
                return int(content)
        if parent.poll() is not None:
            raise QualificationError("termination fixture exited before creating child")
        sleep(0.05)
    raise QualificationError("timed out waiting for complete child PID")


def _terminate_process_tree(parent: subprocess.Popen) -> Captured:
    if os.name == "nt":
        return run_captured(["taskkill", "/PID", str(parent.pid), "/T", "/F"], timeout=20)
    os.killpg(parent.pid, signal.SIGTERM)
    return Captured(("killpg", str(parent.pid), "SIGTERM"), "exited", 0, b"", b"")


def exercise_termination() -> dict:
    child_program = (
        "import pathlib,subprocess,sys,time;"
        "p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(300)']);"
        "target=pathlib.Path(sys.argv[1]);"
        "temporary=target.with_suffix('.tmp');"
        "temporary.write_text(str(p.pid)+'\\n',encoding='ascii');"
        "temporary.replace(target);"
        "print(p.pid,flush=True);time.sleep(300)"
    )
    with tempfile.TemporaryDirectory(prefix="harness-termination-") as directory:
        pid_file = Path(directory) / "child.pid"
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
        parent = subprocess.Popen(
            [sys.executable, "-c", child_program, str(pid_file)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=creationflags,
            start_new_session=os.name != "nt",
        )
        try:
            child_pid = _wait_for_child_pid(pid_file, parent)
            termination = _terminate_process_tree(parent)
            if termination.termination != "exited" or termination.exit_code != 0:
                raise QualificationError("failed to terminate process tree")

            parent.wait(timeout=10)
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline and _process_alive(child_pid):
                time.sleep(0.05)
            if _process_alive(child_pid):
                raise QualificationError("child process survived tree termination")
            return {
                "treeCommand": termination.evidence(),
                "parentTerminated": parent.poll() is not None,
                "childTerminated": True,
            }
        finally:
            if parent.poll() is None:
                _terminate_process_tree(parent)
                parent.wait(timeout=10)
            if parent.stdout is not None:
                parent.stdout.close()
            if parent.stderr is not None:
                parent.stderr.close()


def exercise_recovery() -> dict:
    result = run_captured([sys.executable, "-c", "print('recovery-ok')"])
    expected_stdout = f"recovery-ok{os.linesep}".encode("utf-8")
    if result.termination != "exited" or result.exit_code != 0 or result.stdout != expected_stdout:
        raise QualificationError("recovery command failed after termination check")
    return result.evidence()


def exercise_termination_stress(iterations: int) -> dict:
    if iterations < 1:
        raise QualificationError("termination stress iterations must be positive")
    for _ in range(iterations):
        exercise_termination()
        exercise_recovery()
    return {"iterations": iterations, "completed": iterations}


def write_evidence(output: Path, evidence: dict) -> str:
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(evidence, indent=2, sort_keys=True) + "\n").encode("utf-8")
    output.write_bytes(payload)
    digest = sha256_bytes(payload)
    output.with_suffix(output.suffix + ".sha256").write_text(
        f"{digest}  {output.name}\n", encoding="ascii"
    )
    return digest


def qualify(expected_os: str, workflow: Path, repository: Path) -> dict:
    context = github_context(expected_os)
    policy = validate_workflow_policy(workflow, expected_os)
    return {
        "schemaVersion": "0.1.0",
        "kind": "GitHubRunnerQualification",
        "observedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "status": "pass",
        "expectedOs": expected_os,
        "runner": context,
        "policy": policy,
        "provenance": {
            "commit": verify_commit(context["GITHUB_SHA"], repository),
            "sensorSha256": sha256_file(Path(__file__)),
            "pythonVersion": sys.version.split()[0],
        },
        "checks": {
            "isolation": {
                "boundary": "github-hosted-job-vm",
                "localVirtualization": False,
                "repositorySecretsInjected": False,
            },
            "capture": exercise_capture(),
            "termination": exercise_termination(),
            "recovery": exercise_recovery(),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-os", choices=("Windows", "Linux"))
    parser.add_argument("--workflow", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--repeat-termination", type=int)
    args = parser.parse_args(argv)
    if args.repeat_termination is not None:
        try:
            result = exercise_termination_stress(args.repeat_termination)
        except (QualificationError, OSError, ValueError, subprocess.SubprocessError) as error:
            print(json.dumps({"status": "fail", "error": str(error)}), file=sys.stderr)
            return 1
        print(json.dumps({"status": "pass", **result}))
        return 0
    if args.expected_os is None or args.workflow is None or args.output is None:
        parser.error("--expected-os, --workflow and --output are required for qualification")
    repository = Path.cwd().resolve()
    try:
        evidence = qualify(args.expected_os, args.workflow.resolve(), repository)
    except (QualificationError, OSError, ValueError, subprocess.SubprocessError) as error:
        evidence = {
            "schemaVersion": "0.1.0",
            "kind": "GitHubRunnerQualification",
            "observedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "status": "fail",
            "expectedOs": args.expected_os,
            "error": {"type": type(error).__name__, "message": str(error)},
        }
        write_evidence(args.output, evidence)
        print(json.dumps(evidence), file=sys.stderr)
        return 1
    digest = write_evidence(args.output, evidence)
    print(json.dumps({"status": "pass", "evidenceSha256": digest}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
