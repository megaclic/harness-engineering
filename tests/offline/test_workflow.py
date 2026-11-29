"""End-to-end checks of the vertical slice on throwaway Git repositories."""
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from harness.__main__ import main
from harness.workflow import gitops, sensors
from harness.workflow.orchestrator import Workspace, WorkflowError, agent_metrics, default_config

ACTOR = "human.tester"
CHANGE = "CH-1"
TEST_FILE = """import pathlib
import unittest


class AppTest(unittest.TestCase):
    def test_value(self):
        self.assertTrue(pathlib.Path("src/app.py").exists())
        self.assertIn("VALUE", pathlib.Path("src/app.py").read_text())
"""


def confirm(_prompt):
    return CHANGE


class Project:
    def __init__(self, directory):
        self.root = Path(directory)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "tester")
        self.git("config", "user.email", "tester@example.invalid")
        self.git("config", "core.autocrlf", "false")
        config = default_config(self.root)
        config["projectId"] = "demo"
        config["testCommands"] = [{"id": "unit", "argv": [sys.executable, "-B", "-m", "unittest", "discover",
                                                          "-s", "tests", "-t", "."], "timeoutMs": 60000}]
        self.write(".harness/config.json", json.dumps(config, indent=2))
        self.write(".gitignore", ".harness/state/\n__pycache__/\n")
        self.write("src/app.py", "VALUE = 1\n")
        self.write("tests/__init__.py", "")
        self.write("tests/test_app.py", TEST_FILE)
        self.write("db/migrations/.keep", "")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")

    def git(self, *args):
        return gitops.git(self.root, *args)

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")

    def workspace(self):
        return Workspace(self.root)

    def started(self, scope=("src/**",), level="Fast"):
        workspace = self.workspace()
        workspace.new(CHANGE, statement="Mudar o valor", criteria=[("C1", "VALUE continua definido")],
                      scope=list(scope), actor=ACTOR, level=level)
        while workspace.audit(CHANGE)["state"] != "EXECUTING":
            workspace.approve(CHANGE, actor=ACTOR, confirm=confirm)
        return workspace


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.project = Project(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def failing(self, result):
        return {r["sensorId"]: r["findings"] for r in result["sensors"] if r["verdict"] != "PASS"}

    def test_happy_path_reaches_verified_with_evidence(self):
        workspace = self.project.started()
        self.project.write("src/app.py", "VALUE = 2\n")
        result = workspace.check(CHANGE)
        self.assertEqual(result["verdict"], "PASS", self.failing(result))
        self.assertEqual(workspace.audit(CHANGE)["state"], "VERIFIED")
        self.assertEqual([r["sensorId"] for r in result["sensors"]], list(sensors_ids()))
        self.assertTrue(all(item["sha256"] for item in result["logs"]))

    def test_fast_level_needs_two_approvals_and_standard_three(self):
        for level, expected in (("Fast", 2), ("Standard", 3)):
            with self.subTest(level=level), tempfile.TemporaryDirectory() as directory:
                project = Project(directory)
                workspace = project.workspace()
                workspace.new(CHANGE, statement="x", criteria=[("C1", "y")], scope=["src/**"], actor=ACTOR,
                              level=level)
                count = 0
                while workspace.audit(CHANGE)["state"] != "EXECUTING":
                    workspace.approve(CHANGE, actor=ACTOR, confirm=confirm)
                    count += 1
                self.assertEqual(count, expected)

    def test_status_says_how_many_approvals_remain(self):
        workspace = self.project.workspace()
        workspace.new(CHANGE, statement="x", criteria=[("C1", "y")], scope=["src/**"], actor=ACTOR)
        self.assertEqual(workspace.status(CHANGE)["pendingApprovals"], ["requisitos", "plano e execução"])
        status = workspace.approve(CHANGE, actor=ACTOR, confirm=confirm)
        self.assertEqual(status["pendingApprovals"], ["plano e execução"])
        self.assertIn("falta(m) 1", status["next"])
        status = workspace.approve(CHANGE, actor=ACTOR, confirm=confirm)
        self.assertEqual((status["state"], status["pendingApprovals"]), ("EXECUTING", []))

    def test_approval_requires_typed_change_id_and_authorized_actor(self):
        workspace = self.project.workspace()
        workspace.new(CHANGE, statement="x", criteria=[("C1", "y")], scope=["src/**"], actor=ACTOR)
        with self.assertRaisesRegex(WorkflowError, "não confirmada"):
            workspace.approve(CHANGE, actor=ACTOR, confirm=lambda _: "yes")
        with self.assertRaisesRegex(WorkflowError, "não está autorizado"):
            workspace.approve(CHANGE, actor="human.other", confirm=confirm)
        self.assertEqual(workspace.audit(CHANGE)["state"], "DRAFT")

    def test_new_requires_clean_tree(self):
        self.project.write("src/app.py", "VALUE = 3\n")
        with self.assertRaisesRegex(WorkflowError, "árvore de trabalho"):
            self.project.workspace().new(CHANGE, statement="x", criteria=[("C1", "y")], scope=["src/**"],
                                         actor=ACTOR)

    def test_check_before_execution_is_refused(self):
        workspace = self.project.workspace()
        workspace.new(CHANGE, statement="x", criteria=[("C1", "y")], scope=["src/**"], actor=ACTOR)
        with self.assertRaisesRegex(WorkflowError, "EXECUTING"):
            workspace.check(CHANGE)

    def test_record_changed_after_creation_blocks_approval(self):
        workspace = self.project.workspace()
        workspace.new(CHANGE, statement="x", criteria=[("C1", "y")], scope=["src/**"], actor=ACTOR)
        path = workspace.state / "changes" / CHANGE / "records" / "Requirement-requirement.json"
        record = json.loads(path.read_text(encoding="utf-8"))
        record["statement"] = "Outro requisito"
        path.write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaisesRegex(WorkflowError, "alterado depois de referenciado"):
            workspace.approve(CHANGE, actor=ACTOR, confirm=confirm)
        self.assertEqual(workspace.audit(CHANGE)["state"], "DRAFT")

    def test_scope_guard_rejects_out_of_scope_and_protected_paths(self):
        workspace = self.project.started()
        self.project.write("README.md", "novo\n")
        self.project.write(".github/workflows/x.yml", "on: push\n")
        result = workspace.check(CHANGE)
        self.assertEqual(result["verdict"], "FAIL")
        findings = " ".join(self.failing(result)["S-SCOPE"])
        self.assertIn("fora do escopo aprovado: README.md", findings)
        self.assertIn("caminho protegido alterado: .github/workflows/x.yml", findings)
        self.assertEqual(workspace.audit(CHANGE)["state"], "EXECUTING")

    def test_test_integrity_rejects_each_weakening(self):
        cases = {
            "deleted": lambda p: (p.root / "tests/test_app.py").unlink(),
            "assertion": lambda p: p.write("tests/test_app.py", TEST_FILE.replace(
                '        self.assertIn("VALUE", pathlib.Path("src/app.py").read_text())\n', "")),
            "skip": lambda p: p.write("tests/test_app.py", TEST_FILE.replace(
                "    def test_value", "    @unittest.skip('later')\n    def test_value")),
        }
        expected = {"deleted": "teste apagado", "assertion": "asserção", "skip": "skip/only"}
        for name, mutate in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as directory:
                project = Project(directory)
                workspace = project.started(scope=("src/**", "tests/**"))
                mutate(project)
                result = workspace.check(CHANGE)
                self.assertIn(expected[name], " ".join(self.failing(result).get("S-TEST-INTEGRITY", [])))

    def test_failing_suite_fails_verification(self):
        workspace = self.project.started()
        self.project.write("src/app.py", "OTHER = 1\n")
        result = workspace.check(CHANGE)
        self.assertIn("S-TESTS", self.failing(result))
        self.assertEqual(workspace.audit(CHANGE)["state"], "EXECUTING")

    def test_risk_escalation_requires_new_approval(self):
        workspace = self.project.started(scope=("src/**", "db/**"))
        self.assertEqual(workspace.status(CHANGE)["level"], "Critical")  # db/migrations in scope
        with tempfile.TemporaryDirectory() as directory:
            project = Project(directory)
            workspace = project.started(scope=("src/**", "db/*.py"))
            project.write("db/migrations/001.sql", "create table x();\n")
            result = workspace.check(CHANGE)
            self.assertIn("S-RISK", self.failing(result))
            status = workspace.invalidate(CHANGE, actor=ACTOR, reason="migration", scope=["src/**", "db/**"])
            self.assertEqual((status["state"], status["epoch"], status["level"]), ("DRAFT", 2, "Critical"))
            for _ in range(3):
                workspace.approve(CHANGE, actor=ACTOR, confirm=confirm)
            self.assertEqual(workspace.check(CHANGE)["verdict"], "PASS")

    def test_test_files_do_not_raise_risk(self):
        self.project.write("tests/test_auth_rules.py", "import unittest\n")
        self.project.git("add", "-A")
        self.project.git("commit", "-q", "-m", "auth test")
        workspace = self.project.started(scope=("src/**", "tests/**"))
        self.assertEqual(workspace.status(CHANGE)["level"], "Fast")
        self.project.write("src/app.py", "VALUE = 2\n")
        self.project.write("tests/test_auth_more.py", "import unittest\n")
        result = workspace.check(CHANGE)
        self.assertEqual((result["verdict"], result["riskLevel"]), ("PASS", "Fast"), self.failing(result))

    def test_git_reconciliation_rejects_rewritten_history(self):
        workspace = self.project.started()
        self.project.write("src/app.py", "VALUE = 2\n")
        self.project.git("commit", "-q", "--amend", "-a", "-m", "rewritten base")
        result = workspace.check(CHANGE)
        self.assertIn("baseline", " ".join(self.failing(result)["S-GIT"]))

    def test_change_after_verification_invalidates_previous_evidence(self):
        workspace = self.project.started()
        self.project.write("src/app.py", "VALUE = 2\n")
        self.assertEqual(workspace.check(CHANGE)["verdict"], "PASS")
        self.assertFalse(workspace.status(CHANGE)["stale"])
        self.project.write("README.md", "depois da verificação\n")
        self.assertTrue(workspace.status(CHANGE)["stale"])
        result = workspace.check(CHANGE)
        self.assertEqual(result["verdict"], "FAIL")
        events = [r["event"] for r in ledger_events(workspace)]
        self.assertEqual(events[-3:], ["INVALIDATE", "BEGIN_VERIFICATION", "VERIFICATION_FAILED"])

    def test_run_calls_configured_agent_with_prompt(self):
        workspace = self.project.started()
        workspace.config["agents"]["fake"] = [sys.executable, "-c", "{prompt}"]
        calls = []

        def runner(argv, **kwargs):
            calls.append((argv, kwargs["cwd"]))
            output = {"num_turns": 7, "total_cost_usd": 0.1, "is_error": False,
                      "permission_denials": [{"tool_name": "Bash"}], "result": "pronto"}
            return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(output).encode())

        agent = workspace.run_agent(CHANGE, "fake", runner=runner)
        self.assertEqual(agent["exitCode"], 0)
        self.assertEqual(agent["metrics"],
                         {"num_turns": 7, "total_cost_usd": 0.1, "is_error": False, "permission_denials": 1})
        self.assertIn("pronto", (workspace.repo / agent["log"]).read_text(encoding="utf-8"))
        argv, cwd = calls[0]
        self.assertEqual(cwd, workspace.repo)
        self.assertIn("src/**", argv[-1])
        self.assertIn("Não apague testes", argv[-1])
        self.assertIn("Não tente rodá-los", argv[-1])

    def test_agent_metrics_tolerate_non_json_output(self):
        self.assertIsNone(agent_metrics(b"texto livre do agente\n"))
        self.assertIsNone(agent_metrics(b""))
        self.assertEqual(agent_metrics(b'log\n{"num_turns": 3}\n'), {"num_turns": 3})

    def test_cli_walks_the_flow(self):
        directory = str(self.project.root)

        def cli(*args):
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["--json", "-C", directory, *args])
            return code, json.loads(out.getvalue()) if out.getvalue().strip() else None

        code, created = cli("new", CHANGE, "--statement", "x", "--criterion", "C1=y", "--scope", "src/**")
        self.assertEqual((code, created["state"]), (0, "DRAFT"))
        import builtins
        original, builtins.input = builtins.input, confirm
        try:
            cli("approve", CHANGE)
            cli("approve", CHANGE)
        finally:
            builtins.input = original
        self.project.write("src/app.py", "VALUE = 5\n")
        code, checked = cli("check", CHANGE)
        self.assertEqual((code, checked["verdict"]), (0, "PASS"))
        self.project.write("README.md", "x\n")
        code, checked = cli("check", CHANGE)
        self.assertEqual((code, checked["verdict"]), (1, "FAIL"))
        out = io.StringIO()
        with redirect_stdout(out):
            main(["-C", directory, "status", CHANGE, "--json"])  # --json after the subcommand
        self.assertEqual(json.loads(out.getvalue())["change"], CHANGE)


