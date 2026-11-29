"""Command-line entry points."""
import argparse
import json
import sys
from pathlib import Path

from .control.contracts import ContractError, Contracts, parse_json
from .control.ledger import Ledger
from .control.plan_validation import validate_plan
from .workflow import gitops
from .workflow.orchestrator import Workspace, actor_id, init


def _criterion(text):
    if "=" not in text:
        raise argparse.ArgumentTypeError('use ID=resultado esperado, por exemplo "C1=Login bloqueia após 5 erros"')
    criterion_id, expected = text.split("=", 1)
    return criterion_id.strip(), expected.strip()


def _parser():
    parser = argparse.ArgumentParser(prog="harness")
    parser.add_argument("--json", action="store_true", help="imprimir o resultado em JSON")
    parser.add_argument("-C", dest="directory", type=Path, default=Path("."), help="repositório do projeto")
    # --json is also accepted after the subcommand (harness run CH-1 --json); SUPPRESS keeps the global value.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="imprimir o resultado em JSON")
    sub = parser.add_subparsers(dest="command", required=True)
    sub_add = sub.add_parser
    sub.add_parser = lambda *a, **k: sub_add(*a, parents=[common], **k)

    sub.add_parser("init", help="criar .harness/config.json no projeto")
    new = sub.add_parser("new", help="registrar uma mudança: requisito, critérios e escopo")
    new.add_argument("change")
    new.add_argument("--statement", required=True)
    new.add_argument("--criterion", type=_criterion, action="append", required=True)
    new.add_argument("--scope", action="append", required=True, help="padrão glob permitido, repetível")
    new.add_argument("--level", choices=["Fast", "Standard", "Critical"], default="Fast",
                     help="nível mínimo; o risco calculado pode elevá-lo")
    sub.add_parser("approve", help="aprovar a próxima etapa pendente").add_argument("change")
    run = sub.add_parser("run", help="chamar o agente e verificar o resultado")
    run.add_argument("change")
    run.add_argument("--agent", required=True)
    sub.add_parser("check", help="rodar os sensores e os testes").add_argument("change")
    sub.add_parser("status", help="estado da mudança").add_argument("change")
    sub.add_parser("prompt", help="mostrar o prompt enviado ao agente").add_argument("change")
    invalidate = sub.add_parser("invalidate", help="voltar a DRAFT em nova época, para reaprovar")
    invalidate.add_argument("change")
    invalidate.add_argument("--reason", required=True)
    invalidate.add_argument("--scope", action="append", help="substituir o escopo aprovado")

    validate = sub.add_parser("validate", help="validar um registro JSON e imprimir seu SHA-256")
    validate.add_argument("record", type=Path)
    plan = sub.add_parser("validate-plan", help="validar um plano contra registros e política")
    plan.add_argument("plan", type=Path)
    plan.add_argument("records", type=Path)
    plan.add_argument("policy", type=Path)
    audit = sub.add_parser("ledger-audit", help="auditar a cadeia de uma mudança")
    audit.add_argument("database", type=Path)
    audit.add_argument("project")
    audit.add_argument("change")
    return parser


def _actor(directory):
    return actor_id(gitops.git(directory, "config", "user.name", check=False))


def _human(result):
    if "sensors" in result:
        lines = [f"Verificação: {result['verdict']} (estado {result['state']})"]
        for report in result["sensors"]:
            lines.append(f"  {report['verdict']:<5} {report['sensorId']}")
            lines += [f"        - {finding}" for finding in report["findings"]]
        lines += [f"  log: {item['path']}" for item in result.get("logs", [])]
        if agent := result.get("agent"):
            lines.append(f"Agente: código {agent['exitCode']}, saída em {agent['log']}")
            if agent.get("metrics"):
                lines.append("  " + ", ".join(f"{key}={value}" for key, value in agent["metrics"].items()))
        return "\n".join(lines)
    lines = [f"{key}: {value}" for key, value in result.items() if key not in ("changed", "next")]
    if result.get("changed"):
        lines.append("alterados: " + ", ".join(result["changed"]))
    if result.get("next"):
        lines.append("próximo passo: " + result["next"])
    return "\n".join(lines)


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = _parser().parse_args(argv)
    code = 0
    try:
        if args.command == "init":
            result = {"config": str(init(args.directory)),
                      "next": "revise testCommands e riskRules, faça commit e rode harness new"}
        elif args.command == "validate":
            record = parse_json(args.record.read_bytes())
            record_digest = Contracts().validate(record)
            result = {"kind": record["kind"], "sha256": record_digest}
        elif args.command == "validate-plan":
            result = validate_plan(parse_json(args.plan.read_bytes()), parse_json(args.records.read_bytes()),
                                   parse_json(args.policy.read_bytes()))
        elif args.command == "ledger-audit":
            result = Ledger(args.database).audit(args.project, args.change)
        else:
            workspace = Workspace(args.directory)
            if args.command == "new":
                result = workspace.new(args.change, statement=args.statement, criteria=args.criterion,
                                       scope=args.scope, actor=_actor(args.directory), level=args.level)
            elif args.command == "approve":
                result = workspace.approve(args.change, actor=_actor(args.directory), confirm=input)
            elif args.command == "run":
                agent = workspace.run_agent(args.change, args.agent)
                result = workspace.check(args.change)
                result["agent"] = agent
                code = 0 if result["verdict"] == "PASS" else 1
            elif args.command == "check":
                result = workspace.check(args.change)
                code = 0 if result["verdict"] == "PASS" else 1
            elif args.command == "prompt":
                print(workspace.prompt(args.change))
                return 0
            elif args.command == "invalidate":
                result = workspace.invalidate(args.change, actor=_actor(args.directory), reason=args.reason,
                                              scope=args.scope)
            else:
                result = workspace.status(args.change)
    except (ContractError, OSError, gitops.GitError) as error:
        machine = args.json or args.command in ("validate", "validate-plan", "ledger-audit")
        print(json.dumps({"error": str(error)}) if machine else f"erro: {error}", file=sys.stderr)
        return 1
    machine = args.json or args.command in ("validate", "validate-plan", "ledger-audit")
    print(json.dumps(result, ensure_ascii=False) if machine else _human(result))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
