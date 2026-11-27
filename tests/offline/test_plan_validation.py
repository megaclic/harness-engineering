import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from harness.control.contracts import digest
from harness.control.plan_validation import PlanError, require_sensor_coverage, validate_plan
from tests.offline.fixtures import records


def ref(record):
    return {"kind": record["kind"], "id": record["id"], "sha256": digest(record)}


class PlanTests(unittest.TestCase):
    def setUp(self):
        fixtures = {item["kind"]: item for item in records()}
        self.requirement = fixtures["Requirement"]
        self.requirements = fixtures["RequirementSet"]
        self.requirements["requirements"] = [ref(self.requirement)]
        self.baseline = fixtures["ProjectSnapshot"]
        self.policy = fixtures["Policy"]
        self.plan = fixtures["Plan"]
        self.plan["requirements"] = ref(self.requirements)
        self.plan["baseline"] = ref(self.baseline)

    def verify(self):
        return validate_plan(self.plan, [self.baseline, self.requirements, self.requirement], self.policy)

    def add_task(self, task_id="T2", phase=2, depends=("T1",)):
        self.plan["tasks"].append({**self.plan["tasks"][0], "id": task_id, "phaseIndex": phase,
                                   "dependsOn": list(depends)})

    def test_accepts_backward_dependency_and_proves_exact_criteria(self):
        self.add_task()
        self.assertEqual(self.verify(), {
            "planSha256": digest(self.plan), "policySha256": digest(self.policy), "criterionIds": ["C1"],
        })

    def test_rejects_forward_dependency(self):
        self.add_task(depends=())
        self.plan["tasks"][0]["dependsOn"] = ["T2"]
        with self.assertRaisesRegex(PlanError, "T1.*later phase.*T2"):
            self.verify()

    def test_rejects_cycle_in_same_phase(self):
        self.add_task(phase=1)
        self.plan["tasks"][0]["dependsOn"] = ["T2"]
        with self.assertRaisesRegex(PlanError, "cycle"):
            self.verify()

    def test_rejects_unknown_dependency(self):
        self.plan["tasks"][0]["dependsOn"] = ["unknown"]
        with self.assertRaisesRegex(PlanError, "unknown dependency"):
            self.verify()

    def test_rejects_phase_gaps(self):
        self.add_task(phase=3)
        with self.assertRaisesRegex(PlanError, "contiguous"):
            self.verify()

    def test_rejects_duplicate_task_check_and_criterion_ids(self):
        with self.subTest(kind="task"):
            self.add_task(task_id="T1", phase=1)
            with self.assertRaisesRegex(PlanError, "duplicate task ID"):
                self.verify()
            self.plan["tasks"].pop()
        with self.subTest(kind="check"):
            self.plan["checks"].append(dict(self.plan["checks"][0]))
            with self.assertRaisesRegex(PlanError, "duplicate check ID"):
                self.verify()
            self.plan["checks"].pop()
        with self.subTest(kind="criterion"):
            self.requirement["criteria"].append({"id": "C1", "expected": "Different"})
            self.requirements["requirements"] = [ref(self.requirement)]
            self.plan["requirements"] = ref(self.requirements)
            with self.assertRaisesRegex(PlanError, "duplicate criterion ID"):
                self.verify()

    def test_rejects_missing_and_wrong_criterion_coverage(self):
        self.requirement["criteria"].append({"id": "C2", "expected": "New result"})
        self.requirements["requirements"] = [ref(self.requirement)]
        self.plan["requirements"] = ref(self.requirements)
        with self.assertRaisesRegex(PlanError, "task coverage.*C2"):
            self.verify()
        self.plan["tasks"][0]["criteria"].append("C2")
        with self.assertRaisesRegex(PlanError, "check coverage.*C2"):
            self.verify()
        self.plan["checks"][0]["criterionId"] = "C3"
        with self.assertRaisesRegex(PlanError, "unknown criterion.*C3"):
            self.verify()

    def test_rejects_check_and_task_commands_not_in_policy(self):
        self.plan["checks"][0]["commandIds"] = ["missing"]
        with self.assertRaisesRegex(PlanError, "unknown command.*missing"):
            self.verify()
        self.plan["checks"][0]["commandIds"] = ["unit"]
        self.plan["tasks"][0]["commandIds"] = ["another"]
        with self.assertRaisesRegex(PlanError, "unknown command.*another"):
            self.verify()

    def test_checks_exact_hash_and_same_scope_on_references(self):
        self.baseline["headCommit"] = "c" * 40
        with self.assertRaisesRegex(PlanError, "unresolved.*ProjectSnapshot"):
            self.verify()
        self.baseline["changeId"] = "other"
        self.plan["baseline"] = ref(self.baseline)
        with self.assertRaisesRegex(PlanError, "scope.*ProjectSnapshot"):
            self.verify()
        self.baseline["changeId"] = self.plan["changeId"]
        self.plan["baseline"] = ref(self.baseline)
        self.policy["projectId"] = "other"
        with self.assertRaisesRegex(PlanError, "scope.*Policy"):
            self.verify()

    def test_rejects_wrong_reference_id_even_with_the_correct_hash(self):
        self.plan["baseline"]["id"] = "wrong-id"
        with self.assertRaisesRegex(PlanError, "unresolved reference to ProjectSnapshot wrong-id"):
            self.verify()

    def test_rejects_two_versions_of_a_requirement_in_the_same_set(self):
        other = {**self.requirement, "statement": "Other revision"}
        self.requirements["requirements"].append(ref(other))
        self.plan["requirements"] = ref(self.requirements)
        with self.assertRaisesRegex(PlanError, "duplicate requirement ID"):
            validate_plan(self.plan, [self.baseline, self.requirements, self.requirement, other], self.policy)

    def test_cli_validates_plan_and_rejects_invalid_bundle(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            inputs = [root / name for name in ("plan.json", "records.json", "policy.json")]
            for path, artifact in zip(inputs, (self.plan, [self.baseline, self.requirements, self.requirement], self.policy)):
                path.write_text(json.dumps(artifact), encoding="utf-8")
            command = [sys.executable, "-B", "-m", "harness", "validate-plan", *map(str, inputs)]
            good = subprocess.run(command, capture_output=True, check=True)
            self.assertEqual(json.loads(good.stdout)["criterionIds"], ["C1"])
            inputs[1].write_text("{}", encoding="utf-8")
            bad = subprocess.run(command, capture_output=True)
            self.assertEqual(bad.returncode, 1)
            self.assertIn(b"records must be a JSON array", bad.stderr)


class CoverageTests(unittest.TestCase):
    def test_requires_exact_trusted_ids_and_checks_both_lists(self):
        evidence = next(item for item in records() if item["kind"] == "Evidence")
        report = evidence["report"]
        self.assertEqual(require_sensor_coverage(evidence, ["C1"]), frozenset({"C1"}))
        report["evaluatedIds"] = ["C2"]
        with self.assertRaisesRegex(PlanError, "evaluatedIds.*C1.*C2"):
            require_sensor_coverage(evidence, ["C1"])
        report["expectedIds"] = ["C2"]
        with self.assertRaisesRegex(PlanError, "expectedIds"):
            require_sensor_coverage(evidence, ["C1"])

    def test_required_sensor_fails_closed_without_coverage_or_pass(self):
        evidence = next(item for item in records() if item["kind"] == "Evidence")
        with self.assertRaisesRegex(PlanError, "empty"):
            require_sensor_coverage(evidence, [])
        evidence["report"]["verdict"] = "INCONCLUSIVE"
        evidence["report"]["reasonCode"] = "missing"
        with self.assertRaisesRegex(PlanError, "PASS"):
            require_sensor_coverage(evidence, ["C1"])
