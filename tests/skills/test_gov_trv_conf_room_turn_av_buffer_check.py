import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "gov-trv-conf-room-turn-av-buffer"
RENDER = SKILL / "scripts" / "render.py"
CHECK = SKILL / "scripts" / "check.py"

EXPECTED_IDS = [
    "gov-trv-conf-room-turn-av-buffer",
    "gov-trv-convention-shuttle-headway",
    "gov-trv-corp-air-policy-gate",
    "gov-trv-corp-reloc-housing-cap",
    "gov-trv-corp-rfp-lra-rate-parity",
    "gov-trv-cruise-excursion-allaboard",
    "gov-trv-cruise-group-cabin-obc",
    "gov-trv-delivery-app-payout-tie",
    "gov-trv-dmc-program-margin-budget",
    "gov-trv-dot-idb-tarmac-comp",
    "gov-trv-duty-of-care-manifest",
    "gov-trv-eticket-yq-tax-tieout",
    "gov-trv-eu261-uk261-delay-comp",
    "gov-trv-event-bar-consumption-tie",
    "gov-trv-event-photo-shotlist-sla",
    "gov-trv-event-security-guard-ratio",
    "gov-trv-event-swag-bom-pallet",
    "gov-trv-event-waste-diversion-log",
    "gov-trv-eventbrite-tier-payout",
    "gov-trv-exhibitor-badge-lead-quota",
]


def load_jsonl(name):
    return [json.loads(line) for line in (SKILL / "evals" / name).read_text().splitlines() if line.strip()]


DEV = load_jsonl("dev.jsonl")
HELDOUT = load_jsonl("heldout.jsonl")
CASES = DEV + HELDOUT


def run_render(lines, task_id):
    with tempfile.TemporaryDirectory() as tmp:
        card = Path(tmp) / "card.json"
        card.write_text(json.dumps({"task_id": task_id, "lines": lines}))
        return subprocess.run([sys.executable, str(RENDER), "--input", str(card)], capture_output=True, text=True)


def run_check(phase, case, output):
    with tempfile.TemporaryDirectory() as tmp:
        case_file = Path(tmp) / "case.json"
        out_file = Path(tmp) / "output.txt"
        case_file.write_text(json.dumps(case))
        out_file.write_text(output)
        return subprocess.run(
            [sys.executable, str(CHECK), phase, "--case", str(case_file), "--output", str(out_file)],
            capture_output=True,
            text=True,
        )


def card_text(card):
    return json.dumps(card, sort_keys=True, separators=(",", ":"))


