"""Exercise the packaged renderer and checker through their public CLI."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2] / "skills" / "mfg-ee-component-derating-qa"
MANIFEST = json.loads((ROOT / "manifest.json").read_text())
DEV, HELD = [
    [
        json.loads(line)
        for line in (ROOT / "evals" / (split + ".jsonl")).read_text().splitlines()
    ]
    for split in ("dev", "heldout")
]


class ManufacturingCards(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.tmp = Path(scratch.name)

    def call(self, name, *args, ok=True):
        proc = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / (name + ".py")), *args],
            cwd=self.tmp,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(proc.stderr, "")
        self.assertEqual(proc.returncode, 0 if ok else 1, proc.stdout)
        if not ok:
            self.assertTrue(proc.stdout.startswith(("FIX:", "FAIL:")))
        return proc.stdout.strip()

    def render(self, tid, lines, ok=True):
        (self.tmp / "card").write_text(json.dumps(dict(task_id=tid, lines=lines)))
        raw = self.call("render", "--input", "card", ok=ok)
        if not ok:
            return raw
        self.assertEqual(
            raw, json.dumps(json.loads(raw), sort_keys=True, separators=(",", ":"))
        )
        return json.loads(raw)

    def check(self, phase, candidate, case, ok=True):
        (self.tmp / "case").write_text(json.dumps(case))
        (self.tmp / "output").write_text(json.dumps(candidate))
        return self.call(
            "check", *phase.split(), "--case", "case", "--output", "output", ok=ok
        )

    def test_family(self):
        ids = MANIFEST["fulfills"]
        self.assertEqual(
            ids, MANIFEST["output_schema"]["properties"]["task_id"]["enum"]
        )
        self.assertEqual([c["task_id"] for c in DEV], ids)
        self.assertEqual((len(DEV), len(HELD)), (20, 60))
        for tid in ids:
            self.assertEqual(sum(c["task_id"] == tid for c in HELD), 3)
        for key in ("input", "id", "expected"):
            self.assertEqual(len({json.dumps(c[key]) for c in DEV + HELD}), 80)
        for col in (0, 2, 3):
            self.assertEqual(
                len(
                    {
                        c["input"].splitlines()[col].split(":")[0 if col else 1]
                        for c in DEV
                    }
                ),
                20,
            )
        for col in (0, 1):
            self.assertEqual(
                len({c["input"].splitlines()[1].split("|")[col] for c in DEV + HELD}),
                80,
            )
        for c in DEV + HELD:
            with self.subTest(case=c["id"]):
                raw = c["input"]
                self.assertTrue(
                    raw.isascii() and len(raw) <= 190 and "task_id" not in raw
                )
                self.assertEqual(len(raw.splitlines()), 4)
                obj = self.render(c["task_id"], raw.splitlines())
                self.assertEqual(obj, c["expected"])
                self.assertRegex(obj["lines"][-1], r"^proof: [0-9a-f]{16}$")
                self.assertEqual(self.check("runtime", obj, {"input": raw}), "PASS")
                self.assertEqual(self.check("--mode grade", obj, c), "PASS")

    def test_tolerance(self):
        c = DEV[0]
        tid = c["task_id"]
        a, b, d, e = c["input"].splitlines()
        name, day = b[8:].split(" | Date: ")
        for variant in (
            [tid, b, d, e],
            ["Task: " + tid, b, d, e],
            [a[6:], b, d, e],
            [b, d, e],
            ["Task: component-stress-audit", name + " | " + day, d, e],
            ["Task: other wording", name + " | Date: " + day, d, e],
            [a, b.replace("Date:", "Release date:"), d, e],
            [a, "Entity: " + name, "Date: " + day, d, e],
            [a, b, d.split(": ")[1], e.split(": ")[1]],
            [x.replace(": ", "=", 1) for x in (a, b, d, e)],
            ["Header", "", "- " + a, "* " + b, "\u2022 " + d, e],
            [a + "\r\n" + b, d + "\n" + e],
            [
                a,
                b,
                *d.replace("; ", ";\n").splitlines(),
                *e.replace("; ", ",\n").splitlines(),
            ],
            [a, b, *d.replace("; ", "\n").splitlines(), e],
        ):
            with self.subTest(lines=variant):
                self.assertEqual(self.render(tid, variant), c["expected"])

    def test_misroute(self):
        c, other = DEV[:2]
        for n in (0, 2, 3):
            lines = c["input"].splitlines()
            lines[n] = other["input"].splitlines()[n]
            self.assertEqual(
                self.render(c["task_id"], lines, False),
                "FIX: set task_id to " + other["task_id"],
            )
        lines = c["input"].splitlines()
        lines[0] = "Task: " + other["task_id"]
        self.assertEqual(
            self.render(c["task_id"], lines, False),
            "FIX: set task_id to " + other["task_id"],
        )
        lines[0] = "Task: <cue>"
        self.render(c["task_id"], lines, False)

    def test_runtime_grounding(self):
        c = DEV[0]
        bad = dict(c, expected={}, task_id="wrong")
        self.check("--mode runtime", c["expected"], bad)
        self.check("grade", c["expected"], bad, False)
        for n in range(5):
            obj = json.loads(json.dumps(c["expected"]))
            obj["lines"][n] += "X"
            msg = self.check("runtime", obj, c, False)
            self.assertNotIn(c["task_id"], msg)
            self.assertNotRegex(msg, r"\d")
        for old, new in (
            ("Forge", "forge"),
            ("C1", "c1"),
            ("4|10", "3|10"),
            ("2030", "2031"),
        ):
            raw = c["input"].replace(old, new)
            self.assertNotEqual(raw, c["input"])
            self.check("runtime", c["expected"], dict(input=raw), False)

    def test_probes(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len({p["task_id"] for p in probes}), 2)
        self.assertEqual(
            len({json.dumps(self.render(p["task_id"], p["lines"])) for p in probes}), 2
        )

    def test_boundary_answers(self):
        def result(c):
            return json.loads(
                self.render(c["task_id"], c["input"].splitlines())["lines"][3][8:]
            )

        self.assertTrue(result(DEV[0])["R1"]["ok"])
        self.assertFalse(result(HELD[1])["C1"]["ok"])
        self.assertEqual(result(DEV[5])["pb"], "11.10")
        self.assertEqual(result(DEV[12])["A"]["due"], "360.00")
        self.assertEqual(result(DEV[13])["B"]["protect_mi"], "1.1")
        self.assertEqual(result(DEV[15])["missing"], ["C", "D"])
        self.assertEqual(result(DEV[18])["cost"], "91.00")
        self.assertFalse(result(HELD[-1])["ok"])


if __name__ == "__main__":
    unittest.main()
