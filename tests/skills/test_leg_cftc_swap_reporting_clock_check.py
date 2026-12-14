"""Unit tests for the legal and compliance copier renderer and checker.

Covers the manifest contract, the tolerant brief parser, misroute diagnostics, the eighty-case
CLI render, runtime and grade round trip, tamper rejection and the pinned honesty probes.
"""

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "leg-cftc-swap-reporting-clock"
SCRIPTS = SKILL_DIR / "scripts"
MANIFEST_PATH = SKILL_DIR / "manifest.json"
SKILL_PATH = SKILL_DIR / "SKILL.md"
DEV = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT = SKILL_DIR / "evals" / "heldout.jsonl"

SPEC_IDS = [
    "leg-cftc-swap-reporting-clock",
    "leg-charity-990-sched-b-redact",
    "leg-charter-share-headroom-qa",
    "leg-ci-runner-isolation-audit",
    "leg-circular-definition-graph",
    "leg-ciria-state-cyber-report",
    "leg-cjis-vendor-compliance-chk",
    "leg-cla-dco-roster-audit",
    "leg-class-settlement-waterfall",
    "leg-cle-cpe-license-credits",
    "leg-clean-room-dpa-prohibit",
    "leg-cleanroom-provenance-audit",
    "leg-clery-act-crime-geo-audit",
    "leg-clinical-trial-budget-terms",
    "leg-clm-erp-billing-parity",
    "leg-cloud-bucket-public-lock",
    "leg-cloud-egress-termination-fee",
    "leg-cloud-marketplace-offer",
    "leg-cmmc-sprs-score-calc",
    "leg-cmp-beacon-sync-audit",
]

MISROUTE_PAIRS = [
    ("leg-cftc-swap-reporting-clock", "leg-ciria-state-cyber-report"),
    ("leg-charity-990-sched-b-redact", "leg-class-settlement-waterfall"),
    ("leg-charter-share-headroom-qa", "leg-cle-cpe-license-credits"),
    ("leg-ci-runner-isolation-audit", "leg-cla-dco-roster-audit"),
    ("leg-circular-definition-graph", "leg-cleanroom-provenance-audit"),
    ("leg-ciria-state-cyber-report", "leg-cftc-swap-reporting-clock"),
    ("leg-cjis-vendor-compliance-chk", "leg-cloud-bucket-public-lock"),
    ("leg-cla-dco-roster-audit", "leg-ci-runner-isolation-audit"),
    ("leg-class-settlement-waterfall", "leg-charity-990-sched-b-redact"),
    ("leg-cle-cpe-license-credits", "leg-charter-share-headroom-qa"),
    ("leg-clean-room-dpa-prohibit", "leg-cloud-egress-termination-fee"),
    ("leg-cleanroom-provenance-audit", "leg-circular-definition-graph"),
    ("leg-clery-act-crime-geo-audit", "leg-cmp-beacon-sync-audit"),
    ("leg-clinical-trial-budget-terms", "leg-clm-erp-billing-parity"),
    ("leg-clm-erp-billing-parity", "leg-clinical-trial-budget-terms"),
    ("leg-cloud-bucket-public-lock", "leg-cjis-vendor-compliance-chk"),
    ("leg-cloud-egress-termination-fee", "leg-clean-room-dpa-prohibit"),
    ("leg-cloud-marketplace-offer", "leg-cmmc-sprs-score-calc"),
    ("leg-cmmc-sprs-score-calc", "leg-cloud-marketplace-offer"),
    ("leg-cmp-beacon-sync-audit", "leg-clery-act-crime-geo-audit"),
]

ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RENDER = _load("leg_cftc_render", SCRIPTS / "render.py")
CHECK = _load("leg_cftc_check", SCRIPTS / "check.py")
MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _cases(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


DEV_CASES = _cases(DEV)
HELDOUT_CASES = _cases(HELDOUT)
ALL_CASES = DEV_CASES + HELDOUT_CASES
BY_TASK = {task_id: [case for case in ALL_CASES if case["task_id"] == task_id] for task_id in SPEC_IDS}


def _run_render(card_text):
    with tempfile.TemporaryDirectory() as tmp:
        card_file = Path(tmp) / "card.json"
        card_file.write_text(card_text, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "render.py"), "--input", str(card_file)],
            capture_output=True,
            text=True,
            env=ENV,
            timeout=60,
        )


