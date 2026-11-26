"""Offline command-line entry points."""
import argparse
import json
import sys
from pathlib import Path

from .control.contracts import ContractError, Contracts, parse_json


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="harness-engineering")
    subcommands = parser.add_subparsers(dest="command", required=True)
    validate = subcommands.add_parser("validate", help="check a JSON record and print its SHA-256")
    validate.add_argument("record", type=Path)
    args = parser.parse_args(argv)
    try:
        record = parse_json(args.record.read_bytes())
        result = {"kind": record.get("kind") if isinstance(record, dict) else None,
                  "sha256": Contracts().validate(record)}
    except (ContractError, OSError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
