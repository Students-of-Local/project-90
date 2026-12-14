import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "config-format-normalize"
    / "scripts"
)


def _load(name):
    spec = importlib.util.spec_from_file_location(
        "config_format_normalize_" + name, SCRIPTS / (name + ".py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade


def make_input(fmt, text):
    return json.dumps({"FORMAT": fmt, "TEXT": text})


YAML_INPUT = make_input("yaml", "server:\n  host: local\n  port: 8080\n  tls: true\n")
YAML_EXPECTED = {
    "config": {"server": {"host": "local", "port": 8080, "tls": True}},
    "diagnostics": [],
}


def yaml_case(expected=None, input_text=YAML_INPUT):
    return {
        "id": "test",
        "input": input_text,
        "expected": dict(expected if expected is not None else YAML_EXPECTED),
    }


class TestConfigFormatNormalize(unittest.TestCase):
    def test_valid_object_passes_runtime_and_grade(self):
        out = json.dumps(YAML_EXPECTED)
        self.assertEqual(check_runtime(YAML_INPUT, out), [])
        self.assertEqual(check_grade(yaml_case(), out), [])

    def test_key_order_in_output_does_not_break_json(self):
        # JSON objects are unordered: a shuffled-but-equivalent envelope is valid,
        # and the case's own expected output must pass both phases unchanged.
        out = '{"diagnostics":[],"config":{"server":{"tls":true,"port":8080,"host":"local"}}}'
        self.assertEqual(check_runtime(YAML_INPUT, out), [])
        self.assertEqual(check_grade(yaml_case(), out), [])

    def test_wrong_scalar_type_fails_grade(self):
        bad = {
            "config": {"server": {"host": "local", "port": "8080", "tls": True}},
            "diagnostics": [],
        }
        problems = check_grade(yaml_case(), json.dumps(bad))
        self.assertTrue(problems)
        self.assertIn("expected integer 8080", " ".join(problems))

    def test_dropped_nesting_fails_grade(self):
        bad = {
            "config": {"server.host": "local", "server.port": 8080, "server.tls": True},
            "diagnostics": [],
        }
        problems = check_grade(yaml_case(), json.dumps(bad))
        self.assertTrue(problems)

    def test_missing_diagnostic_fails_grade(self):
        dup_input = make_input("yaml", "a: 1\na: 2\n")
        expected = {
            "config": {"a": 2},
            "diagnostics": [
                {"line": 2, "code": "DUP_KEY", "message": "duplicate key a"}
            ],
        }
        case = {"id": "dup", "input": dup_input, "expected": expected}
        out = json.dumps({"config": {"a": 2}, "diagnostics": []})
        problems = check_grade(case, out)
        self.assertTrue(problems)
        self.assertIn("diagnostics", " ".join(problems))

    def test_extra_diagnostic_fails_grade(self):
        out = {
            "config": {"server": {"host": "local", "port": 8080, "tls": True}},
            "diagnostics": [{"line": 1, "code": "DUP_KEY", "message": "false report"}],
        }
        self.assertTrue(check_grade(yaml_case(), json.dumps(out)))

    def test_fence_fails_runtime(self):
        fenced = "```json\n" + json.dumps(YAML_EXPECTED) + "\n```"
        problems = check_runtime(YAML_INPUT, fenced)
        self.assertTrue(any("fence" in line.lower() for line in problems))

    def test_fatal_error_requires_null_config_and_one_diagnostic(self):
        bad_indent = make_input("yaml", "root:\n    child: 1\n")
        out = {
            "config": {"root": {"child": 1}},
            "diagnostics": [{"line": 2, "code": "BAD_INDENT", "message": "jump"}],
        }
        problems = check_runtime(bad_indent, json.dumps(out))
        self.assertTrue(any("config must be null" in line for line in problems))

    def test_fatal_case_passes_when_well_formed(self):
        bad_indent = make_input("yaml", "root:\n    child: 1\n")
        expected = {
            "config": None,
            "diagnostics": [{"line": 2, "code": "BAD_INDENT", "message": "jump"}],
        }
        case = {"id": "bad", "input": bad_indent, "expected": expected}
        self.assertEqual(check_grade(case, json.dumps(expected)), [])

    def test_wrong_top_level_field_fails_runtime(self):
        out = {"config": {}, "diagnostics": [], "notes": "extra"}
        self.assertTrue(check_runtime(YAML_INPUT, json.dumps(out)))

    def test_bad_indent_code_only_applies_to_yaml(self):
        toml_input = make_input("toml", "a = 1\n")
        out = {
            "config": None,
            "diagnostics": [
                {"line": 1, "code": "BAD_INDENT", "message": "wrong format"}
            ],
        }
        problems = check_runtime(toml_input, json.dumps(out))
        self.assertTrue(problems)
        self.assertIn("code", " ".join(problems))


RENDER = _load("render")
render = RENDER.render
CardError = RENDER.CardError


def card_for(case):
    envelope = json.loads(case["input"])
    lines = envelope["TEXT"].split("\n")
    while lines and lines[-1] == "":
        lines.pop()
    return json.dumps(
        {"format": envelope["FORMAT"].strip().lower(), "source_lines": lines}
    )


class TestConfigFormatNormalizeRenderer(unittest.TestCase):
    def test_dev_cases_round_trip_through_renderer(self):
        dev_path = SCRIPTS.parent / "evals" / "dev.jsonl"
        dev = [
            json.loads(line)
            for line in dev_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertGreaterEqual(len(dev), 8)
        for case in dev:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_grade(case, render(card_for(case))), [])

    def test_renderer_rejects_unusable_cards(self):
        for raw in ("", "<<<bad>>>", "{}", '{"format":"yaml","source_lines":[]}'):
            with self.subTest(raw=raw):
                with self.assertRaises(CardError):
                    render(raw)

    def test_diagnostic_lines_count_blank_and_comment_lines(self):
        text = "# note\n\nserver:\n  port: 80\n  port: 81\n"
        raw = json.dumps({"format": "yaml", "source_lines": text.split("\n")[:-1]})
        out = json.loads(render(raw))
        self.assertEqual(out["config"], {"server": {"port": 81}})
        self.assertEqual(
            [(item["line"], item["code"]) for item in out["diagnostics"]],
            [(5, "DUP_KEY")],
        )


if __name__ == "__main__":
    unittest.main()