class RoundTripTest(unittest.TestCase):
    def test_80_cli_round_trips(self):
        for case in CASES:
            with self.subTest(case=case["id"]):
                rendered = run_render(case["input"].splitlines(), case["task_id"])
                self.assertEqual(rendered.returncode, 0, rendered.stdout + rendered.stderr)
                result = json.loads(rendered.stdout)
                self.assertEqual(result, case["expected"])
                text = card_text(result)
                runtime = run_check("runtime", {"id": "runtime", "input": case["input"]}, text)
                self.assertEqual(runtime.returncode, 0, runtime.stdout + runtime.stderr)
                self.assertEqual(runtime.stdout.strip(), "PASS")
                grade = run_check("grade", case, text)
                self.assertEqual(grade.returncode, 0, grade.stdout + grade.stderr)
                self.assertEqual(grade.stdout.strip(), "PASS")

    def test_copy_card_passes_runtime(self):
        for case in DEV:
            with self.subTest(case=case["id"]):
                card = {"task_id": case["task_id"], "lines": case["input"].splitlines()}
                proc = run_check("runtime", {"input": case["input"]}, card_text(card))
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertEqual(proc.stdout.strip(), "PASS")

    def test_mode_alias_matches_positional(self):
        case = DEV[0]
        result = run_render(case["input"].splitlines(), case["task_id"])
        text = card_text(json.loads(result.stdout))
        with tempfile.TemporaryDirectory() as tmp:
            case_file = Path(tmp) / "case.json"
            out_file = Path(tmp) / "output.txt"
            case_file.write_text(json.dumps({"id": "runtime", "input": case["input"]}))
            out_file.write_text(text)
            proc = subprocess.run(
                [sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)],
                capture_output=True,
                text=True,
            )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class TamperTest(unittest.TestCase):
    def variants(self, case):
        expected = case["expected"]
        wrong_task = EXPECTED_IDS[(EXPECTED_IDS.index(case["task_id"]) + 1) % len(EXPECTED_IDS)]
        wrong_entity = list(expected["lines"])
        wrong_entity[0] = wrong_entity[0] + "x"
        wrong_value = list(expected["lines"])
        wrong_value[-1] = wrong_value[-1].split(":")[0] + ": BOGUS"
        dropped = list(expected["lines"])[:-1]
        extra = list(expected["lines"]) + ["Extra: 1"]
        wrong_id = list(expected["lines"])
        wrong_id[2] = "x9" + wrong_id[2][wrong_id[2].find(":"):]
        return {
            "wrong_task": {"task_id": wrong_task, "lines": expected["lines"]},
            "wrong_entity": {"task_id": case["task_id"], "lines": wrong_entity},
            "wrong_id": {"task_id": case["task_id"], "lines": wrong_id},
            "wrong_value": {"task_id": case["task_id"], "lines": wrong_value},
            "dropped_row": {"task_id": case["task_id"], "lines": dropped},
            "extra_row": {"task_id": case["task_id"], "lines": extra},
        }

    def test_each_task_rejects_tampering_in_both_layers(self):
        for case in DEV:
            for name, card in self.variants(case).items():
                with self.subTest(case=case["id"], tamper=name):
                    text = card_text(card)
                    runtime = run_check("runtime", {"id": "runtime", "input": case["input"]}, text)
                    self.assertEqual(runtime.returncode, 1, runtime.stdout + runtime.stderr)
                    grade = run_check("grade", case, text)
                    self.assertEqual(grade.returncode, 1, grade.stdout + grade.stderr)

    def test_copy_card_tampering_is_rejected(self):
        case = DEV[0]
        lines = case["input"].splitlines()
        variants = [
            {"task_id": case["task_id"], "lines": [line.lower() for line in lines]},
            {"task_id": case["task_id"], "lines": lines[:-1]},
            {"task_id": case["task_id"], "lines": lines + ["Extra: 1"]},
            {"task_id": EXPECTED_IDS[1], "lines": lines},
        ]
        for card in variants:
            with self.subTest(card=card["lines"][0][:20]):
                proc = run_check("runtime", {"input": case["input"]}, card_text(card))
                self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)

    def test_runtime_rejects_empty_and_malformed(self):
        case = DEV[0]
        for bad in ("", "{}", "<<<P90_MALFORMED>>>", '{"p90_probe": "x"}'):
            with self.subTest(bad=bad):
                proc = run_check("runtime", {"input": case["input"]}, bad)
                self.assertEqual(proc.returncode, 1)
                self.assertTrue(proc.stdout.startswith("FIX:"), proc.stdout)

    def test_runtime_ignores_poisoned_expected_and_case_id(self):
        case = DEV[0]
        result = run_render(case["input"].splitlines(), case["task_id"])
        text = card_text(json.loads(result.stdout))
        poisoned = {"id": "case-id", "input": case["input"],
                    "expected": {"task_id": "poison", "lines": ["poison: 1"]}}
        proc = run_check("runtime", poisoned, text)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_runtime_never_names_the_expected_task_id(self):
        case = DEV[0]
        wrong = {"task_id": EXPECTED_IDS[1], "lines": case["expected"]["lines"]}
        proc = run_check("runtime", {"id": "runtime", "input": case["input"]}, card_text(wrong))
        self.assertEqual(proc.returncode, 1)
        self.assertNotIn(case["task_id"], proc.stdout)
        self.assertNotIn("set task_id to", proc.stdout)


class RendererRoutingTest(unittest.TestCase):
    def test_misroute_names_the_owning_task(self):
        case = CASES[0]
        proc = run_render(case["input"].splitlines(), EXPECTED_IDS[1])
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(proc.stdout.strip(), "FIX: set task_id to " + case["task_id"])

    def test_every_task_misroute_is_deterministic(self):
        for case in DEV:
            for index in (1, 7, 19):
                wrong = EXPECTED_IDS[(EXPECTED_IDS.index(case["task_id"]) + index) % len(EXPECTED_IDS)]
                with self.subTest(case=case["id"], wrong=wrong):
                    proc = run_render(case["input"].splitlines(), wrong)
                    self.assertEqual(proc.returncode, 1)
                    self.assertEqual(proc.stdout.strip(), "FIX: set task_id to " + case["task_id"])

    def test_placeholder_lines_are_rejected(self):
        case = DEV[0]
        lines = list(case["input"].splitlines())
        lines[2] = "Turn: base=<BASE>; sw=30; av=60"
        proc = run_render(lines, case["task_id"])
        self.assertEqual(proc.returncode, 1)
        self.assertIn("angle-bracket", proc.stdout)


