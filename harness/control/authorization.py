"""Human confirmation and effect guards for the trusted Control process."""
import hashlib
import hmac
from dataclasses import dataclass
from datetime import datetime

from .contracts import ContractError, Contracts, canonical_bytes, digest, parse_json

_BINDINGS = {
    "requirements": {"RequirementSet", "DecisionSet", "ScopedPolicy"},
    "plan": {"Authorization", "Plan", "RiskAssessment", "ScopedPolicy"},
    "execution": {"Authorization", "Plan", "RiskAssessment", "ProjectSnapshot", "Toolchain", "ScopedPolicy"},
    "publication": {"ReleaseManifest", "EvidenceSet", "RiskAssessment", "ScopedPolicy"},
}
_CHECKPOINT = {"plan": "planning", "execution": "pre-execution", "publication": "pre-publication"}
_LEVELS = ("Fast", "Standard", "Critical")
_EFFECTS = {
    "APPROVE_REQUIREMENTS": ("requirements", "approve-requirements", "REQUIREMENTS_APPROVED"),
    "APPROVE_PLAN": ("plan", "approve-plan", "PLAN_APPROVED"),
    "BEGIN_EXECUTION": ("execution", None, "EXECUTING"),
    "BEGIN_PUBLICATION": ("publication", "publish", "PUBLISHING"),
}


class AuthorizationError(ContractError):
    """A human decision is absent, stale, or outside its authorized scope."""


@dataclass(frozen=True)
class HumanApproval:
    """Receipt stored by Control alongside the immutable Authorization."""
    tag: str


def _tag(key, authorization):
    return hmac.new(key, b"harness/authorization/v1\0" + canonical_bytes(authorization),
                    hashlib.sha256).hexdigest()


def _ref(record, sha256):
    return {"kind": record["kind"], "id": record["id"], "sha256": sha256}


def _scope(record):
    return record["projectId"], record["changeId"]


def _key(keys, actor_id):
    key = keys.get(actor_id)
    if not isinstance(key, bytes) or len(key) < 32:
        raise AuthorizationError("operator key unavailable")
    return key


def confirm_locally(request, *, operator_id, key, approved_risk=None, read_confirmation=input, contracts=None):
    """Show the exact request on the local operator channel and authenticate their explicit act."""
    contracts = contracts if contracts is not None else Contracts()
    request = parse_json(canonical_bytes(request))
    contracts.validate(request)
    if request["kind"] != "Authorization" or request["issuerId"] != operator_id:
        raise AuthorizationError("request does not belong to this operator")
    secret = _key({operator_id: key}, operator_id)
    if request["phase"] in _CHECKPOINT:
        _approved_risk(contracts, request, approved_risk)
    preview = canonical_bytes(request).decode("utf-8")
    if approved_risk is not None:
        preview += "\nRisk: " + approved_risk["level"]
    phrase = f'{request["decision"]} {request["requestId"]}'
    if read_confirmation(f'{preview}\nType "{phrase}" to confirm: ') != phrase:
        raise AuthorizationError("human confirmation did not match the request")
    return HumanApproval(_tag(secret, request))


def _approved_risk(contracts, request, approved):
    if approved is None:
        raise AuthorizationError("approved risk assessment is missing")
    sha256 = contracts.validate(approved)
    if (approved["kind"] != "RiskAssessment" or _scope(approved) != _scope(request)
            or approved["epoch"] != request["epoch"] or approved["checkpoint"] != _CHECKPOINT[request["phase"]]
            or _ref(approved, sha256) not in request["bindings"]):
        raise AuthorizationError("approved risk does not match the request")


def require_authorization(request, approval, *, operator_keys, now, scoped_policy, phase, scope,
                          epoch, request_id, expected_bindings, revoked=(), approved_risk=None,
                          current_risk=None, contracts=None):
    """Check a receipt against context derived by Control at the point of use."""
    contracts = contracts if contracts is not None else Contracts()
    sha256 = contracts.validate(request)
    policy_sha = contracts.validate(scoped_policy)
    if request["kind"] != "Authorization" or scoped_policy["kind"] != "ScopedPolicy" or phase not in _BINDINGS:
        raise AuthorizationError("expected authorization and scoped policy")
    if (_scope(request) != _scope(scoped_policy) or request["phase"] != phase
            or scoped_policy["phase"] != phase or request["epoch"] != epoch
            or request["requestId"] != request_id):
        raise AuthorizationError("phase, project, change, request, or epoch mismatch")
    issuer = request["issuerId"]
    if issuer not in scoped_policy["authorizedIssuerIds"]:
        raise AuthorizationError("operator is not authorized by policy")
    tag = _tag(_key(operator_keys, issuer), request)
    if not isinstance(approval, HumanApproval) or not hmac.compare_digest(tag, approval.tag):
        raise AuthorizationError("invalid human approval receipt")
    if request["decision"] != "granted" or sha256 in revoked:
        raise AuthorizationError("authorization denied or revoked")

    issued = datetime.fromisoformat(request["issuedAt"])
    expires = datetime.fromisoformat(request["expiresAt"]) if request["expiresAt"] else None
    if now.utcoffset() is None or now < issued or (expires is not None and not now < expires):
        raise AuthorizationError("authorization outside its validity interval")

    bindings = request["bindings"]
    if ({ref["kind"] for ref in bindings} != _BINDINGS[phase] or len(bindings) != len(_BINDINGS[phase])
            or {canonical_bytes(ref) for ref in bindings} != {canonical_bytes(ref) for ref in expected_bindings}
            or _ref(scoped_policy, policy_sha) not in bindings):
        raise AuthorizationError("authorization bindings differ from the current request")
    for field in ("operations", "targets"):
        if (not scope[field] or not set(scope[field]) <= set(request["scope"][field])
                or not set(request["scope"][field]) <= set(scoped_policy["scope"][field])):
            raise AuthorizationError(f"authorization scope mismatch for {field}")
    if phase == "publication" and len(request["scope"]["targets"]) != 1:
        raise AuthorizationError("publication requires one exact target")

    if phase in _CHECKPOINT:
        _approved_risk(contracts, request, approved_risk)
        if current_risk is None:
            raise AuthorizationError("current risk assessment is missing")
        contracts.validate(current_risk)
        if (current_risk["kind"] != "RiskAssessment" or _scope(current_risk) != _scope(request)
                or current_risk["epoch"] != epoch or current_risk["policy"] != approved_risk["policy"]
                or (phase == "execution" and current_risk["checkpoint"] not in
                    {"pre-execution", "post-change", "pre-verification"})
                or (phase != "execution" and current_risk["checkpoint"] != _CHECKPOINT[phase])):
            raise AuthorizationError("current risk is outside the authorized context")
        if (approved_risk["blocking"] or current_risk["blocking"]
                or _LEVELS.index(current_risk["level"]) > _LEVELS.index(approved_risk["level"])):
            raise AuthorizationError("risk blocks the effect or requires a new human approval")
    return sha256


def guard_transition(record, *, request, approval, target, scope, **context):
    """Apply a fresh authorization decision inside a Ledger append guard."""
    if record["event"] not in _EFFECTS:
        raise AuthorizationError("event has no authorization mapping")
    phase, operation, destination = _EFFECTS[record["event"]]
    if (_scope(record) != _scope(request) or record["epoch"] != request["epoch"]
            or _ref(request, digest(request)) not in record["refs"]
            or target not in scope["targets"] or (operation is not None and scope["operations"] != [operation])):
        raise AuthorizationError("transition is outside the request")
    require_authorization(request, approval, phase=phase, epoch=record["epoch"], scope=scope, **context)
    return destination
