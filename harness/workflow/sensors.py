"""P0 sensors. Each returns a sensor report shaped like the Evidence contract."""
import re

from . import gitops

ASSERTION = re.compile(
    r"\bassert\w*\b|\bexpect\s*\(|\.should\b|\bt\.(?:equal|deepEqual|ok|throws)\b|\bassertThat\b"
)
SKIP = re.compile(
    r"@(?:unittest\.)?skip\w*|pytest\.mark\.(?:skip|xfail)|\b(?:it|test|describe)\.(?:skip|only|todo)\s*\("
    r"|\bx(?:it|test|describe)\s*\(|\bf(?:it|describe)\s*\(|\bself\.skipTest\s*\(|t\.Skip\w*\s*\("
    r"""|\bskip\s*:\s*(?:true\b|['"])|\bsolo\s*:\s*true\b"""  # Dart: test(..., skip: true|'why'), solo: true
)


def report(sensor_id, expected, findings):
    return {
        "sensorId": sensor_id, "expectedIds": list(expected), "evaluatedIds": list(expected),
        "findings": list(findings), "verdict": "FAIL" if findings else "PASS",
    }


def scope_guard(changed, allowed, protected):
    findings = []
    for path in changed:
        if gitops.matches(path, protected):
            findings.append(f"caminho protegido alterado: {path}")
        elif not gitops.matches(path, allowed):
            findings.append(f"fora do escopo aprovado: {path}")
    return report("S-SCOPE", ["allowed-paths", "protected-paths"], findings)


def test_integrity(repo, baseline, changed, test_paths):
    findings = []
    for path in changed:
        if not gitops.matches(path, test_paths) or not gitops.exists_at(repo, baseline, path):
            continue
        current = repo / path
        if not current.is_file():
            findings.append(f"teste apagado: {path}")
            continue
        before = gitops.read_at(repo, baseline, path)
        after = current.read_text(encoding="utf-8", errors="replace")
        lost = len(ASSERTION.findall(before)) - len(ASSERTION.findall(after))
        if lost > 0:
            findings.append(f"{lost} asserção(ões) a menos: {path}")
        added = len(SKIP.findall(after)) - len(SKIP.findall(before))
        if added > 0:
            findings.append(f"{added} marcador(es) de skip/only novo(s): {path}")
    return report("S-TEST-INTEGRITY", ["deleted-tests", "assertion-count", "skip-markers"], findings)


def git_reconciliation(repo, baseline, ledger_audit):
    findings = []
    if not gitops.is_ancestor(repo, baseline, "HEAD"):
        findings.append(f"a baseline {baseline[:12]} não está na história do HEAD")
    if operation := gitops.pending_operation(repo):
        findings.append(f"operação Git em andamento: {operation}")
    try:
        ledger_audit()
    except Exception as error:  # the ledger reports every inconsistency as an exception
        findings.append(f"ledger inconsistente: {error}")
    return report("S-GIT", ["baseline-ancestor", "no-pending-operation", "ledger-chain"], findings)


def risk_gate(rule_ids, approved_level, current_level, blocking):
    order = ("Fast", "Standard", "Critical")
    findings = []
    if blocking:
        findings.append("sinal de risco obrigatório indeterminado")
    elif order.index(current_level) > order.index(approved_level):
        findings.append(f"risco subiu de {approved_level} para {current_level}: exige nova aprovação "
                        "(harness invalidate, depois harness approve)")
    return report("S-RISK", rule_ids, findings)


def tests_report(results):
    findings = [f"{command_id} terminou com {status}" for command_id, status in results if status != 0]
    return report("S-TESTS", [command_id for command_id, _ in results], findings)