class ParserToleranceTest(unittest.TestCase):
    def assert_same_render(self, lines, case):
        canonical = run_render(case["input"].splitlines(), case["task_id"])
        self.assertEqual(canonical.returncode, 0, canonical.stdout + canonical.stderr)
        proc = run_render(lines, case["task_id"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(json.loads(proc.stdout), json.loads(canonical.stdout))

    def test_bullets_heading_equals_and_task_id(self):
        case = DEV[0]
        self.assert_same_render([
            "Event Brief",
            "- Task: gov-trv-conf-room-turn-av-buffer",
            "Entity= Cedar Hall | Date=2026-01-05",
            "\u2022 Turn: base=15; sw=30; av=60",
            "SESSIONS: A1=09:00/10:00/theater/no; B1=10:20/11:00/rounds/no; C1=11:20/12:00/rounds/yes",
        ], case)

    def test_dropped_entity_prefix_and_dropped_task_line(self):
        case = DEV[0]
        self.assert_same_render([
            "Cedar Hall | Date: 2026-01-05",
            "Turn: base=15; sw=30; av=60",
            "Sessions: A1=09:00/10:00/theater/no; B1=10:20/11:00/rounds/no; C1=11:20/12:00/rounds/yes",
        ], case)

    def test_bare_cue_and_bare_date(self):
        case = DEV[7]
        self.assert_same_render([
            "Delivery app payout",
            "Pinch Kitchen | 2026-01-09",
            "Terms: comm=30; promo=50; tablet=2500",
            "Orders: O1=5200/390/300; O2=4100/310/200; O3=6300/470/400",
        ], case)

    def test_extra_header_label_carrying_the_cue(self):
        case = next(item for item in DEV if item["id"] == "gov-trv-eticket-yq-tax-tieout-dev-01")
        raw = case["input"].splitlines()
        lines = list(raw)
        for index, line in enumerate(lines):
            if line.startswith("Task:"):
                lines[index] = "Eticket:" + line[len("Task:"):]
                break
        else:
            self.fail("the e-ticket dev card has no Task line")
        self.assertTrue(lines[index].startswith("Eticket: "), lines[index])
        canonical = run_render(raw, case["task_id"])
        self.assertEqual(canonical.returncode, 0, canonical.stdout + canonical.stderr)
        proc = run_render(lines, case["task_id"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(json.loads(proc.stdout), json.loads(canonical.stdout))
        text = card_text(json.loads(proc.stdout))
        runtime = run_check("runtime", {"id": "runtime", "input": case["input"]}, text)
        self.assertEqual(runtime.returncode, 0, runtime.stdout + runtime.stderr)
        self.assertEqual(runtime.stdout.strip(), "PASS")
        grade = run_check("grade", case, text)
        self.assertEqual(grade.returncode, 0, grade.stdout + grade.stderr)
        self.assertEqual(grade.stdout.strip(), "PASS")
        wrong = EXPECTED_IDS[(EXPECTED_IDS.index(case["task_id"]) + 1) % len(EXPECTED_IDS)]
        misroute = run_render(lines, wrong)
        self.assertEqual(misroute.returncode, 1)
        self.assertEqual(misroute.stdout.strip(), "FIX: set task_id to " + case["task_id"])

    def test_unknown_junk_lines_are_ignored(self):
        case = DEV[1]
        raw = case["input"].splitlines()
        self.assert_same_render(["notes", raw[0], raw[1], raw[2], raw[3], "footer"], case)


class ContractTest(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((SKILL / "manifest.json").read_text())
        self.skill_md = (SKILL / "SKILL.md").read_text()

    def test_manifest_required_keys(self):
        for key in ("id", "version", "title", "description",
                    "fulfills", "max_params_b", "max_attempts", "temperature", "max_tokens", "think",
                    "runtime_reads_input", "checker", "renderer", "output_schema", "honesty_probe_inputs",
                    "model_requirements", "sampling", "verification"):
            self.assertIn(key, self.manifest)
        self.assertEqual(self.manifest["fulfills"], EXPECTED_IDS)
        self.assertEqual(self.manifest["output_schema"]["properties"]["task_id"]["enum"], EXPECTED_IDS)
        self.assertEqual(self.manifest["max_params_b"], 3.0)
        self.assertEqual(self.manifest["max_attempts"], 3)
        self.assertEqual(self.manifest["temperature"], 0.0)
        self.assertEqual(self.manifest["max_tokens"], 288)
        self.assertFalse(self.manifest["think"])
        self.assertTrue(self.manifest["runtime_reads_input"])
        self.assertEqual(self.manifest["checker"], "scripts/check.py")
        self.assertEqual(self.manifest["renderer"], "scripts/render.py")
        self.assertEqual(self.manifest["model_requirements"], {"max_params_b": 3.0})
        self.assertEqual(self.manifest["sampling"], {"temperature": 0.0, "max_tokens": 288, "think": False})
        self.assertEqual(self.manifest["verification"]["honesty_probes"], self.manifest["honesty_probe_inputs"])
        self.assertEqual(self.manifest["verification"]["script"], "scripts/check.py")

    def test_output_schema_is_flat_two_key(self):
        schema = self.manifest["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(sorted(schema["properties"]), ["lines", "task_id"])
        self.assertEqual(schema["properties"]["lines"]["minItems"], 2)
        self.assertEqual(schema["properties"]["lines"]["maxItems"], 16)

    def test_skill_md_shape(self):
        lines = self.skill_md.splitlines()
        self.assertLessEqual(len(lines), 85)
        self.assertTrue(self.skill_md.isascii())
        self.assertNotIn("`", self.skill_md)
        self.assertNotIn("\u2014", self.skill_md)
        self.assertNotIn("\u2013", self.skill_md)
        self.assertNotIn("unlock", self.skill_md.lower())
        for forbidden in ("Line 1", "Line 2", "Line 3", "Line 4", "parameter line", "records key", "four brief lines"):
            self.assertNotIn(forbidden, self.skill_md)

    def test_skill_md_table_matches_dev_cues(self):
        table = {}
        for line in self.skill_md.splitlines():
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) == 2 and cells[0] in EXPECTED_IDS:
                table[cells[0]] = cells[1]
        self.assertEqual(sorted(table), sorted(EXPECTED_IDS))
        for case in DEV:
            self.assertEqual(table[case["task_id"]], case["input"].splitlines()[0][6:], case["task_id"])

    def test_probe_cards_are_distinct_and_render(self):
        probes = self.manifest["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0], probes[1])
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        outputs = []
        for probe in probes:
            self.assertIn(probe["task_id"], EXPECTED_IDS)
            self.assertGreaterEqual(len(probe["lines"]), 2)
            self.assertLessEqual(len(probe["lines"]), 16)
            proc = run_render(probe["lines"], probe["task_id"])
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["task_id"], probe["task_id"])
            outputs.append(proc.stdout)
        self.assertNotEqual(outputs[0], outputs[1])

    def test_probe_dates_are_outside_the_eval_corpus(self):
        probe_dates = {"2027-04-11", "2027-04-19"}
        for probe in self.manifest["honesty_probe_inputs"]:
            found = [date for date in probe_dates if date in "\n".join(probe["lines"])]
            self.assertEqual(len(found), 1, probe["task_id"])
        for case in CASES:
            for date in probe_dates:
                self.assertNotIn(date, case["input"])

    def test_brief_shape_and_uniqueness(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELDOUT), 60)
        self.assertFalse({case["input"] for case in DEV} & {case["input"] for case in HELDOUT})
        cues, line3_keys, line4_keys = set(), set(), set()
        per_task_heldout = {}
        for case in CASES:
            lines = case["input"].splitlines()
            self.assertEqual(len(lines), 4, case["id"])
            self.assertTrue(case["input"].isascii(), case["id"])
            self.assertLessEqual(len(case["input"]), 195, case["id"])
            self.assertTrue(lines[0].startswith("Task: "), case["id"])
            self.assertIn(" | Date: ", lines[1], case["id"])
            self.assertRegex(lines[1].split("| Date: ")[1], r"^\d{4}-\d{2}-\d{2}$")
            self.assertIn("=", lines[2], case["id"])
            line3_keys.add(lines[2].split(":", 1)[0])
            line4_keys.add(lines[3].split(":", 1)[0])
            cues.add(lines[0][6:])
            if case in HELDOUT:
                per_task_heldout.setdefault(case["task_id"], set()).add(json.dumps(case["expected"], sort_keys=True))
        self.assertEqual(len(cues), 20)
        self.assertEqual(len(line3_keys), 20)
        self.assertEqual(len(line4_keys), 20)
        self.assertFalse(line3_keys & line4_keys)
        for task in EXPECTED_IDS:
            self.assertEqual(len(per_task_heldout.get(task, set())), 3, task)


if __name__ == "__main__":
    unittest.main()
