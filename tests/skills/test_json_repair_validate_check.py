import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2] / "skills" / "json-repair-validate" / "scripts"
)


def _load(name):
    spec = importlib.util.spec_from_file_location(
        "json_repair_validate_" + name, SCRIPTS / (name + ".py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade

SCHEMA = {
    "type": "object",
    "required": ["id", "enabled"],
    "properties": {
        "id": {"type": "string"},
        "enabled": {"type": "boolean"},
        "retries": {"type": "integer"},
    },
    "additionalProperties": False,
}
INPUT = (
    "SCHEMA: " + json.dumps(SCHEMA, separators=(",", ":")) + "\nBROKEN:\n"
    "{ id: 'abc', enabled: true, retries: 3, }"
)
EXPECTED = {"id": "abc", "enabled": True, "retries": 3}


def make_case(expected=None, input_text=INPUT):
    return {"id": "test", "input": input_text, "expected": dict(expected or EXPECTED)}


class TestJsonRepairValidate(unittest.TestCase):
    def test_valid_input_passes(self):
        self.assertEqual(check_runtime(INPUT, json.dumps(EXPECTED)), [])
        self.assertEqual(check_grade(make_case(), json.dumps(EXPECTED)), [])

    def test_expected_passes_case_blind_runtime(self):
        # The case's own expected output must pass runtime even though runtime never reads the case.
        for line in (
            Path(__file__)
            .resolve()
            .parents[2]
            .joinpath("skills", "json-repair-validate", "evals", "dev.jsonl")
            .read_text()
            .splitlines()
        ):
            case = json.loads(line)
            rendered = json.dumps(case["expected"], ensure_ascii=False)
            self.assertEqual(check_runtime(case["input"], rendered), [], case["id"])
            self.assertEqual(check_grade(case, rendered), [], case["id"])

    def test_runtime_is_case_blind(self):
        other = "SCHEMA: " + json.dumps(
            {
                "type": "object",
                "required": ["x"],
                "properties": {"x": {"type": "string"}},
            }
        )
        for probe in ("", "{}", "P90_BOGUS", '{"p90": "bogus"}'):
            self.assertEqual(
                check_runtime(INPUT, probe), check_runtime(other, probe), probe
            )

    def test_whitespace_and_key_order_pass(self):
        text = '{\n  "retries":3,\n   "enabled": true,\n "id": "abc"\n}'
        self.assertEqual(check_runtime(INPUT, text), [])
        self.assertEqual(check_grade(make_case(), text), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(INPUT, ""))
        self.assertTrue(check_grade(make_case(), "   \n"))

    def test_invalid_json_fails(self):
        bad = "{ id: 'abc', enabled: true, }"
        self.assertTrue(check_runtime(INPUT, bad))
        self.assertTrue(check_grade(make_case(), bad))
        self.assertTrue(any("valid JSON" in line for line in check_runtime(INPUT, bad)))

    def test_missing_required_key_fails_grade(self):
        missing = json.dumps({"id": "abc", "retries": 3})
        self.assertEqual(check_runtime(INPUT, missing), [])
        errors = check_grade(make_case(), missing)
        self.assertTrue(errors)
        self.assertTrue(any("enabled" in line or "Missing" in line for line in errors))

    def test_extra_property_fails_grade(self):
        extra = json.dumps({"id": "abc", "enabled": True, "retries": 3, "debug": True})
        self.assertEqual(check_runtime(INPUT, extra), [])
        errors = check_grade(make_case(), extra)
        self.assertTrue(errors)
        self.assertTrue(any("debug" in line for line in errors))

    def test_wrong_type_fails_grade(self):
        wrong_id = json.dumps({"id": 5, "enabled": True, "retries": 3})
        wrong_bool = json.dumps({"id": "abc", "enabled": "true", "retries": 3})
        wrong_int = json.dumps({"id": "abc", "enabled": True, "retries": "3"})
        for text in (wrong_id, wrong_bool, wrong_int):
            self.assertEqual(check_runtime(INPUT, text), [], text)
            self.assertTrue(check_grade(make_case(), text), text)

    def test_wrong_value_fails_grade(self):
        wrong = json.dumps({"id": "abd", "enabled": True, "retries": 3})
        self.assertEqual(check_runtime(INPUT, wrong), [])
        self.assertTrue(check_grade(make_case(), wrong))

    def test_python_literals_and_fences_fail(self):
        py = '{"id": "abc", "enabled": True, "retries": None}'
        fenced = "```json\n" + json.dumps(EXPECTED) + "\n```"
        for text in (py, fenced):
            self.assertTrue(check_runtime(INPUT, text))
            self.assertTrue(check_grade(make_case(), text))

    def test_duplicate_key_fails(self):
        dup = '{"id": "abc", "enabled": true, "retries": 3, "retries": 4}'
        self.assertTrue(check_runtime(INPUT, dup))
        self.assertTrue(check_grade(make_case(), dup))

    def test_enum_and_nullable(self):
        schema = {
            "type": "object",
            "required": ["mode", "note"],
            "properties": {
                "mode": {"type": "string", "enum": ["fast", "safe"]},
                "note": {"type": ["string", "null"]},
            },
            "additionalProperties": False,
        }
        input_text = (
            "SCHEMA: "
            + json.dumps(schema)
            + "\nBROKEN:\n{'mode': 'safe', 'note': None}"
        )
        expected = {"mode": "safe", "note": None}
        case = {"id": "enum", "input": input_text, "expected": expected}
        self.assertEqual(check_runtime(input_text, json.dumps(expected)), [])
        self.assertEqual(check_grade(case, json.dumps(expected)), [])
        self.assertTrue(check_grade(case, '{"mode": "slow", "note": null}'))


if __name__ == "__main__":
    unittest.main()
