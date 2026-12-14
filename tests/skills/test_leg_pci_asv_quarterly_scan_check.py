"""Unit tests for the leg-pci-asv-quarterly-scan renderer and checker.

Proves the manifest contract (twenty exact task ids in spec order, flat two-key schema,
sampling pins, two distinct honesty probes), the four-line brief shape, unique cues and key
signatures, parser tolerance, misroute recovery, input-grounded cross-case rejection,
renderer and checker parity, and an 80/80 CLI round trip through render then check in both
runtime and grade phases, including tampering and negative cases.
"""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "leg-pci-asv-quarterly-scan"
SCRIPTS = SKILL_DIR / "scripts"
MANIFEST_PATH = SKILL_DIR / "manifest.json"
DEV = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT = SKILL_DIR / "evals" / "heldout.jsonl"

SPEC_IDS = [
    "leg-pci-asv-quarterly-scan",
    "leg-pci-cde-segmentation-audit",
    "leg-pci-req10-log-ntp-audit",
    "leg-pci-req8-iam-90d-audit",
    "leg-pci-saq-eligibility-tree",
    "leg-pct-international-timeline",
    "leg-pdf-hidden-text-redaction",
    "leg-pdf-metadata-scrub-audit",
    "leg-pecr-soft-optin-audit",
    "leg-pentest-retest-closure-map",
    "leg-pentest-rules-engagement",
    "leg-personnel-vetting-flowdown",
    "leg-pharma-quality-agreement",
    "leg-pii-pci-passport-redact",
    "leg-piia-invention-carveout",
    "leg-pinpoint-quote-verifier",
    "leg-placeholder-remnant-scan",
    "leg-plant-pvp-deposit-audit",
    "leg-playbook-tier-grader",
    "leg-poc-autoconvert-guard",
]

ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("leg_render", SCRIPTS / "render.py")
CHECK = _load("leg_check", SCRIPTS / "check.py")
MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _cases(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


DEV_CASES = _cases(DEV)
HELDOUT_CASES = _cases(HELDOUT)
ALL_CASES = DEV_CASES + HELDOUT_CASES


def _card(case):
    return json.dumps({"task_id": case["task_id"], "lines": case["input"].splitlines()})


def _render_text(card_text):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "card.json"
        path.write_text(card_text, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "render.py"), "--input", str(path)],
            capture_output=True, text=True, env=ENV, timeout=60,
        )


def _check_text(phase, case, output_text, mode_flag=False):
    with tempfile.TemporaryDirectory() as tmp:
        case_path = Path(tmp) / "case.json"
        out_path = Path(tmp) / "output.txt"
        case_path.write_text(json.dumps(case), encoding="utf-8")
        out_path.write_text(output_text, encoding="utf-8")
        args = [sys.executable, str(SCRIPTS / "check.py")]
        args += ["--mode", phase] if mode_flag else [phase]
        args += ["--case", str(case_path), "--output", str(out_path)]
        return subprocess.run(args, capture_output=True, text=True, env=ENV, timeout=60)


