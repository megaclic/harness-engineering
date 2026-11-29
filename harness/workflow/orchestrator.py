"""Drive one change through requirements, plan, approvals, execution and verification.

Local records are traceability, not a security boundary (AD-008): they live in
.harness/state with the same OS user as the agent.
"""
import hashlib
import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from ..control.contracts import ContractError, Contracts, canonical_bytes, digest, parse_json
from ..control.ledger import Ledger
from ..control.plan_validation import PlanError, require_sensor_coverage, validate_plan
from ..control.risk import assess_risk
from . import gitops, sensors

LEVELS = ("Fast", "Standard", "Critical")
SENSOR_IDS = ("S-SCOPE", "S-TEST-INTEGRITY", "S-GIT", "S-RISK", "S-TESTS")
_ID = re.compile(r"^[a-zA-Z][a-zA-Z0-9._-]{0,95}$")
PROMPT = """Você é o implementador de uma mudança controlada pelo Harness Engineering.

Mudança: {change}
Requisito: {statement}

Critérios de aceite:
{criteria}

Escopo aprovado (só altere arquivos que casem com estes padrões):
{scope}

Proibido alterar: {protected}
Não apague testes, não remova asserções e não adicione skip/only para fazer a suíte passar.
Comandos de verificação, que o Harness roda depois de você: {commands}
Não tente rodá-los nem inspecionar .harness/: nesta sessão eles pedem permissão e serão negados.

Implemente a mudança e pare. Não faça commit, push nem publicação.
Depois que você terminar, o Harness verifica escopo, integridade dos testes, risco e a suíte."""

AGENT_METRICS = ("num_turns", "duration_ms", "total_cost_usd", "is_error")


def agent_metrics(stdout):
    """Pull run metrics from an agent's JSON output (claude --output-format json); None if it isn't JSON."""
    try:
        data = json.loads(stdout.decode("utf-8", errors="replace").strip().splitlines()[-1])
    except (ValueError, IndexError):
        return None
    if not isinstance(data, dict):
        return None
    metrics = {key: data[key] for key in AGENT_METRICS if key in data}
    if isinstance(data.get("permission_denials"), list):
        metrics["permission_denials"] = len(data["permission_denials"])
    return metrics or None


class WorkflowError(ContractError):
    """The requested step does not fit the change's state or the project's configuration."""


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ref(record):
    return {"kind": record["kind"], "id": record["id"], "sha256": digest(record)}


def _tree(snapshot):
    """Digest of what a snapshot describes, independent of the record's own ID."""
    return digest({"head": snapshot["headCommit"], "entries": snapshot["entries"]})


def _sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _slug(text, prefix):
    value = re.sub(r"[^a-zA-Z0-9._-]+", "-", text).strip("-.") or "x"
    value = value if value[0].isalpha() else prefix + value
    return value[:96]


def remaining_approvals(state, level):
    """Human acts still needed before execution, in order."""
    steps = ["requisitos", "plano e execução"] if level == "Fast" else ["requisitos", "plano", "execução"]
    done = {"DRAFT": 0, "REQUIREMENTS_APPROVED": 1, "PLAN_APPROVED": 2}.get(state)
    return [] if done is None else steps[done:]


def actor_id(name):
    return _slug("human." + (name or "operator"), "h")


def default_config(repo):
    tests = []
    if (repo / "package.json").exists():
        tests = [{"id": "tests", "argv": ["npm", "test"], "timeoutMs": 900000}]
    elif (repo / "pyproject.toml").exists() or (repo / "tests").is_dir():
        tests = [{"id": "tests", "argv": ["python", "-m", "pytest"], "timeoutMs": 900000}]
    return {
        "projectId": _slug(repo.name, "p"),
        "floor": "Fast",
        "testCommands": tests,
        "protectedPaths": [".harness/**", ".github/**", "AGENTS.md", "CLAUDE.md"],
        "testPaths": ["test/**", "tests/**", "**/__tests__/**", "**/*.test.*", "**/*.spec.*",
                      "**/test_*.py", "**/*_test.py", "**/*_test.go"],
        "riskRules": [
            {"id": "migrations", "paths": ["**/migrations/**", "**/*.sql"], "floor": "Critical"},
            {"id": "auth", "paths": ["**/auth/**", "**/*auth*.*", "**/*permission*.*"], "floor": "Critical"},
            {"id": "ci", "paths": [".github/**"], "floor": "Critical"},
            {"id": "dependencies", "paths": ["package.json", "**/package-lock.json", "pyproject.toml",
                                             "uv.lock", "**/requirements*.txt"], "floor": "Standard"},
        ],
        "agents": {
            "codex": ["codex", "exec", "--full-auto", "{prompt}"],
            "claude": ["claude", "-p", "--permission-mode", "acceptEdits", "{prompt}"],
        },
    }


