"""Locally resolved JSON Schema contracts and JCS fingerprints."""
import hashlib
import json
import math
from importlib.resources import files

import rfc8785
from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError, ValidationError
from referencing import Registry, Resource
from referencing.exceptions import Unresolvable
from referencing.jsonschema import UnknownDialect

DIALECT = "https://json-schema.org/draft/2020-12/schema"
SCHEMAS = {
    "contracts-0.1.0.json": (
        "urn:harness-engineering:contracts:0.1.0",
        ("Requirement", "Plan", "Authorization", "Evidence", "RiskAssessment", "StateTransition"),
    ),
    "auxiliary-0.1.0.json": (
        "urn:harness-engineering:auxiliary-contracts:0.1.0",
        (
            "RequirementSet", "ProjectSnapshot", "Policy", "ScopedPolicy", "DecisionSet",
            "GuidanceBundle", "SensorBundle", "Toolchain", "CommandLog", "CheckSet",
            "EvidenceSet", "ReleaseManifest",
        ),
    ),
}


class ContractError(ValueError):
    """The artifact or its local schema is not usable."""


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ContractError(f"duplicate JSON key: {key!r}")
        result[key] = value
    return result


def _invalid_number(value):
    raise ContractError(f"non-finite JSON number: {value}")


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        _invalid_number(value)
    return number


def parse_json(raw: bytes):
    try:
        return json.loads(
            raw.decode("utf-8"), object_pairs_hook=_unique_object,
            parse_constant=_invalid_number, parse_float=_finite_float,
        )
    except ContractError:
        raise
    except (ValueError, RecursionError) as error:
        raise ContractError(f"invalid UTF-8 JSON: {error}") from error


def canonical_bytes(value) -> bytes:
    try:
        return rfc8785.dumps(value)
    except (rfc8785.CanonicalizationError, RecursionError) as error:
        raise ContractError(f"value cannot be canonicalized: {error}") from error


def digest(value) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def _check_local_references(registry, schema_id, resource):
    resolver = registry.resolver(schema_id)
    pending = [resource]
    while pending:
        node = pending.pop()
        schema = node.contents
        if isinstance(schema, bool):
            continue
        if node is not resource and ("$id" in schema or "$schema" in schema):
            raise ContractError("nested schema IDs and dialects are outside the local bundle profile")
        if "$dynamicRef" in schema:
            raise ContractError("dynamic references are outside the local bundle profile")
        if "$ref" in schema:
            target = resolver.lookup(schema["$ref"]).contents
            if not isinstance(target, (dict, bool)):
                raise ContractError(f"reference does not point to a schema: {schema['$ref']}")
        pending.extend(node.subresources())


class Contracts:
    """Validate records using only the versioned schemas supplied with Control."""

    def __init__(self, schema_directory=None):
        directory = schema_directory if schema_directory is not None else files(__package__).joinpath("schemas")
        registry = Registry()
        resources = {}
        references = {}
        for filename, (schema_id, kinds) in SCHEMAS.items():
            try:
                schema = parse_json(directory.joinpath(filename).read_bytes())
                if not isinstance(schema, dict) or schema.get("$schema") != DIALECT or schema.get("$id") != schema_id:
                    raise ContractError("unexpected schema dialect or identifier")
                Draft202012Validator.check_schema(schema)
                expected = [{"$ref": f"#/$defs/{kind}"} for kind in kinds]
                routes = schema["oneOf"]
                if len(routes) != len(expected) or any(routes.count(route) != 1 for route in expected):
                    raise ContractError("schema must expose every registered contract exactly once")
                resource = Resource.from_contents(schema)
                resources[schema_id] = resource
                registry = registry.with_resource(schema_id, resource)
                references.update((kind, f"{schema_id}#/$defs/{kind}") for kind in kinds)
            except (OSError, SchemaError, ContractError, KeyError, TypeError, AttributeError) as error:
                raise ContractError(f"invalid or missing local schema {filename}: {error}") from error
        for schema_id, resource in resources.items():
            try:
                _check_local_references(registry, schema_id, resource)
            except (Unresolvable, UnknownDialect, ContractError) as error:
                raise ContractError(f"invalid local schema references for {schema_id}: {error}") from error
        formats = FormatChecker()
        if "date-time" not in formats.checkers:
            raise ContractError("local schema date-time checker is unavailable")
        self._validators = {
            kind: Draft202012Validator({"$ref": reference}, registry=registry, format_checker=formats)
            for kind, reference in references.items()
        }

    def validate(self, record: dict) -> str:
        if not isinstance(record, dict) or not isinstance(record.get("kind"), str):
            raise ContractError("record must be an object with a string kind")
        kind = record["kind"]
        if kind not in self._validators:
            raise ContractError(f"unknown contract kind: {kind!r}")
        try:
            self._validators[kind].validate(record)
        except ValidationError as error:
            raise ContractError(f"{kind} {error.json_path}: {error.message}") from error
        except (Unresolvable, RecursionError) as error:
            raise ContractError(f"{kind}: cannot resolve local schema") from error
        return digest(record)