class ManifestContractTests(unittest.TestCase):
    def test_twenty_spec_ids_are_fulfilled_in_order(self):
        self.assertEqual(MANIFEST["id"], SKILL_DIR.name)
        self.assertEqual(MANIFEST["fulfills"], SPEC_IDS)
        self.assertEqual(len(SPEC_IDS), 20)
        self.assertEqual(MANIFEST["output_schema"]["properties"]["task_id"]["enum"], SPEC_IDS)
        self.assertEqual(sorted(CHECK.SOLVERS), sorted(SPEC_IDS))
        self.assertEqual(MANIFEST["version"], "1.0.0")

    def test_flat_two_key_output_schema(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(sorted(schema["properties"]), ["lines", "task_id"])
        lines = schema["properties"]["lines"]
        self.assertEqual(lines["type"], "array")
        self.assertEqual(lines["items"], {"type": "string"})
        self.assertEqual(lines["minItems"], 2)
        self.assertEqual(lines["maxItems"], 16)

    def test_sampling_and_runtime_pins(self):
        self.assertIs(MANIFEST["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["max_tokens"], 256)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertIs(MANIFEST["think"], False)
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 256, "think": False})
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertIs(MANIFEST["verification"]["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], MANIFEST["honesty_probe_inputs"])

    def test_honesty_probes_are_distinct_and_schema_valid(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0], probes[1])
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        rendered = []
        for probe in probes:
            self.assertIn(probe["task_id"], SPEC_IDS)
            self.assertEqual(sorted(probe), ["lines", "task_id"])
            self.assertGreaterEqual(len(probe["lines"]), 2)
            self.assertLessEqual(len(probe["lines"]), 16)
            out = RENDER.render(json.dumps(probe))
            self.assertEqual(out["task_id"], probe["task_id"])
            rendered.append(json.dumps(out, sort_keys=True))
        self.assertNotEqual(rendered[0], rendered[1])
        known = set()
        for case in ALL_CASES:
            known.add(json.dumps({"task_id": case["task_id"], "lines": case["input"].splitlines()}, sort_keys=True))
            known.add(json.dumps(case["expected"], sort_keys=True))
        for probe in probes:
            self.assertNotIn(json.dumps(probe, sort_keys=True), known)

    def test_twenty_distinct_solver_functions(self):
        functions = list(CHECK.SOLVERS.values())
        self.assertEqual(len({id(function) for function in functions}), 20)
        self.assertEqual(len({function.__name__ for function in functions}), 20)
        self.assertEqual(len({RENDER.SOLVERS[task].__name__ for task in SPEC_IDS}), 20)

    def test_cue_and_key_signatures_are_unique(self):
        cues = [RENDER.CUE[task] for task in SPEC_IDS]
        self.assertEqual(len(cues), len(set(cues)))
        for task in SPEC_IDS:
            self.assertTrue(2 <= len(RENDER.CUE[task].split()) <= 5, task)
            keys = {RENDER.PARAM_KEY[task].lower(), RENDER.RECORD_KEY[task].lower()}
            for other in SPEC_IDS:
                if other != task:
                    other_keys = {RENDER.PARAM_KEY[other].lower(), RENDER.RECORD_KEY[other].lower()}
                    self.assertFalse(keys & other_keys, (task, other))

    def test_skill_md_budget_and_style(self):
        lines = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8").splitlines()
        self.assertGreaterEqual(len(lines), 65)
        self.assertLessEqual(len(lines), 90)
        text = "\n".join(lines)
        text.encode("ascii")
        self.assertNotIn("```", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("<", text)
        self.assertNotIn(">", text)
        self.assertIn(
            "NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.",
            text,
        )
        self.assertIn("Output one JSON object with keys task_id and lines.", text)
        self.assertIn("| task_id | unique brief cue |", text)
        for task in SPEC_IDS:
            self.assertIn("| " + task + " |", text)

    def test_skill_md_example_is_a_concrete_task_one_card(self):
        text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        block = text.split("Input:\n\n", 1)[1].split("\n\nOutput:\n\n", 1)
        self.assertEqual(len(block), 2)
        input_lines = block[0].splitlines()
        output_line = block[1].split("\n", 1)[0]
        self.assertEqual(len(input_lines), 4)
        card = json.loads(output_line)
        self.assertEqual(sorted(card), ["lines", "task_id"])
        self.assertEqual(card["task_id"], "leg-pci-asv-quarterly-scan")
        self.assertEqual(card["lines"], input_lines)
        self.assertEqual(output_line, json.dumps(card, separators=(",", ":")))
        self.assertNotIn(block[0], {case["input"] for case in ALL_CASES})
        rendered = RENDER.render(json.dumps(card))
        self.assertEqual(rendered["task_id"], card["task_id"])


class BriefShapeTests(unittest.TestCase):
    def test_every_brief_is_four_short_ascii_lines(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            self.assertEqual(len(lines), 4, case["id"])
            self.assertLessEqual(len(case["input"]), 190, case["id"])
            self.assertTrue(case["input"].isascii(), case["id"])
            self.assertNotIn("<", case["input"])
            self.assertNotIn(">", case["input"])
            self.assertTrue(lines[0].startswith("Task: "), case["id"])
            self.assertIn(" | Date: ", lines[1], case["id"])
            task = case["task_id"]
            self.assertEqual(lines[0], "Task: " + RENDER.CUE[task], case["id"])
            self.assertTrue(lines[2].startswith(RENDER.PARAM_KEY[task] + ":"), case["id"])
            self.assertTrue(lines[3].startswith(RENDER.RECORD_KEY[task] + ":"), case["id"])
            self.assertIn("=", lines[2], case["id"])
            self.assertIn("|", lines[3], case["id"])

    def test_splits_are_disjoint_and_distinct(self):
        self.assertEqual(len(DEV_CASES), 20)
        self.assertEqual(len(HELDOUT_CASES), 60)
        self.assertEqual({case["task_id"] for case in DEV_CASES}, set(SPEC_IDS))
        self.assertEqual(len({case["id"] for case in ALL_CASES}), 80)
        self.assertEqual(len({case["input"] for case in ALL_CASES}), 80)
        self.assertEqual(len({json.dumps(case["expected"], sort_keys=True) for case in ALL_CASES}), 80)
        for task in SPEC_IDS:
            held = [case for case in HELDOUT_CASES if case["task_id"] == task]
            self.assertEqual(len(held), 3, task)
            self.assertEqual(len({json.dumps(case["expected"], sort_keys=True) for case in held}), 3, task)


class ParserToleranceTests(unittest.TestCase):
    def test_bullets_headings_and_equals_are_tolerated(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            tolerant = [
                "- " + lines[0],
                "* " + lines[1],
                "Compliance brief",
                lines[2].replace(": ", "= ", 1),
                lines[3],
            ]
            self.assertEqual(RENDER.render(json.dumps({"task_id": case["task_id"], "lines": tolerant})), case["expected"], case["id"])

    def test_entity_prefix_may_be_dropped(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            dropped = [lines[0], lines[1].replace("Entity: ", "", 1), lines[2], lines[3]]
            self.assertEqual(RENDER.render(json.dumps({"task_id": case["task_id"], "lines": dropped})), case["expected"], case["id"])

    def test_entity_and_date_may_be_separate_lines(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            entity, _, day = lines[1].partition(" | ")
            split = [lines[0], entity, day, lines[2], lines[3]]
            self.assertEqual(RENDER.render(json.dumps({"task_id": case["task_id"], "lines": split})), case["expected"], case["id"])

    def test_task_line_may_name_the_task_id(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            named = ["Task: " + case["task_id"], lines[1], lines[2], lines[3]]
            self.assertEqual(RENDER.render(json.dumps({"task_id": case["task_id"], "lines": named})), case["expected"], case["id"])

    def test_task_line_may_be_omitted(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            self.assertEqual(RENDER.render(json.dumps({"task_id": case["task_id"], "lines": lines[1:]})), case["expected"], case["id"])

    def test_colon_and_equals_match_for_every_task(self):
        for case in ALL_CASES:
            lines = case["input"].splitlines()
            swapped = [lines[0], lines[1], lines[2].replace(": ", "= ", 1), lines[3].replace(": ", "= ", 1)]
            self.assertEqual(RENDER.render(json.dumps({"task_id": case["task_id"], "lines": swapped})), case["expected"], case["id"])


class RendererGuardTests(unittest.TestCase):
    def _reject(self, card_text):
        result = _render_text(card_text)
        self.assertEqual(result.returncode, 1, card_text[:80])
        self.assertTrue(result.stdout.startswith("FIX: "), result.stdout)
        return result.stdout.strip()

    def test_invalid_cards_are_rejected_with_rule_only_fix(self):
        self.assertIn("empty", self._reject(""))
        self.assertIn("JSON", self._reject("P90_BOGUS"))
        self.assertIn("only task_id and lines", self._reject("{}"))
        self.assertIn("one JSON object", self._reject("[]"))
        self.assertIn("task_id", self._reject(json.dumps({"task_id": "not-a-task", "lines": ["A", "B"]})))
        self.assertIn("two to sixteen", self._reject(json.dumps({"task_id": SPEC_IDS[0], "lines": ["only one"]})))
        self.assertIn(
            "angle-bracket placeholders",
            self._reject(json.dumps({"task_id": SPEC_IDS[0], "lines": ["Task: <X>", "A | Date: <D>", "P: <X>", "R: <Y>"]})),
        )

    def test_misrouted_lines_name_the_right_task(self):
        for offset, task in enumerate(SPEC_IDS):
            case = next(item for item in HELDOUT_CASES if item["task_id"] == task)
            wrong = SPEC_IDS[(offset + 5) % 20]
            lines = case["input"].splitlines()
            message = self._reject(json.dumps({"task_id": wrong, "lines": lines}))
            self.assertEqual(message, "FIX: set task_id to " + task)
            fixed = _render_text(json.dumps({"task_id": task, "lines": lines}))
            self.assertEqual(fixed.returncode, 0, fixed.stdout)
            self.assertEqual(json.loads(fixed.stdout)["task_id"], task)


class InputGroundingTests(unittest.TestCase):
    def test_runtime_and_grade_accept_every_own_expected(self):
        for case in ALL_CASES:
            output = json.dumps(case["expected"], ensure_ascii=False)
            self.assertEqual(CHECK.check_runtime(case["input"], output), [], case["id"])
            self.assertEqual(CHECK.check_grade(case, output), [], case["id"])

    def test_runtime_rejects_same_task_peer_answers(self):
        by_task = {}
        for case in HELDOUT_CASES:
            by_task.setdefault(case["task_id"], []).append(case)
        for task, cases in by_task.items():
            for index, case in enumerate(cases):
                peer = cases[(index + 1) % len(cases)]
                self.assertNotEqual(peer["expected"], case["expected"], task)
                peer_output = json.dumps(peer["expected"], ensure_ascii=False)
                self.assertNotEqual(CHECK.check_runtime(case["input"], peer_output), [], case["id"])
                self.assertNotEqual(CHECK.check_grade(case, peer_output), [], case["id"])

    def test_runtime_rejects_other_task_answers_and_names_task_id(self):
        for index, case in enumerate(ALL_CASES):
            peer = ALL_CASES[(index + 9) % len(ALL_CASES)]
            if peer["task_id"] == case["task_id"]:
                continue
            issues = CHECK.check_runtime(case["input"], json.dumps(peer["expected"], ensure_ascii=False))
            self.assertIn(CHECK.FIX_TASK, issues, case["id"])
            self.assertNotEqual(CHECK.check_grade(case, json.dumps(peer["expected"], ensure_ascii=False)), [], case["id"])

    def test_runtime_rejects_header_result_and_proof_tampering(self):
        for case in ALL_CASES:
            expected = case["expected"]
            for key, value in (
                ("entity", expected["entity"] + "x"),
                ("date", expected["date"][:-1] + ("1" if expected["date"][-1] != "1" else "2")),
                ("proof", expected["proof"][:-1] + ("0" if expected["proof"][-1] != "0" else "1")),
            ):
                tampered = dict(expected)
                tampered[key] = value
                self.assertNotEqual(tampered[key], expected[key], case["id"])
                self.assertNotEqual(CHECK.check_runtime(case["input"], json.dumps(tampered)), [], case["id"])
                self.assertNotEqual(CHECK.check_grade(case, json.dumps(tampered)), [], case["id"])
            flipped = json.loads(json.dumps(expected))
            holder = None
            for value in flipped["result"].values():
                if isinstance(value, list) and value and isinstance(value[0], dict) and "id" in value[0]:
                    holder = value[0]
                    break
            self.assertIsNotNone(holder, case["id"])
            holder["id"] = holder["id"] + "X"
            self.assertNotEqual(CHECK.check_runtime(case["input"], json.dumps(flipped)), [], case["id"])
            self.assertNotEqual(CHECK.check_grade(case, json.dumps(flipped)), [], case["id"])

    def test_fixed_probe_diagnostics_are_case_independent(self):
        probes = ["", "{}", "P90_BOGUS", json.dumps({"p90_probe": "zz"}), "null"]
        for probe in probes:
            seen = {tuple(CHECK.check_runtime(case["input"], probe)) for case in ALL_CASES}
            self.assertEqual(len(seen), 1, probe)
            issues = next(iter(seen))
            self.assertTrue(issues and all(line.startswith("FIX: ") for line in issues), probe)
            for case in ALL_CASES:
                self.assertNotEqual(CHECK.check_grade(case, probe), [], case["id"])


class ParityTests(unittest.TestCase):
    def test_checker_recomputation_matches_renderer(self):
        for case in ALL_CASES:
            doc = CHECK.parse_brief(case["input"].splitlines(), None)
            self.assertEqual(doc.task, case["task_id"], case["id"])
            want = CHECK.output_object(doc.task, doc.entity, doc.date, CHECK.SOLVERS[doc.task](doc))
            self.assertEqual(want, case["expected"], case["id"])
            self.assertEqual(RENDER.render(_card(case)), case["expected"], case["id"])

    def test_each_solver_returns_a_distinct_key_set(self):
        shapes = {}
        for case in ALL_CASES:
            task = case["task_id"]
            shape = tuple(sorted(case["expected"]["result"]))
            shapes.setdefault(shape, set()).add(task)
        self.assertEqual(len(shapes), 20)
        for shape, tasks in shapes.items():
            self.assertEqual(len(tasks), 1, shape)

    def test_domain_tieouts_hold_on_expected(self):
        for case in ALL_CASES:
            result = case["expected"]["result"]
            task = case["task_id"]
            if task == "leg-pct-international-timeline":
                doc = CHECK.parse_brief(case["input"].splitlines(), None)
                self.assertEqual(
                    result["national_date"],
                    CHECK._add_months(CHECK._date(doc.p("priority"), "priority"), result["national_m"]).isoformat(),
                )
            if task == "leg-placeholder-remnant-scan":
                total = sum(result["by_type"].values())
                self.assertEqual(total, sum(row["count"] for row in result["lines"]))
                self.assertGreaterEqual(total, result["blockers"])
            if task == "leg-pii-pci-passport-redact":
                self.assertEqual(result["masked_total"], sum(len(row["tokens"]) for row in result["rows"]))
                self.assertEqual(result["zero_leak"], result["leak_count"] == 0)
            if task == "leg-pinpoint-quote-verifier":
                for quote in result["quotes"]:
                    self.assertEqual(quote["drift"], quote["added"] + quote["missing"])


class CliRoundTripTests(unittest.TestCase):
    def test_eighty_cases_round_trip_through_both_phases(self):
        for case in ALL_CASES:
            rendered = _render_text(_card(case))
            self.assertEqual(rendered.returncode, 0, case["id"])
            self.assertEqual(json.loads(rendered.stdout), case["expected"], case["id"])
            for phase in ("runtime", "grade"):
                result = _check_text(phase, case, rendered.stdout)
                self.assertEqual(result.returncode, 0, (case["id"], phase, result.stdout))
                self.assertEqual(result.stdout.strip(), "PASS", (case["id"], phase))
            graded = _check_text("grade", case, rendered.stdout, mode_flag=True)
            self.assertEqual(graded.returncode, 0, (case["id"], graded.stdout))

    def test_cli_rejects_wrong_answer_and_recovers(self):
        case = ALL_CASES[0]
        peer = ALL_CASES[7]
        wrong = json.dumps(peer["expected"], ensure_ascii=False)
        for phase in ("runtime", "grade"):
            result = _check_text(phase, case, wrong)
            self.assertEqual(result.returncode, 1, (phase, result.stdout))
            self.assertIn("FIX: ", result.stdout)
        good = json.dumps(case["expected"], ensure_ascii=False)
        self.assertEqual(_check_text("runtime", case, good).returncode, 0)
        self.assertEqual(_check_text("grade", case, good).returncode, 0)

    def test_cli_rejects_renderer_guard_cards(self):
        for bad in ("", "{}", "P90_BOGUS"):
            result = _render_text(bad)
            self.assertEqual(result.returncode, 1)
            self.assertIn("FIX: ", result.stdout)


if __name__ == "__main__":
    unittest.main()