class SensorUnitTest(unittest.TestCase):
    def test_glob_semantics(self):
        self.assertTrue(gitops.matches("src/a/b.py", ["src/**"]))
        self.assertTrue(gitops.matches("x/migrations/1.sql", ["**/migrations/**"]))
        self.assertTrue(gitops.matches("migrations/1.sql", ["**/migrations/**"]))
        self.assertFalse(gitops.matches("src/a/b.py", ["src/*.py"]))
        self.assertFalse(gitops.matches("srcx/a.py", ["src/**"]))

    def test_skip_markers_cover_dart(self):
        for text in ("test('a', () {}, skip: true);", 'testWidgets("b", (t) async {}, skip: "later");',
                     "test('c', () {}, solo: true);", "@unittest.skip('x')", "it.only('d', () => {})"):
            self.assertTrue(sensors.SKIP.search(text), text)
        for text in ("test('a', () {});", "final skipped = 0;", "skip: false"):
            self.assertFalse(sensors.SKIP.search(text), text)

    def test_reports_are_valid_evidence_reports(self):
        passed = sensors.scope_guard(["src/a.py"], ["src/**"], [".github/**"])
        self.assertEqual((passed["verdict"], passed["findings"]), ("PASS", []))
        failed = sensors.tests_report([("unit", 1), ("lint", 0)])
        self.assertEqual(failed["verdict"], "FAIL")
        self.assertEqual(failed["expectedIds"], ["unit", "lint"])


def sensors_ids():
    return ("S-SCOPE", "S-TEST-INTEGRITY", "S-GIT", "S-RISK", "S-TESTS")


def ledger_events(workspace):
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect(workspace.state / "ledger.sqlite")) as db:
        return [json.loads(body) for (body,) in db.execute("SELECT body FROM events ORDER BY sequence")]


if __name__ == "__main__":
    unittest.main()
