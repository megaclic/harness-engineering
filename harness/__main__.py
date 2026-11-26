"""Offline command-line entry points."""
import argparse
import json
import sys
from pathlib import Path

from .control.contracts import ContractError, Contracts, parse_json
from .control.ledger import Ledger
from .control.plan_validation import validate_plan


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="harness-engineering")
    subcommands = parser.add_subparsers(dest="command", required=True)
    validate = subcommands.add_parser("validate", help="check a JSON record and print its SHA-256")
    validate.add_argument("record", type=Path)
    plan = subcommands.add_parser("validate-plan", help="check a plan against local records and policy")
    plan.add_argument("plan", type=Path)
    plan.add_argument("records", type=Path)
    plan.add_argument("policy", type=Path)
    audit = subcommands.add_parser("ledger-audit", help="audit a change's state and confirmed head")
    audit.add_argument("database", type=Path)
    audit.add_argument("project")
    audit.add_argument("change")
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            record = parse_json(args.record.read_bytes())
            record_digest = Contracts().validate(record)
            result = {"kind": record["kind"], "sha256": record_digest}
        elif args.command == "validate-plan":
            result = validate_plan(
                parse_json(args.plan.read_bytes()),
                parse_json(args.records.read_bytes()),
                parse_json(args.policy.read_bytes()),
            )
        else:
            result = Ledger(args.database).audit(args.project, args.change)
    except (ContractError, OSError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
