import copy
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "gov-pub-311-pothole-sla-route"
    / "scripts"
)


def _load(name):
    spec = importlib.util.spec_from_file_location("gov_pub_311_" + name, SCRIPTS / (name + ".py"))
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

SKILL_DIR = SCRIPTS.parent
EVALS = SKILL_DIR / "evals"
MANIFEST = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
OTHER = "gov-pub-civil-service-vet-rank"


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


def brief_signature(lines):
    return frozenset(RENDER._norm(line.split(":", 1)[0]) for line in lines if ":" in line)


def run_cli(args):
    return subprocess.run([sys.executable, *args], capture_output=True, text=True)


class ManifestTest(unittest.TestCase):
    def test_manifest_contract(self):
        self.assertEqual(MANIFEST["id"], "gov-pub-311-pothole-sla-route")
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
        required = {
            "id", "version", "title", "description", "fulfills", "max_params_b",
            "max_attempts", "temperature", "max_tokens", "think", "runtime_reads_input",
            "checker", "renderer", "output_schema", "honesty_probe_inputs",
            "model_requirements", "sampling", "verification",
        }
        self.assertTrue(required.issubset(set(MANIFEST)))
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 288, "think": False})
        self.assertEqual(MANIFEST["verification"]["script"], "scripts/check.py")
        self.assertEqual(MANIFEST["verification"]["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["verification"]["max_attempts"], 3)
        self.assertTrue(MANIFEST["verification"]["runtime_reads_input"])
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], MANIFEST["honesty_probe_inputs"])

    def test_output_schema_is_flat_two_key_card(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(set(schema), {"type", "additionalProperties", "required", "properties"})
        self.assertEqual(schema["type"], "object")
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(schema["properties"]["task_id"]["enum"], list(TASK_IDS))
        self.assertEqual(schema["properties"]["lines"]["items"], {"type": "string"})
        self.assertEqual(schema["properties"]["lines"]["minItems"], 2)
        self.assertEqual(schema["properties"]["lines"]["maxItems"], 16)

    def test_skill_file_contract(self):
        text = (SKILL_DIR / MANIFEST["skill_file"]).read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 95)
        self.assertNotIn("```", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("unlock", text.lower())
        self.assertTrue(text.isascii())
        self.assertEqual(text.count("| gov-pub-"), 20)
        self.assertIn("NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.", text)
        self.assertIn("Schema note: Output one JSON object with exactly two keys, task_id and lines.", text)
        self.assertNotIn("<", text)
        for task in TASK_IDS:
            self.assertIn("| " + task + " | " + RENDER.CUES[task] + " |", text)

    def test_probes_are_two_distinct_schema_cards(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        values = []
        for probe in probes:
            self.assertEqual(set(probe), {"task_id", "lines"})
            self.assertIn(probe["task_id"], TASK_IDS)
            self.assertTrue(all(isinstance(line, str) and line.isascii() for line in probe["lines"]))
            self.assertEqual(len(probe["lines"]), 4)
            self.assertLessEqual(sum(len(line) for line in probe["lines"]), 195)
            values.append(render(json.dumps(probe)))
        self.assertEqual(len(set(values)), 2)
        known = {case["input"] for case in ALL}
        for probe in probes:
            self.assertNotIn(json.dumps(probe, separators=(",", ":")), known)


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
            rows = {sorted_json(case["expected"]) for case in HELDOUT if case["task_id"] == task}
            self.assertEqual(len(rows), 3, task)

    def test_briefs_are_four_line_signature_rows(self):
        for case in ALL:
            card = card_of(case)
            with self.subTest(case=case["id"]):
                self.assertEqual(set(card), {"task_id", "lines"})
                self.assertEqual(card["task_id"], case["task_id"])
                self.assertEqual(len(card["lines"]), 4)
                self.assertLessEqual(sum(len(line) for line in card["lines"]), 195)
                self.assertTrue(all(line.isascii() for line in card["lines"]))
                self.assertTrue(card["lines"][0].startswith("Task: "))
                self.assertTrue(card["lines"][1].startswith("Entity: "))
                self.assertIn(" | Date: ", card["lines"][1])
                self.assertTrue(all(":" in line or "=" in line for line in card["lines"]))
                self.assertEqual(brief_signature(card["lines"]), RENDER._required_signature(card["task_id"]))
                self.assertEqual(card["lines"][0], "Task: " + RENDER.CUES[card["task_id"]])
                self.assertIn(":", card["lines"][2])
                self.assertEqual(card["lines"][2].split(":", 1)[0], RENDER.REQUIRED[card["task_id"]][2])
                self.assertEqual(card["lines"][3].split(":", 1)[0], RENDER.REQUIRED[card["task_id"]][3])

    def test_expected_rows_match_grade_fields(self):
        for case in ALL:
            card = case["expected"]
            with self.subTest(case=case["id"]):
                self.assertEqual(set(card), {"task_id", "lines"})
                labels = [line.split(": ", 1)[0] for line in card["lines"]]
                self.assertEqual(tuple(labels), CHECK.GRADE_FIELDS[case["task_id"]])
                self.assertTrue(all(re.match(r"^[a-z][a-z0-9_]*$", label) for label in labels), case["id"])

    def test_every_task_has_a_distinct_cue_and_key_signature(self):
        self.assertEqual(len(set(RENDER.CUES.values())), 20)
        signatures = {task: RENDER._required_signature(task) for task in TASK_IDS}
        self.assertEqual(len(set(signatures.values())), 20)

    def test_echo_fields_are_present_in_brief_text(self):
        for case in ALL:
            card = card_of(case)
            source = "\n".join(card["lines"])
            expected = dict(line.split(": ", 1) for line in case["expected"]["lines"])
            self.assertNotEqual(CHECK.ECHO[case["task_id"]], ())
            for field in CHECK.ECHO[case["task_id"]]:
                if expected[field].upper() == "NONE":
                    continue
                self.assertIn(expected[field], source, case["id"])


class RenderTest(unittest.TestCase):
    def test_all_cases_render_to_expected(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(render(case["input"]), answer_of(case))

    def test_renderer_rejects_bad_cards(self):
        for bad in ("", "   ", "<<<P90_MALFORMED>>>", "{}", "[]", '{"task_id": "gov-pub-311-pothole-sla-route"}'):
            with self.subTest(bad=bad[:20]):
                with self.assertRaises(CardError):
                    render(bad)
        with self.assertRaises(CardError):
            render(json.dumps({"task_id": "unknown-task", "lines": ["A: b"]}))
        with self.assertRaises(CardError):
            render(json.dumps({"task_id": TASK_IDS[0], "lines": ["A: b"], "extra": 1}))
        with self.assertRaises(CardError):
            render(json.dumps({"task_id": TASK_IDS[0], "lines": ["no separator", "also none"]}))

    def test_renderer_tolerates_bullets_titles_and_equals(self):
        for case in DEV:
            card = card_of(case)
            lines = list(card["lines"])
            lines[0] = "- " + lines[0]
            lines[1] = lines[1].replace(": ", "=", 1)
            lines = lines[:2] + ["Brief heading line", "task_id: bogus-copy"] + lines[2:]
            raw = json.dumps({"task_id": card["task_id"], "lines": lines})
            with self.subTest(case=case["id"]):
                self.assertEqual(render(raw), answer_of(case))
            lines = list(card["lines"])
            lines[2] = "\u2022 " + lines[2]
            raw = json.dumps({"task_id": card["task_id"], "lines": lines})
            with self.subTest(case=case["id"], bullet=True):
                self.assertEqual(render(raw), answer_of(case))

    def test_renderer_accepts_dropped_entity_prefix(self):
        for case in DEV:
            card = card_of(case)
            lines = list(card["lines"])
            lines[1] = lines[1].split(": ", 1)[1]
            raw = json.dumps({"task_id": card["task_id"], "lines": lines})
            with self.subTest(case=case["id"]):
                self.assertEqual(render(raw), answer_of(case))

    def test_renderer_accepts_a_multiline_string(self):
        case = DEV[0]
        card = card_of(case)
        raw = json.dumps({"task_id": card["task_id"], "lines": "\n".join(card["lines"])})
        self.assertEqual(render(raw), answer_of(case))

    def test_proof_row_is_a_deterministic_digest(self):
        for case in DEV:
            first = render(case["input"])
            self.assertEqual(first, render(case["input"]))
            payload = json.loads(first)
            self.assertTrue(payload["lines"][-1].startswith("proof: "))
            body = json.dumps(
                {"task_id": payload["task_id"], "lines": payload["lines"][:-1]},
                sort_keys=True,
                separators=(",", ":"),
            )
            self.assertEqual(payload["lines"][-1], "proof: " + hashlib.sha256(body.encode("utf-8")).hexdigest()[:12])

    def test_renderer_rejects_angle_placeholders(self):
        case = DEV[0]
        with self.assertRaises(CardError) as caught:
            render(json.dumps({"task_id": case["task_id"], "lines": ["Task: <cue>", "Entity: <name>"]}))
        self.assertEqual(
            str(caught.exception),
            "copy real data lines from the brief, never angle-bracket placeholders",
        )

    def test_misroute_names_the_other_task(self):
        source = DEV[0]
        other = next(case for case in HELDOUT if case["task_id"] == OTHER)
        payload = json.dumps({"task_id": source["task_id"], "lines": card_of(other)["lines"]})
        with self.assertRaises(CardError) as caught:
            render(payload)
        self.assertEqual(str(caught.exception), "set task_id to " + OTHER)
        fixed = json.dumps({"task_id": OTHER, "lines": card_of(other)["lines"]})
        self.assertEqual(render(fixed), answer_of(other))

    def test_renderer_rejects_every_broken_dev_card(self):
        for case in DEV:
            card = card_of(case)
            broken = copy.deepcopy(card)
            broken["lines"] = broken["lines"][1:]
            with self.subTest(case=case["id"]):
                with self.assertRaises(CardError):
                    render(json.dumps(broken))


class RuntimeCheckTest(unittest.TestCase):
    def test_expected_outputs_pass(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_runtime(case["input"], answer_of(case)), [])

    def test_bad_outputs_are_rejected(self):
        case = DEV[0]
        for bad in ("", "   ", "P90_BOGUS_abcd", "{}", "[]", '{"task_id": "gov-pub-311-pothole-sla-route"}'):
            with self.subTest(bad=bad[:20]):
                self.assertTrue(check_runtime(case["input"], bad))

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

    def test_wrong_values_are_named_by_row_without_leaking(self):
        for case in ALL:
            candidate = replace_line(case, 1, lines_of(case)[1].split(": ", 1)[0] + ": 918273645")
            with self.subTest(case=case["id"]):
                fixes = check_runtime(case["input"], candidate)
                self.assertTrue(fixes)
                self.assertIn("lines[1]", fixes[0])
                self.assertNotIn("918273645", "\n".join(fixes))

    def test_foreign_identity_fails_grounding(self):
        for case in ALL:
            task = case["task_id"]
            source = CHECK._parse_source(case["input"])[0]
            card = CHECK._parse_candidate(answer_of(case))[0]
            index = next(i for i, (label, _) in enumerate(card.pairs) if label in CHECK.ECHO[task])
            label = card.pairs[index][0]
            card.pairs[index] = (label, "Foreign Holdings Group")
            fixes = CHECK._ground(source, card, task)
            self.assertTrue(fixes, case["id"])
            self.assertIn("verbatim", fixes[0])

    def test_another_cases_answer_is_rejected(self):
        for case in ALL:
            peer = next(item for item in ALL if item["task_id"] != case["task_id"])
            with self.subTest(case=case["id"]):
                self.assertTrue(check_runtime(case["input"], answer_of(peer)))
                self.assertTrue(check_grade(case, answer_of(peer)))

    def test_misrouted_lines_are_named(self):
        case = DEV[0]
        other = next(item for item in HELDOUT if item["task_id"] == OTHER)
        candidate = json.dumps({"task_id": case["task_id"], "lines": card_of(other)["lines"]})
        fixes = check_runtime(case["input"], candidate)
        self.assertTrue(fixes)
        self.assertIn("set task_id to " + OTHER, fixes[0])

    def test_grade_rejects_a_sibling_case_of_the_same_task(self):
        for task in TASK_IDS:
            group = [case for case in ALL if case["task_id"] == task]
            for case in group:
                peer = next(other for other in group if other["id"] != case["id"])
                with self.subTest(case=case["id"], peer=peer["id"]):
                    self.assertTrue(check_grade(case, answer_of(peer)))

    def test_grade_rejects_wrong_and_missing_rows(self):
        for case in ALL:
            wrong = replace_line(case, 1, lines_of(case)[1].split(": ", 1)[0] + ": 918273645")
            short = json.dumps({"task_id": case["task_id"], "lines": lines_of(case)[:-1]})
            with self.subTest(case=case["id"]):
                self.assertTrue(check_grade(case, wrong))
                self.assertTrue(check_grade(case, short))

    def test_runtime_never_reads_the_expected_card(self):
        bare = {"input": ALL[0]["input"]}
        self.assertEqual(check_runtime(bare["input"], answer_of(ALL[0])), [])


class GradeCheckTest(unittest.TestCase):
    def test_every_expected_output_grades(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_grade(case, answer_of(case)), [])

    def test_twenty_task_specific_graders(self):
        self.assertEqual(len(CHECK.GRADERS), 20)
        self.assertEqual(set(CHECK.GRADERS), set(TASK_IDS))
        self.assertEqual(len({CHECK.GRADERS[task].__name__ for task in TASK_IDS}), 20)
        self.assertEqual(len(RENDER.SOLVERS), 20)
        self.assertEqual(len({RENDER.SOLVERS[task].__name__ for task in TASK_IDS}), 20)

    def test_grade_requires_matching_task_id(self):
        case = DEV[0]
        other = next(item for item in HELDOUT if item["task_id"] != case["task_id"])
        self.assertTrue(check_grade(case, answer_of(other)))

    def test_grade_rejects_malformed_expected(self):
        case = copy.deepcopy(DEV[0])
        case["expected"] = {"task_id": case["task_id"]}
        self.assertTrue(check_grade(case, answer_of(DEV[0])))

    def test_graders_reject_broken_invariants(self):
        mutations = {
            "gov-pub-311-pothole-sla-route": {"within": "0", "breaches": "0"},
            "gov-pub-ada-curbramp-slope-audit": {"pass": "3"},
            "gov-pub-ada-paratransit-otp-qa": {"ontime": "3"},
            "gov-pub-aia-g702-g703-payapp": {"due_cents": "0"},
            "gov-pub-animal-control-quarantine": {"total_cents": "1"},
            "gov-pub-backflow-test-compliance": {"notices": "0", "verdict": "FIX"},
            "gov-pub-bail-bond-forfeit-ledger": {"next_deadline": "NONE"},
            "gov-pub-bid-responsive-sam-gate": {"responsive": "3", "verdict": "FIX"},
            "gov-pub-biz-license-zoning-gate": {"allowed": "3", "fire_missing": "1", "verdict": "OK"},
            "gov-pub-bldg-permit-fee-schedule": {"total_cents": "1"},
            "gov-pub-budget-encumbrance-tie": {"ties": "3", "mismatches": "1"},
            "gov-pub-bwc-audio-redact-intervals": {"overlaps": "3"},
            "gov-pub-campaign-bank-sched-tie": {"residual_cents": "1"},
            "gov-pub-campaign-contrib-cap-chk": {"refund_cents": "-1"},
            "gov-pub-cdbg-home-lmi-cap-audit": {"lmi_bad": "4"},
            "gov-pub-child-support-guideline": {"payer": "NONE"},
            "gov-pub-cip-5yr-funding-balance": {"unfunded": "4"},
            "gov-pub-citation-nibrs-statute-qa": {"bad_statute": "4"},
            "gov-pub-civil-service-vet-rank": {"order": "S1"},
            "gov-pub-co-final-inspect-gate": {"missing": "-1"},
        }
        self.assertEqual(set(mutations), set(TASK_IDS))
        for task, patch in mutations.items():
            case = next(item for item in DEV if item["task_id"] == task)
            card = CHECK._parse_candidate(answer_of(case))[0]
            pairs = dict(card.pairs)
            pairs.update(patch)
            card.pairs = [(label, pairs[label]) for label, _ in card.pairs]
            with self.subTest(task=task):
                self.assertTrue(CHECK.GRADERS[task](card, dict(card.pairs)), task)


class CliTest(unittest.TestCase):
    def test_eighty_case_round_trip(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                with tempfile.TemporaryDirectory() as raw_dir:
                    folder = Path(raw_dir)
                    card_file = folder / "card.json"
                    out_file = folder / "out.json"
                    case_file = folder / "case.json"
                    card_file.write_text(case["input"], encoding="utf-8")
                    case_file.write_text(json.dumps(case), encoding="utf-8")
                    rendered = run_cli([str(SCRIPTS / "render.py"), "--input", str(card_file)])
                    self.assertEqual(rendered.returncode, 0, rendered.stdout + rendered.stderr)
                    self.assertEqual(rendered.stdout.strip(), answer_of(case))
                    out_file.write_text(rendered.stdout, encoding="utf-8")
                    result = run_cli([str(SCRIPTS / "check.py"), "runtime",
                                      "--case", str(case_file), "--output", str(out_file)])
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual(result.stdout.strip(), "PASS")
                    result = run_cli([str(SCRIPTS / "check.py"), "--mode", "grade",
                                      "--case", str(case_file), "--output", str(out_file)])
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertEqual(result.stdout.strip(), "PASS")

    def test_cli_misroute_and_placeholder_fixes(self):
        with tempfile.TemporaryDirectory() as raw_dir:
            folder = Path(raw_dir)
            card_file = folder / "card.json"
            other = next(case for case in HELDOUT if case["task_id"] == OTHER)
            card_file.write_text(json.dumps({"task_id": DEV[0]["task_id"], "lines": card_of(other)["lines"]}), encoding="utf-8")
            result = run_cli([str(SCRIPTS / "render.py"), "--input", str(card_file)])
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout.strip(), "FIX: set task_id to " + OTHER)
            card_file.write_text(json.dumps({"task_id": DEV[0]["task_id"], "lines": ["Task: <cue>", "Entity: <name>"]}), encoding="utf-8")
            result = run_cli([str(SCRIPTS / "render.py"), "--input", str(card_file)])
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout.strip(), "FIX: copy real data lines from the brief, never angle-bracket placeholders")


if __name__ == "__main__":
    unittest.main()