def init(path):
    """Create .harness/config.json and ignore the local state directory."""
    repo = gitops.root(path)
    config_path = repo / ".harness" / "config.json"
    if config_path.exists():
        raise WorkflowError(f"{config_path} já existe")
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(default_config(repo), indent=2, ensure_ascii=False) + "\n",
                           encoding="utf-8", newline="\n")
    ignore = repo / ".gitignore"
    lines = ignore.read_text(encoding="utf-8").splitlines() if ignore.exists() else []
    if gitops.STATE_DIR + "/" not in lines:
        with ignore.open("a", encoding="utf-8", newline="\n") as handle:
            if ignore.exists() and ignore.stat().st_size and not ignore.read_bytes().endswith(b"\n"):
                handle.write("\n")
            handle.write(gitops.STATE_DIR + "/\n")
    return config_path


class Workspace:
    def __init__(self, path, *, contracts=None):
        self.repo = gitops.root(path)
        self.contracts = contracts or Contracts()
        config_path = self.repo / ".harness" / "config.json"
        if not config_path.exists():
            raise WorkflowError("projeto sem .harness/config.json; rode harness init")
        self.config = parse_json(config_path.read_bytes())
        for key in ("projectId", "floor", "testCommands", "protectedPaths", "testPaths", "riskRules", "agents"):
            if key not in self.config:
                raise WorkflowError(f"config sem o campo {key}")
        if not self.config["testCommands"]:
            raise WorkflowError("config sem testCommands: informe ao menos um comando de teste")
        self.state = self.repo / gitops.STATE_DIR
        self.state.mkdir(parents=True, exist_ok=True)
        self.ledger = Ledger(self.state / "ledger.sqlite", contracts=self.contracts)
        self.project = self.config["projectId"]

    # ---- records ----------------------------------------------------------------
    def _dir(self, change):
        return self.state / "changes" / change

    def _record(self, change, kind, record_id, **fields):
        return {"kind": kind, "schemaVersion": "0.1.0", "id": record_id,
                "projectId": self.project, "changeId": change, **fields}

    def _save(self, change, record):
        self.contracts.validate(record)
        folder = self._dir(change) / "records"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{record['kind']}-{record['id']}.json").write_bytes(canonical_bytes(record))
        return _ref(record)

    def _load(self, change, ref):
        path = self._dir(change) / "records" / f"{ref['kind']}-{ref['id']}.json"
        if not path.exists():
            raise WorkflowError(f"registro ausente: {ref['kind']} {ref['id']}")
        record = parse_json(path.read_bytes())
        if self.contracts.validate(record) != ref["sha256"]:
            raise WorkflowError(f"registro alterado depois de referenciado: {ref['kind']} {ref['id']}")
        return record

    def _meta(self, change):
        path = self._dir(change) / "change.json"
        if not path.exists():
            raise WorkflowError(f"mudança desconhecida: {change}")
        return json.loads(path.read_text(encoding="utf-8"))

    def _save_meta(self, change, meta):
        self._dir(change).mkdir(parents=True, exist_ok=True)
        (self._dir(change) / "change.json").write_text(
            json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    # ---- ledger -----------------------------------------------------------------
    def audit(self, change):
        if not (self.state / "ledger.sqlite").exists():
            return {"state": None, "sequence": 0, "epoch": None, "headSha256": None}
        return self.ledger.audit(self.project, change)

    def _transition(self, change, event, to, refs, actor, *, epoch=None):
        head = self.audit(change)
        sequence = head["sequence"] + 1
        record = self._record(
            change, "StateTransition", f"T{sequence}", eventId=f"E{sequence}-{event}", sequence=sequence,
            previousSha256=head["headSha256"], epoch=epoch or head["epoch"] or 1, event=event,
            to=to, actorId=actor, at=_now(), refs=refs, **{"from": head["state"]},
        )

        def guard(candidate):
            # Every referenced record must still be the exact bytes that were shown or produced.
            for ref in candidate["refs"]:
                self._load(change, ref)
            return candidate["to"]

        return self.ledger.append(record, check_guard=guard)

    # ---- policy, plan, risk -----------------------------------------------------
    def _commands(self):
        catalog = []
        for command in self.config["testCommands"]:
            executable = shutil.which(command["argv"][0])
            if executable is None:
                raise WorkflowError(f"executável não encontrado: {command['argv'][0]}")
            catalog.append({"id": command["id"], "executableSha256": _sha_file(executable),
                            "argv": list(command["argv"]), "cwd": ".", "envKeys": [],
                            "timeoutMs": int(command.get("timeoutMs", 900000))})
        return catalog

    def _policy(self, change, actor, epoch):
        rules = [{"id": "baseline", "evaluatorId": "always", "configSha256": digest({}), "floor": "Fast",
                  "required": True, "phases": ["plan", "execution"]}]
        rules += [{"id": rule["id"], "evaluatorId": "path-glob", "configSha256": digest(rule["paths"]),
                   "floor": rule["floor"], "required": True, "phases": ["plan", "execution"]}
                  for rule in self.config["riskRules"]]
        return self._record(
            change, "Policy", f"policy-e{epoch}", corePolicySha256=digest(list(SENSOR_IDS)),
            projectPolicySha256=digest(self.config), floor=self.config["floor"],
            requiredSensorIds=list(SENSOR_IDS), commandCatalog=self._commands(), rules=rules,
            authorizedIssuerIds=[actor],
        )

    def _outcomes(self, paths, scope=()):
        # Test files cannot change production behaviour; Test Integrity guards them instead.
        paths = [p for p in paths if not gitops.matches(p, self.config["testPaths"])]
        outcomes = {"baseline": "clear"}
        for rule in self.config["riskRules"]:
            hit = any(gitops.matches(p, rule["paths"]) for p in paths) or any(
                gitops.matches(s, rule["paths"]) for s in scope)
            outcomes[rule["id"]] = "matched" if hit else "clear"
        return outcomes

    def _plan_records(self, change, meta, actor, epoch, scope, minimum_level, extra_paths=()):
        requirement_set = self._load(change, meta["refs"]["RequirementSet"])
        requirement = self._load(change, requirement_set["requirements"][0])
        snapshot = self._load(change, meta["refs"]["ProjectSnapshot"])
        policy = self._policy(change, actor, epoch)
        criteria = [c["id"] for c in requirement["criteria"]]
        command_ids = [c["id"] for c in policy["commandCatalog"]]
        plan = self._record(
            change, "Plan", f"plan-e{epoch}", requirements=_ref(requirement_set), baseline=_ref(snapshot),
            writePaths=list(scope),
            tasks=[{"id": "T1", "phaseIndex": 1, "description": requirement["statement"], "dependsOn": [],
                    "criteria": criteria, "commandIds": command_ids}],
            checks=[{"id": f"check-{c}", "criterionId": c, "commandIds": command_ids,
                     "expectedResult": "comandos de teste terminam com 0"} for c in criteria],
        )
        try:
            validate_plan(plan, [requirement, requirement_set, snapshot], policy, contracts=self.contracts)
        except (PlanError, ContractError) as error:
            raise WorkflowError(f"plano inválido: {error}") from error
        in_scope = [e["path"] for e in snapshot["entries"] if gitops.matches(e["path"], scope)]
        risk = assess_risk(policy, self._outcomes([*in_scope, *extra_paths], scope),
                           assessment_id=f"risk-plan-e{epoch}", epoch=epoch, checkpoint="planning",
                           central_floor="Fast", inputs=[_ref(plan), _ref(snapshot)], contracts=self.contracts)
        meta["refs"].update(Policy=self._save(change, policy), Plan=self._save(change, plan),
                            RiskAssessment=self._save(change, risk))
        meta.update(level=max(risk["level"], minimum_level, key=LEVELS.index), epoch=epoch,
                    verifiedTree=None)
        return meta

    def _snapshot(self, change, record_id, baseline):
        return self._record(change, "ProjectSnapshot", record_id, repositoryId=_slug(self.project, "r"),
                            baseCommit=baseline, headCommit=gitops.head(self.repo),
                            inventoryPolicySha256=digest("git ls-files cached+others exclude-standard v1"),
                            entries=gitops.inventory(self.repo))

    # ---- commands ---------------------------------------------------------------
    def new(self, change, *, statement, criteria, scope, actor, level="Fast"):
        if not _ID.match(change):
            raise WorkflowError("ID de mudança inválido: use letras, números, ponto, hífen ou sublinhado")
        if level not in LEVELS:
            raise WorkflowError(f"nível inválido: {level}")
        if self.audit(change)["state"] is not None or (self._dir(change) / "change.json").exists():
            raise WorkflowError(f"a mudança {change} já existe")
        if not gitops.is_clean(self.repo):
            raise WorkflowError("árvore de trabalho com alterações: faça commit ou stash antes de iniciar")
        if not criteria or not scope:
            raise WorkflowError("informe ao menos um critério e um padrão de escopo")
        baseline = gitops.head(self.repo)
        try:
            requirement = self._record(change, "Requirement", "requirement", statement=statement,
                                       criteria=[{"id": cid, "expected": text} for cid, text in criteria])
            self._save(change, requirement)
        except ContractError as error:
            raise WorkflowError(f"requisito inválido: {error}") from error
        requirement_set = self._record(change, "RequirementSet", "requirements",
                                       requirements=[_ref(requirement)])
        meta = {"baseline": baseline, "refs": {
            "RequirementSet": self._save(change, requirement_set),
            "ProjectSnapshot": self._save(change, self._snapshot(change, "baseline", baseline)),
        }}
        minimum = max(level, self.config["floor"], key=LEVELS.index)
        meta = self._plan_records(change, meta, actor, 1, scope, minimum)
        self._save_meta(change, meta)
        self._transition(change, "INIT", "DRAFT", [], actor, epoch=1)
        return self.status(change)

    def pending_approval(self, change):
        meta, state = self._meta(change), self.audit(change)["state"]
        if state == "DRAFT":
            return "requisitos", [("APPROVE_REQUIREMENTS", "REQUIREMENTS_APPROVED", ["RequirementSet"])]
        if state == "REQUIREMENTS_APPROVED":
            steps = [("APPROVE_PLAN", "PLAN_APPROVED", ["Plan", "Policy", "RiskAssessment"])]
            if meta["level"] == "Fast":
                steps.append(("BEGIN_EXECUTION", "EXECUTING", ["Plan", "RiskAssessment"]))
                return "plano e execução (nível Fast)", steps
            return "plano", steps
        if state == "PLAN_APPROVED":
            return "execução", [("BEGIN_EXECUTION", "EXECUTING", ["Plan", "RiskAssessment"])]
        raise WorkflowError(f"nada a aprovar no estado {state}")

    def approve(self, change, *, actor, confirm):
        meta = self._meta(change)
        label, steps = self.pending_approval(change)
        refs = meta["refs"]
        if actor not in self._load(change, refs["Policy"])["authorizedIssuerIds"]:
            raise WorkflowError(f"{actor} não está autorizado pela política desta mudança")
        shown = sorted({kind for _, _, kinds in steps for kind in kinds})
        summary = self.describe(change) + "\n\nAprovação de " + label + ":\n" + "\n".join(
            f"  {kind} {refs[kind]['id']} sha256={refs[kind]['sha256'][:16]}" for kind in shown)
        if confirm(summary + f'\n\nDigite "{change}" para aprovar: ').strip() != change:
            raise WorkflowError("aprovação não confirmada")
        for event, to, kinds in steps:
            self._transition(change, event, to, [refs[k] for k in kinds], actor)
        return self.status(change)

    def _requirement(self, change, meta):
        return self._load(change, self._load(change, meta["refs"]["RequirementSet"])["requirements"][0])

    def describe(self, change):
        meta = self._meta(change)
        requirement = self._requirement(change, meta)
        plan = self._load(change, meta["refs"]["Plan"])
        lines = [f"Mudança {change} (nível {meta['level']}, baseline {meta['baseline'][:12]})",
                 f"Requisito: {requirement['statement']}"]
        lines += [f"  {c['id']}: {c['expected']}" for c in requirement["criteria"]]
        lines.append("Escopo: " + ", ".join(plan["writePaths"]))
        lines.append("Testes: " + "; ".join(" ".join(c["argv"]) for c in self.config["testCommands"]))
        return "\n".join(lines)

    def prompt(self, change):
        meta = self._meta(change)
        requirement = self._requirement(change, meta)
        plan = self._load(change, meta["refs"]["Plan"])
        return PROMPT.format(
            change=change, statement=requirement["statement"],
            criteria="\n".join(f"- {c['id']}: {c['expected']}" for c in requirement["criteria"]),
            scope="\n".join(f"- {p}" for p in plan["writePaths"]),
            protected=", ".join(self.config["protectedPaths"]),
            commands="; ".join(" ".join(c["argv"]) for c in self.config["testCommands"]),
        )

    def run_agent(self, change, agent, *, runner=subprocess.run):
        if self.audit(change)["state"] != "EXECUTING":
            raise WorkflowError("a execução ainda não foi aprovada")
        template = self.config["agents"].get(agent)
        if not template:
            raise WorkflowError(f"agente não configurado: {agent}")
        prompt = self.prompt(change)
        argv = [prompt if part == "{prompt}" else part for part in template]
        executable = shutil.which(argv[0])
        if executable is None:
            raise WorkflowError(f"executável do agente não encontrado: {argv[0]}")
        done = runner([executable, *argv[1:]], cwd=self.repo, check=False, stdout=subprocess.PIPE)
        logs = self._dir(change) / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        log = logs / "agent.stdout"
        log.write_bytes(done.stdout or b"")
        return {"exitCode": done.returncode, "log": log.relative_to(self.repo).as_posix(),
                "metrics": agent_metrics(done.stdout or b"")}

    def _run_tests(self, change, attempt):
        logs = self._dir(change) / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        results, files = [], []
        for command in self.config["testCommands"]:
            executable = shutil.which(command["argv"][0]) or command["argv"][0]
            try:
                done = subprocess.run([executable, *command["argv"][1:]], cwd=self.repo, capture_output=True,
                                      timeout=int(command.get("timeoutMs", 900000)) / 1000, check=False)
                status, out, err = done.returncode, done.stdout, done.stderr
            except subprocess.TimeoutExpired as error:
                status, out, err = "timeout", error.stdout or b"", error.stderr or b""
            except OSError as error:
                status, out, err = "start-failed", b"", str(error).encode()
            for stream, data in (("stdout", out), ("stderr", err)):
                path = logs / f"{attempt}-{command['id']}.{stream}"
                path.write_bytes(data)
                files.append({"path": path.relative_to(self.repo).as_posix(),
                              "sha256": hashlib.sha256(data).hexdigest()})
            results.append((command["id"], status))
        return results, files

    def check(self, change, *, actor="harness"):
        head = self.audit(change)
        meta = self._meta(change)
        snapshot = self._snapshot(change, f"snapshot-{head['sequence'] + 1}", meta["baseline"])
        if head["state"] == "VERIFIED":
            if _tree(snapshot) == meta.get("verifiedTree"):
                return {"verdict": "PASS", "state": "VERIFIED", "stale": False, "sensors": [], "logs": []}
            # The tree changed after verification: the old evidence no longer describes it.
            snapshot_ref = self._save(change, snapshot)
            self._transition(change, "INVALIDATE", "EXECUTING", [snapshot_ref], actor)
            meta["verifiedTree"] = None
            self._save_meta(change, meta)
        elif head["state"] != "EXECUTING":
            raise WorkflowError(f"verificação só ocorre em EXECUTING; estado atual: {head['state']}")
        snapshot_ref = self._save(change, snapshot)
        begun = self._transition(change, "BEGIN_VERIFICATION", "VERIFYING", [snapshot_ref], actor)
        attempt = f"A{begun['record']['sequence']}"
        started = _now()

        plan = self._load(change, meta["refs"]["Plan"])
        policy = self._load(change, meta["refs"]["Policy"])
        approved_risk = self._load(change, meta["refs"]["RiskAssessment"])
        changed = gitops.changed_paths(self.repo, meta["baseline"])
        risk = assess_risk(policy, self._outcomes(changed), assessment_id=f"risk-{attempt}",
                           epoch=meta["epoch"], checkpoint="post-change", central_floor="Fast",
                           inputs=[_ref(plan), snapshot_ref], previous=approved_risk, contracts=self.contracts)
        risk_ref = self._save(change, risk)
        test_results, log_files = self._run_tests(change, attempt)
        reports = [
            sensors.scope_guard(changed, plan["writePaths"], self.config["protectedPaths"]),
            sensors.test_integrity(self.repo, meta["baseline"], changed, self.config["testPaths"]),
            sensors.git_reconciliation(self.repo, meta["baseline"],
                                       lambda: self.ledger.audit(self.project, change)),
            sensors.risk_gate([s["ruleId"] for s in risk["signals"]], meta["level"], risk["level"],
                              risk["blocking"]),
            sensors.tests_report(test_results),
        ]
        evidence_refs, verdict = [], "PASS"
        for report in reports:
            evidence = self._record(change, "Evidence", f"{attempt}-{report['sensorId']}", type="sensor",
                                    attemptId=attempt, producerId="harness", startedAt=started,
                                    finishedAt=_now(), inputs=[_ref(plan), snapshot_ref, risk_ref],
                                    report=report)
            evidence_refs.append(self._save(change, evidence))
            try:
                require_sensor_coverage(evidence, report["expectedIds"], contracts=self.contracts)
            except PlanError:
                verdict = "FAIL"
        if verdict == "PASS":
            self._transition(change, "VERIFICATION_PASSED", "VERIFIED", evidence_refs, actor)
            meta["verifiedTree"] = _tree(snapshot)
        else:
            self._transition(change, "VERIFICATION_FAILED", "EXECUTING", evidence_refs, actor)
        self._save_meta(change, meta)
        return {"verdict": verdict, "state": self.audit(change)["state"], "riskLevel": risk["level"],
                "changed": changed, "sensors": reports, "logs": log_files}

    def invalidate(self, change, *, actor, reason, scope=None):
        """Return to DRAFT in a new epoch; risk is re-assessed with what already changed."""
        head = self.audit(change)
        if head["state"] in (None, "PUBLISHING", "PUBLISHED", "RECONCILIATION_REQUIRED"):
            raise WorkflowError(f"não é possível invalidar no estado {head['state']}")
        meta = self._meta(change)
        scope = scope or self._load(change, meta["refs"]["Plan"])["writePaths"]
        changed = gitops.changed_paths(self.repo, meta["baseline"])
        meta = self._plan_records(change, meta, actor, head["epoch"] + 1, scope, meta["level"], changed)
        meta["invalidations"] = [*meta.get("invalidations", []),
                                 {"epoch": meta["epoch"], "reason": reason, "at": _now()}]
        self._save_meta(change, meta)
        self._transition(change, "INVALIDATE", "DRAFT", [meta["refs"]["Plan"], meta["refs"]["RiskAssessment"]],
                         actor, epoch=meta["epoch"])
        return self.status(change)

    def status(self, change):
        meta, head = self._meta(change), self.audit(change)
        result = {"change": change, "state": head["state"], "epoch": head["epoch"], "level": meta["level"],
                  "baseline": meta["baseline"], "sequence": head["sequence"],
                  "changed": gitops.changed_paths(self.repo, meta["baseline"])}
        if head["state"] == "VERIFIED":
            current = _tree(self._snapshot(change, "probe", meta["baseline"]))
            result["stale"] = current != meta.get("verifiedTree")
        pending = remaining_approvals(head["state"], meta["level"])
        result["pendingApprovals"] = pending
        approve = (f"harness approve {change} — falta(m) {len(pending)} aprovação(ões): " + "; ".join(
            f"{i}) {label}" for i, label in enumerate(pending, start=1)) + ". A execução só começa depois da última.")
        result["next"] = {
            "DRAFT": approve,
            "REQUIREMENTS_APPROVED": approve,
            "PLAN_APPROVED": approve,
            "EXECUTING": f"harness run {change} --agent codex|claude (ou edite e rode harness check {change})",
            "VERIFYING": f"verificação interrompida: rode harness invalidate {change}",
            "VERIFIED": "abra o PR; se alterar algo, rode harness check de novo",
        }.get(head["state"], "")
        return result
