import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from importlib.resources import files
from unittest.mock import patch

from harness.control.contracts import ContractError, Contracts, canonical_bytes, digest, parse_json
from tests.offline.fixtures import records


class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contracts = Contracts()

    def test_all_kinds_use_local_schema_registry(self):
        fixtures = records()
        self.assertEqual(len({record["kind"] for record in fixtures}), 18)
        with patch("socket.socket.connect", side_effect=AssertionError("network access")):
            contracts = Contracts()
            for record in fixtures:
                with self.subTest(kind=record["kind"]):
                    self.assertEqual(contracts.validate(record), digest(record))

    def test_schema_rejects_fields_version_empty_coverage_and_bad_calendar(self):
        samples = {item["kind"]: item for item in records()}
        for invalid in [
            {**samples["Requirement"], "criteria": []},
            {**samples["Requirement"], "schemaVersion": "0.0.1"},
            {**samples["Requirement"], "extra": True},
            {**samples["Authorization"], "expiresAt": "2026-11-31T13:00:00Z"},
            {**samples["Evidence"], "report": {**samples["Evidence"]["report"], "evaluatedIds": []}},
            {**samples["CheckSet"], "plan": samples["RequirementSet"]["requirements"][0]},
            {**samples["Requirement"], "kind": "Unknown"},
        ]:
            with self.subTest(kind=invalid["kind"]), self.assertRaises(ContractError):
                self.contracts.validate(invalid)

    def test_hash_ignores_object_order_and_uses_utf16_jcs_order(self):
        expected = '{"a":1,"z":{"a":true,"a2":null},"😀":"azul","\ue000":0}'.encode()
        first = parse_json('{"\\ue000":0,"😀":"azul","z":{"a2":null,"a":true},"a":1}'.encode())
        second = parse_json(expected)
        self.assertEqual(canonical_bytes(first), expected)
        self.assertEqual(digest(first), hashlib.sha256(expected).hexdigest())
        self.assertEqual(digest(first), digest(second))

    def test_bad_json_is_rejected_before_shape_validation(self):
        for raw in [b'{"n":{"x":1,"x":2}}', b'{"n":NaN}', b'{"n":1e500}', b'\xff', b'{']:
            with self.subTest(raw=raw), self.assertRaises(ContractError):
                parse_json(raw)

    def test_noncanonical_values_are_rejected(self):
        for value in [9007199254740992, "\ud800"]:
            with self.subTest(value=type(value).__name__), self.assertRaises(ContractError):
                digest(value)

    def test_missing_schema_is_explicit(self):
        with tempfile.TemporaryDirectory() as temp, self.assertRaisesRegex(ContractError, "schema"):
            Contracts(Path(temp))

    def test_malformed_schema_is_explicit(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            (directory / "contracts-0.1.0.json").write_text('{"type":7}', encoding="utf-8")
            with self.assertRaisesRegex(ContractError, "invalid or missing local schema"):
                Contracts(directory)

    def test_schema_bundle_rejects_wrong_dialect_missing_kind_and_unresolved_refs(self):
        schemas = files("harness.control").joinpath("schemas")
        core_name = "contracts-0.1.0.json"
        auxiliary_name = "auxiliary-0.1.0.json"
        for scenario in ("dialect", "missing kind", "local ref", "cross-file ref"):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as temp:
                directory = Path(temp)
                core = json.loads(schemas.joinpath(core_name).read_bytes())
                auxiliary = json.loads(schemas.joinpath(auxiliary_name).read_bytes())
                if scenario == "dialect":
                    core["$schema"] = "urn:unknown-draft"
                elif scenario == "missing kind":
                    core["oneOf"].pop(0)
                elif scenario == "local ref":
                    del core["$defs"]["criterion"]
                else:
                    auxiliary["$defs"]["treeEntry"]["properties"]["sha256"]["$ref"] = (
                        core["$id"] + "#/$defs/unknown"
                    )
                (directory / core_name).write_text(json.dumps(core), encoding="utf-8")
                (directory / auxiliary_name).write_text(json.dumps(auxiliary), encoding="utf-8")
                with self.assertRaisesRegex(ContractError, "local schema"):
                    Contracts(directory)

    def test_cli_reports_digest_and_fails_for_invalid_record(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.json"
            record = records()[0]
            path.write_text(json.dumps(record), encoding="utf-8")
            command = [sys.executable, "-B", "-m", "harness", "validate", str(path)]
            good = subprocess.run(command, capture_output=True, check=True)
            self.assertEqual(json.loads(good.stdout), {"kind": "Requirement", "sha256": digest(record)})
            path.write_text("{}", encoding="utf-8")
            bad = subprocess.run(command, capture_output=True)
            self.assertEqual(bad.returncode, 1)
            self.assertIn(b"error", bad.stderr)
