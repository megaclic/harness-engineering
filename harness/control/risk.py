"""Classify risk from trusted, recorded rule outcomes."""
from .contracts import ContractError, Contracts

_LEVELS = ("Fast", "Standard", "Critical")
_PHASE = {
    "planning": "plan",
    "pre-execution": "execution",
    "post-change": "execution",
    "pre-verification": "execution",
    "pre-publication": "publication",
}


class RiskError(ContractError):
    """The assessment cannot be calculated from the supplied context."""


def _reference(record, sha256):
    return {"kind": record["kind"], "id": record["id"], "sha256": sha256}


def _ref_order(ref):
    return ref["kind"], ref["id"], ref["sha256"]


def assess_risk(policy, outcomes, *, assessment_id, epoch, checkpoint, central_floor,
                inputs, previous=None, contracts=None):
    """Return a RiskAssessment without executing rules or authorizing an effect.

    Control supplies the floor from the pinned central policy, the effective
    policy, the rule outcomes, and its latest confirmed assessment, if any.
    """
    contracts = contracts if contracts is not None else Contracts()
    policy_sha = contracts.validate(policy)
    if policy["kind"] != "Policy" or checkpoint not in _PHASE or central_floor not in _LEVELS:
        raise RiskError("expected a Policy, known checkpoint and valid central floor")

    rule_ids = [rule["id"] for rule in policy["rules"]]
    if len(rule_ids) != len(set(rule_ids)):
        raise RiskError("duplicate rule ID in policy")
    rules = {rule["id"]: rule for rule in policy["rules"] if _PHASE[checkpoint] in rule["phases"]}
    if not rules:
        raise RiskError(f"no applicable risk rules for {checkpoint}")
    extra = set(outcomes) - rules.keys()
    if extra:
        raise RiskError(f"outcomes not applicable at {checkpoint}: {', '.join(sorted(extra))}")

    levels = [central_floor, policy["floor"]]
    project, change = policy["projectId"], policy["changeId"]
    assessment_inputs = list(inputs)
    if previous is not None:
        previous_sha = contracts.validate(previous)
        if (previous["kind"], previous["projectId"], previous["changeId"]) != ("RiskAssessment", project, change):
            raise RiskError("previous assessment belongs to a different scope")
        if previous["epoch"] > epoch:
            raise RiskError("previous assessment belongs to a later epoch")
        if previous["epoch"] == epoch:
            levels.append(previous["level"])
            previous_ref = _reference(previous, previous_sha)
            if previous_ref not in assessment_inputs:
                assessment_inputs.append(previous_ref)

    signals = []
    blocking = False
    for rule_id, rule in sorted(rules.items()):
        outcome = outcomes.get(rule_id, "unknown")
        signals.append({"ruleId": rule_id, "outcome": outcome, "floor": rule["floor"], "observedIn": inputs})
        if outcome == "matched":
            levels.append(rule["floor"])
        if outcome == "unknown" and rule["required"]:
            blocking = True

    result = {
        "kind": "RiskAssessment", "schemaVersion": policy["schemaVersion"], "id": assessment_id,
        "projectId": project, "changeId": change, "epoch": epoch, "checkpoint": checkpoint,
        "policy": _reference(policy, policy_sha), "inputs": assessment_inputs, "signals": signals,
        "level": "Critical" if blocking else max(levels, key=_LEVELS.index), "blocking": blocking,
    }
    try:
        contracts.validate(result)
    except ContractError as error:
        raise RiskError(str(error)) from error
    result["inputs"] = sorted(assessment_inputs, key=_ref_order)
    sources = sorted(inputs, key=_ref_order)
    for signal in signals:
        signal["observedIn"] = sources
    return result
