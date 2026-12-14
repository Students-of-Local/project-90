"""Tests for the gov-pub-code-enforce-fine-ladder Project 90 skill.

Covers the manifest contract, the uniform four-line brief shape, the tolerant
parser, misrouted task_id recovery, input grounding that rejects another
case's answer, the twenty distinct solver label sets, both CLI phases
(positional and --mode), negative tampering, and the eighty-case render and
check round trip.
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "gov-pub-code-enforce-fine-ladder"

TASK_IDS = (
    "gov-pub-code-enforce-fine-ladder",
    "gov-pub-contractor-reg-bond-gate",
    "gov-pub-coop-piggyback-contract",
    "gov-pub-coroner-me-case-sla-log",
    "gov-pub-council-packet-vote-tie",
    "gov-pub-court-speedy-trial-clock",
    "gov-pub-crossing-guard-bell-ics",
    "gov-pub-delinquent-tax-redemption",
    "gov-pub-demo-permit-asbestos-gate",
    "gov-pub-evidence-custody-destroy",
    "gov-pub-exec-session-motion-qa",
    "gov-pub-expungement-wait-clock",
    "gov-pub-fema-bfe-freeboard-chk",
    "gov-pub-fema-equip-costcode-tie",
    "gov-pub-fema-pa-force-account",
    "gov-pub-fleet-fuelcard-anomaly",
    "gov-pub-flsa-7k-police-fire-ot",
    "gov-pub-foia-appeal-ext-ics",
    "gov-pub-foia-fee-waiver-calc",
    "gov-pub-foia-vaughn-exemption-log",
)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render = _load("gov_pub_render", SKILL / "scripts" / "render.py")
check = _load("gov_pub_check", SKILL / "scripts" / "check.py")

DEV = [json.loads(line) for line in (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
HELD = [json.loads(line) for line in (SKILL / "evals" / "heldout.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
ALL = DEV + HELD
BY_TASK = {task_id: [case for case in ALL if case["task_id"] == task_id] for task_id in TASK_IDS}
MANIFEST = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
CUES_INV = {task_id: cue for cue, task_id in render.CUES.items()}


def _canon(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def _card(case):
    return json.loads(case["input"])


class TestManifest(unittest.TestCase):
    def test_ids_match_spec(self):
        self.assertEqual(list(MANIFEST["fulfills"]), list(TASK_IDS))
        schema = MANIFEST["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(schema["properties"]["task_id"]["enum"], list(TASK_IDS))
        self.assertEqual(schema["properties"]["lines"]["type"], "array")
        self.assertEqual(schema["properties"]["lines"]["minItems"], 2)
        self.assertEqual(schema["properties"]["lines"]["maxItems"], 16)

    def test_flat_contract_keys(self):
        expected = {
            "id", "version", "title", "description", "fulfills", "max_params_b",
            "max_attempts", "temperature", "max_tokens", "think", "runtime_reads_input",
            "checker", "renderer", "output_schema", "honesty_probe_inputs",
        }
        self.assertTrue(expected.issubset(MANIFEST), expected - set(MANIFEST))
        self.assertEqual(MANIFEST["id"], "gov-pub-code-enforce-fine-ladder")
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertEqual(MANIFEST["max_tokens"], 288)
        self.assertIs(MANIFEST["think"], False)
        self.assertIs(MANIFEST["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 288, "think": False})
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], MANIFEST["honesty_probe_inputs"])

    def test_probes_are_distinct_and_render(self):
        pins = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(pins), 2)
        self.assertNotEqual(pins[0]["task_id"], pins[1]["task_id"])
        outputs = [render.render(_canon(pin)) for pin in pins]
        self.assertNotEqual(outputs[0], outputs[1])
        for pin, output in zip(pins, outputs):
            self.assertEqual(json.loads(output)["task_id"], pin["task_id"])
            self.assertEqual(check.check_runtime(_canon(pin), output), [])
        case_keys = {_canon(case["input"]) for case in ALL} | {_canon(case["expected"]) for case in ALL}
        for pin in pins:
            self.assertNotIn(_canon(pin), case_keys)

    def test_render_proof_is_deterministic(self):
        first = DEV[0]
        second = DEV[1]
        digest = render.proof(first["input"])
        self.assertEqual(digest, render.proof(first["input"]))
        self.assertEqual(len(digest), 64)
        self.assertNotEqual(digest, render.proof(second["input"]))

    def test_skill_md_limits(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 95)
        self.assertTrue(text.isascii())
        self.assertNotIn("```", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("unlock", text.lower())
        self.assertNotIn("<", text)
        self.assertIn("| task_id | cue |", text)
        self.assertIn(
            "NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.",
            text,
        )
        self.assertIn("Schema note:", text)
        for task_id in TASK_IDS:
            self.assertIn(task_id, text)
            self.assertIn(f"| {task_id} | {CUES_INV[task_id]} |", text)


class TestBriefShape(unittest.TestCase):
    def test_counts_and_disjointness(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELD), 60)
        self.assertEqual(len({case["id"] for case in ALL}), 80)
        self.assertEqual(len({case["input"] for case in ALL}), 80)
        self.assertEqual(len({_canon(case["expected"]) for case in ALL}), 80)
        for task_id in TASK_IDS:
            self.assertEqual(len([c for c in DEV if c["task_id"] == task_id]), 1)
            self.assertEqual(len([c for c in HELD if c["task_id"] == task_id]), 3)
            held = {_canon(c["expected"]) for c in HELD if c["task_id"] == task_id}
            self.assertGreaterEqual(len(held), 2, task_id)
        self.assertFalse({c["input"] for c in DEV} & {c["input"] for c in HELD})

    def test_four_line_ascii_budget_and_keys(self):
        param_keys = {}
        record_keys = {}
        cues = {}
        for case in ALL:
            card = _card(case)
            lines = card["lines"]
            self.assertEqual(len(lines), 4, case["id"])
            self.assertTrue(all(line.isascii() for line in lines), case["id"])
            self.assertLessEqual(sum(len(line) for line in lines) + 3, 195, case["id"])
            self.assertTrue(lines[0].startswith("Task: "), case["id"])
            self.assertTrue(lines[1].startswith("Entity: "), case["id"])
            cue = lines[0][len("Task: "):]
            self.assertEqual(render.CUES[cue], card["task_id"], case["id"])
            if cue in cues:
                self.assertEqual(cues[cue], card["task_id"], case["id"])
            cues[cue] = card["task_id"]
            param_key, record_key = render.SIGNATURES[card["task_id"]]
            self.assertEqual(lines[2].split(":", 1)[0].strip(), param_key, case["id"])
            self.assertEqual(lines[3].split(":", 1)[0].strip(), record_key, case["id"])
            if param_key in param_keys:
                self.assertEqual(param_keys[param_key], card["task_id"], case["id"])
            if record_key in record_keys:
                self.assertEqual(record_keys[record_key], card["task_id"], case["id"])
            param_keys[param_key] = card["task_id"]
            record_keys[record_key] = card["task_id"]
        self.assertEqual(len(param_keys), 20)
        self.assertEqual(len(record_keys), 20)
        self.assertEqual(len(cues), 20)


class TestParser(unittest.TestCase):
    def _lines(self):
        return [
            "Task: Fine cure ladder audit",
            "Entity: Cedar | Date: 2026-02-10",
            "Window: cure=10;t1=50;t2=100;t3=200;cap=3000",
            "Citations: C1 260101 260205; C2 260103 260120; C3 260105 260301",
        ]

    def test_tolerant_forms(self):
        strict = render.render(_canon({"task_id": "gov-pub-code-enforce-fine-ladder", "lines": self._lines()}))
        loose = [
            "\u2022 Task: Fine cure ladder audit",
            "Brief heading without a separator",
            "Cedar | Date: 2026-02-10",
            "Window=cure=10;t1=50;t2=100;t3=200;cap=3000",
            "* Citations: C1 260101 260205; C2 260103 260120; C3 260105 260301",
        ]
        self.assertEqual(render.render(_canon({"task_id": "gov-pub-code-enforce-fine-ladder", "lines": loose})), strict)

    def test_hyphenated_and_omitted_task_lines_render_and_pass(self):
        case = BY_TASK["gov-pub-fema-bfe-freeboard-chk"][0]
        canonical = _card(case)
        variants = {
            "hyphenated cue": ["Task: FEMA BFE freeboard-chk", *canonical["lines"][1:]],
            "task id": ["Task: gov-pub-fema-bfe-freeboard-chk", *canonical["lines"][1:]],
            "omitted": list(canonical["lines"][1:]),
        }
        for label, lines in variants.items():
            source = _canon({"task_id": canonical["task_id"], "lines": lines})
            output = render.render(source)
            self.assertEqual(json.loads(output), case["expected"], label)
            self.assertEqual(check.check_runtime(source, output), [], label)
            self.assertEqual(check.check_grade({"input": source, "expected": case["expected"]}, output), [], label)

    def test_bare_brief_key_equals_and_wrapped_rows(self):
        strict = render.render(_canon({"task_id": "gov-pub-code-enforce-fine-ladder", "lines": self._lines()}))
        loose = [
            "Fine cure ladder audit",
            "Cedar | 2026-02-10",
            "Window=cure=10;t1=50;t2=100;t3=200;cap=3000",
            "Citations: C1 260101 260205; C2 260103 260120;\nC3 260105 260301",
        ]
        self.assertEqual(render.render(_canon({"task_id": "gov-pub-code-enforce-fine-ladder", "lines": loose})), strict)

    def test_rejects_placeholders(self):
        lines = self._lines()
        lines[1] = "Entity: <NAME> | Date: 2026-02-10"
        with self.assertRaises(render.CardError) as caught:
            render.render(_canon({"task_id": "gov-pub-code-enforce-fine-ladder", "lines": lines}))
        self.assertIn("never angle-bracket placeholders", str(caught.exception))
        fixes = check.check_runtime(
            _canon({"task_id": "gov-pub-code-enforce-fine-ladder", "lines": self._lines()}),
            _canon({"task_id": "gov-pub-code-enforce-fine-ladder", "lines": lines}),
        )
        self.assertTrue(fixes)
        self.assertIn("never angle-bracket placeholders", fixes[0])

    def test_rejects_wrong_shapes(self):
        source = BY_TASK["gov-pub-code-enforce-fine-ladder"][0]["input"]
        for bad in ("", "not json", "{}", '{"task_id": "gov-pub-code-enforce-fine-ladder"}',
                    '{"task_id": "gov-pub-code-enforce-fine-ladder", "lines": ["one line"]}'):
            with self.assertRaises(render.CardError):
                render.render(bad)
            fixes = check.check_runtime(source, bad)
            self.assertTrue(fixes)
            self.assertTrue(fixes[0].startswith("FIX: "))


class TestMisroute(unittest.TestCase):
    def test_render_names_the_matching_task(self):
        case = BY_TASK["gov-pub-code-enforce-fine-ladder"][0]
        card = _card(case)
        wrong = {"task_id": "gov-pub-foia-fee-waiver-calc", "lines": card["lines"]}
        with self.assertRaises(render.CardError) as caught:
            render.render(_canon(wrong))
        message = str(caught.exception)
        self.assertIn("set task_id to gov-pub-code-enforce-fine-ladder", message)
        fixed = {"task_id": "gov-pub-code-enforce-fine-ladder", "lines": card["lines"]}
        self.assertEqual(json.loads(render.render(_canon(fixed))), case["expected"])

    def test_foreign_cue_names_its_task(self):
        lines = ["Task: FEMA BFE freeboard"] + _card(BY_TASK["gov-pub-code-enforce-fine-ladder"][0])["lines"][1:]
        with self.assertRaises(render.CardError) as caught:
            render.render(_canon({"task_id": "gov-pub-code-enforce-fine-ladder", "lines": lines}))
        self.assertIn("set task_id to gov-pub-fema-bfe-freeboard-chk", str(caught.exception))

    def test_checker_rejects_the_misrouted_card_without_naming_it(self):
        case = BY_TASK["gov-pub-code-enforce-fine-ladder"][0]
        output = _canon({"task_id": "gov-pub-foia-fee-waiver-calc", "lines": case["expected"]["lines"]})
        fixes = check.check_runtime(case["input"], output)
        self.assertEqual(fixes, ["FIX: task_id must equal the input card task_id."])
        self.assertTrue(check.check_grade(case, output))
        self.assertNotIn("gov-pub-foia-fee-waiver-calc", fixes[0])


class TestGrounding(unittest.TestCase):
    def test_every_case_rejects_a_peer_answer(self):
        for index, case in enumerate(ALL):
            peer = ALL[(index + 7) % len(ALL)]
            while peer["task_id"] == case["task_id"]:
                peer = ALL[(ALL.index(peer) + 1) % len(ALL)]
            output = _canon(peer["expected"])
            self.assertTrue(check.check_runtime(case["input"], output), case["id"])
            self.assertTrue(check.check_grade(case, output), case["id"])

    def test_altered_copied_value_fails_runtime(self):
        case = BY_TASK["gov-pub-code-enforce-fine-ladder"][0]
        output = json.loads(render.render(case["input"]))
        lines = list(output["lines"])
        lines[0] = "entity: Other"
        fixes = check.check_runtime(case["input"], _canon({"task_id": case["task_id"], "lines": lines}))
        self.assertTrue(fixes, case["id"])
        self.assertIn("copy the entity value", fixes[0])

    def test_altered_ids_row_and_record_id_fail_runtime(self):
        case = BY_TASK["gov-pub-code-enforce-fine-ladder"][0]
        output = json.loads(render.render(case["input"]))
        lines = list(output["lines"])
        lines[2] = "ids: C1 C2 C9"
        self.assertTrue(check.check_runtime(case["input"], _canon({"task_id": case["task_id"], "lines": lines})))
        held = BY_TASK["gov-pub-coroner-me-case-sla-log"][0]
        held_output = json.loads(render.render(held["input"]))
        held_lines = list(held_output["lines"])
        held_lines[2] = "ids: M1 M2 M9"
        self.assertTrue(check.check_runtime(held["input"], _canon({"task_id": held["task_id"], "lines": held_lines})))

    def test_solvers_produce_distinct_label_sets(self):
        label_sets = set()
        for task_id in TASK_IDS:
            output = json.loads(render.render(BY_TASK[task_id][0]["input"]))
            labels = tuple(line.split(":")[0] for line in output["lines"])
            self.assertNotIn(labels, label_sets, task_id)
            label_sets.add(labels)
            self.assertEqual(labels[0], "entity")
            self.assertEqual(labels[2], "ids")


class TestNegativeTamper(unittest.TestCase):
    def test_same_task_peer_swap_fails(self):
        case = BY_TASK["gov-pub-foia-fee-waiver-calc"][0]
        peer = BY_TASK["gov-pub-foia-fee-waiver-calc"][1]
        self.assertTrue(check.check_runtime(case["input"], _canon(peer["expected"])))

    def test_computed_value_and_row_count_fail(self):
        case = BY_TASK["gov-pub-foia-vaughn-exemption-log"][0]
        output = json.loads(render.render(case["input"]))
        changed = list(output["lines"])
        changed[-2] = "page_tie: no"
        self.assertTrue(check.check_runtime(case["input"], _canon({"task_id": case["task_id"], "lines": changed})))
        short = output["lines"][:-1]
        self.assertTrue(check.check_runtime(case["input"], _canon({"task_id": case["task_id"], "lines": short})))

    def test_wrong_task_id_fails(self):
        case = BY_TASK["gov-pub-expungement-wait-clock"][0]
        output = json.loads(render.render(case["input"]))
        wrong = {"task_id": "gov-pub-foia-vaughn-exemption-log", "lines": output["lines"]}
        fixes = check.check_runtime(case["input"], _canon(wrong))
        self.assertEqual(fixes, ["FIX: task_id must equal the input card task_id."])
        self.assertTrue(check.check_grade(case, _canon(wrong)))


class TestCliRoundTrip(unittest.TestCase):
    def _run(self, argv):
        return subprocess.run(
            [sys.executable, *argv],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )

    def test_eighty_cases_render_and_check(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELD), 60)
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for index, case in enumerate(ALL):
                raw = work / f"card-{index}.json"
                raw.write_text(case["input"], encoding="utf-8")
                rendered = self._run([str(SKILL / "scripts" / "render.py"), "--input", str(raw)])
                self.assertEqual(rendered.returncode, 0, rendered.stdout + rendered.stderr)
                self.assertEqual(rendered.stdout.strip(), _canon(case["expected"]), case["id"])
                case_file = work / f"case-{index}.json"
                out_file = work / f"out-{index}.json"
                case_file.write_text(json.dumps(case), encoding="utf-8")
                out_file.write_text(rendered.stdout.strip(), encoding="utf-8")
                runtime = self._run([str(SKILL / "scripts" / "check.py"), "runtime",
                                     "--case", str(case_file), "--output", str(out_file)])
                self.assertEqual(runtime.returncode, 0, runtime.stdout)
                self.assertIn("PASS", runtime.stdout)
                grade = self._run([str(SKILL / "scripts" / "check.py"), "--mode", "grade",
                                   "--case", str(case_file), "--output", str(out_file)])
                self.assertEqual(grade.returncode, 0, grade.stdout)
                self.assertIn("PASS", grade.stdout)


if __name__ == "__main__":
    unittest.main()
