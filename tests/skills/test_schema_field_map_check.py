import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2] / "skills" / "schema-field-map" / "scripts"
)


def _load():
    spec = importlib.util.spec_from_file_location(
        "schema_field_map_check", SCRIPTS / "check.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CHECK = _load()

CONTRACT = {
    "source": {
        "Full Name": "ada lovelace",
        "Email": "ADA@Example.COM",
        "Joined": "3/14/2026",
        "Legacy": "x",
    },
    "target_schema": {
        "type": "object",
        "required": ["name", "email", "joined"],
        "properties": {
            "name": {"type": "string"},
            "email": {"type": "string"},
            "joined": {"type": "string"},
        },
    },
    "mapping": [
        {"from": "Full Name", "to": "name", "transform": "title"},
        {"from": "Email", "to": "email", "transform": "lower"},
        {"from": "Joined", "to": "joined", "transform": "date_iso"},
    ],
    "strict": True,
}
INPUT = json.dumps(CONTRACT)
EXPECTED = {
    "mapped": {
        "name": "Ada Lovelace",
        "email": "ada@example.com",
        "joined": "2026-03-14",
    },
    "unmapped_source": ["Legacy"],
    "missing_required": [],
    "warnings": ["unmapped source field: Legacy"],
}


def case(expected=None):
    return {
        "id": "unit",
        "input": INPUT,
        "expected": EXPECTED if expected is None else expected,
    }


def out(**overrides):
    value = json.loads(json.dumps(EXPECTED))
    value.update(overrides)
    return json.dumps(value)


class SchemaFieldMapCheckTest(unittest.TestCase):
    def assert_rejected(self, output):
        self.assertTrue(
            CHECK.check_grade(case(), output), f"grade accepted: {output!r}"
        )

    def assert_both_rejected(self, output):
        self.assertTrue(
            CHECK.check_runtime(INPUT, output), f"runtime accepted: {output!r}"
        )
        self.assert_rejected(output)

    def test_expected_output_passes(self):
        self.assertEqual(CHECK.check_runtime(INPUT, json.dumps(EXPECTED)), [])
        self.assertEqual(CHECK.check_grade(case(), json.dumps(EXPECTED)), [])

    def test_empty_output_fails(self):
        self.assert_both_rejected("")

    def test_code_fence_fails(self):
        self.assert_both_rejected("```json\n" + json.dumps(EXPECTED) + "\n```")

    def test_missing_required_field_fails(self):
        mapped = dict(EXPECTED["mapped"])
        del mapped["joined"]
        self.assert_rejected(out(mapped=mapped, missing_required=[]))

    def test_unmapped_list_not_exact_fails(self):
        self.assert_both_rejected(out(unmapped_source=["Legacy", "Email"]))
        self.assert_both_rejected(out(unmapped_source=[]))

    def test_wrong_transform_value_fails(self):
        mapped = dict(EXPECTED["mapped"])
        mapped["email"] = "ADA@Example.COM"
        self.assert_rejected(out(mapped=mapped))

    def test_invented_value_fails(self):
        mapped = dict(EXPECTED["mapped"])
        mapped["phone"] = "+15551234567"
        self.assert_rejected(out(mapped=mapped))

    def test_invented_value_in_required_field_fails(self):
        mapped = dict(EXPECTED["mapped"])
        mapped["name"] = "Ada Lovelace Jr"
        self.assert_rejected(out(mapped=mapped))

    def test_extra_result_key_fails(self):
        value = json.loads(json.dumps(EXPECTED))
        value["errors"] = []
        self.assert_both_rejected(json.dumps(value))

    def test_missing_result_key_fails(self):
        value = json.loads(json.dumps(EXPECTED))
        del value["warnings"]
        self.assert_both_rejected(json.dumps(value))

    def test_wrong_warning_type_fails(self):
        self.assert_both_rejected(out(warnings="unmapped source field: Legacy"))

    def test_wrong_mapped_type_fails(self):
        self.assert_both_rejected(
            out(mapped={"name": 1, "email": "ada@example.com", "joined": "2026-03-14"})
        )

    def test_extra_mapped_key_fails_runtime(self):
        mapped = dict(EXPECTED["mapped"])
        mapped["nickname"] = "ada"
        self.assert_both_rejected(out(mapped=mapped))

    def test_number_tolerance_and_integer_float_equivalence(self):
        contract = json.loads(json.dumps(CONTRACT))
        contract["target_schema"]["properties"]["amount"] = {"type": "number"}
        contract["mapping"].append(
            {"from": "Amount", "to": "amount", "transform": "number"}
        )
        contract["source"]["Amount"] = "10.00"
        expected = json.loads(json.dumps(EXPECTED))
        expected["mapped"]["amount"] = 10
        candidate = json.loads(json.dumps(expected))
        candidate["mapped"]["amount"] = 10.0
        unit = {
            "id": "unit-number",
            "input": json.dumps(contract),
            "expected": expected,
        }
        self.assertEqual(CHECK.check_grade(unit, json.dumps(candidate)), [])


if __name__ == "__main__":
    unittest.main()
