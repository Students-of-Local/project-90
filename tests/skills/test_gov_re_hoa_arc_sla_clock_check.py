import copy
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "gov-re-hoa-arc-sla-clock"
SCRIPTS = SKILL / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("gov_re_hoa_" + name, SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("render")
CHECK = _load("check")
render = RENDER.render
CardError = RENDER.CardError
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade
TASK_IDS = RENDER.TASK_IDS

SKILL_MD = (SKILL / "SKILL.md").read_text(encoding="utf-8")
MANIFEST = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
EVALS = SKILL / "evals"


def load_cases(name):
    with (EVALS / name).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


DEV = load_cases("dev.jsonl")
HELDOUT = load_cases("heldout.jsonl")
ALL = DEV + HELDOUT


def card_of(case):
    return json.loads(case["input"])


def answer_of(case):
    return json.dumps(case["expected"], sort_keys=True, separators=(",", ":"))


def digest(task_id, lines):
    return CHECK._digest(task_id, lines)


class ManifestTest(unittest.TestCase):
    def test_manifest_contract(self):
        self.assertEqual(MANIFEST["id"], "gov-re-hoa-arc-sla-clock")
        self.assertEqual(MANIFEST["version"], "1.0.0")
        self.assertEqual(MANIFEST["fulfills"], list(TASK_IDS))
        self.assertEqual(len(MANIFEST["fulfills"]), 20)
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertEqual(MANIFEST["max_tokens"], 288)
        self.assertFalse(MANIFEST["think"])
        self.assertTrue(MANIFEST["runtime_reads_input"])
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 288, "think": False})
        self.assertEqual(MANIFEST["verification"]["script"], "scripts/check.py")
        self.assertEqual(MANIFEST["verification"]["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["verification"]["max_attempts"], 3)
        self.assertTrue(MANIFEST["verification"]["runtime_reads_input"])

    def test_output_schema_is_two_key_card(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(set(schema), {"type", "required", "additionalProperties", "properties"})
        self.assertEqual(schema["type"], "object")
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(schema["properties"]["task_id"]["enum"], list(TASK_IDS))
        self.assertEqual(schema["properties"]["lines"]["items"], {"type": "string"})
        self.assertEqual(schema["properties"]["lines"]["minItems"], 2)
        self.assertEqual(schema["properties"]["lines"]["maxItems"], 16)

    def test_probes_match_and_render_distinctly(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], probes)
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        outs = [render(json.dumps(probe)) for probe in probes]
        self.assertEqual(len(set(outs)), 2)
        self.assertEqual(json.loads(outs[0])["task_id"], probes[0]["task_id"])
        self.assertEqual(json.loads(outs[1])["task_id"], probes[1]["task_id"])
        self.assertIn("2027-03-11", json.dumps(probes[0]))
        self.assertIn("2027-03-19", json.dumps(probes[1]))

    def test_probe_dates_absent_from_eval_corpus(self):
        corpus = "\n".join(case["input"] for case in ALL)
        self.assertNotIn("2027-03-11", corpus)
        self.assertNotIn("2027-03-19", corpus)


class SkillDocTest(unittest.TestCase):
    def test_skill_is_short_ascii_and_plain(self):
        self.assertLessEqual(len(SKILL_MD.splitlines()), 95)
        self.assertTrue(SKILL_MD.isascii())
        self.assertNotIn("`", SKILL_MD)
        self.assertNotIn("\u2013", SKILL_MD)
        self.assertNotIn("\u2014", SKILL_MD)
        self.assertNotIn("unlock", SKILL_MD.lower())
        self.assertIn("NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.", SKILL_MD)
        self.assertIn("Schema: one JSON object with task_id", SKILL_MD)

    def test_cue_table_has_every_task_and_matches_renderer(self):
        for task_id in TASK_IDS:
            self.assertIn(f"| {task_id} | {RENDER.CUES[task_id]} |", SKILL_MD)
        self.assertEqual(SKILL_MD.count("| gov-re-"), 20)


class RenderTest(unittest.TestCase):
    def test_all_cases_render_to_expected(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(render(case["input"]), answer_of(case))

    def test_every_answer_has_task_lines_and_proof(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                card = json.loads(render(case["input"]))
                self.assertEqual(set(card), {"task_id", "lines", "proof"})
                self.assertEqual(card["task_id"], case["task_id"])
                self.assertTrue(all(isinstance(line, str) and line.isascii() for line in card["lines"]))
                self.assertEqual(card["proof"], digest(card["task_id"], card["lines"]))
                self.assertTrue(2 <= len(card["lines"]) <= 16)

    def test_proof_is_deterministic(self):
        case = DEV[0]
        first = json.loads(render(case["input"]))["proof"]
        second = json.loads(render(case["input"]))["proof"]
        self.assertEqual(first, second)
        self.assertEqual(len(first), 16)

    def test_renderer_rejects_bad_cards(self):
        for bad in ("", "   ", "<<<P90_MALFORMED>>>", "{}", "[]", '{"task_id": "gov-re-hoa-arc-sla-clock"}'):
            with self.subTest(bad=bad):
                with self.assertRaises(CardError):
                    render(bad)
        with self.assertRaises(CardError):
            render(json.dumps({"task_id": "unknown-task", "lines": ["A: b", "C: d", "E: f", "G: h"]}))

    def test_renderer_rejects_angle_placeholders(self):
        case = card_of(DEV[0])
        broken = copy.deepcopy(case)
        broken["lines"][2] = "arc_rule: days=<N>; near=5"
        with self.assertRaises(CardError):
            render(json.dumps(broken))

    def test_renderer_accepts_bullets_headings_and_equals(self):
        card = card_of(DEV[0])
        want = render(json.dumps(card))
        variants = [
            ["- " + line for line in card["lines"]],
            ["* " + line for line in card["lines"]],
            ["## Task card", "- " + card["lines"][0], *card["lines"][1:]],
            [line.replace(": ", "=", 1) for line in card["lines"]],
        ]
        for lines in variants:
            with self.subTest(lines=lines):
                self.assertEqual(render(json.dumps({"task_id": card["task_id"], "lines": lines})), want)

    def test_renderer_accepts_dropped_entity_prefix(self):
        card = card_of(DEV[0])
        lines = copy.deepcopy(card["lines"])
        lines[1] = lines[1][len("Entity: "):]
        self.assertEqual(render(json.dumps({"task_id": card["task_id"], "lines": lines})), render(json.dumps(card)))

    def test_renderer_accepts_omitted_task_line_or_task_id(self):
        card = card_of(DEV[0])
        no_task = copy.deepcopy(card)
        no_task["lines"] = no_task["lines"][1:]
        self.assertEqual(render(json.dumps(no_task)), render(json.dumps(card)))
        by_id = copy.deepcopy(card)
        by_id["lines"][0] = "Task: " + card["task_id"]
        self.assertEqual(render(json.dumps(by_id)), render(json.dumps(card)))

    def test_renderer_rejects_misrouted_signature_and_cue(self):
        arc = card_of(DEV[0])
        noi = card_of(next(case for case in DEV if case["task_id"] == "gov-re-income-approach-proforma"))
        broken = copy.deepcopy(arc)
        broken["lines"][2] = noi["lines"][2]
        broken["lines"][3] = noi["lines"][3]
        with self.assertRaisesRegex(CardError, "set task_id to gov-re-income-approach-proforma"):
            render(json.dumps(broken))
        cued = copy.deepcopy(arc)
        cued["lines"][0] = "Task: NOI cap value"
        with self.assertRaisesRegex(CardError, "set task_id to gov-re-income-approach-proforma"):
            render(json.dumps(cued))

    def test_every_task_has_a_unique_cue_and_key_signature(self):
        self.assertEqual(len(set(RENDER.CUES.values())), 20)
        self.assertEqual(len(set(RENDER.PARAM_KEYS.values())), 20)
        self.assertEqual(len(set(RENDER.RECORD_KEYS.values())), 20)
        self.assertEqual(len(RENDER.SIGNATURES), 20)
        for task_id in TASK_IDS:
            self.assertNotIn(RENDER.PARAM_KEYS[task_id], RENDER.RECORD_KEYS.values())
            self.assertNotIn(RENDER.RECORD_KEYS[task_id], RENDER.PARAM_KEYS.values())

    def test_solvers_produce_distinct_answer_shapes(self):
        shapes = set()
        for task_id in TASK_IDS:
            case = next(c for c in DEV if c["task_id"] == task_id)
            labels = tuple(line.split(":", 1)[0] for line in case["expected"]["lines"])
            shapes.add(labels)
        self.assertEqual(len(shapes), 20)


class RuntimeTest(unittest.TestCase):
    def test_all_cases_pass_runtime(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_runtime(case["input"], answer_of(case)), [])

    def test_runtime_rejects_the_unrendered_input_card(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertNotEqual(check_runtime(case["input"], case["input"]), [])

    def test_runtime_rejects_empty_sentinel_and_wrong_shape(self):
        case = DEV[0]
        for bad in ("", "{}", "[]", "not json", "P90_BOGUS", json.dumps({"task_id": case["task_id"]})):
            with self.subTest(bad=bad):
                self.assertNotEqual(check_runtime(case["input"], bad), [])

    def test_runtime_rejects_wrong_task_id(self):
        case = DEV[0]
        broken = copy.deepcopy(case["expected"])
        broken["task_id"] = "gov-re-income-approach-proforma"
        self.assertNotEqual(check_runtime(case["input"], json.dumps(broken)), [])

    def test_runtime_rejects_a_stale_proof(self):
        case = DEV[0]
        broken = copy.deepcopy(case["expected"])
        broken["proof"] = "0" * 16
        self.assertNotEqual(check_runtime(case["input"], json.dumps(broken)), [])

    def test_runtime_rejects_a_swapped_record(self):
        case = next(c for c in DEV if c["task_id"] == "gov-re-hoa-arc-sla-clock")
        broken = copy.deepcopy(case["expected"])
        broken["lines"][0] = broken["lines"][0].replace("A11", "A99", 1)
        broken["proof"] = digest(broken["task_id"], broken["lines"])
        self.assertNotEqual(check_runtime(case["input"], json.dumps(broken)), [])

    def test_runtime_rejects_a_mutated_number(self):
        case = next(c for c in DEV if c["task_id"] == "gov-re-hoa-reserve-pct-funded")
        broken = copy.deepcopy(case["expected"])
        broken["lines"][1] = "ffb_total: 999999.99"
        broken["proof"] = digest(broken["task_id"], broken["lines"])
        self.assertNotEqual(check_runtime(case["input"], json.dumps(broken)), [])

    def test_runtime_diagnostics_name_no_answer_value(self):
        for case in ALL:
            broken = copy.deepcopy(case["expected"])
            broken["lines"] = ["wrong: value"] * len(broken["lines"])
            broken["proof"] = digest(broken["task_id"], broken["lines"])
            issues = "\n".join(check_runtime(case["input"], json.dumps(broken)))
            for line in case["expected"]["lines"]:
                self.assertNotIn(line, issues)
                if ": " in line and len(line.split(": ", 1)[1]) >= 4:
                    self.assertNotIn(line.split(": ", 1)[1], issues)

    def test_runtime_ignores_a_poisoned_expected_block(self):
        case = DEV[0]
        poisoned = {"input": case["input"], "expected": {"task_id": "wrong", "lines": []}, "id": "wrong"}
        self.assertEqual(check_runtime(poisoned["input"], answer_of(case)), [])

    def test_every_task_rejects_a_tampered_answer(self):
        for case in ALL:
            broken = copy.deepcopy(case["expected"])
            line = broken["lines"][-1]
            head, sep, tail = line.partition(": ")
            if re.search(r"\d", tail):
                tail = re.sub(r"\d", lambda m: "9" if m.group(0) != "9" else "8", tail, count=1)
            else:
                tail = tail + "X"
            broken["lines"][-1] = head + (sep or ": ") + tail
            broken["proof"] = digest(broken["task_id"], broken["lines"])
            with self.subTest(case=case["id"]):
                self.assertNotEqual(check_runtime(case["input"], json.dumps(broken)), [])


class GradeTest(unittest.TestCase):
    def test_all_cases_pass_grade(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_grade(case, answer_of(case)), [])

    def test_grade_rejects_another_cases_valid_answer(self):
        for index, case in enumerate(ALL):
            peer = ALL[(index + 1) % len(ALL)]
            with self.subTest(case=case["id"], peer=peer["id"]):
                self.assertNotEqual(check_grade(case, answer_of(peer)), [])

    def test_grade_rejects_mutated_expected(self):
        for case in ALL:
            broken = copy.deepcopy(case["expected"])
            line = broken["lines"][-1]
            head, sep, tail = line.partition(": ")
            tail = re.sub(r"\d", lambda m: "9" if m.group(0) != "9" else "8", tail, count=1) if re.search(r"\d", tail) else tail + "X"
            broken["lines"][-1] = head + (sep or ": ") + tail
            broken["proof"] = digest(broken["task_id"], broken["lines"])
            with self.subTest(case=case["id"]):
                self.assertNotEqual(check_grade(case, json.dumps(broken)), [])

    def test_grade_rejects_wrong_expected_task_id(self):
        case = DEV[0]
        peer = next(c for c in ALL if c["task_id"] != case["task_id"])
        fake = {"input": case["input"], "expected": peer["expected"]}
        self.assertNotEqual(check_grade(fake, answer_of(case)), [])

    def test_grade_rejects_a_stale_expected_proof(self):
        case = DEV[0]
        fake = copy.deepcopy(case)
        fake["expected"]["proof"] = "0" * 16
        self.assertNotEqual(check_grade(fake, answer_of(case)), [])


class CorpusTest(unittest.TestCase):
    def test_corpus_shape(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELDOUT), 60)
        self.assertEqual(len(ALL), 80)
        self.assertEqual(len({c["id"] for c in ALL}), 80)
        self.assertEqual(len({c["input"] for c in ALL}), 80)
        self.assertEqual(len({json.dumps(c["expected"], sort_keys=True) for c in ALL}), 80)

    def test_every_task_has_one_dev_and_three_heldout_cases(self):
        for task in TASK_IDS:
            self.assertEqual(sum(1 for c in DEV if c["task_id"] == task), 1)
            self.assertEqual(sum(1 for c in HELDOUT if c["task_id"] == task), 3)

    def test_heldout_expected_values_are_distinct_per_task(self):
        for task in TASK_IDS:
            rows = {json.dumps(c["expected"], sort_keys=True) for c in HELDOUT if c["task_id"] == task}
            self.assertEqual(len(rows), 3, task)

    def test_briefs_are_short_ascii_four_line_cards(self):
        for case in ALL:
            card = card_of(case)
            brief = "\n".join(card["lines"])
            with self.subTest(case=case["id"]):
                self.assertLessEqual(len(brief), 195)
                self.assertEqual(len(card["lines"]), 4)
                self.assertTrue(all(line.isascii() for line in card["lines"]))
                self.assertEqual(card["task_id"], case["task_id"])
                self.assertTrue(card["lines"][0].startswith("Task: "))
                self.assertRegex(card["lines"][1], r"^Entity: .+ \| Date: \d{4}-\d{2}-\d{2}$")
                self.assertIn(": ", card["lines"][2])
                self.assertIn(": ", card["lines"][3])

    def test_each_task_brief_uses_its_own_cue_and_keys(self):
        for case in ALL:
            card = card_of(case)
            task = case["task_id"]
            with self.subTest(case=case["id"]):
                self.assertEqual(card["lines"][0], "Task: " + RENDER.CUES[task])
                self.assertTrue(card["lines"][2].startswith(RENDER.PARAM_KEYS[task] + ": "))
                self.assertTrue(card["lines"][3].startswith(RENDER.RECORD_KEYS[task] + ": "))

    def test_entities_are_unique_across_cases(self):
        entities = [card_of(case)["lines"][1].split("|")[0].replace("Entity:", "").strip() for case in ALL]
        self.assertEqual(len(set(entities)), 80)


class CliTest(unittest.TestCase):
    def _run(self, args):
        return subprocess.run(
            [sys.executable, *args],
            capture_output=True,
            text=True,
            timeout=60,
        )

    def test_cli_round_trip_all_80_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            for index, case in enumerate(ALL):
                with self.subTest(case=case["id"]):
                    input_path = tmpdir / f"input_{index}.json"
                    output_path = tmpdir / f"output_{index}.txt"
                    case_path = tmpdir / f"case_{index}.json"
                    input_path.write_text(case["input"], encoding="utf-8")
                    case_path.write_text(json.dumps(case), encoding="utf-8")
                    rendered = self._run([str(SCRIPTS / "render.py"), "--input", str(input_path)])
                    self.assertEqual(rendered.returncode, 0, rendered.stdout + rendered.stderr)
                    output_path.write_text(rendered.stdout, encoding="utf-8")
                    runtime = self._run([str(SCRIPTS / "check.py"), "runtime", "--case", str(case_path), "--output", str(output_path)])
                    self.assertEqual(runtime.returncode, 0, runtime.stdout + runtime.stderr)
                    grade = self._run([str(SCRIPTS / "check.py"), "--mode", "grade", "--case", str(case_path), "--output", str(output_path)])
                    self.assertEqual(grade.returncode, 0, grade.stdout + grade.stderr)

    def test_cli_reports_a_fix_for_a_bad_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text("{}", encoding="utf-8")
            result = self._run([str(SCRIPTS / "render.py"), "--input", str(bad)])
            self.assertEqual(result.returncode, 1)
            self.assertIn("FIX:", result.stdout)

    def test_cli_reports_a_fix_for_a_bad_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            case = DEV[0]
            case_path = Path(tmp) / "case.json"
            output_path = Path(tmp) / "out.txt"
            case_path.write_text(json.dumps(case), encoding="utf-8")
            output_path.write_text("{}", encoding="utf-8")
            result = self._run([str(SCRIPTS / "check.py"), "runtime", "--case", str(case_path), "--output", str(output_path)])
            self.assertEqual(result.returncode, 1)
            self.assertIn("FIX:", result.stdout)


if __name__ == "__main__":
    unittest.main()
