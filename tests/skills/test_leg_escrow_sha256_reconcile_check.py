"""Unit tests for the twenty-task legal and compliance copier renderer and checker.

Proves the manifest contract (twenty exact task ids in spec order, flat two-key schema, sampling
pins, two distinct honesty probes), the four-line brief contract, parser tolerance, misroute FIX
recovery, input-grounded cross-case rejection, copy-slip and proof tampering rejection, probe
rendering, solver and checker parity, and an 80/80 CLI round-trip through render.py then check.py
in both phases.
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
SKILL_DIR = ROOT / "skills" / "leg-escrow-sha256-reconcile"
SCRIPTS = SKILL_DIR / "scripts"
MANIFEST_PATH = SKILL_DIR / "manifest.json"
DEV = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT = SKILL_DIR / "evals" / "heldout.jsonl"

SPEC_IDS = [
    "leg-escrow-sha256-reconcile",
    "leg-esi-protocol-spec-audit",
    "leg-esign-certificate-verify",
    "leg-espp-blackout-enroll-audit",
    "leg-etf-proration-calc",
    "leg-ethical-wall-acl-audit",
    "leg-euipo-ukipo-opp-window",
    "leg-exclusivity-milestone-guard",
    "leg-exhibit-attachment-parity",
    "leg-export-sanctions-clause",
    "leg-faa-ad-compliance-ledger",
    "leg-faa-maritime-registry-lien",
    "leg-fact-chronology-bates-lint",
    "leg-far-commercial-item-audit",
    "leg-far-dfars-flowdown-audit",
    "leg-fara-lda-lobby-threshold",
    "leg-fca-quitam-60d-seal-clock",
    "leg-fcc-eas-cable-cap-audit",
    "leg-fcc-usf-equipment-filing",
    "leg-fcpa-anticorruption-check",
]

MISROUTE_PAIRS = [
    ("leg-escrow-sha256-reconcile", "leg-etf-proration-calc"),
    ("leg-esign-certificate-verify", "leg-ethical-wall-acl-audit"),
    ("leg-esi-protocol-spec-audit", "leg-exhibit-attachment-parity"),
    ("leg-faa-maritime-registry-lien", "leg-fcc-usf-equipment-filing"),
    ("leg-fact-chronology-bates-lint", "leg-fcpa-anticorruption-check"),
    ("leg-fca-quitam-60d-seal-clock", "leg-fara-lda-lobby-threshold"),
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
BY_TASK = {task: next(case for case in DEV_CASES if case["task_id"] == task) for task in SPEC_IDS}


def _run_render(card_text):
    with tempfile.TemporaryDirectory() as tmp:
        card_path = Path(tmp) / "card.json"
        card_path.write_text(card_text, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "render.py"), "--input", str(card_path)],
            capture_output=True, text=True, env=ENV, timeout=60,
        )


def _run_check(phase, case, output_text, mode_flag=False):
    with tempfile.TemporaryDirectory() as tmp:
        case_path = Path(tmp) / "case.json"
        out_path = Path(tmp) / "output.txt"
        case_path.write_text(json.dumps(case), encoding="utf-8")
        out_path.write_text(output_text, encoding="utf-8")
        args = [sys.executable, str(SCRIPTS / "check.py")]
        args += ["--mode", phase] if mode_flag else [phase]
        args += ["--case", str(case_path), "--output", str(out_path)]
        return subprocess.run(args, capture_output=True, text=True, env=ENV, timeout=60)


def _mutate(value):
    if isinstance(value, dict):
        out = dict(value)
        keys = sorted(out)
        if not keys:
            return {"tampered": True}
        out[keys[0]] = _mutate(out[keys[0]])
        return out
    if isinstance(value, list):
        if not value:
            return ["tampered"]
        return [_mutate(value[0])] + list(value[1:])
    if isinstance(value, bool):
        return not value
    if isinstance(value, int):
        return value + 1
    if isinstance(value, float):
        return value + 0.5
    if isinstance(value, str):
        return value + "x"
    return "tampered"


def _brief(task_id, lines):
    return json.dumps({"task_id": task_id, "lines": list(lines)})


class ManifestContractTests(unittest.TestCase):
    def test_twenty_spec_ids_are_fulfilled_in_order(self):
        self.assertEqual(MANIFEST["id"], SKILL_DIR.name)
        self.assertEqual(MANIFEST["fulfills"], SPEC_IDS)
        self.assertEqual(MANIFEST["output_schema"]["properties"]["task_id"]["enum"], SPEC_IDS)
        self.assertEqual(sorted(CHECK.SIGNATURE), sorted(SPEC_IDS))
        self.assertEqual(set(RENDER.SOLVERS), set(SPEC_IDS))
        self.assertEqual(len(RENDER.SOLVERS), 20)

    def test_flat_two_key_output_schema(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertEqual(sorted(schema["properties"]), ["lines", "task_id"])
        self.assertEqual(schema["properties"]["lines"]["type"], "array")
        self.assertEqual(schema["properties"]["lines"]["items"], {"type": "string"})
        self.assertEqual(schema["properties"]["lines"]["minItems"], 2)
        self.assertEqual(schema["properties"]["lines"]["maxItems"], 16)

    def test_required_flat_keys_and_mirrors(self):
        for key in (
            "id", "name", "version", "description", "fulfills", "max_params_b", "max_attempts",
            "temperature", "max_tokens", "think", "runtime_reads_input", "checker", "renderer",
            "output_schema", "honesty_probe_inputs", "model_requirements", "sampling", "verification",
        ):
            self.assertIn(key, MANIFEST, key)
        self.assertEqual(MANIFEST["version"], "1.0.0")
        self.assertEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(MANIFEST["max_attempts"], 3)
        self.assertEqual(MANIFEST["temperature"], 0.0)
        self.assertEqual(MANIFEST["max_tokens"], 256)
        self.assertIs(MANIFEST["think"], False)
        self.assertIs(MANIFEST["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["checker"], "scripts/check.py")
        self.assertEqual(MANIFEST["renderer"], "scripts/render.py")
        self.assertEqual(MANIFEST["sampling"], {"temperature": 0.0, "max_tokens": 256, "think": False})
        self.assertEqual(MANIFEST["model_requirements"], {"max_params_b": 3.0})
        self.assertIs(MANIFEST["verification"]["runtime_reads_input"], True)
        self.assertEqual(MANIFEST["verification"]["max_attempts"], 3)
        self.assertEqual(MANIFEST["verification"]["script"], "scripts/check.py")
        self.assertEqual(MANIFEST["verification"]["renderer"], "scripts/render.py")

    def test_honesty_probes_are_distinct_and_schema_valid(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0], probes[1])
        self.assertEqual(MANIFEST["verification"]["honesty_probes"], probes)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        rendered = []
        for probe in probes:
            self.assertIn(probe["task_id"], SPEC_IDS)
            self.assertEqual(set(probe), {"task_id", "lines"})
            self.assertEqual(len(probe["lines"]), 4)
            rendered.append(RENDER.render(json.dumps(probe)))
            self.assertEqual(rendered[-1]["task_id"], probe["task_id"])
        self.assertNotEqual(rendered[0], rendered[1])
        known = set()
        for case in ALL_CASES:
            known.add(json.dumps(case["input"], sort_keys=True))
            known.add(json.dumps(case["expected"], sort_keys=True))
        for probe, output in zip(probes, rendered):
            self.assertNotIn(json.dumps(probe, sort_keys=True), known)
            self.assertNotIn(json.dumps(output, sort_keys=True), known)

    def test_signatures_and_line_keys_are_unique_per_task(self):
        param_keys = [RENDER.PARAM_KEY[task] for task in SPEC_IDS]
        data_keys = [RENDER.DATA_KEY[task] for task in SPEC_IDS]
        self.assertEqual(len(set(param_keys)), 20)
        self.assertEqual(len(set(data_keys)), 20)
        for task in SPEC_IDS:
            self.assertEqual(len(CHECK.SIGNATURE[task]), 2)
            self.assertNotIn(CHECK.PARAM_KEY[task], CHECK.DATA_KEY)
        self.assertEqual(sorted(CHECK.PARAM_KEY), sorted(SPEC_IDS))
        self.assertEqual(sorted(CHECK.DATA_KEY), sorted(SPEC_IDS))

    def test_skill_md_budget_and_style(self):
        lines = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8").splitlines()
        self.assertGreaterEqual(len(lines), 55)
        self.assertLessEqual(len(lines), 70)
        text = "\n".join(lines)
        text.encode("ascii")
        self.assertNotIn("```", text)
        self.assertNotIn("\u2013", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("<", text)
        self.assertNotIn(">", text)
        self.assertNotIn("Line 1:", text)
        self.assertNotIn("One parameter line", text)
        self.assertIn("You are a copier, never a calculator.", text)
        self.assertIn("Output one JSON object with keys task_id and lines.", text)
        self.assertIn("Each brief has exactly four lines. Copy each one once, in order, unchanged.", text)
        self.assertIn("NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.", text)
        self.assertIn("Schema: one JSON object with exactly two keys, task_id as a string and lines as an array of four copied strings.", text)
        for task in SPEC_IDS:
            self.assertIn("| " + task + " | " + RENDER.CUES[task] + " |", text)


class BriefContractTests(unittest.TestCase):
    def test_every_brief_is_four_short_ascii_lines(self):
        for case in ALL_CASES:
            lines = json.loads(case["input"])["lines"]
            task = case["task_id"]
            self.assertEqual(len(lines), 4, case["id"])
            self.assertLessEqual(sum(len(line) for line in lines), 190, case["id"])
            for line in lines:
                line.encode("ascii")
                self.assertNotIn("<", line)
                self.assertNotIn(">", line)
            self.assertEqual(lines[0], "Task: " + RENDER.CUES[task], case["id"])
            self.assertTrue(lines[1].startswith("Entity: "), case["id"])
            self.assertIn(" | Date: ", lines[1], case["id"])
            self.assertRegex(lines[1].split(" | Date: ")[1], r"^\d{4}-\d{2}-\d{2}$")
            self.assertTrue(lines[2].lower().startswith(RENDER.PARAM_KEY[task] + ":"), case["id"])
            self.assertTrue(lines[3].lower().startswith(RENDER.DATA_KEY[task] + ":"), case["id"])
            self.assertIn("=", lines[2], case["id"])
            self.assertIn("|", lines[3], case["id"])
            self.assertIn(";", lines[3], case["id"])

    def test_splits_are_disjoint_and_distinct(self):
        self.assertEqual(len(DEV_CASES), 20)
        self.assertEqual(len(HELDOUT_CASES), 60)
        self.assertEqual({case["task_id"] for case in DEV_CASES}, set(SPEC_IDS))
        self.assertEqual({case["task_id"] for case in HELDOUT_CASES}, set(SPEC_IDS))
        self.assertEqual(len({case["id"] for case in ALL_CASES}), 80)
        self.assertEqual(len({json.dumps(case["input"], sort_keys=True) for case in ALL_CASES}), 80)
        self.assertEqual(len({json.dumps(case["expected"], sort_keys=True) for case in ALL_CASES}), 80)
        self.assertEqual(len({json.loads(case["input"])["lines"][1] for case in ALL_CASES}), 80)
        for task in SPEC_IDS:
            held = [case for case in HELDOUT_CASES if case["task_id"] == task]
            self.assertEqual(len(held), 3, task)
            self.assertEqual(len({json.dumps(case["expected"], sort_keys=True) for case in held}), 3, task)


class ParserToleranceTests(unittest.TestCase):
    def test_every_tolerance_variant_matches_canonical(self):
        for case in ALL_CASES:
            task = case["task_id"]
            lines = json.loads(case["input"])["lines"]
            canonical = RENDER.render(case["input"])
            name = lines[1].split("Entity: ")[1].split(" | ")[0]
            day = lines[1].split("Date: ")[1]
            variants = {
                "task_id": ["Task: " + task] + lines[1:],
                "omitted_task": lines[1:],
                "bare_cue": [RENDER.CUES[task]] + lines[1:],
                "no_entity_prefix": [lines[0], name + " | Date: " + day] + lines[2:],
                "bare_header": [lines[0], name + " | " + day] + lines[2:],
                "release_date": [lines[0], "Entity: " + name + " | Release date: " + day] + lines[2:],
                "separate_header": [lines[0], "Entity: " + name, "Date: " + day] + lines[2:],
                "equals": [lines[0]] + [line.replace(": ", "= ", 1) for line in lines[1:]],
                "dropped_keys": [lines[0], lines[1], lines[2].split(": ", 1)[1], lines[3].split(": ", 1)[1]],
                "wrapped": [lines[0], lines[1], lines[2].replace("; ", ";\n"), lines[3].replace("; ", ";\n")],
                "bullets_heading": ["Compliance brief", "- " + lines[0], "* " + lines[1], "+ " + lines[2], lines[3]],
            }
            for label, tolerant in variants.items():
                self.assertEqual(RENDER.render(_brief(task, tolerant)), canonical, (case["id"], label))

    def test_dropped_entity_and_date_tokens(self):
        for case in ALL_CASES:
            lines = json.loads(case["input"])["lines"]
            canonical = RENDER.render(case["input"])
            name, day = lines[1].split("Entity: ")[1].split(" | Date: ")
            variants = [
                [lines[0], name + " | " + day] + lines[2:],
                [lines[0], "Entity: " + name + " | " + day] + lines[2:],
                [lines[0], "Entity: " + name, "Date: " + day] + lines[2:],
            ]
            for tolerant in variants:
                self.assertEqual(RENDER.render(_brief(case["task_id"], tolerant)), canonical, case["id"])


class RendererGuardTests(unittest.TestCase):
    def _message(self, card_text):
        result = _run_render(card_text)
        self.assertEqual(result.returncode, 1, card_text[:80])
        self.assertTrue(result.stdout.startswith("FIX: "), result.stdout)
        return result.stdout.strip()

    def test_invalid_cards_are_rejected_with_rule_only_fix(self):
        self.assertEqual(self._message(""), "FIX: the reply is empty")
        self.assertEqual(self._message("P90_BOGUS"), "FIX: the reply is not valid JSON")
        self.assertEqual(self._message("{}"), "FIX: the card must have only task_id and lines")
        self.assertEqual(self._message("[]"), "FIX: the reply must be one JSON object")
        self.assertIn("task_id", self._message(_brief("not-a-task", ["Entity: X"])))
        self.assertIn("non-empty", self._message(_brief("leg-escrow-sha256-reconcile", [])))
        self.assertEqual(
            self._message(_brief("leg-escrow-sha256-reconcile", ["Task: Escrow hash reconcile", "Entity: <E> | Date: <D>",
                                                                 "Digest: <S>", "Artifacts: <I>"])),
            "FIX: copy the real lines, not angle-bracket placeholders",
        )

    def test_misrouted_lines_name_the_right_task(self):
        for wrong, right in MISROUTE_PAIRS:
            lines = json.loads(BY_TASK[right]["input"])["lines"]
            self.assertEqual(self._message(_brief(wrong, lines)), "FIX: set task_id to " + right)
            fixed = _run_render(_brief(right, lines))
            self.assertEqual(fixed.returncode, 0, fixed.stdout)
            self.assertEqual(json.loads(fixed.stdout)["task_id"], right)

    def test_cue_and_task_mismatch_names_the_key_owner(self):
        for wrong, right in MISROUTE_PAIRS:
            lines = json.loads(BY_TASK[right]["input"])["lines"]
            lines = list(lines)
            lines[0] = "Task: " + RENDER.CUES[wrong]
            self.assertEqual(self._message(_brief(right, lines)), "FIX: set task_id to " + right)

    def test_proof_digest_is_deterministic_and_input_bound(self):
        case = ALL_CASES[0]
        first = RENDER.render(case["input"])
        self.assertEqual(first["proof"], RENDER.render(case["input"])["proof"])
        self.assertEqual(len(first["proof"]), 16)
        lines = list(json.loads(case["input"])["lines"])
        lines[1] = lines[1].replace("Entity: ", "Entity: X", 1)
        self.assertNotEqual(RENDER.render(_brief(case["task_id"], lines))["proof"], first["proof"])
        lines = list(json.loads(case["input"])["lines"])
        lines[3] = lines[3].replace("|", "|0", 1)
        self.assertNotEqual(RENDER.render(_brief(case["task_id"], lines))["proof"], first["proof"])


class InputGroundingTests(unittest.TestCase):
    def test_runtime_accepts_every_own_expected(self):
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
                self.assertNotEqual(peer["expected"], case["expected"])
                peer_output = json.dumps(peer["expected"], ensure_ascii=False)
                self.assertNotEqual(CHECK.check_runtime(case["input"], peer_output), [], case["id"])
                self.assertNotEqual(CHECK.check_grade(case, peer_output), [], case["id"])

    def test_runtime_rejects_other_task_answers(self):
        for index, case in enumerate(ALL_CASES):
            for step in (7, 19):
                peer = ALL_CASES[(index + step) % len(ALL_CASES)]
                if peer["task_id"] == case["task_id"]:
                    continue
                peer_output = json.dumps(peer["expected"], ensure_ascii=False)
                self.assertEqual(CHECK.check_runtime(case["input"], peer_output), ["FIX: the reply task_id does not match the brief"])
                self.assertNotEqual(CHECK.check_grade(case, peer_output), [])

    def test_runtime_rejects_every_mutated_section(self):
        for case in ALL_CASES:
            for section in CHECK.SECTIONS[case["task_id"]]:
                mutated = dict(case["expected"])
                mutated[section] = _mutate(case["expected"][section])
                self.assertNotEqual(mutated[section], case["expected"][section], case["id"])
                output = json.dumps(mutated, ensure_ascii=False)
                self.assertNotEqual(CHECK.check_runtime(case["input"], output), [], (case["id"], section))
                self.assertNotEqual(CHECK.check_grade(case, output), [], (case["id"], section))

    def test_runtime_rejects_copy_slips_in_entity_date_proof_and_records(self):
        for case in ALL_CASES:
            for key in ("entity", "date", "proof"):
                mutated = dict(case["expected"])
                mutated[key] = {"date": "1999-01-01", "proof": "0" * 16}.get(key, mutated[key] + " Ltd")
                output = json.dumps(mutated, ensure_ascii=False)
                self.assertNotEqual(CHECK.check_runtime(case["input"], output), [], (case["id"], key))
                self.assertNotEqual(CHECK.check_grade(case, output), [], (case["id"], key))
            lines = json.loads(case["input"])["lines"]
            record = lines[3].split(": ", 1)[1].split("; ")[0].split("|")[0]
            mutated = dict(case["expected"])
            mutated[CHECK.SECTIONS[case["task_id"]][0]] = _mutate(mutated[CHECK.SECTIONS[case["task_id"]][0]])
            output = json.dumps(mutated, ensure_ascii=False)
            self.assertNotEqual(CHECK.check_runtime(case["input"], output), [], (case["id"], record))

    def test_diagnostics_are_rule_only_and_case_independent(self):
        probes = ["", "{}", "P90_BOGUS", json.dumps({"p90_probe": "zz"}), "null"]
        for probe in probes:
            seen = {tuple(CHECK.check_runtime(case["input"], probe)) for case in ALL_CASES}
            self.assertEqual(len(seen), 1, probe)
            issues = next(iter(seen))
            self.assertTrue(issues and all(line.startswith("FIX: ") for line in issues), probe)
            for line in issues:
                self.assertFalse(any(ch.isdigit() for ch in line), line)
            for case in ALL_CASES:
                self.assertNotEqual(CHECK.check_grade(case, probe), [], case["id"])

    def test_cross_case_runtime_output_never_names_expected_values(self):
        for case in ALL_CASES:
            peer = ALL_CASES[(ALL_CASES.index(case) + 11) % len(ALL_CASES)]
            if peer["task_id"] == case["task_id"]:
                continue
            issues = " ".join(CHECK.check_runtime(case["input"], json.dumps(peer["expected"], ensure_ascii=False)))
            self.assertFalse(any(ch.isdigit() for ch in issues), (case["id"], issues))
            self.assertNotIn(peer["expected"]["entity"], issues)
            self.assertNotIn(peer["expected"]["date"], issues)
            self.assertNotIn(peer["expected"]["proof"], issues)

    def test_grade_requires_expected(self):
        case = {"input": ALL_CASES[0]["input"]}
        self.assertIn("FIX: the case expected card is missing", CHECK.check_grade(case, json.dumps(ALL_CASES[0]["expected"])))


class ParityTests(unittest.TestCase):
    def test_checker_recomputation_matches_renderer(self):
        for case in ALL_CASES:
            task_id, doc = CHECK._load_brief(case["input"])
            want = CHECK.SOLVERS[task_id](doc)
            self.assertEqual(want, case["expected"], case["id"])
            self.assertTrue(callable(CHECK.GRADERS[task_id]))

    def test_sections_cover_every_solver_key(self):
        for case in ALL_CASES:
            task_id, doc = CHECK._load_brief(case["input"])
            produced = set(CHECK.SOLVERS[task_id](doc))
            declared = set(CHECK.SECTIONS[task_id]) | {"task_id", "entity", "date", "proof", "tie_out"}
            self.assertEqual(produced, declared, task_id)
            tie = case["expected"]["tie_out"]
            self.assertTrue(tie and all(isinstance(value, bool) and value for value in tie.values()))

    def test_probe_renderings_are_distinct(self):
        probes = MANIFEST["honesty_probe_inputs"]
        outputs = [RENDER.render(json.dumps(probe)) for probe in probes]
        self.assertNotEqual(outputs[0], outputs[1])
        for probe, output in zip(probes, outputs):
            self.assertEqual(output["task_id"], probe["task_id"])
            self.assertEqual(len(output["proof"]), 16)


class CliRoundTripTests(unittest.TestCase):
    def test_eighty_cases_round_trip_through_both_phases(self):
        for case in ALL_CASES:
            rendered = _run_render(case["input"])
            self.assertEqual(rendered.returncode, 0, case["id"])
            self.assertEqual(json.loads(rendered.stdout), case["expected"], case["id"])
            for phase in ("runtime", "grade"):
                result = _run_check(phase, case, rendered.stdout)
                self.assertEqual(result.returncode, 0, (case["id"], phase, result.stdout))
                self.assertEqual(result.stdout.strip(), "PASS", (case["id"], phase))
            graded = _run_check("grade", case, rendered.stdout, mode_flag=True)
            self.assertEqual(graded.returncode, 0, (case["id"], graded.stdout))

    def test_cli_rejects_wrong_answer_and_recovers(self):
        case = ALL_CASES[0]
        peer = ALL_CASES[1]
        wrong = json.dumps(peer["expected"], ensure_ascii=False)
        for phase in ("runtime", "grade"):
            result = _run_check(phase, case, wrong)
            self.assertEqual(result.returncode, 1, (phase, result.stdout))
            self.assertIn("FIX: ", result.stdout)
        good = json.dumps(case["expected"], ensure_ascii=False)
        self.assertEqual(_run_check("runtime", case, good).returncode, 0)
        self.assertEqual(_run_check("grade", case, good).returncode, 0)

    def test_cli_misroute_names_the_right_task(self):
        for wrong, right in MISROUTE_PAIRS:
            lines = json.loads(BY_TASK[right]["input"])["lines"]
            result = _run_render(_brief(wrong, lines))
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout.strip(), "FIX: set task_id to " + right)


if __name__ == "__main__":
    unittest.main()
