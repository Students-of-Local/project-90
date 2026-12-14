import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "hr-screen-osha-hazwoper-gate"
SCRIPTS = SKILL / "scripts"

TASKS = [
    "hr-screen-osha-hazwoper-gate",
    "hr-screen-reapply-cooldown-gate",
    "hr-screen-recruiter-req-load",
    "hr-screen-rehire-cooldown-check",
    "hr-screen-shift-coverage-match",
    "hr-screen-typed-skills-test-qa",
    "hr-screen-union-apprentice-tier",
    "hr-screen-weighted-rubric-score",
    "hr-sec125-pretax-taxability-qa",
    "hr-sick-ca-sb616-accrual-cap",
    "hr-sick-co-hfwa-phe-ledger",
    "hr-sick-frontload-vs-accrual",
    "hr-sick-il-plawa-chicago-dual",
    "hr-sick-mn-esst-accrual-cap",
    "hr-sick-nj-ma-az-or-wait-gate",
    "hr-sick-ny-employer-size-tier",
    "hr-sick-regular-rate-payout",
    "hr-sick-wa-unlimited-accrual",
    "hr-std-elimination-salary-coord",
    "hr-tb-immunization-clinical",
]


def _load(name):
    spec = importlib.util.spec_from_file_location("hr_osha_" + name, SCRIPTS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


render = _load("render")
check = _load("check")
DEV = [json.loads(line) for line in (SKILL / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
HELD = [json.loads(line) for line in (SKILL / "evals" / "heldout.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
ALL = DEV + HELD
MANIFEST = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
BY_TASK = {task: [case for case in ALL if case["task_id"] == task] for task in TASKS}


def card_of(case):
    return json.dumps(
        {"task_id": case["task_id"], "lines": case["input"].splitlines()},
        ensure_ascii=False,
        separators=(",", ":"),
    )


def expected_text(case):
    return json.dumps(case["expected"], ensure_ascii=False, separators=(",", ":"))


def out_kv(case, key):
    prefix = key + ": "
    for line in case["expected"]["lines"][2:]:
        if line.startswith(prefix):
            return line[len(prefix):]
    raise AssertionError("missing " + key)


def row_fields(case, rid):
    prefix = rid + ": "
    for line in case["expected"]["lines"][2:]:
        if line.startswith(prefix):
            out = {}
            for part in line[len(prefix):].split("; "):
                head, sep, value = part.partition("=")
                if sep:
                    out[head] = value
            return out
    raise AssertionError("missing " + rid)


def run_cli(args):
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, timeout=60)


class TestInventory(unittest.TestCase):
    def test_counts_disjointness_and_shape(self):
        self.assertEqual(len(DEV), 20)
        self.assertEqual(len(HELD), 60)
        self.assertEqual(len({case["id"] for case in ALL}), 80)
        self.assertFalse({case["id"] for case in DEV} & {case["id"] for case in HELD})
        self.assertFalse({case["input"] for case in DEV} & {case["input"] for case in HELD})
        self.assertEqual(len({case["input"] for case in ALL}), 80)
        counts = Counter(case["task_id"] for case in HELD)
        for task in TASKS:
            self.assertEqual(counts[task], 3, task)
            self.assertEqual(sum(1 for case in DEV if case["task_id"] == task), 1, task)
            distinct = {json.dumps(case["expected"], sort_keys=True) for case in HELD if case["task_id"] == task}
            self.assertEqual(len(distinct), 3, task)
        self.assertEqual(len({json.dumps(case["expected"], sort_keys=True) for case in ALL}), 80)

    def test_every_brief_is_four_ascii_lines_under_191(self):
        cues = set()
        for case in ALL:
            lines = case["input"].splitlines()
            self.assertEqual(len(lines), 4, case["id"])
            self.assertLessEqual(len(case["input"]), 190, case["id"])
            self.assertTrue(all(ord(ch) < 128 for ch in case["input"]), case["id"])
            self.assertTrue(lines[0].startswith("Task: "), case["id"])
            self.assertIn(" | Date: ", lines[1], case["id"])
            self.assertIn(": ", lines[2], case["id"])
            self.assertIn(": ", lines[3], case["id"])
            cues.add(lines[0])
        self.assertEqual(len(cues), 20)

    def test_entities_dates_and_keys_are_unique_per_task(self):
        entities = {case["input"].splitlines()[1].split(" | Date: ")[0].replace("Entity: ", "", 1) for case in ALL}
        dates = {case["input"].splitlines()[1].split(" | Date: ")[1] for case in ALL}
        self.assertEqual(len(entities), 80)
        self.assertEqual(len(dates), 80)
        param_keys = {line.split(":", 1)[0] for case in DEV for line in [case["input"].splitlines()[2]]}
        record_keys = {line.split(":", 1)[0] for case in DEV for line in [case["input"].splitlines()[3]]}
        self.assertEqual(len(param_keys), 20)
        self.assertEqual(len(record_keys), 20)
        self.assertEqual(set(render.PARAM_KEY), set(TASKS))
        self.assertEqual(set(render.RECORD_KEY), set(TASKS))
        self.assertEqual(set(check.PARAM_KEY), set(TASKS))
        self.assertEqual(set(check.RECORD_KEY), set(TASKS))

    def test_expected_is_grounded_in_the_brief(self):
        for case in ALL:
            lines = case["input"].splitlines()
            expected = case["expected"]
            self.assertEqual(expected["task_id"], case["task_id"], case["id"])
            self.assertEqual(expected["lines"][0], "entity: " + lines[1].split(" | Date: ")[0].replace("Entity: ", "", 1), case["id"])
            self.assertEqual(expected["lines"][1], "date: " + lines[1].split(" | Date: ")[1], case["id"])
            self.assertLessEqual(len(expected["lines"]), 16, case["id"])
            self.assertTrue(expected["lines"][-1].startswith("proof: "), case["id"])
            proof = expected["lines"][-1][len("proof: "):]
            self.assertRegex(proof, r"^[0-9a-f]{16}$", case["id"])

    def test_every_task_has_a_solver_and_a_grade(self):
        self.assertEqual(len(render.SOLVERS), 20)
        self.assertEqual(len(set(render.SOLVERS.values())), 20)
        self.assertEqual(len(check.BODIES), 20)
        self.assertEqual(len(check.GRADERS), 20)
        self.assertEqual(len(set(check.GRADERS.values())), 20)
        self.assertEqual(set(render.SOLVERS), set(TASKS))
        self.assertEqual(set(check.GRADERS), set(TASKS))


class TestManifestAndSkill(unittest.TestCase):
    def test_manifest_flat_contract(self):
        for key in (
            "id", "name", "version", "description", "fulfills", "max_params_b",
            "max_attempts", "temperature", "max_tokens", "think", "runtime_reads_input",
            "checker", "renderer", "output_schema", "honesty_probe_inputs",
            "model_requirements", "sampling", "verification",
        ):
            self.assertIn(key, MANIFEST, key)
        self.assertEqual(MANIFEST["id"], "hr-screen-osha-hazwoper-gate")
        self.assertEqual(MANIFEST["name"], "hr-screen-osha-hazwoper-gate")
        self.assertEqual(MANIFEST["version"], "1.0.0")
        self.assertEqual(MANIFEST["fulfills"], TASKS)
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

    def test_output_schema_is_flat_two_key(self):
        schema = MANIFEST["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertEqual(schema["required"], ["task_id", "lines"])
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(set(schema["properties"]), {"task_id", "lines"})
        self.assertEqual(schema["properties"]["task_id"]["enum"], TASKS)
        lines = schema["properties"]["lines"]
        self.assertEqual(lines["type"], "array")
        self.assertEqual(lines["items"], {"type": "string"})
        self.assertEqual(lines["minItems"], 2)
        self.assertEqual(lines["maxItems"], 16)

    def test_verification_mirrors_probes(self):
        verification = MANIFEST["verification"]
        self.assertEqual(verification["script"], "scripts/check.py")
        self.assertEqual(verification["renderer"], "scripts/render.py")
        self.assertEqual(verification["max_attempts"], 3)
        self.assertTrue(verification["runtime_reads_input"])
        self.assertEqual(verification["honesty_probes"], MANIFEST["honesty_probe_inputs"])
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        self.assertNotEqual(probes[0]["task_id"], probes[1]["task_id"])
        for probe in probes:
            self.assertEqual(set(probe), {"task_id", "lines"})
            self.assertIn(probe["task_id"], TASKS)
            self.assertGreaterEqual(len(probe["lines"]), 2)
            self.assertLessEqual(len(probe["lines"]), 16)

    def test_skill_md_limits(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 85)
        self.assertTrue(all(ord(ch) < 128 for ch in text))
        self.assertNotIn("```", text)
        self.assertNotIn("\u2014", text)
        self.assertNotIn("\u2013", text)
        self.assertIsNone(re.search(r"<[A-Za-z][^>]*>", text))
        self.assertIn("NEVER copy keywords from this table into lines[]; copy only the exact input lines verbatim.", text)
        rows = [line for line in text.splitlines() if line.startswith("| hr-")]
        self.assertEqual(len(rows), 20)
        for task in TASKS:
            self.assertIn(task, text)
        for case in DEV:
            cue = case["input"].splitlines()[0][len("Task: "):]
            self.assertIn("| " + cue + " |", text)


class TestRenderer(unittest.TestCase):
    def test_renderer_matches_every_expected(self):
        for case in ALL:
            self.assertEqual(render.render(card_of(case)), expected_text(case), case["id"])

    def test_renderer_rejects_bad_cards(self):
        case = DEV[0]
        with self.assertRaises(render.CardError):
            render.render("")
        with self.assertRaises(render.CardError):
            render.render("{}")
        with self.assertRaises(render.CardError):
            render.render("not json at all")
        extra = json.loads(card_of(case))
        extra["extra"] = 1
        with self.assertRaises(render.CardError):
            render.render(json.dumps(extra))
        short = json.loads(card_of(case))
        short["lines"] = short["lines"][:3]
        with self.assertRaises(render.CardError):
            render.render(json.dumps(short))
        angle = json.loads(card_of(case))
        angle["lines"][2] = "hazwoper: window=<WINDOW>; minhours=40"
        with self.assertRaises(render.CardError):
            render.render(json.dumps(angle))

    def test_renderer_names_the_right_task_on_misroute(self):
        cross = {"task_id": DEV[0]["task_id"], "lines": DEV[1]["input"].splitlines()}
        with self.assertRaises(render.CardError) as caught:
            render.render(json.dumps(cross))
        self.assertEqual(str(caught.exception), "FIX: set task_id to " + DEV[1]["task_id"])

    def test_renderer_is_deterministic_and_proof_covers_lines(self):
        case = DEV[5]
        first = render.render(card_of(case))
        second = render.render(card_of(case))
        self.assertEqual(first, second)
        payload = json.loads(first)
        self.assertEqual(payload["lines"][-1][:7], "proof: ")
        self.assertEqual(first, json.dumps(payload, sort_keys=True, separators=(",", ":")))

    def test_honesty_probes_render_distinct_outputs(self):
        rendered = []
        for probe in MANIFEST["honesty_probe_inputs"]:
            payload = json.loads(render.render(json.dumps(probe)))
            self.assertEqual(payload["task_id"], probe["task_id"])
            self.assertTrue(payload["lines"][-1].startswith("proof: "))
            rendered.append(json.dumps(payload, sort_keys=True))
        self.assertNotEqual(rendered[0], rendered[1])


class TestParserTolerance(unittest.TestCase):
    def _base(self):
        return DEV[0]["input"].splitlines()

    def _same_output(self, lines, exact=True):
        case = DEV[0]
        payload = json.loads(render.render(json.dumps({"task_id": case["task_id"], "lines": lines})))
        want = json.loads(expected_text(case))
        if exact:
            self.assertEqual(payload, want)
        else:
            self.assertEqual(payload["task_id"], want["task_id"])
            self.assertEqual(payload["lines"][:-1], want["lines"][:-1])
            self.assertRegex(payload["lines"][-1], r"^proof: [0-9a-f]{16}$")

    def test_accepts_task_id_in_the_task_line(self):
        base = self._base()
        self._same_output(["Task: " + DEV[0]["task_id"]] + base[1:])

    def test_accepts_omitted_task_line_and_bare_cue(self):
        base = self._base()
        self._same_output(base[1:])
        self._same_output([base[0][len("Task: "):]] + base[1:])

    def test_accepts_dropped_entity_and_date_prefixes(self):
        base = self._base()
        self._same_output([base[0], base[1].replace("Entity: ", "")] + base[2:])
        self._same_output([base[0], base[1].replace("Date: ", "")] + base[2:])

    def test_accepts_separate_entity_and_date_lines(self):
        base = self._base()
        name, rest = base[1].split(" | Date: ")
        self._same_output([base[0], name, "Date: " + rest] + base[2:])

    def test_accepts_equals_on_the_param_line(self):
        base = self._base()
        self._same_output([base[0], base[1], base[2].replace(": ", "=", 1), base[3]])

    def test_stitches_wrapped_param_and_record_lines(self):
        base = self._base()
        left, right = base[2].split("; ")
        self._same_output([base[0], base[1], left + ";", right, base[3]], exact=False)
        first, second = base[3].split("; ", 1)
        self._same_output([base[0], base[1], base[2], first + ";", second], exact=False)

    def test_ignores_bullets_headings_and_blank_lines(self):
        base = self._base()
        raw = ["APPLICANT BRIEF", ""] + ["- " + line for line in base] + ["", "note"]
        self._same_output(raw)

    def test_accepts_embedded_newlines_and_release_date(self):
        case = DEV[0]
        whole = render.render(json.dumps({"task_id": case["task_id"], "lines": [case["input"]]}))
        self.assertEqual(whole, expected_text(case))
        base = self._base()
        self._same_output([base[0], base[1].replace("Date: ", "Release date: ")] + base[2:])

    def test_rejects_angle_placeholders(self):
        base = self._base()
        lines = list(base)
        lines[2] = "hazwoper: window=<WINDOW>; minhours=40"
        with self.assertRaises(render.CardError):
            render._parse_brief(lines)

    def test_rejects_unknown_and_mixed_keys(self):
        base = self._base()
        unknown = list(base)
        unknown[2] = "other_params: window=365"
        with self.assertRaises(render.CardError):
            render._parse_brief(unknown)
        mixed = list(base)
        mixed[3] = DEV[1]["input"].splitlines()[3]
        with self.assertRaises(render.CardError):
            render._parse_brief(mixed)


class TestChecker(unittest.TestCase):
    def test_checker_accepts_every_expected(self):
        for case in ALL:
            text = expected_text(case)
            self.assertEqual(check.check_runtime(case["input"], text), [], case["id"])
            self.assertEqual(check.check_grade(case, text), [], case["id"])

    def test_runtime_rejects_empty_and_malformed(self):
        case = DEV[0]
        self.assertTrue(check.check_runtime(case["input"], ""))
        self.assertTrue(check.check_runtime(case["input"], "{}"))
        self.assertTrue(check.check_runtime(case["input"], "P90_BOGUS"))
        self.assertTrue(check.check_runtime(case["input"], json.dumps({"p90": "x"})))

    def test_runtime_rejects_a_copy_slip(self):
        case = DEV[0]
        payload = json.loads(expected_text(case))
        payload["lines"][2] = payload["lines"][2].replace("status=OK", "status=BAD", 1)
        self.assertTrue(check.check_runtime(case["input"], json.dumps(payload)))

    def test_runtime_rejects_a_dropped_line_and_a_wrong_task(self):
        case = DEV[0]
        payload = json.loads(expected_text(case))
        payload["lines"] = payload["lines"][:-2]
        self.assertTrue(check.check_runtime(case["input"], json.dumps(payload)))
        wrong = json.loads(expected_text(case))
        wrong["task_id"] = TASKS[1]
        self.assertTrue(check.check_runtime(case["input"], json.dumps(wrong)))

    def test_runtime_rejects_a_tampered_answer_with_a_fresh_proof(self):
        case = DEV[3]
        payload = json.loads(expected_text(case))
        payload["lines"][2] = payload["lines"][2].replace("status=CLEAR", "status=WAIT", 1)
        lines = case["input"].splitlines()
        param_raw = lines[2].split(": ", 1)[1]
        record_raw = lines[3].split(": ", 1)[1]
        entity = lines[1].split(" | Date: ")[0].replace("Entity: ", "", 1)
        date_text = lines[1].split(" | Date: ")[1]
        body = payload["lines"][2:-1]
        payload["lines"][-1] = "proof: " + render.proof_of(case["task_id"], entity, date_text, param_raw, record_raw, body)
        problems = check.check_runtime(case["input"], json.dumps(payload))
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith("FIX: "))

    def test_runtime_rejects_a_stale_proof(self):
        case = DEV[3]
        payload = json.loads(expected_text(case))
        payload["lines"][-1] = "proof: " + "0" * 16
        self.assertTrue(check.check_runtime(case["input"], json.dumps(payload)))

    def test_grade_rejects_a_foreign_peer(self):
        left, right = DEV[0], HELD[0]
        self.assertTrue(check.check_grade(left, expected_text(right)))
        self.assertTrue(check.check_runtime(left["input"], expected_text(right)))

    def test_grade_rejects_a_case_without_expected(self):
        case = dict(DEV[0])
        case.pop("expected")
        self.assertTrue(check.check_grade(case, expected_text(DEV[0])))

    def test_grade_rejects_a_wrong_proof_only(self):
        case = DEV[0]
        payload = json.loads(expected_text(case))
        payload["lines"][-1] = "proof: " + render.proof_of(case["task_id"], "x", "y", "z", "w", ["a"])
        self.assertTrue(check.check_grade(case, json.dumps(payload)))


class TestTaskRules(unittest.TestCase):
    def test_task_rules(self):
        case = BY_TASK[TASKS[0]][0]
        self.assertEqual(row_fields(case, "A2")["days"], "365")
        self.assertEqual(row_fields(case, "A3")["status"], "LAPSED")
        self.assertEqual(out_kv(case, "lapsed"), "1")

        case = BY_TASK[TASKS[1]][0]
        self.assertEqual(row_fields(case, "C1")["status"], "BLOCKED")
        self.assertEqual(row_fields(case, "C3")["days"], "180")
        self.assertEqual(row_fields(case, "C3")["status"], "CLEAR")

        case = BY_TASK[TASKS[2]][1]
        self.assertEqual(out_kv(case, "moves"), "1")
        self.assertEqual(out_kv(case, "plan"), "R2_to_Ben")
        self.assertEqual(out_kv(case, "verdict"), "BALANCED")

        case = BY_TASK[TASKS[3]][0]
        self.assertEqual(out_kv(case, "block"), "1")
        self.assertEqual(out_kv(case, "wait"), "1")
        self.assertEqual(row_fields(case, "E3")["available"], "never")

        case = BY_TASK[TASKS[4]][0]
        self.assertEqual(row_fields(case, "A")["pct"], "66.67")
        self.assertEqual(row_fields(case, "A")["status"], "PASS")
        self.assertEqual(row_fields(case, "C")["status"], "FAIL")

        case = BY_TASK[TASKS[5]][1]
        self.assertEqual(row_fields(case, "T1")["netwpm"], "40.00")
        self.assertEqual(row_fields(case, "T1")["status"], "PASS")
        self.assertEqual(row_fields(case, "T3")["accuracy"], "95.00")
        self.assertEqual(row_fields(case, "T3")["status"], "FAIL")

        case = BY_TASK[TASKS[6]][0]
        self.assertEqual(row_fields(case, "S1")["ratio"], "3.00")
        self.assertEqual(row_fields(case, "S1")["allowed"], "12")
        self.assertEqual(row_fields(case, "S2")["status"], "FAIL")

        case = BY_TASK[TASKS[7]][3]
        self.assertEqual(out_kv(case, "top"), "C1")
        case = BY_TASK[TASKS[7]][2]
        self.assertEqual(out_kv(case, "qualified"), "0")
        self.assertEqual(out_kv(case, "top"), "none")

        case = BY_TASK[TASKS[8]][0]
        self.assertEqual(row_fields(case, "D1")["expect"], "Y/N/N/Y")
        self.assertEqual(row_fields(case, "D1")["status"], "MISMATCH")
        case = BY_TASK[TASKS[8]][3]
        self.assertEqual(out_kv(case, "mismatches"), "0")
        self.assertEqual(out_kv(case, "verdict"), "PASS")

        case = BY_TASK[TASKS[9]][0]
        self.assertEqual(row_fields(case, "E1")["accrued"], "40.00")
        self.assertEqual(row_fields(case, "E3")["status"], "FIX")
        case = BY_TASK[TASKS[9]][1]
        self.assertEqual(row_fields(case, "E2")["carry"], "80.00")

        case = BY_TASK[TASKS[10]][0]
        self.assertEqual(row_fields(case, "E3")["phe_left"], "0.00")
        self.assertEqual(row_fields(case, "E3")["total"], "48.00")
        case = BY_TASK[TASKS[10]][2]
        self.assertEqual(row_fields(case, "E3")["phe_left"], "-10.00")

        case = BY_TASK[TASKS[11]][0]
        self.assertEqual(row_fields(case, "E2")["statutory"], "20.16")
        self.assertEqual(row_fields(case, "E2")["status"], "SHORT")
        case = BY_TASK[TASKS[11]][1]
        self.assertEqual(row_fields(case, "E2")["statutory"], "10.19")
        self.assertEqual(row_fields(case, "E2")["status"], "OK")

        case = BY_TASK[TASKS[12]][0]
        self.assertEqual(row_fields(case, "E2")["total"], "80.00")
        case = BY_TASK[TASKS[12]][1]
        self.assertEqual(row_fields(case, "E1")["total"], "60.00")

        case = BY_TASK[TASKS[13]][0]
        self.assertEqual(row_fields(case, "E2")["status"], "WAIT")
        self.assertEqual(out_kv(case, "ineligible"), "1")
        case = BY_TASK[TASKS[13]][1]
        self.assertEqual(row_fields(case, "E3")["status"], "FIX")
        self.assertEqual(out_kv(case, "over"), "1")

        case = BY_TASK[TASKS[14]][0]
        self.assertEqual(row_fields(case, "E1")["gate"], "120")
        self.assertEqual(row_fields(case, "E3")["status"], "MISMATCH")

        case = BY_TASK[TASKS[15]][0]
        self.assertEqual(out_kv(case, "tier"), "100+")
        self.assertEqual(out_kv(case, "cap"), "56")
        case = BY_TASK[TASKS[15]][2]
        self.assertEqual(out_kv(case, "tier"), "under5")
        self.assertEqual(row_fields(case, "E1")["paid"], "no")

        case = BY_TASK[TASKS[16]][1]
        self.assertEqual(row_fields(case, "A")["regrate"], "20.63")
        self.assertEqual(row_fields(case, "A")["required"], "330.08")
        self.assertEqual(row_fields(case, "A")["status"], "SHORT")

        case = BY_TASK[TASKS[17]][0]
        self.assertEqual(row_fields(case, "E3")["carry"], "40.00")
        self.assertEqual(out_kv(case, "over"), "1")
        case = BY_TASK[TASKS[17]][1]
        self.assertEqual(row_fields(case, "E3")["accrued"], "100.00")

        case = BY_TASK[TASKS[18]][1]
        self.assertEqual(row_fields(case, "C3")["std"], "1500.00")
        self.assertEqual(row_fields(case, "C1")["pto_need"], "72.00")
        self.assertEqual(row_fields(case, "C1")["status"], "OK")

        case = BY_TASK[TASKS[19]][2]
        self.assertEqual(row_fields(case, "A")["flu_days"], "365")
        self.assertEqual(row_fields(case, "A")["status"], "CLEAR")
        self.assertEqual(row_fields(case, "C")["flu_days"], "366")
        self.assertEqual(row_fields(case, "C")["status"], "BLOCKED")


class TestCliRoundTrip(unittest.TestCase):
    def test_all_eighty_cases_round_trip_through_the_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for case in ALL:
                card = work / "card.json"
                card.write_text(card_of(case), encoding="utf-8")
                rendered = run_cli([str(SCRIPTS / "render.py"), "--input", str(card)])
                self.assertEqual(rendered.returncode, 0, case["id"] + rendered.stdout + rendered.stderr)
                self.assertEqual(rendered.stdout.strip(), expected_text(case), case["id"])
                case_file = work / "case.json"
                case_file.write_text(json.dumps(case), encoding="utf-8")
                out_file = work / "out.txt"
                out_file.write_text(rendered.stdout.strip(), encoding="utf-8")
                runtime = run_cli([str(SCRIPTS / "check.py"), "runtime", "--case", str(case_file), "--output", str(out_file)])
                self.assertEqual(runtime.returncode, 0, case["id"] + runtime.stdout)
                self.assertEqual(runtime.stdout.strip(), "PASS", case["id"])
                grade = run_cli([str(SCRIPTS / "check.py"), "--mode", "grade", "--case", str(case_file), "--output", str(out_file)])
                self.assertEqual(grade.returncode, 0, case["id"] + grade.stdout)

    def test_cli_rejects_tampering(self):
        case = DEV[0]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            payload = json.loads(expected_text(case))
            payload["lines"][2] = payload["lines"][2].replace("status=OK", "status=BAD", 1)
            payload["lines"][-1] = "proof: " + "0" * 16
            out_file = work / "out.txt"
            out_file.write_text(json.dumps(payload), encoding="utf-8")
            case_file = work / "case.json"
            case_file.write_text(json.dumps(case), encoding="utf-8")
            runtime = run_cli([str(SCRIPTS / "check.py"), "runtime", "--case", str(case_file), "--output", str(out_file)])
            self.assertEqual(runtime.returncode, 1)
            self.assertTrue(runtime.stdout.startswith("FIX: "))
            grade = run_cli([str(SCRIPTS / "check.py"), "grade", "--case", str(case_file), "--output", str(out_file)])
            self.assertEqual(grade.returncode, 1)
            out_file.write_text("{}", encoding="utf-8")
            runtime = run_cli([str(SCRIPTS / "check.py"), "--mode", "runtime", "--case", str(case_file), "--output", str(out_file)])
            self.assertEqual(runtime.returncode, 1)
            self.assertTrue(runtime.stdout.startswith("FIX: "))

    def test_cli_renderer_rejects_a_misroute(self):
        cross = {"task_id": DEV[0]["task_id"], "lines": DEV[1]["input"].splitlines()}
        with tempfile.TemporaryDirectory() as tmp:
            card = Path(tmp) / "card.json"
            card.write_text(json.dumps(cross), encoding="utf-8")
            proc = run_cli([str(SCRIPTS / "render.py"), "--input", str(card)])
            self.assertEqual(proc.returncode, 1)
            self.assertIn("FIX: set task_id to " + DEV[1]["task_id"], proc.stdout)

    def test_cli_accepts_task_id_and_omitted_task_line(self):
        case = DEV[0]
        base = case["input"].splitlines()
        for lines in (["Task: " + case["task_id"]] + base[1:], base[1:]):
            with tempfile.TemporaryDirectory() as tmp:
                card = Path(tmp) / "card.json"
                card.write_text(json.dumps({"task_id": case["task_id"], "lines": lines}), encoding="utf-8")
                proc = run_cli([str(SCRIPTS / "render.py"), "--input", str(card)])
                self.assertEqual(proc.returncode, 0, proc.stdout)
                self.assertEqual(proc.stdout.strip(), expected_text(case))


if __name__ == "__main__":
    unittest.main()
