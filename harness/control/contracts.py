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

SCHEMAS = ("contracts-0.1.0.json", "auxiliary-0.1.0.json")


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


class Contracts:
    """Validate records using only the versioned schemas supplied with Control."""

    def __init__(self, schema_directory=None):
        directory = schema_directory if schema_directory is not None else files(__package__).joinpath("schemas")
        registry = Registry()
        references = {}
        for filename in SCHEMAS:
            try:
                schema = parse_json(directory.joinpath(filename).read_bytes())
                Draft202012Validator.check_schema(schema)
                schema_id = schema["$id"]
                registry = registry.with_resource(schema_id, Resource.from_contents(schema))
                for variant in schema["oneOf"]:
                    ref = variant["$ref"]
                    kind = ref.rsplit("/", 1)[-1]
                    if kind in references:
                        raise ContractError(f"duplicate contract kind: {kind}")
                    references[kind] = schema_id + ref
            except (OSError, SchemaError, ContractError, KeyError, TypeError, AttributeError) as error:
                raise ContractError(f"invalid or missing local schema {filename}: {error}") from error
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
