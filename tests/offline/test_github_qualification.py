import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, call, patch

from harness.control import github_qualification as qualification
from harness.control.github_qualification import (
    Captured,
    QualificationError,
    exercise_capture,
    exercise_recovery,
    exercise_termination,
    github_context,
    main,
    validate_workflow_policy,
    verify_commit,
    write_evidence,
)


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "runner-qualification.yml"


class GitHubQualificationTests(unittest.TestCase):
    def test_pid_reader_waits_for_missing_empty_and_partial_content(self):
        pid_file = MagicMock()
        pid_file.exists.side_effect = [False, True, True, True]
        pid_file.read_text.side_effect = ["", "12", "1234\n"]
        parent = MagicMock()
        parent.poll.return_value = None
        clock = iter((0.0, 0.1, 0.2, 0.3, 0.4)).__next__
        sleep = MagicMock()
        child_pid = qualification._wait_for_child_pid(
            pid_file, parent, timeout=1, clock=clock, sleep=sleep
        )
        self.assertEqual(child_pid, 1234)
        self.assertEqual(pid_file.read_text.call_count, 3)
        self.assertEqual(sleep.call_args_list, [call(0.05), call(0.05), call(0.05)])

    def test_pid_reader_times_out_with_an_explicit_error(self):
        pid_file = MagicMock()
        pid_file.exists.return_value = True
        pid_file.read_text.return_value = "12"
        parent = MagicMock()
        parent.poll.return_value = None
        clock = iter((0.0, 0.5, 1.0)).__next__
        with self.assertRaisesRegex(
            QualificationError, "timed out waiting for complete child PID"
        ):
            qualification._wait_for_child_pid(
                pid_file, parent, timeout=1, clock=clock, sleep=lambda _: None
            )

    def test_termination_timeout_cleans_up_the_created_process_tree(self):
        parent = MagicMock()
        parent.pid = 4321
        parent.poll.return_value = None
        parent.stdout = MagicMock()
        parent.stderr = MagicMock()
        termination = Captured(("terminate-tree", "4321"), "exited", 0, b"", b"")

        def terminate(created):
            created.poll.return_value = 1
            return termination

        with patch.object(qualification.subprocess, "Popen", return_value=parent), patch.object(
            qualification, "_wait_for_child_pid",
            side_effect=QualificationError("timed out waiting for complete child PID"),
        ), patch.object(qualification, "_terminate_process_tree", side_effect=terminate) as cleanup:
            with self.assertRaisesRegex(
                QualificationError, "timed out waiting for complete child PID"
            ):
                exercise_termination()
        cleanup.assert_called_once_with(parent)
        parent.wait.assert_called_once_with(timeout=10)

    def test_stress_mode_runs_termination_and_recovery_for_every_iteration(self):
        with patch.object(
            qualification, "exercise_termination", return_value={"childTerminated": True}
        ) as termination, patch.object(
            qualification, "exercise_recovery", return_value={"termination": "exited"}
        ) as recovery:
            result = qualification.exercise_termination_stress(20)
        self.assertEqual(result, {"iterations": 20, "completed": 20})
        self.assertEqual(termination.call_count, 20)
        self.assertEqual(recovery.call_count, 20)

    def test_workflow_pins_windows_runner_actions_and_read_only_policy(self):
        policy = validate_workflow_policy(WORKFLOW, "Windows")
        self.assertEqual(policy["expectedImage"], "windows-2025")
        self.assertEqual(policy["permissions"], "contents: read")
        self.assertFalse(policy["checkoutCredentialsPersisted"])
        self.assertFalse(policy["repositorySecretsReferenced"])
        self.assertFalse(policy["selfHostedRunnerReferenced"])

    def test_workflow_pins_linux_runner_actions_and_read_only_policy(self):
        policy = validate_workflow_policy(WORKFLOW, "Linux")
        self.assertEqual(policy["expectedImage"], "ubuntu-24.04")
        self.assertEqual(policy["permissions"], "contents: read")
        self.assertFalse(policy["checkoutCredentialsPersisted"])
        self.assertFalse(policy["repositorySecretsReferenced"])
        self.assertFalse(policy["selfHostedRunnerReferenced"])

    def test_workflow_policy_rejects_secret_and_self_hosted_inputs(self):
        source = WORKFLOW.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "workflow.yml"
            candidate.write_text(source + "\n# secrets.EXAMPLE\n", encoding="utf-8")
            with self.assertRaisesRegex(QualificationError, "secret or token"):
                validate_workflow_policy(candidate, "Windows")
            candidate.write_text(source.replace("windows-2025", "self-hosted"), encoding="utf-8")
            with self.assertRaisesRegex(QualificationError, "self-hosted"):
                validate_workflow_policy(candidate, "Windows")

    def test_runner_context_rejects_local_execution(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(QualificationError, "missing GitHub runner context"):
                github_context("Windows")

    def test_runner_context_rejects_injected_github_token(self):
        context = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_JOB": "qualify-windows",
            "GITHUB_REPOSITORY": "example/harness-engineering",
            "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_RUN_ID": "123",
            "GITHUB_SHA": "a" * 40,
            "GITHUB_TOKEN": "test-token-not-a-secret",
            "GITHUB_WORKFLOW": "runner-qualification",
            "RUNNER_ARCH": "X64",
            "RUNNER_NAME": "GitHub Actions test runner",
            "RUNNER_OS": "Windows",
        }
        with patch.dict(os.environ, context, clear=True):
            with self.assertRaisesRegex(
                QualificationError, "GITHUB_TOKEN was injected into the command environment"
            ):
                github_context("Windows")

    def test_commit_check_rejects_a_different_checkout(self):
        captured = Captured(("git", "rev-parse", "HEAD"), "exited", 0, b"wrong\n", b"")
        with patch.object(qualification, "run_captured", return_value=captured):
            with self.assertRaisesRegex(QualificationError, "does not match"):
                verify_commit("expected", ROOT)

    def test_evidence_declares_hosted_boundary_without_local_virtualization(self):
        context = {"GITHUB_SHA": "a" * 40, "RUNNER_OS": "Windows"}
        with patch.object(qualification, "github_context", return_value=context), patch.object(
            qualification, "validate_workflow_policy", return_value={"expectedImage": "windows-2025"}
        ), patch.object(qualification, "verify_commit", return_value={"matched": True}), patch.object(
            qualification, "sha256_file", return_value="b" * 64
        ), patch.object(qualification, "exercise_capture", return_value={"termination": "exited"}), patch.object(
            qualification, "exercise_termination", return_value={"childTerminated": True}
        ), patch.object(qualification, "exercise_recovery", return_value={"termination": "exited"}):
            evidence = qualification.qualify("Windows", WORKFLOW, ROOT)
        self.assertEqual(evidence["checks"]["isolation"]["boundary"], "github-hosted-job-vm")
        self.assertFalse(evidence["checks"]["isolation"]["localVirtualization"])
        self.assertFalse(evidence["checks"]["isolation"]["repositorySecretsInjected"])

    def test_capture_hashes_exact_stdout_and_stderr(self):
        evidence = exercise_capture()
        expected_stdout = f"capture-out{os.linesep}".encode("utf-8")
        expected_stderr = f"capture-err{os.linesep}".encode("utf-8")
        self.assertEqual(evidence["termination"], "exited")
        self.assertEqual(evidence["exitCode"], 0)
        self.assertEqual(evidence["stdoutSha256"], hashlib.sha256(expected_stdout).hexdigest())
        self.assertEqual(evidence["stderrSha256"], hashlib.sha256(expected_stderr).hexdigest())

    def test_process_tree_termination_kills_parent_and_child(self):
        evidence = exercise_termination()
        self.assertTrue(evidence["parentTerminated"])
        self.assertTrue(evidence["childTerminated"])
        self.assertEqual(evidence["treeCommand"]["termination"], "exited")
        self.assertEqual(evidence["treeCommand"]["exitCode"], 0)

    def test_recovery_runs_after_termination_check(self):
        exercise_termination()
        evidence = exercise_recovery()
        self.assertEqual(evidence["termination"], "exited")
        self.assertEqual(evidence["exitCode"], 0)

    def test_evidence_sidecar_matches_written_json(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "evidence.json"
            digest = write_evidence(output, {"status": "pass", "value": 1})
            self.assertEqual(digest, hashlib.sha256(output.read_bytes()).hexdigest())
            self.assertEqual(output.with_suffix(".json.sha256").read_text(encoding="ascii"), f"{digest}  evidence.json\n")

    def test_main_fails_closed_and_writes_evidence_outside_github(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            output = Path(directory) / "failed.json"
            exit_code = main([
                "--expected-os", "Windows",
                "--workflow", str(WORKFLOW),
                "--output", str(output),
            ])
            evidence = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(exit_code, 1)
            self.assertEqual(evidence["status"], "fail")
            self.assertEqual(evidence["error"]["type"], "QualificationError")
            self.assertTrue(output.with_suffix(".json.sha256").is_file())


if __name__ == "__main__":
    unittest.main()