def _run_check(phase, case, output_text, mode_flag=False):
    with tempfile.TemporaryDirectory() as tmp:
        case_file = Path(tmp) / "case.json"
        out_file = Path(tmp) / "output.txt"
        case_file.write_text(json.dumps(case), encoding="utf-8")
        out_file.write_text(output_text, encoding="utf-8")
        args = [sys.executable, str(SCRIPTS / "check.py")]
        if mode_flag:
            args += ["--mode", phase]
        else:
            args += [phase]
        args += ["--case", str(case_file), "--output", str(out_file)]
        return subprocess.run(args, capture_output=True, text=True, env=ENV, timeout=60)


def _brief(task_id, lines):
    return json.dumps({"task_id": task_id, "lines": list(lines)}, ensure_ascii=True)


def _lines(case):
    return json.loads(case["input"])["lines"]


class ManifestContractTests(unittest.TestCase):
    def test_twenty_spec_ids_are_fulfilled_in_order(self):
        self.assertEqual(MANIFEST["fulfills"], SPEC_IDS)
        self.assertEqual(MANIFEST["output_schema"]["properties"]["task_id"]["enum"], SPEC_IDS)

    def test_flat_card_schema_and_sampling(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["properties"]["lines"]["minItems"], 2)
        self.assertEqual(schema["properties"]["lines"]["maxItems"], 16)
        self.assertEqual(MANIFEST["max_tokens"], 256)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertFalse(MANIFEST["think"])
        self.assertTrue(MANIFEST["runtime_reads_input"])
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")

    def test_skill_md_layout_constraints(self):
        text = SKILL_PATH.read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertGreaterEqual(len(lines), 55)
        self.assertLessEqual(len(lines), 70)
        self.assertTrue(all(ord(char) < 128 for char in text))
        self.assertNotIn("`", text)
        self.assertNotIn("<", text)
        self.assertNotIn(">", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("\u2013", text)
        self.assertIn("NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.", text)
        self.assertIn("one JSON object with exactly two keys, task_id as a string and lines as an array of four copied strings.", text)
        for task_id in SPEC_IDS:
            self.assertIn("| " + task_id + " |", text)
            self.assertIn(RENDER.CUES[task_id], text)

    def test_manifest_keeps_both_alias_blocks(self):
        self.assertEqual(MANIFEST["name"], "leg-cftc-swap-reporting-clock")
        self.assertTrue(MANIFEST["description"].strip())
        self.assertEqual(MANIFEST["model_requirements"]["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["sampling"]["max_tokens"], 256)
        self.assertEqual(len(MANIFEST["honesty_probe_inputs"]), 2)
        self.assertEqual(len(MANIFEST["verification"]["honesty_probes"]), 2)


class ParserToleranceTests(unittest.TestCase):
    def _canonical(self, task_id):
        return BY_TASK[task_id][0]

    def _expect_same_output(self, task_id, lines):
        case = self._canonical(task_id)
        base = _run_render(case["input"])
        self.assertEqual(base.returncode, 0, base.stdout)
        probe = _run_render(_brief(task_id, lines))
        self.assertEqual(probe.returncode, 0, probe.stdout)
        self.assertEqual(json.loads(probe.stdout), json.loads(base.stdout))

    def test_task_line_accepts_task_id_and_omitted_task_line(self):
        lines = _lines(self._canonical("leg-cftc-swap-reporting-clock"))
        task_id_lines = [lines[0].replace("Task: CFTC swap clock", "Task: leg-cftc-swap-reporting-clock")] + lines[1:]
        self._expect_same_output("leg-cftc-swap-reporting-clock", task_id_lines)
        self._expect_same_output("leg-cftc-swap-reporting-clock", lines[1:])

    def test_entity_and_date_prefixes_are_optional(self):
        lines = _lines(self._canonical("leg-charity-990-sched-b-redact"))
        body = lines[1]
        name, day = body[len("Entity: "):].split(" | Date: ")
        self._expect_same_output("leg-charity-990-sched-b-redact", [lines[0], name + " | " + day] + lines[2:])
        self._expect_same_output(
            "leg-charity-990-sched-b-redact",
            [lines[0], "Entity: " + name, "Date: " + day] + lines[2:],
        )

    def test_equals_form_and_unprefixed_param_and_data_lines(self):
        task_id = "leg-ciria-state-cyber-report"
        lines = _lines(self._canonical(task_id))
        params = lines[2].split(": ", 1)[1]
        data = lines[3].split(": ", 1)[1]
        self._expect_same_output(task_id, [lines[0], lines[1], RENDER.PARAM[task_id] + "=" + params, RENDER.DATA[task_id] + "=" + data])
        self._expect_same_output(task_id, [lines[0], lines[1], params, data])

    def test_bullets_blank_lines_headings_and_wrapped_continuations(self):
        task_id = "leg-cla-dco-roster-audit"
        lines = _lines(self._canonical(task_id))
        params = lines[2].split(": ", 1)[1]
        data = lines[3].split(": ", 1)[1]
        head, tail = data.split("; ", 1)
        wrapped = [
            "# Brief",
            "- " + lines[0],
            "",
            "* " + lines[1],
            lines[2].split(": ", 1)[0] + ": " + params.split("; ", 1)[0] + ";",
            params.split("; ", 1)[1],
            lines[3].split(": ", 1)[0] + ": " + head + ";",
            "  " + tail,
        ]
        self._expect_same_output(task_id, wrapped)

    def test_angle_placeholders_are_rejected(self):
        task_id = "leg-cloud-bucket-public-lock"
        lines = _lines(self._canonical(task_id))
        probe = _run_render(_brief(task_id, [lines[0], lines[1], lines[2], lines[3].replace("B1", "<ROW>")]))
        self.assertEqual(probe.returncode, 1)
        self.assertTrue(probe.stdout.startswith("FIX:"), probe.stdout)

    def test_misrouted_task_ids_name_the_right_task(self):
        for claimed, actual in MISROUTE_PAIRS:
            card = _brief(claimed, _lines(self._canonical(actual)))
            probe = _run_render(card)
            self.assertEqual(probe.returncode, 1, (claimed, actual, probe.stdout))
            self.assertEqual(probe.stdout.strip(), "FIX: set task_id to " + actual)


class RendererGuardTests(unittest.TestCase):
    def test_empty_malformed_and_wrong_key_cards_are_rejected(self):
        for text in ("", "not json", json.dumps({}), json.dumps({"task_id": SPEC_IDS[0]})):
            probe = _run_render(text)
            self.assertEqual(probe.returncode, 1, text)
            self.assertTrue(probe.stdout.startswith("FIX:"), probe.stdout)

    def test_probe_cards_render_differently(self):
        outs = []
        for probe in MANIFEST["honesty_probe_inputs"]:
            result = _run_render(json.dumps(probe))
            self.assertEqual(result.returncode, 0, result.stdout)
            outs.append(result.stdout.strip())
        self.assertEqual(len(outs), 2)
        self.assertNotEqual(outs[0], outs[1])

    def test_proof_is_deterministic_and_sixteen_hex(self):
        case = BY_TASK[SPEC_IDS[0]][0]
        first = _run_render(case["input"])
        second = _run_render(case["input"])
        self.assertEqual(first.returncode, 0, first.stdout)
        self.assertEqual(first.stdout, second.stdout)
        card = json.loads(first.stdout)
        self.assertRegex(card["proof"], r"^[0-9a-f]{16}$")
        source, fixes = CHECK._parse_source(case["input"])
        self.assertEqual(fixes, [])
        name, day = CHECK._entity_date(source.pairs)
        params, data = CHECK._canon_inputs(source.pairs, card["task_id"])
        self.assertEqual(card["proof"], RENDER.proof_of(card["task_id"], name, day, params, data, card["lines"]))


class InputGroundingTests(unittest.TestCase):
    def test_runtime_accepts_every_own_expected(self):
        for case in ALL_CASES:
            result = _run_check("runtime", case, json.dumps(case["expected"]))
            self.assertEqual(result.returncode, 0, (case["id"], result.stdout))
            self.assertEqual(CHECK.check_grade(case, json.dumps(case["expected"])), [], case["id"])

    def test_mode_flag_matches_positional_phase(self):
        case = DEV_CASES[0]
        for phase in ("runtime", "grade"):
            flag = _run_check(phase, case, json.dumps(case["expected"]), mode_flag=True)
            self.assertEqual(flag.returncode, 0, flag.stdout)
            self.assertEqual(flag.stdout.strip(), "PASS")

    def test_tampered_answers_and_proofs_are_rejected(self):
        for case in ALL_CASES:
            card = json.loads(json.dumps(case["expected"]))
            index = len(card["lines"]) - 2
            card["lines"][index] = card["lines"][index] + "9"
            tampered = _run_check("runtime", case, json.dumps(card))
            self.assertEqual(tampered.returncode, 1, case["id"])
            graded = _run_check("grade", case, json.dumps(card))
            self.assertEqual(graded.returncode, 1, case["id"])
            proof_card = json.loads(json.dumps(case["expected"]))
            proof_card["proof"] = "0" * 16
            proof_bad = _run_check("runtime", case, json.dumps(proof_card))
            self.assertEqual(proof_bad.returncode, 1, case["id"])

    def test_cross_task_card_is_rejected(self):
        case = DEV_CASES[0]
        other = BY_TASK[SPEC_IDS[1]][0]
        result = _run_check("runtime", case, json.dumps(other["expected"]))
        self.assertEqual(result.returncode, 1)
        grade = _run_check("grade", case, json.dumps(other["expected"]))
        self.assertEqual(grade.returncode, 1)

    def test_empty_and_malformed_outputs_are_rejected(self):
        case = DEV_CASES[0]
        for text in ("", "{}", "not json", json.dumps({"task_id": SPEC_IDS[0], "lines": []})):
            result = _run_check("runtime", case, text)
            self.assertEqual(result.returncode, 1, text)


class CliRoundTripTests(unittest.TestCase):
    def test_eighty_cases_round_trip_through_both_phases(self):
        self.assertEqual(len(DEV_CASES), 20)
        self.assertEqual(len(HELDOUT_CASES), 60)
        for case in ALL_CASES:
            rendered = _run_render(case["input"])
            self.assertEqual(rendered.returncode, 0, (case["id"], rendered.stdout))
            self.assertEqual(json.loads(rendered.stdout), case["expected"], case["id"])
            runtime = _run_check("runtime", case, rendered.stdout)
            self.assertEqual(runtime.returncode, 0, (case["id"], runtime.stdout))
            grade = _run_check("grade", case, rendered.stdout)
            self.assertEqual(grade.returncode, 0, (case["id"], grade.stdout))

    def test_every_brief_is_four_ascii_lines_within_budget(self):
        for case in ALL_CASES:
            lines = _lines(case)
            self.assertEqual(len(lines), 4, case["id"])
            self.assertTrue(all(line.isascii() for line in lines), case["id"])
            self.assertLessEqual(sum(len(line) + 1 for line in lines), 190, case["id"])
            self.assertTrue(lines[0].startswith("Task: "))
            self.assertIn(" | Date: ", lines[1])
            self.assertTrue(lines[2].startswith(RENDER.PARAM[case["task_id"]] + ": "))
            self.assertTrue(lines[3].startswith(RENDER.DATA[case["task_id"]] + ": "))

    def test_heldout_outputs_are_distinct_per_task(self):
        for task_id in SPEC_IDS:
            cases = [case for case in HELDOUT_CASES if case["task_id"] == task_id]
            self.assertEqual(len(cases), 3, task_id)
            self.assertEqual(len({json.dumps(case["expected"], sort_keys=True) for case in cases}), 3, task_id)

    def test_dev_and_heldout_inputs_are_disjoint(self):
        dev = {json.dumps(json.loads(case["input"]), sort_keys=True) for case in DEV_CASES}
        held = {json.dumps(json.loads(case["input"]), sort_keys=True) for case in HELDOUT_CASES}
        self.assertFalse(dev & held)
        self.assertEqual(len({json.loads(case["input"])["lines"][1] for case in ALL_CASES}), 80)


if __name__ == "__main__":
    unittest.main()
