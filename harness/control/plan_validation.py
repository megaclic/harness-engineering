"""Deterministic checks across the records that make up a plan."""
from graphlib import CycleError, TopologicalSorter

from .contracts import ContractError, Contracts


class PlanError(ContractError):
    """The records have valid shapes but do not form a valid plan or proof."""


def _check_scope(record, plan):
    if (record["projectId"], record["changeId"]) != (plan["projectId"], plan["changeId"]):
        raise PlanError(f"scope mismatch for {record['kind']} {record['id']}")


def _by_id(records, label):
    result = {}
    for record in records:
        item_id = record["id"]
        if item_id in result:
            raise PlanError(f"duplicate {label} ID: {item_id}")
        result[item_id] = record
    return result


def _check_criteria(used, expected, label):
    unknown = used - expected
    if unknown:
        raise PlanError(f"{label}: unknown criterion IDs: {', '.join(sorted(unknown))}")
    missing = expected - used
    if missing:
        raise PlanError(f"{label} coverage missing: {', '.join(sorted(missing))}")


def validate_plan(plan, records, policy, *, contracts=None):
    """Validate a proposed plan against explicit local records and the selected policy."""
    contracts = contracts if contracts is not None else Contracts()
    plan_digest = contracts.validate(plan)
    policy_digest = contracts.validate(policy)
    if plan["kind"] != "Plan" or policy["kind"] != "Policy":
        raise PlanError("expected a Plan and a Policy")
    _check_scope(policy, plan)
    if not isinstance(records, list):
        raise PlanError("records must be a JSON array")

    index = {}
    for item in records:
        item_digest = contracts.validate(item)
        index[item["kind"], item["id"], item_digest] = item

    def resolve(ref):
        key = ref["kind"], ref["id"], ref["sha256"]
        if key not in index:
            raise PlanError(f"unresolved reference to {ref['kind']} {ref['id']}")
        item = index[key]
        _check_scope(item, plan)
        return item

    resolve(plan["baseline"])
    requirement_set = resolve(plan["requirements"])
    requirements = _by_id((resolve(ref) for ref in requirement_set["requirements"]), "requirement")
    criteria = set(_by_id((c for req in requirements.values() for c in req["criteria"]), "criterion"))
    commands = set(_by_id(policy["commandCatalog"], "command"))
    tasks = _by_id(plan["tasks"], "task")
    checks = _by_id(plan["checks"], "check")
    phases = sorted({task["phaseIndex"] for task in tasks.values()})
    if any(index != phase for index, phase in enumerate(phases, start=1)):
        raise PlanError("task phases must be contiguous from 1")

    graph = {}
    for task_id, task in tasks.items():
        for dependency in task["dependsOn"]:
            if dependency not in tasks:
                raise PlanError(f"{task_id}: unknown dependency {dependency}")
            if tasks[dependency]["phaseIndex"] > task["phaseIndex"]:
                raise PlanError(f"{task_id} depends on later phase task {dependency}")
        graph[task_id] = task["dependsOn"]
    try:
        TopologicalSorter(graph).prepare()
    except CycleError as error:
        raise PlanError(f"task dependency cycle: {' -> '.join(error.args[1])}") from error

    _check_criteria({c for task in tasks.values() for c in task["criteria"]}, criteria, "task")
    _check_criteria({check["criterionId"] for check in checks.values()}, criteria, "check")
    for item in (*tasks.values(), *checks.values()):
        unknown = set(item["commandIds"]) - commands
        if unknown:
            raise PlanError(f"{item['id']}: unknown command IDs: {', '.join(sorted(unknown))}")

    return {"planSha256": plan_digest, "policySha256": policy_digest, "criterionIds": sorted(criteria)}


def require_sensor_coverage(evidence, expected_ids, *, contracts=None):
    """Check coverage against Control's expected IDs for a mandatory sensor.

    Producer authentication and evidence admissibility are separate checks.
    """
    contracts = contracts if contracts is not None else Contracts()
    contracts.validate(evidence)
    if evidence["kind"] != "Evidence" or evidence["type"] != "sensor":
        raise PlanError("expected sensor Evidence")
    expected = frozenset(expected_ids)
    if not expected:
        raise PlanError("mandatory sensor has empty expected coverage")
    report = evidence["report"]
    if report["verdict"] != "PASS":
        raise PlanError("mandatory sensor requires PASS")
    for field in ("expectedIds", "evaluatedIds"):
        actual = set(report[field])
        if actual != expected:
            raise PlanError(f"{field} mismatch: expected {sorted(expected)}, found {sorted(actual)}")
    return expected
