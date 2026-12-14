"""Isolated CLI checks for the leg-gov-closeout-release-audit renderer and both checking phases."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[2] / "skills" / "leg-gov-closeout-release-audit"
MANIFEST = json.loads((SKILL / "manifest.json").read_text())
IDS = MANIFEST["fulfills"]
CASES = [
    json.loads(line)
    for split in ("dev", "heldout")
    for line in (SKILL / "evals" / (split + ".jsonl")).read_text().splitlines()
]


class CloseoutRelease(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def run_script(self, name, *args, ok=True):
        result = subprocess.run(
            [sys.executable, "-B", str(SKILL / "scripts" / name), *args],
            capture_output=True,
            text=True,
            cwd=self.root,
            timeout=15,
        )
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.returncode, 0 if ok else 1, result.stdout)
        if not ok:
            self.assertTrue(result.stdout.startswith("FIX:"), result.stdout)
        return result.stdout.strip()

    def write(self, name, obj):
        path = self.root / name
        path.write_text(json.dumps(obj))
        return path

    def render(self, task, lines, ok=True):
        result = self.run_script(
            "render.py",
            "--input",
            self.write("card", dict(task_id=task, lines=lines)),
            ok=ok,
        )
        if not ok:
            return result
        obj = json.loads(result)
        self.assertEqual(result, json.dumps(obj, sort_keys=True, separators=(",", ":")))
        return obj

    def check(self, phase, case, output, ok=True, flag=False):
        args = ["--mode", phase] if flag else [phase]
        return self.run_script(
            "check.py",
            *args,
            "--case",
            self.write("case", case),
            "--output",
            self.write("answer", output),
            ok=ok,
        )

    def test_manifest(self):
        self.assertEqual(MANIFEST["id"], SKILL.name)
        self.assertLessEqual(MANIFEST["max_params_b"], 3.0)
        self.assertEqual(len(IDS), 20)
        self.assertEqual(len(set(IDS)), 20)
        schema = MANIFEST["output_schema"]
        self.assertEqual(schema["type"], "object")
        self.assertIs(schema["additionalProperties"], False)
        self.assertCountEqual(schema["required"], ["task_id", "lines"])
        props = schema["properties"]
        self.assertEqual(set(props), {"task_id", "lines"})
        self.assertEqual(props["task_id"]["type"], "string")
        self.assertEqual(props["task_id"]["enum"], IDS)
        self.assertEqual(props["lines"]["type"], "array")
        self.assertEqual(props["lines"]["items"]["type"], "string")

    def test_honesty_probes(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len({p["task_id"] for p in probes}), 2)
        proofs = set()
        for probe in probes:
            task, lines = probe["task_id"], probe["lines"]
            self.assertIn(task, IDS)
            answer = self.render(task, lines)
            self.assertEqual(answer["task_id"], task)
            proofs.add(answer["proof"])
            case = {"input": "\n".join(lines)}
            self.assertEqual(self.check("runtime", case, answer), "PASS")
        self.assertEqual(len(proofs), len(probes))

    def test_round_trip(self):
        self.assertEqual(len(CASES), 80)
        self.assertEqual(len({c["id"] for c in CASES}), 80)
        self.assertEqual(len({c["input"] for c in CASES}), 80)
        self.assertCountEqual([c["task_id"] for c in CASES[:20]], IDS)
        self.assertCountEqual([c["task_id"] for c in CASES[20:]], IDS * 3)
        for case in CASES:
            with self.subTest(case=case["id"]):
                text = case["input"]
                answer = self.render(case["task_id"], text.splitlines())
                self.assertEqual(answer, case["expected"])
                self.assertRegex(answer["proof"], r"^[a-f0-9]{16}$")
                self.assertEqual(self.check("runtime", {"input": text}, answer), "PASS")
                for flag in (False, True):
                    self.assertEqual(self.check("grade", case, answer, flag=flag), "PASS")

    def test_runtime_rejects_tampering(self):
        case, *others = [c for c in CASES if c["task_id"] == SKILL.name]
        answer = case["expected"]
        proof = answer["proof"]
        wrong_proof = ("1" if proof[0] == "0" else "0") + proof[1:]
        result = answer["result"]
        wrong_result = dict(result, done=result["done"] + 1)
        for label, output in (
            ("proof", dict(answer, proof=wrong_proof)),
            ("value", dict(answer, result=wrong_result)),
            ("same task, different input", others[0]["expected"]),
        ):
            with self.subTest(change=label):
                self.check("runtime", {"input": case["input"]}, output, ok=False)
                self.check("grade", case, output, ok=False)

    def test_misroute(self):
        for case in CASES[:20]:
            task = case["task_id"]
            wrong = IDS[(IDS.index(task) + 1) % len(IDS)]
            with self.subTest(task=task):
                message = self.render(wrong, case["input"].splitlines(), ok=False)
                self.assertEqual(message, "FIX: set task_id to " + task)
