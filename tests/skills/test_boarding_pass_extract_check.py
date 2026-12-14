import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "boarding-pass-extract"
    / "scripts"
)


def _load(name):
    spec = importlib.util.spec_from_file_location("boarding_pass_extract_" + name, SCRIPTS / (name + ".py"))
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

EVALS = SCRIPTS.parent / "evals"
MANIFEST = json.loads((SCRIPTS.parent / "manifest.json").read_text(encoding="utf-8"))


def load_cases(name):
    with (EVALS / name).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


DEV = load_cases("dev.jsonl")
HELDOUT = load_cases("heldout.jsonl")
ALL = DEV + HELDOUT


def sorted_json(value):
    return json.dumps(value, sort_keys=True)


def card_of(case):
    return json.loads(case["input"])


def answer_of(case):
    return json.dumps(case["expected"], separators=(",", ":"), sort_keys=True)


def lines_of(case):
    return list(case["expected"]["lines"])


def replace_line(case, index, text):
    card = copy.deepcopy(case["expected"])
    card["lines"][index] = text
    return json.dumps(card, separators=(",", ":"), sort_keys=True)


def label_index(case, label):
    return [line.split(": ", 1)[0] for line in lines_of(case)].index(label)


class ManifestTest(unittest.TestCase):
    def test_manifest_contract(self):
        self.assertEqual(MANIFEST["id"], "boarding-pass-extract")
        self.assertEqual(MANIFEST["fulfills"], list(TASK_IDS))
        self.assertEqual(len(MANIFEST["fulfills"]), 20)
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertEqual(MANIFEST["max_tokens"], 448)
        self.assertFalse(MANIFEST["think"])
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertTrue(MANIFEST["runtime_reads_input"])
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 448, "think": False})
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], MANIFEST["honesty_probe_inputs"])
        self.assertEqual(MANIFEST["verification"]["runtime_reads_input"], True)

    def test_output_schema_is_flat_two_key_card(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(set(schema), {"type", "additionalProperties", "required", "properties"})
        self.assertEqual(schema["type"], "object")
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(schema["properties"]["task_id"]["enum"], list(TASK_IDS))
        self.assertEqual(schema["properties"]["lines"]["items"], {"type": "string"})
        self.assertLessEqual(schema["properties"]["lines"]["maxItems"], 16)

    def test_skill_file_contract(self):
        text = (SCRIPTS.parent / MANIFEST["skill_file"]).read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 85)
        self.assertNotIn("```", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("unlock", text.lower())
        self.assertTrue(text.isascii())
        table_rows = [line for line in text.splitlines() if line.startswith("| ")]
        self.assertEqual(len(table_rows) - 2, 20)
        self.assertIn("Output one JSON object with keys task_id and lines.", text)
        self.assertIn(
            "NEVER copy words from this table into lines[]; copy ONLY the brief's real data lines verbatim.",
            text,
        )

    def test_probes_are_two_distinct_schema_cards(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        values = []
        for probe in probes:
            self.assertEqual(set(probe), {"task_id", "lines"})
            self.assertIn(probe["task_id"], TASK_IDS)
            self.assertTrue(all(isinstance(line, str) and line.isascii() for line in probe["lines"]))
            self.assertFalse(any("<" in line or ">" in line for line in probe["lines"]))
            values.append(render(json.dumps(probe)))
        self.assertEqual(len(set(values)), 2)
        inputs = {case["input"] for case in ALL}
        for probe in probes:
            self.assertNotIn(json.dumps(probe, separators=(",", ":")), inputs)


class EvalCorpusTest(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELDOUT), 60)
        self.assertEqual([case["task_id"] for case in DEV], list(TASK_IDS))
        for task in TASK_IDS:
            self.assertEqual(sum(1 for case in HELDOUT if case["task_id"] == task), 3, task)

    def test_inputs_and_expected_are_all_distinct(self):
        self.assertEqual(len({case["input"] for case in ALL}), 80)
        self.assertEqual(len({sorted_json(case["expected"]) for case in ALL}), 80)
        for task in TASK_IDS:
            rows = {sorted_json(c["expected"]) for c in HELDOUT if c["task_id"] == task}
            self.assertEqual(len(rows), 3, task)
            rows = {sorted_json(c["expected"]) for c in ALL if c["task_id"] == task}
            self.assertEqual(len(rows), 4, task)

    def test_briefs_are_short_ascii_rows(self):
        for case in ALL:
            card = card_of(case)
            with self.subTest(case=case["id"]):
                self.assertEqual(set(card), {"task_id", "lines"})
                self.assertEqual(card["task_id"], case["task_id"])
                self.assertTrue(3 <= len(card["lines"]) <= 4)
                self.assertLessEqual(sum(len(line) for line in card["lines"]), 200)
                self.assertTrue(all(line.isascii() for line in card["lines"]))
                self.assertTrue(all(": " in line or "=" in line for line in card["lines"]))

    def test_entities_and_dates_do_not_repeat(self):
        entities = [json.loads(case["input"])["lines"][0] for case in ALL]
        dates = [json.loads(case["input"])["lines"][1] for case in ALL]
        self.assertEqual(len(set(entities)), 80)
        self.assertEqual(len(set(dates)), 80)

    def test_task_signatures_are_distinct_and_match_the_map(self):
        self.assertEqual(len(set(RENDER.SIGNATURES.values())), 20)
        self.assertEqual(set(RENDER.SIGNATURES), set(TASK_IDS))
        self.assertEqual(set(CHECK.SIGNATURES), set(TASK_IDS))
        for case in ALL:
            card = card_of(case)
            pairs = RENDER._parse_lines(card["lines"])
            self.assertEqual(RENDER.matched_tasks(pairs), [case["task_id"]], case["id"])
            self.assertTrue(RENDER.matches_signature(pairs, case["task_id"]))


class RenderTest(unittest.TestCase):
    def test_all_cases_render_to_expected(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(render(case["input"]), answer_of(case))

    def test_every_answer_is_a_two_key_card(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                card = json.loads(render(case["input"]))
                self.assertEqual(set(card), {"task_id", "lines"})
                self.assertEqual(card["task_id"], case["task_id"])
                self.assertTrue(all(": " in line for line in card["lines"]))

    def test_renderer_rejects_bad_cards(self):
        for bad in ("", "   ", "<<<P90_MALFORMED>>>", "{}", "[]", '{"task_id": "boarding-pass-extract"}'):
            with self.subTest(bad=bad):
                with self.assertRaises(CardError):
                    render(bad)
        with self.assertRaises(CardError):
            render(json.dumps({"task_id": "unknown-task", "lines": ["entity: x", "as_of: 2026-01-01"]}))
        with self.assertRaises(CardError):
            render(json.dumps({"task_id": TASK_IDS[0], "lines": ["entity: x", "as_of: 2026-01-01"], "extra": 1}))
        with self.assertRaises(CardError):
            render(json.dumps({"task_id": TASK_IDS[0], "lines": ["no separator here", "also none"]}))

    def test_renderer_tolerates_bullets_headings_and_equals(self):
        for case in DEV:
            card = card_of(case)
            lines = list(card["lines"])
            lines[0] = "- " + lines[0]
            lines[1] = lines[1].replace(": ", "=", 1)
            lines = ["Extraction brief heading", "task_id: bogus-copy", "* Notes heading"] + lines
            raw = json.dumps({"task_id": card["task_id"], "lines": lines})
            with self.subTest(case=case["id"]):
                self.assertEqual(render(raw), answer_of(case))

    def test_renderer_accepts_a_multiline_string(self):
        case = DEV[0]
        card = card_of(case)
        raw = json.dumps({"task_id": card["task_id"], "lines": "\n".join(card["lines"])})
        self.assertEqual(render(raw), answer_of(case))

    def test_renderer_rejects_placeholder_rows(self):
        case = DEV[0]
        card = card_of(case)
        for bad_row in ("entity: <company name>", "pass: <LAST/FIRST>"):
            broken = copy.deepcopy(card)
            broken["lines"] = broken["lines"][:2] + [bad_row]
            with self.subTest(bad_row=bad_row):
                with self.assertRaises(CardError) as caught:
                    render(json.dumps(broken))
                self.assertEqual(
                    str(caught.exception),
                    "copy real data lines from the brief, never angle-bracket placeholders",
                )

    def test_renderer_names_the_matching_task_on_a_misroute(self):
        source = next(case for case in ALL if case["task_id"] == "utility-meter-reading")
        card = {"task_id": "boarding-pass-extract", "lines": card_of(source)["lines"]}
        with self.assertRaises(CardError) as caught:
            render(json.dumps(card))
        self.assertEqual(
            str(caught.exception),
            "copied lines match utility-meter-reading keys, set task_id to utility-meter-reading",
        )
        with tempfile.TemporaryDirectory() as tmp:
            source_file = Path(tmp) / "input.json"
            source_file.write_text(json.dumps(card), encoding="utf-8")
            cli = subprocess.run(
                [sys.executable, str(SCRIPTS / "render.py"), "--input", str(source_file)],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(cli.returncode, 1)
        self.assertEqual(
            cli.stdout.strip(),
            "FIX: copied lines match utility-meter-reading keys, set task_id to utility-meter-reading",
        )

    def test_renderer_rejects_every_broken_dev_card(self):
        for case in DEV:
            card = card_of(case)
            broken = copy.deepcopy(card)
            broken["lines"] = [line for line in broken["lines"] if not line.startswith("entity:")]
            with self.subTest(case=case["id"]):
                with self.assertRaises(CardError):
                    render(json.dumps(broken))


class RuntimeCheckTest(unittest.TestCase):
    def test_expected_outputs_pass_and_are_grounded(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_runtime(case["input"], answer_of(case)), [])

    def test_bad_outputs_are_rejected(self):
        case = DEV[0]
        for bad in ("", "   ", "P90_BOGUS_abcd", "{}", "[]", '{"task_id": "boarding-pass-extract"}'):
            with self.subTest(bad=bad):
                self.assertTrue(check_runtime(case["input"], bad))
        self.assertTrue(
            check_runtime(case["input"], json.dumps({"task_id": case["task_id"], "lines": ["entity: <x>"]}))
        )

    def test_wrong_shape_is_rejected(self):
        case = DEV[0]
        candidates = [
            json.dumps({"task_id": case["task_id"], "lines": "entity: x"}),
            json.dumps({"task_id": case["task_id"], "lines": []}),
            json.dumps({"task_id": case["task_id"], "lines": ["entity: x"]}),
            json.dumps({"task_id": "unknown-task", "lines": lines_of(case)}),
            json.dumps({"task_id": case["task_id"], "lines": lines_of(case), "extra": 1}),
            json.dumps({"task_id": case["task_id"], "lines": lines_of(case)[:-1] + ["no separator"]}),
        ]
        for candidate in candidates:
            with self.subTest(candidate=candidate[:40]):
                self.assertTrue(check_runtime(case["input"], candidate))

    def test_wrong_values_are_named_by_row(self):
        for case in ALL:
            index = label_index(case, "as_of")
            candidate = replace_line(case, index, "as_of: 1999-12-31")
            with self.subTest(case=case["id"]):
                fixes = check_runtime(case["input"], candidate)
                self.assertTrue(fixes)
                self.assertTrue(any(f"lines[{index}]" in line for line in fixes))
                self.assertNotIn("1999-12-31", "\n".join(fixes))

    def test_foreign_entity_fails_grounding(self):
        for case in ALL:
            candidate = replace_line(case, 0, "entity: Foreign Holdings Group")
            with self.subTest(case=case["id"]):
                fixes = check_runtime(case["input"], candidate)
                self.assertTrue(fixes)
                self.assertIn("verbatim", fixes[0])

    def test_another_cases_answer_is_rejected(self):
        for case in ALL:
            peer = next(item for item in ALL if item["task_id"] != case["task_id"])
            with self.subTest(case=case["id"]):
                self.assertTrue(check_runtime(case["input"], answer_of(peer)))
                self.assertTrue(check_grade(case, answer_of(peer)))

    def test_grade_rejects_a_sibling_case_of_the_same_task(self):
        for task in TASK_IDS:
            group = [case for case in ALL if case["task_id"] == task]
            for case in group:
                peer = next(other for other in group if other["id"] != case["id"])
                with self.subTest(case=case["id"], peer=peer["id"]):
                    self.assertTrue(check_grade(case, answer_of(peer)))

    def test_grade_rejects_wrong_and_missing_rows(self):
        for case in ALL:
            index = label_index(case, "as_of")
            wrong = replace_line(case, index, "as_of: 1999-12-31")
            short = json.dumps({"task_id": case["task_id"], "lines": lines_of(case)[:-1]})
            with self.subTest(case=case["id"]):
                self.assertTrue(check_grade(case, wrong))
                self.assertTrue(check_grade(case, short))


class GradeCheckTest(unittest.TestCase):
    def test_every_expected_output_grades(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_grade(case, answer_of(case)), [])

    def test_twenty_task_specific_graders(self):
        self.assertEqual(len(CHECK.GRADERS), 20)
        self.assertEqual(set(CHECK.GRADERS), set(TASK_IDS))
        self.assertEqual(len({CHECK.GRADERS[task].__name__ for task in TASK_IDS}), 20)
        self.assertEqual(len({CHECK.WANTS[task].__name__ for task in TASK_IDS}), 20)

    def test_grade_requires_matching_task_id(self):
        case = DEV[0]
        other = next(item for item in HELDOUT if item["task_id"] != case["task_id"])
        self.assertTrue(check_grade(case, answer_of(other)))

    def test_grade_rejects_a_flipped_verdict(self):
        for case in ALL:
            labels = [line.split(": ", 1)[0] for line in lines_of(case)]
            if "verdict" not in labels:
                continue
            index = labels.index("verdict")
            value = lines_of(case)[index].split(": ", 1)[1]
            flipped = "PASS" if value != "PASS" else "FAIL"
            with self.subTest(case=case["id"]):
                self.assertTrue(check_grade(case, replace_line(case, index, f"verdict: {flipped}")))


class CliRoundTripTest(unittest.TestCase):
    def test_all_eighty_cases_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "input.json"
            output = root / "output.json"
            case_file = root / "case.json"
            for case in ALL:
                with self.subTest(case=case["id"]):
                    source.write_text(case["input"], encoding="utf-8")
                    case_file.write_text(
                        json.dumps({"id": case["id"], "input": case["input"], "expected": case["expected"]}),
                        encoding="utf-8",
                    )
                    rendered = subprocess.run(
                        [sys.executable, str(SCRIPTS / "render.py"), "--input", str(source)],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(rendered.returncode, 0, rendered.stdout + rendered.stderr)
                    self.assertEqual(rendered.stdout.strip(), answer_of(case))
                    output.write_text(rendered.stdout, encoding="utf-8")
                    for phase in ("runtime", "grade"):
                        checked = subprocess.run(
                            [
                                sys.executable,
                                str(SCRIPTS / "check.py"),
                                phase,
                                "--case",
                                str(case_file),
                                "--output",
                                str(output),
                            ],
                            capture_output=True,
                            text=True,
                            check=False,
                        )
                        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
                        self.assertEqual(checked.stdout.strip(), "PASS")

    def test_mode_alias_and_placeholder_fix(self):
        case = DEV[0]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "input.json"
            output = root / "output.json"
            case_file = root / "case.json"
            source.write_text(
                json.dumps({"task_id": case["task_id"], "lines": ["entity: <name>", "as_of: 2026-01-01"]}),
                encoding="utf-8",
            )
            output.write_text("not json", encoding="utf-8")
            case_file.write_text(json.dumps(case), encoding="utf-8")
            rendered = subprocess.run(
                [sys.executable, str(SCRIPTS / "render.py"), "--input", str(source)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(rendered.returncode, 1)
            self.assertEqual(
                rendered.stdout.strip(),
                "FIX: copy real data lines from the brief, never angle-bracket placeholders",
            )
            for args in (["runtime"], ["--mode", "runtime"]):
                checked = subprocess.run(
                    [sys.executable, str(SCRIPTS / "check.py"), *args, "--case", str(case_file), "--output", str(output)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(checked.returncode, 1, checked.stdout)
                self.assertTrue(checked.stdout.startswith("FIX: Output is not valid JSON."))
            output.write_text(render(case["input"]), encoding="utf-8")
            good = subprocess.run(
                [sys.executable, str(SCRIPTS / "check.py"), "--mode", "grade", "--case", str(case_file), "--output", str(output)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(good.returncode, 0, good.stdout)


if __name__ == "__main__":
    unittest.main()
