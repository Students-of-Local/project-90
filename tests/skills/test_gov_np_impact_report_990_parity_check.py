import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_ID = "gov-np-impact-report-990-parity"
SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / SKILL_ID / "scripts"
SKILL_DIR = SCRIPTS.parent
EVALS = SKILL_DIR / "evals"


def _load(name):
    spec = importlib.util.spec_from_file_location("gov_np_" + name, SCRIPTS / (name + ".py"))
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
MANIFEST = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))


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
    return json.dumps(case["expected"], separators=(",", ":"))


def lines_of(case):
    return list(case["expected"]["lines"])


def replace_line(case, index, text):
    card = copy.deepcopy(case["expected"])
    card["lines"][index] = text
    return json.dumps(card, separators=(",", ":"))


class ManifestTest(unittest.TestCase):
    def test_manifest_contract(self):
        self.assertEqual(MANIFEST["id"], SKILL_ID)
        self.assertEqual(MANIFEST["fulfills"], list(TASK_IDS))
        self.assertEqual(len(MANIFEST["fulfills"]), 20)
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertEqual(MANIFEST["max_tokens"], 288)
        self.assertFalse(MANIFEST["think"])
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertTrue(MANIFEST["runtime_reads_input"])
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(set(MANIFEST), {
            "id", "title", "domain", "version", "fulfills", "scope", "tags",
            "max_params_b", "max_attempts", "temperature", "max_tokens", "think",
            "skill_file", "checker", "renderer", "runtime_reads_input",
            "bare_prompt", "output_schema", "honesty_probe_inputs",
            "model_requirements", "sampling", "verification",
        })

    def test_mirrored_blocks_match_top_level(self):
        self.assertEqual(MANIFEST["model_requirements"]["max_params_b"], MANIFEST["max_params_b"])
        self.assertEqual(MANIFEST["sampling"], {
            "temperature": MANIFEST["temperature"],
            "max_tokens": MANIFEST["max_tokens"],
            "think": MANIFEST["think"],
        })
        verification = MANIFEST["verification"]
        self.assertEqual(verification["script"], MANIFEST["checker"])
        self.assertEqual(verification["renderer"], MANIFEST["renderer"])
        self.assertEqual(verification["max_attempts"], MANIFEST["max_attempts"])
        self.assertIs(verification["runtime_reads_input"], MANIFEST["runtime_reads_input"])
        self.assertEqual(verification["honesty_probes"], MANIFEST["honesty_probe_inputs"])

    def test_output_schema_is_two_key_card(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(set(schema), {"type", "additionalProperties", "required", "properties"})
        self.assertEqual(schema["type"], "object")
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(schema["properties"]["task_id"]["enum"], list(TASK_IDS))
        self.assertEqual(schema["properties"]["lines"]["items"], {"type": "string"})
        self.assertEqual(schema["properties"]["lines"]["minItems"], 2)
        self.assertEqual(schema["properties"]["lines"]["maxItems"], 16)

    def test_skill_file_contract(self):
        text = (SKILL_DIR / MANIFEST["skill_file"]).read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 95)
        self.assertNotIn("```", text)
        self.assertNotIn("`", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("unlock", text.lower())
        self.assertNotIn("<", text)
        self.assertNotIn(">", text)
        self.assertTrue(text.isascii())
        self.assertEqual(text.count("| gov-np-"), 20)
        self.assertIn("| task_id | cue |", text)
        self.assertIn("NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.", text)
        self.assertIn("The card has two keys: task_id is one supported id and lines is the four input lines in order.", text)
        self.assertIn("Output one JSON object with keys task_id and lines.", text)

    def test_probes_are_two_distinct_schema_cards(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        values = []
        for probe in probes:
            self.assertEqual(set(probe), {"task_id", "lines"})
            self.assertIn(probe["task_id"], TASK_IDS)
            self.assertIsInstance(probe["lines"], list)
            self.assertEqual(len(probe["lines"]), 4)
            self.assertTrue(all(isinstance(line, str) and line.isascii() for line in probe["lines"]))
            values.append(render(json.dumps(probe)))
        self.assertEqual(len(set(values)), 2)
        reserved = {case["input"] for case in ALL} | {sorted_json(case["expected"]) for case in ALL}
        for probe in probes:
            self.assertNotIn(json.dumps(probe, separators=(",", ":")), reserved)
            self.assertNotIn(sorted_json(probe), reserved)


class EvalCorpusTest(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELDOUT), 60)
        dev_counts = {task: 0 for task in TASK_IDS}
        held_counts = {task: 0 for task in TASK_IDS}
        for case in DEV:
            dev_counts[case["task_id"]] += 1
        for case in HELDOUT:
            held_counts[case["task_id"]] += 1
        self.assertEqual(dev_counts, {task: 1 for task in TASK_IDS})
        self.assertEqual(held_counts, {task: 3 for task in TASK_IDS})

    def test_inputs_and_expected_are_all_distinct(self):
        self.assertEqual(len({case["input"] for case in ALL}), 80)
        self.assertEqual(len({sorted_json(case["expected"]) for case in ALL}), 80)
        for task in TASK_IDS:
            rows = {sorted_json(c["expected"]) for c in HELDOUT if c["task_id"] == task}
            self.assertEqual(len(rows), 3, task)

    def test_cards_are_short_ascii_rows(self):
        for case in ALL:
            card = card_of(case)
            with self.subTest(case=case["id"]):
                self.assertEqual(set(card), {"task_id", "lines"})
                self.assertEqual(card["task_id"], case["task_id"])
                self.assertEqual(len(card["lines"]), 4)
                self.assertTrue(all(line.isascii() for line in card["lines"]))
                self.assertEqual(card["lines"][0], "Task: " + RENDER.CUES[case["task_id"]])
                self.assertIn(" | Date: ", card["lines"][1])
                self.assertLessEqual(sum(len(line) for line in card["lines"]) + 3, 195)

    def test_entities_and_dates_do_not_repeat(self):
        entities = []
        dates = []
        for case in ALL:
            lines = card_of(case)["lines"]
            entities.append(lines[1].split(": ", 1)[1].split(" | Date: ", 1)[0])
            dates.append(lines[1].split(" | Date: ", 1)[1])
        self.assertEqual(len(set(entities)), 80)
        self.assertEqual(len(set(dates)), 80)

    def test_every_answer_is_a_two_key_card(self):
        for case in ALL:
            answer = case["expected"]
            with self.subTest(case=case["id"]):
                self.assertEqual(set(answer), {"task_id", "lines"})
                self.assertEqual(answer["task_id"], case["task_id"])
                self.assertIsInstance(answer["lines"], list)
                self.assertTrue(2 <= len(answer["lines"]) <= 16)
                self.assertEqual([line.split(": ", 1)[0] for line in answer["lines"]], list(CHECK.GRADE_FIELDS[case["task_id"]]))

    def test_label_signatures_are_distinct_per_task(self):
        signatures = {task: tuple(CHECK.GRADE_FIELDS[task]) for task in TASK_IDS}
        self.assertEqual(len(set(signatures.values())), 20)
        briefs = {task: tuple(RENDER.REQUIRED[task]) for task in TASK_IDS}
        self.assertEqual(len(set(briefs.values())), 20)
        self.assertEqual(len(set(RENDER.CUES.values())), 20)
        for task in TASK_IDS:
            self.assertTrue(3 <= len(RENDER.CUES[task].split()) <= 5, task)
            self.assertNotEqual(RENDER.REQUIRED[task][2].lower(), RENDER.REQUIRED[task][3].lower())

    def test_brief_keys_are_unique_per_task(self):
        params = [RENDER.REQUIRED[task][2].lower() for task in TASK_IDS]
        records = [RENDER.REQUIRED[task][3].lower() for task in TASK_IDS]
        self.assertEqual(len(set(params)), 20)
        self.assertEqual(len(set(records)), 20)
        self.assertFalse(set(params) & set(records))

    def test_every_task_output_has_grounded_identifier(self):
        for case in ALL:
            labels = [line.split(": ", 1)[0] for line in lines_of(case)]
            with self.subTest(case=case["id"]):
                for label in CHECK.ECHO[case["task_id"]]:
                    self.assertIn(label, labels, case["id"])
                self.assertIn("entity", labels)


class RoundTripTest(unittest.TestCase):
    def test_render_matches_expected_for_all_cases(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(json.loads(render(case["input"])), case["expected"])

    def test_runtime_and_grade_accept_all_cases(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                output = answer_of(case)
                self.assertEqual(check_runtime(case["input"], output), [])
                self.assertEqual(check_grade(case, output), [])

    def test_cli_round_trip_for_all_cases(self):
        renderer = SCRIPTS / "render.py"
        checker = SCRIPTS / "check.py"
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for index, case in enumerate(ALL):
                with self.subTest(case=case["id"]):
                    raw_path = tmp / f"raw-{index}.json"
                    case_path = tmp / f"case-{index}.json"
                    out_path = tmp / f"out-{index}.json"
                    raw_path.write_text(case["input"], encoding="utf-8")
                    case_path.write_text(json.dumps(case), encoding="utf-8")
                    rendered = subprocess.run(
                        [sys.executable, str(renderer), "--input", str(raw_path)],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(rendered.returncode, 0, rendered.stderr)
                    self.assertEqual(json.loads(rendered.stdout), case["expected"])
                    out_path.write_text(rendered.stdout, encoding="utf-8")
                    runtime = subprocess.run(
                        [sys.executable, str(checker), "runtime", "--case", str(case_path), "--output", str(out_path)],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(runtime.returncode, 0, runtime.stderr)
                    self.assertEqual(runtime.stdout.strip(), "PASS")
                    grade = subprocess.run(
                        [sys.executable, str(checker), "--mode", "grade", "--case", str(case_path), "--output", str(out_path)],
                        capture_output=True, text=True, check=False,
                    )
                    self.assertEqual(grade.returncode, 0, grade.stderr)
                    self.assertEqual(grade.stdout.strip(), "PASS")


class ParserToleranceTest(unittest.TestCase):
    def test_bullets_equals_signs_and_dropped_entity_prefix(self):
        case = DEV[0]
        lines = card_of(case)["lines"]
        tolerant = [
            "- " + lines[0],
            lines[1].split(": ", 1)[1],
            lines[2].replace(": ", "=", 1),
            "* " + lines[3],
        ]
        card = {"task_id": case["task_id"], "lines": tolerant}
        self.assertEqual(json.loads(render(json.dumps(card))), case["expected"])

    def test_bare_heading_is_ignored(self):
        case = DEV[1]
        card = card_of(case)
        card["lines"] = ["Annual report"] + card["lines"]
        self.assertEqual(json.loads(render(json.dumps(card))), case["expected"])

    def test_angle_placeholders_are_rejected(self):
        case = DEV[0]
        card = card_of(case)
        card["lines"][2] = "Copy: <rev>"
        with self.assertRaises(CardError):
            render(json.dumps(card))

    def test_non_ascii_is_rejected(self):
        case = DEV[0]
        card = card_of(case)
        card["lines"][0] = "Task: Impact 990 parity \u00e9"
        with self.assertRaises(CardError):
            render(json.dumps(card))


class TamperTest(unittest.TestCase):
    def test_mutated_value_fails_runtime(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                lines = lines_of(case)
                index = 3 if len(lines) > 3 else 2
                old = lines[index]
                label, value = old.split(": ", 1)
                if value.isdigit():
                    value = str(int(value) + 7)
                else:
                    value = value + "X"
                output = replace_line(case, index, f"{label}: {value}")
                self.assertNotEqual(check_runtime(case["input"], output), [])

    def test_mutated_entity_fails_runtime(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                output = replace_line(case, 0, "entity: Ghost Entity")
                self.assertNotEqual(check_runtime(case["input"], output), [])

    def test_mutated_date_fails_runtime(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                output = replace_line(case, 1, "date: 1999-12-31")
                self.assertNotEqual(check_runtime(case["input"], output), [])

    def test_wrong_task_id_fails_runtime(self):
        case = DEV[0]
        card = copy.deepcopy(case["expected"])
        card["task_id"] = TASK_IDS[1]
        self.assertNotEqual(check_runtime(case["input"], json.dumps(card, separators=(",", ":"))), [])

    def test_dropped_row_fails_runtime(self):
        case = DEV[0]
        card = copy.deepcopy(case["expected"])
        card["lines"] = card["lines"][:-1]
        self.assertNotEqual(check_runtime(case["input"], json.dumps(card, separators=(",", ":"))), [])

    def test_copied_id_case_slip_fails_runtime(self):
        case = next(c for c in ALL if c["task_id"] == "gov-np-livestream-tech-mute-log" and "mute_ids: NONE" not in c["expected"]["lines"])
        lines = lines_of(case)
        index = next(i for i, line in enumerate(lines) if line.startswith("mute_ids: "))
        value = lines[index].split(": ", 1)[1]
        output = replace_line(case, index, "mute_ids: " + value.lower())
        self.assertNotEqual(check_runtime(case["input"], output), [])

    def test_peer_answer_fails_grade(self):
        case = DEV[0]
        peer = next(c for c in HELDOUT if c["task_id"] != case["task_id"])
        self.assertNotEqual(check_grade(case, answer_of(peer)), [])

    def test_misroute_line_signature_is_named(self):
        source = card_of(DEV[0])
        target = DEV[1]
        card = {"task_id": source["task_id"], "lines": card_of(target)["lines"]}
        with self.assertRaises(CardError) as raised:
            render(json.dumps(card))
        self.assertIn("set task_id to " + target["task_id"], str(raised.exception))


if __name__ == "__main__":
    unittest.main()
