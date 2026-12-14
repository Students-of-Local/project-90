"""Exercise the public renderer and checker CLIs in isolated directories."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2] / "skills" / "mfg-supplier-scar-aging-gate"
MANIFEST = json.loads((ROOT / "manifest.json").read_text())


def cases(split):
    return [
        json.loads(s)
        for s in (ROOT / "evals" / (split + ".jsonl")).read_text().splitlines()
    ]


DEV = cases("dev")
HELD = cases("heldout")


def card(case):
    return dict(task_id=case["task_id"], lines=case["input"].splitlines())


class SupplierGateTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def call(self, script, *args, ok=True):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / script), *args],
            cwd=self.base,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(proc.stderr, "")
        self.assertEqual(proc.returncode, 0 if ok else 1, proc.stdout)
        if not ok:
            self.assertTrue(proc.stdout.startswith(("FIX:", "FAIL:")))
        return proc.stdout.strip()

    def render(self, obj, ok=True):
        path = self.base / "card"
        path.write_text(json.dumps(obj))
        return self.call("render.py", "--input", path, ok=ok)

    def check(self, case, text, *phase, ok=True):
        brief = self.base / "case"
        output = self.base / "output"
        brief.write_text(json.dumps(case))
        output.write_text(text)
        return self.call("check.py", *phase, "--case", brief, "--output", output, ok=ok)

    def test_eighty_cases(self):
        ids = MANIFEST["fulfills"]
        self.assertEqual(
            ids, MANIFEST["output_schema"]["properties"]["task_id"]["enum"]
        )
        self.assertEqual([c["task_id"] for c in DEV], ids)
        self.assertCountEqual([c["task_id"] for c in HELD], ids * 3)
        self.assertEqual(len({c["expected"]["lines"][-2] for c in DEV + HELD}), 80)
        for i in (0, 2, 3):
            self.assertEqual(
                len(
                    {
                        c["input"].splitlines()[i].split(": ", 1)[int(i == 0)]
                        for c in DEV
                    }
                ),
                20,
            )
        for values in ([c[k] for c in DEV + HELD] for k in ("input", "id", "expected")):
            self.assertEqual(len(set(map(json.dumps, values))), 80)
        for i in (0, 1):
            self.assertEqual(
                len({card(c)["lines"][1].split(" | ")[i] for c in DEV + HELD}), 80
            )
        for c in DEV + HELD:
            with self.subTest(case=c["id"]):
                self.assertTrue(c["input"].isascii() and len(c["input"]) <= 190)
                self.assertNotIn("task_id", c["input"])
                self.assertEqual(len(card(c)["lines"]), 4)
                raw = self.render(card(c))
                self.assertEqual(
                    raw,
                    json.dumps(c["expected"], sort_keys=True, separators=(",", ":")),
                )
                self.check({"input": c["input"]}, raw, "runtime")
                self.check(c, raw, "--mode", "grade")

    def test_copy_variants(self):
        for c in DEV:
            obj = card(c)
            t, h, p, d = obj["lines"]
            name, stamp = h[8:].split(" | Date: ")
            variants = [
                ["Task: " + obj["task_id"], h, p, d],
                [h, p, d],
                [t[6:], name + " | " + stamp, p, d],
                [
                    "Task: alternate wording",
                    name + " | Date: " + stamp,
                    p.split(": ")[1],
                    d.split(": ")[1],
                ],
                [
                    t.replace(" ", "-").replace("Task:-", "Task: "),
                    h.replace("Date:", "Release date:"),
                    p,
                    d,
                ],
                [
                    t,
                    "Entity: " + name,
                    "Date: " + stamp,
                    p.replace(": ", "=", 1),
                    d.replace(": ", "=", 1),
                ],
                [
                    "Heading",
                    "- " + t,
                    "* " + h,
                    "\u2022 " + p.replace("; ", ";\r"),
                    *d.replace("; ", ";\n").splitlines(),
                ],
                [t + "\\n" + h, p + "\\r" + d],
            ]
            for lines in variants:
                with self.subTest(task=obj["task_id"], lines=lines):
                    self.assertEqual(
                        json.loads(self.render(dict(obj, lines=lines))), c["expected"]
                    )

    def test_misroute(self):
        for i, c in enumerate(DEV):
            other = DEV[i - 1]
            for j in (0, 2, 3, 4):
                obj = card(c)
                if j == 4:
                    obj["lines"][0] = "Task: " + other["task_id"]
                else:
                    obj["lines"][j] = card(other)["lines"][j]
                self.assertEqual(
                    self.render(obj, False), "FIX: set task_id to " + other["task_id"]
                )

    def test_tampering(self):
        case = DEV[0]
        expected = case["expected"]
        for i in range(len(expected["lines"])):
            bad = dict(expected, lines=expected["lines"].copy())
            bad["lines"][i] = bad["lines"][i].swapcase() + "x"
            diagnostic = self.check(
                case, json.dumps(bad), "--mode", "runtime", ok=False
            )
            self.assertNotIn(case["task_id"], diagnostic)
            self.assertNotRegex(diagnostic, r"\d")
        poisoned = dict(case, expected={})
        self.check(poisoned, json.dumps(expected), "runtime")
        self.check(poisoned, json.dumps(expected), "grade", ok=False)
        self.check(case, self.render(card(HELD[0])), "grade", ok=False)
        obj = card(case)
        obj["lines"][1] = "Entity: <name> | Date: 2029-01-01"
        self.render(obj, False)

    def test_probes_and_example(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len({self.render(p) for p in probes}), 2)
        sample = (
            (ROOT / "SKILL.md").read_text().split("Input:\n")[1].split("## Check")[0]
        )
        brief, raw = sample.split("Output:")
        self.assertEqual(json.loads(raw)["lines"], brief.strip().splitlines())
        self.render(json.loads(raw))

    def test_thresholds(self):
        def result(c):
            return json.loads(json.loads(self.render(card(c)))["lines"][-2][8:])

        self.assertFalse(result(DEV[0])["A"]["po_hold"])
        self.assertTrue(result(HELD[0])["A"]["po_hold"])
        self.assertEqual(result(DEV[4])["takt"], "40.000000")
        self.assertFalse(result(HELD[14])["precedence"]["C"])
        self.assertEqual(result(DEV[13])["samples"][1], "11.000000")
        self.assertTrue(result(DEV[18])["A"]["ok"])
        self.assertEqual(result(DEV[19])["residuals"]["A"], "0.000000")
