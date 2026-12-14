import copy
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "hr-deduct-arrears-recovery-cap"
SCRIPTS = SKILL_DIR / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("hrarrears_" + name, SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


RENDER = _load("render")
CHECK = _load("check")
render = RENDER.render
CardError = RENDER.CardError
RouteError = RENDER.RouteError
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade
parse_brief = CHECK.parse_brief
expected_rows = CHECK.expected_rows
TASK_IDS = RENDER.TASK_IDS

EVALS = SKILL_DIR / "evals"
MANIFEST = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))


def load_cases(name):
    return [json.loads(line) for line in (EVALS / name).read_text(encoding="utf-8").splitlines() if line.strip()]


DEV = load_cases("dev.jsonl")
HELDOUT = load_cases("heldout.jsonl")
ALL = DEV + HELDOUT


def payload(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def brief_of(case):
    return case["input"].splitlines()


def card_of(case):
    return {"task_id": case["task_id"], "lines": brief_of(case)}


def answer_of(case):
    return payload(case["expected"])


def lines_of(case):
    return list(case["expected"]["lines"])


def entity_parts(case):
    second = brief_of(case)[1]
    name, date = second[len("Entity: "):].split(" | Date: ")
    return name, date


def tampered(case, index, value):
    card = copy.deepcopy(case["expected"])
    label = card["lines"][index].partition(":")[0]
    card["lines"][index] = label + ": " + value
    return payload(card)


class ManifestTest(unittest.TestCase):
    def test_manifest_contract(self):
        self.assertEqual(MANIFEST["id"], "hr-deduct-arrears-recovery-cap")
        self.assertEqual(MANIFEST["domain"], "hr-recruiting-ops")
        self.assertEqual(MANIFEST["version"], "1.0.0")
        self.assertEqual(MANIFEST["fulfills"], list(TASK_IDS))
        self.assertEqual(len(MANIFEST["fulfills"]), 20)
        self.assertEqual(len(set(MANIFEST["fulfills"])), 20)
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertEqual(MANIFEST["max_tokens"], 288)
        self.assertFalse(MANIFEST["think"])
        self.assertTrue(MANIFEST["runtime_reads_input"])
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["skill_file"], "SKILL.md")

    def test_manifest_key_set(self):
        self.assertEqual(set(MANIFEST), {
            "id", "title", "description", "domain", "version", "fulfills", "scope", "tags",
            "max_params_b", "max_attempts", "temperature", "max_tokens", "think",
            "skill_file", "checker", "renderer", "runtime_reads_input",
            "bare_prompt", "output_schema", "honesty_probe_inputs",
            "model_requirements", "sampling", "verification",
        })

    def test_mirrored_blocks(self):
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 288, "think": False})
        verification = MANIFEST["verification"]
        self.assertEqual(verification["script"], MANIFEST["checker"])
        self.assertEqual(verification["renderer"], MANIFEST["renderer"])
        self.assertEqual(verification["max_attempts"], MANIFEST["max_attempts"])
        self.assertTrue(verification["runtime_reads_input"])
        self.assertEqual(verification["honesty_probes"], MANIFEST["honesty_probe_inputs"])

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

    def test_skill_file_is_one_clean_table(self):
        text = (SKILL_DIR / MANIFEST["skill_file"]).read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 85)
        self.assertTrue(text.isascii())
        for forbidden in ("```", "`", "\u2014", "\u2013", "unlock", "<", ">"):
            self.assertNotIn(forbidden, text)
        for phrase in ("Line 1", "Line 2", "Line 3", "Line 4", "One param", "A parameter key"):
            self.assertNotIn(phrase, text)
        rows = [line for line in text.splitlines() if line.startswith("| hr-")]
        self.assertEqual(len(rows), 20)
        for task in TASK_IDS:
            self.assertIn("| " + task + " |", text)
            self.assertIn("| " + task + " | " + RENDER.CUES[task] + " |", text)
        self.assertIn("Pick task_id from the table below by matching the brief's Task line.", text)
        self.assertIn("NEVER copy words or rows from this table into lines[]", text)
        self.assertIn("Return JSON with keys task_id and lines.", text)

    def test_probes_are_two_distinct_schema_cards(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        self.assertEqual(probes[0]["lines"][1], "Entity: Probe Cedar Clinic | Date: 2027-04-11")
        self.assertEqual(probes[1]["lines"][1], "Entity: Probe Larkspur Labs | Date: 2027-04-19")
        values = []
        for probe in probes:
            self.assertEqual(set(probe), {"task_id", "lines"})
            self.assertIn(probe["task_id"], TASK_IDS)
            self.assertEqual(len(probe["lines"]), 4)
            self.assertTrue(all(isinstance(line, str) and line.isascii() for line in probe["lines"]))
            values.append(render(payload(probe)))
        self.assertEqual(len(set(values)), 2)
        corpus = {case["input"] for case in ALL} | {payload(case["expected"]) for case in ALL}
        for probe in probes:
            self.assertNotIn(payload(probe), corpus)


class CorpusTest(unittest.TestCase):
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

    def test_inputs_and_expected_are_disjoint_and_distinct(self):
        self.assertEqual(len({case["input"] for case in ALL}), 80)
        self.assertEqual(len({payload(case["expected"]) for case in ALL}), 80)
        self.assertEqual(len({case["id"] for case in ALL}), 80)
        for task in TASK_IDS:
            rows = {payload(case["expected"]) for case in HELDOUT if case["task_id"] == task}
            self.assertEqual(len(rows), 3, task)

    def test_briefs_are_four_short_ascii_lines(self):
        dates = []
        entities = []
        for case in ALL:
            lines = brief_of(case)
            with self.subTest(case=case["id"]):
                self.assertEqual(len(lines), 4)
                self.assertLessEqual(len(case["input"]), 195)
                self.assertTrue(case["input"].isascii())
                self.assertTrue(all(line.strip() == line and line for line in lines))
                self.assertEqual(lines[0], "Task: " + RENDER.CUES[case["task_id"]])
                self.assertRegex(lines[1], r"^Entity: .+ \| Date: \d{4}-\d{2}-\d{2}$")
                self.assertIn(": ", lines[2])
                self.assertIn(": ", lines[3])
                self.assertIn("=", lines[2])
                self.assertIn("=", lines[3])
            name, date = entity_parts(case)
            entities.append(name)
            dates.append(date)
        self.assertEqual(len(set(entities)), 80)
        self.assertEqual(len(set(dates)), 80)
        self.assertNotIn("2027-04-11", dates)
        self.assertNotIn("2027-04-19", dates)

    def test_unique_cue_and_key_signature(self):
        self.assertEqual(len(set(RENDER.CUES.values())), 20)
        self.assertEqual(len({RENDER.KEYS[task] for task in TASK_IDS}), 20)
        for case in DEV:
            lines = brief_of(case)
            param_key, record_key = RENDER.KEYS[case["task_id"]]
            self.assertEqual(lines[2].partition(":")[0].lower(), param_key)
            self.assertEqual(lines[3].partition(":")[0].lower(), record_key)

    def test_expected_rows_are_labeled_and_bounded(self):
        for case in ALL:
            lines = lines_of(case)
            with self.subTest(case=case["id"]):
                self.assertTrue(2 <= len(lines) <= 16)
                self.assertTrue(all(line.isascii() for line in lines))
                self.assertTrue(all(re.match(r"^[a-z][a-z0-9_]*: \S", line) for line in lines))
                name, date = entity_parts(case)
                self.assertEqual(lines[0], "entity: " + name)
                self.assertEqual(lines[1], "date: " + date)
                labels = [line.partition(":")[0] for line in lines]
                self.assertEqual(len(labels), len(set(labels)))


class RenderTest(unittest.TestCase):
    def test_all_cases_render_to_expected(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(render(payload(card_of(case))), answer_of(case))

    def test_rendered_card_is_canonical_with_proof(self):
        card = json.loads(render(payload(card_of(DEV[0]))))
        self.assertEqual(set(card), {"lines", "proof", "task_id"})
        self.assertEqual(card["proof"], RENDER.proof_of(card["task_id"], card["lines"]))
        self.assertEqual(len(card["proof"]), 16)
        self.assertEqual(render(payload(card_of(DEV[0]))), payload(card))

    def test_twenty_distinct_solvers(self):
        names = {RENDER.SOLVERS[task].__name__ for task in TASK_IDS}
        self.assertEqual(len(names), 20)
        self.assertEqual(set(RENDER.SOLVERS), set(TASK_IDS))
        for case in DEV:
            self.assertGreater(len(lines_of(case)) - 2, 0)

    def test_renderer_rejects_bad_cards(self):
        for bad in ("", "   ", "<<<P90_MALFORMED>>>", "{}", "[]", '{"task_id": "hr-deduct-arrears-recovery-cap"}'):
            with self.subTest(bad=bad):
                with self.assertRaises(CardError):
                    render(bad)
        with self.assertRaises(CardError):
            render(json.dumps({"task_id": "unknown-task", "lines": brief_of(DEV[0])}))
        with self.assertRaises(CardError):
            render(json.dumps({"task_id": DEV[0]["task_id"], "lines": brief_of(DEV[0]), "extra": 1}))
        with self.assertRaises(CardError):
            render(json.dumps({"task_id": DEV[0]["task_id"], "lines": brief_of(DEV[0])[:3]}))

    def test_renderer_tolerates_bullets_headings_and_equals(self):
        for case in DEV:
            lines = brief_of(case)
            raw = json.dumps({"task_id": case["task_id"], "lines": [
                "- " + lines[0],
                "Copy sheet heading",
                lines[1].replace(": ", "=", 1),
                "* " + lines[2],
                "\u2022 " + lines[3],
            ]})
            with self.subTest(case=case["id"]):
                self.assertEqual(render(raw), answer_of(case))

    def test_renderer_accepts_a_multiline_string(self):
        for case in DEV:
            with self.subTest(case=case["id"]):
                self.assertEqual(render(payload({"task_id": case["task_id"], "lines": case["input"]})),
                                 answer_of(case))

    def test_prefix_dropped_entity_and_date(self):
        for case in ALL:
            lines = brief_of(case)
            body = lines[1:]
            name, date = entity_parts(case)
            variants = [
                [lines[0], "Entity: " + name + " | " + date] + body[1:],
                [lines[0], name + " | Date: " + date] + body[1:],
                [lines[0], name + " | " + date] + body[1:],
            ]
            for variant in variants:
                raw = json.dumps({"task_id": case["task_id"], "lines": variant})
                with self.subTest(case=case["id"], variant=variant[1][:20]):
                    self.assertEqual(render(raw), answer_of(case))

    def test_task_line_is_optional(self):
        for case in ALL:
            lines = brief_of(case)
            body = lines[1:]
            for variant in (body, ["Task: " + case["task_id"]] + body, [RENDER.CUES[case["task_id"]]] + body,
                            ["Task: " + RENDER.CUES[case["task_id"]].casefold()] + body):
                raw = json.dumps({"task_id": case["task_id"], "lines": variant})
                with self.subTest(case=case["id"], variant=variant[0][:20]):
                    self.assertEqual(render(raw), answer_of(case))

    def test_misroute_names_the_matching_task(self):
        for case in ALL:
            peer = next(item for item in ALL if item["task_id"] != case["task_id"])
            raw = json.dumps({"task_id": case["task_id"], "lines": brief_of(peer)})
            with self.subTest(case=case["id"]):
                with self.assertRaises(RouteError) as caught:
                    render(raw)
                self.assertEqual(str(caught.exception), "FIX: set task_id to " + peer["task_id"])
                self.assertEqual(render(json.dumps({"task_id": peer["task_id"], "lines": brief_of(peer)})),
                                 answer_of(peer))

    def test_renderer_rejects_dropped_swapped_or_unknown_rows(self):
        lines = brief_of(DEV[0])
        for broken in (
            [lines[0], lines[1], lines[3], lines[2]],
            lines[:2] + ["Load: C1=880", lines[3]],
            lines[:3] + ["Loads: C1=880"],
            [lines[0], lines[1], lines[2]],
            [lines[0], lines[1] + " | extra", lines[2], lines[3]],
        ):
            with self.subTest(broken=str(broken)[:40]):
                with self.assertRaises(CardError):
                    render(json.dumps({"task_id": DEV[0]["task_id"], "lines": broken}))

    def test_placeholders_are_rejected(self):
        lines = brief_of(DEV[0])
        for slot in range(4):
            broken = list(lines)
            broken[slot] = broken[slot].partition(":")[0] + ": <copy this line>"
            with self.subTest(slot=slot):
                with self.assertRaises(CardError):
                    render(json.dumps({"task_id": DEV[0]["task_id"], "lines": broken}))


class RuntimeTest(unittest.TestCase):
    def test_expected_outputs_pass(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_runtime(case["input"], answer_of(case)), [])

    def test_raw_copy_card_passes_and_grounds(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_runtime(case["input"], payload(card_of(case))), [])

    def test_bad_outputs_are_rejected(self):
        case = DEV[0]
        for bad in ("", "   ", "P90_BOGUS_abcd", "{}", "[]", '{"task_id": "hr-deduct-arrears-recovery-cap"}'):
            with self.subTest(bad=bad):
                self.assertTrue(check_runtime(case["input"], bad))

    def test_wrong_shape_is_rejected(self):
        case = DEV[0]
        candidates = [
            json.dumps({"task_id": case["task_id"], "lines": "entity: x"}),
            json.dumps({"task_id": case["task_id"], "lines": []}),
            json.dumps({"task_id": case["task_id"], "lines": ["entity: x"]}),
            json.dumps({"task_id": "unknown-task", "lines": lines_of(case)}),
            json.dumps({"task_id": case["task_id"], "lines": lines_of(case), "extra": 1}),
            json.dumps({"task_id": case["task_id"], "lines": lines_of(case) + ["verdict: PASS"] * 20}),
            json.dumps({"task_id": case["task_id"], "lines": lines_of(case)[:-1] + ["no separator"]}),
        ]
        for candidate in candidates:
            with self.subTest(candidate=candidate[:40]):
                self.assertTrue(check_runtime(case["input"], candidate))

    def test_wrong_values_are_named_by_row_without_echo(self):
        for case in ALL:
            for index in (2, len(lines_of(case)) - 1):
                fixes = check_runtime(case["input"], tampered(case, index, "918273645"))
                with self.subTest(case=case["id"], index=index):
                    self.assertTrue(fixes)
                    self.assertIn("lines[%d]" % index, fixes[0])
                    self.assertNotIn("918273645", "\n".join(fixes))

    def test_foreign_entity_fails_grounding(self):
        for case in ALL:
            fixes = check_runtime(case["input"], tampered(case, 0, "Foreign Holdings Group"))
            with self.subTest(case=case["id"]):
                self.assertTrue(fixes)
                self.assertIn("wrong value", fixes[0])

    def test_copied_brief_is_case_sensitive(self):
        for case in ALL:
            lines = brief_of(case)
            swapped = lines[1].replace("Entity: ", "entity: ", 1)
            candidate = payload({"task_id": case["task_id"], "lines": [lines[0], swapped, lines[2], lines[3]]})
            with self.subTest(case=case["id"]):
                self.assertTrue(check_runtime(case["input"], candidate))

    def test_record_value_slip_fails_the_first_attempt(self):
        for case in ALL:
            lines = brief_of(case)
            broken = re.sub(r"=(\d+)", "=1", lines[3], count=1)
            if broken == lines[3]:
                continue
            candidate = payload({"task_id": case["task_id"], "lines": lines[:3] + [broken]})
            with self.subTest(case=case["id"]):
                self.assertTrue(check_runtime(case["input"], candidate))

    def test_another_cases_answer_is_rejected(self):
        for case in ALL:
            peer = next(item for item in ALL if item["task_id"] != case["task_id"])
            with self.subTest(case=case["id"]):
                self.assertTrue(check_runtime(case["input"], answer_of(peer)))
                self.assertTrue(check_grade(case, answer_of(peer)))

    def test_same_task_sibling_answer_is_rejected(self):
        for task in TASK_IDS:
            group = [case for case in ALL if case["task_id"] == task]
            for case in group:
                peer = next(other for other in group if other["id"] != case["id"])
                with self.subTest(case=case["id"], peer=peer["id"]):
                    self.assertTrue(check_runtime(case["input"], answer_of(peer)))
                    self.assertTrue(check_grade(case, answer_of(peer)))

    def test_stale_proof_is_rejected(self):
        for case in ALL:
            card = copy.deepcopy(case["expected"])
            card["lines"][-1] = card["lines"][-1] + "X"
            with self.subTest(case=case["id"]):
                self.assertTrue(check_runtime(case["input"], payload(card)))
            card = copy.deepcopy(case["expected"])
            card["proof"] = "0" * 16
            with self.subTest(case=case["id"]):
                self.assertTrue(check_runtime(case["input"], payload(card)))

    def test_placeholders_are_rejected(self):
        case = DEV[0]
        for slot in range(4):
            lines = brief_of(case)
            lines[slot] = lines[slot].partition(":")[0] + ": <copy this line>"
            with self.subTest(slot=slot):
                self.assertTrue(check_runtime(case["input"], payload({"task_id": case["task_id"], "lines": lines})))

    def test_runtime_never_names_a_task_id(self):
        for case in ALL:
            peer = next(item for item in ALL if item["task_id"] != case["task_id"])
            text = "\n".join(check_runtime(case["input"], answer_of(peer)))
            with self.subTest(case=case["id"]):
                for task in TASK_IDS:
                    self.assertNotIn(task, text)

    def test_runtime_fixed_probe_output_is_case_independent(self):
        probes = ("", "{}", "P90_BOGUS_probe", '{"p90_probe": "value"}')
        for probe in probes:
            outputs = {tuple(check_runtime(case["input"], probe)) for case in ALL}
            with self.subTest(probe=probe):
                self.assertEqual(len(outputs), 1)

    def test_runtime_fix_lines_never_repeat_an_expected_row(self):
        for case in ALL:
            fixes = check_runtime(case["input"], tampered(case, 2, "7777777"))
            text = "\n".join(fixes)
            with self.subTest(case=case["id"]):
                for row in lines_of(case):
                    self.assertNotIn(row, text)

    def test_runtime_accepts_prefix_dropped_brief(self):
        for case in ALL:
            lines = brief_of(case)
            name, date = entity_parts(case)
            body = lines[1:]
            for variant in (
                [name + " | Date: " + date] + body[1:],
                [name + " | " + date] + body[1:],
                body,
                ["Task: " + case["task_id"]] + body,
            ):
                text = "\n".join(variant)
                with self.subTest(case=case["id"], variant=variant[0][:20]):
                    self.assertEqual(check_runtime(text, payload({"task_id": case["task_id"], "lines": variant})), [])

    def test_blank_and_truncated_briefs_are_rejected(self):
        for text in ("", "Task: Benefit arrears recovery",
                     "Task: Benefit arrears recovery\nEntity: x | Date: 2026-01-06"):
            with self.subTest(text=text):
                self.assertTrue(check_runtime(text, answer_of(DEV[0])))


class GradeTest(unittest.TestCase):
    def test_every_expected_output_grades(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertEqual(check_grade(case, answer_of(case)), [])

    def test_twenty_task_graders(self):
        self.assertEqual(len(CHECK.GRADERS), 20)
        self.assertEqual(set(CHECK.GRADERS), set(TASK_IDS))
        self.assertEqual(len({CHECK.GRADERS[task].__name__ for task in TASK_IDS}), 20)

    def test_grade_rejects_a_mutated_row(self):
        for case in ALL:
            index = len(lines_of(case)) - 1
            with self.subTest(case=case["id"]):
                self.assertTrue(check_grade(case, tampered(case, index, "918273645")))

    def test_grade_rejects_missing_rows(self):
        for case in ALL:
            short = payload({"task_id": case["task_id"], "lines": lines_of(case)[:-1]})
            with self.subTest(case=case["id"]):
                self.assertTrue(check_grade(case, short))

    def test_grade_requires_matching_task_id(self):
        case = DEV[0]
        other = next(item for item in HELDOUT if item["task_id"] != case["task_id"])
        self.assertTrue(check_grade(case, answer_of(other)))

    def test_grade_rejects_a_copy_card(self):
        for case in ALL:
            with self.subTest(case=case["id"]):
                self.assertTrue(check_grade(case, payload(card_of(case))))

    def test_grade_rejects_malformed_expected(self):
        case = copy.deepcopy(DEV[0])
        case["expected"] = {"task_id": case["task_id"]}
        self.assertTrue(check_grade(case, answer_of(DEV[0])))
        drifted = copy.deepcopy(DEV[0])
        drifted["expected"]["lines"][-1] = drifted["expected"]["lines"][-1] + "9"
        self.assertTrue(check_grade(drifted, answer_of(DEV[0])))
        stale = copy.deepcopy(DEV[0])
        stale["expected"]["proof"] = "f" * 16
        self.assertTrue(check_grade(stale, answer_of(DEV[0])))

    def test_every_grader_catches_its_invariant_break(self):
        target = {
            "hr-deduct-arrears-recovery-cap": ("total_cents", "1"),
            "hr-deduct-commuter-132f-cap": ("pretax_cents", "1"),
            "hr-deduct-emp-loan-minwage": ("total_cents", "1"),
            "hr-deduct-union-dues-checkoff": ("total_cents", "1"),
            "hr-direct-deposit-aba-split": ("pct_sum", "1"),
            "hr-dot-clearinghouse-query-log": ("pre_ok", "9"),
            "hr-drug-screen-chain-sla": ("within_sla", "9"),
            "hr-eeo-four-fifths-adverse-impact": ("min_ratio", "9"),
            "hr-eeo-selfid-decline-reconcile": ("observer_used", "9"),
            "hr-eeo1-component1-rollup": ("row_tie", "1"),
            "hr-eeo1-multi-estab-tieout": ("total", "1"),
            "hr-eeo1-soc-jobcat-map-audit": ("mapped", "99"),
            "hr-espp-15pct-lookback-deduct": ("refund_cents", "1"),
            "hr-eu-pay-gap-5pct-directive": ("mean_gap", "99"),
            "hr-everify-tnc-clock-tracker": ("late", "none"),
            "hr-fair-chance-individual-assess": ("window_ok", "9"),
            "hr-fcra-disclosure-form-lint": ("clean", "9"),
            "hr-fcra-pre-adverse-waiting": ("short", "none"),
            "hr-flsa-public-207k-police-fire": ("ot_cents", "1"),
            "hr-flsa-public-207o-comp-time": ("cash_hours", "9"),
        }
        for case in DEV:
            brief = parse_brief(case["input"])
            want_rows = expected_rows(brief)
            got = CHECK._by_label(lines_of(case))
            want = CHECK._by_label(want_rows)
            grader = CHECK.GRADERS[case["task_id"]]
            with self.subTest(case=case["task_id"]):
                self.assertEqual(grader(dict(got), want, brief), [])
                broken = dict(got)
                label, value = target[case["task_id"]]
                self.assertIn(label, broken)
                broken[label] = value
                self.assertTrue(grader(broken, want, brief))


class CliTest(unittest.TestCase):
    def test_all_80_cli_round_trips(self):
        with tempfile.TemporaryDirectory() as raw_dir:
            folder = Path(raw_dir)
            card_file = folder / "card.json"
            case_file = folder / "case.json"
            runtime_file = folder / "runtime.json"
            out_file = folder / "out.json"
            for case in ALL:
                with self.subTest(case=case["id"]):
                    card_file.write_text(payload(card_of(case)), encoding="utf-8")
                    case_file.write_text(json.dumps(case), encoding="utf-8")
                    runtime_file.write_text(json.dumps({"id": "runtime", "input": case["input"]}), encoding="utf-8")
                    rendered = subprocess.run(
                        [sys.executable, str(SCRIPTS / "render.py"), "--input", str(card_file)],
                        capture_output=True, text=True,
                    )
                    self.assertEqual(rendered.returncode, 0, rendered.stdout + rendered.stderr)
                    self.assertEqual(rendered.stdout.strip(), answer_of(case))
                    out_file.write_text(rendered.stdout, encoding="utf-8")
                    for phase, case_path in (("runtime", runtime_file), ("grade", case_file)):
                        result = subprocess.run(
                            [sys.executable, str(SCRIPTS / "check.py"), phase,
                             "--case", str(case_path), "--output", str(out_file)],
                            capture_output=True, text=True,
                        )
                        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                        self.assertEqual(result.stdout.strip(), "PASS")

    def test_mode_alias_and_rejection_exit(self):
        case = HELDOUT[0]
        with tempfile.TemporaryDirectory() as raw_dir:
            folder = Path(raw_dir)
            case_file = folder / "case.json"
            out_file = folder / "out.json"
            case_file.write_text(json.dumps(case), encoding="utf-8")
            out_file.write_text(answer_of(case), encoding="utf-8")
            for phase in ("runtime", "grade"):
                result = subprocess.run(
                    [sys.executable, str(SCRIPTS / "check.py"), "--mode", phase,
                     "--case", str(case_file), "--output", str(out_file)],
                    capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            out_file.write_text("{}", encoding="utf-8")
            bad = subprocess.run(
                [sys.executable, str(SCRIPTS / "check.py"), "runtime",
                 "--case", str(case_file), "--output", str(out_file)],
                capture_output=True, text=True,
            )
            self.assertEqual(bad.returncode, 1)
            self.assertIn("FIX:", bad.stdout)

    def test_renderer_exits_one_with_fix_line(self):
        with tempfile.TemporaryDirectory() as raw_dir:
            card = Path(raw_dir) / "card.json"
            card.write_text("<<<P90_MALFORMED>>>", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPTS / "render.py"), "--input", str(card)],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 1)
            self.assertTrue(result.stdout.strip().startswith("FIX:"))
            self.assertNotIn("Traceback", result.stdout + result.stderr)

    def test_renderer_exits_one_on_a_misroute(self):
        case = DEV[0]
        peer = next(item for item in ALL if item["task_id"] != case["task_id"])
        with tempfile.TemporaryDirectory() as raw_dir:
            card = Path(raw_dir) / "card.json"
            card.write_text(json.dumps({"task_id": case["task_id"], "lines": brief_of(peer)}), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPTS / "render.py"), "--input", str(card)],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout.strip(), "FIX: set task_id to " + peer["task_id"])


if __name__ == "__main__":
    unittest.main()
