"""CLI and arithmetic regressions for the clinical record card family."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = (
    Path(__file__).resolve().parents[2] / "skills" / "med-multiqc-ngs-acceptance-gate"
)
MANIFEST = json.loads((ROOT / "manifest.json").read_text())
CASES = [
    json.loads(s)
    for split in ("dev", "heldout")
    for s in (ROOT / "evals" / (split + ".jsonl")).read_text().splitlines()
]


class ClinicalCards(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)

    def cli(self, name, *args, ok=True):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / (name + ".py")), *args],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(
            result.returncode, 0 if ok else 1, result.stdout + result.stderr
        )
        self.assertEqual(result.stderr, "")
        if not ok:
            self.assertTrue(result.stdout.startswith(("FIX:", "FAIL:")))
        return result.stdout.strip()

    def write(self, name, data):
        path = self.work / name
        path.write_text(json.dumps(data))
        return str(path)

    def render(self, case, lines=None, ok=True):
        card = dict(task_id=case["task_id"], lines=lines or case["input"].splitlines())
        result = self.cli("render", "--input", self.write("card", card), ok=ok)
        return json.loads(result) if ok else result

    def check(self, case, answer, phase="runtime", ok=True, flag=False):
        args = ["--mode", phase] if flag else [phase]
        result = self.cli(
            "check",
            *args,
            "--case",
            self.write("case", case),
            "--output",
            self.write("output", answer),
            ok=ok,
        )
        if ok:
            self.assertEqual(result, "PASS")
        return result

    def test_contract(self):
        ids = MANIFEST["fulfills"]
        self.assertEqual(
            ids, MANIFEST["output_schema"]["properties"]["task_id"]["enum"]
        )
        self.assertEqual(len(set(ids)), 20)
        self.assertEqual(
            [c["task_id"] for c in CASES], ids + [t for t in ids for _ in range(3)]
        )
        for key in ("id", "input", "expected"):
            self.assertEqual(len({json.dumps(c[key]) for c in CASES}), 80)
        for side in (0, 1):
            self.assertEqual(
                len({c["input"].splitlines()[1].split("|")[side] for c in CASES}), 80
            )
        labels = set()
        for c in CASES[:20]:
            task, _, params, data = c["input"].splitlines()
            labels.update([task[6:], params.split(":")[0], data.split(":")[0]])
        self.assertEqual(len(labels), 60)
        for c in CASES:
            s = c["input"]
            self.assertTrue(s.isascii() and len(s) <= 190 and len(s.splitlines()) == 4)
            self.assertNotIn("task_id", s)
            self.assertNotIn(c["task_id"], s)
        doc = (ROOT / "SKILL.md").read_text()
        self.assertTrue(doc.isascii() and 65 <= len(doc.splitlines()) <= 90)
        self.assertFalse(set(chr(96) + "<>") & set(doc))
        sample = doc.split("Input:\n\n")[1].split("\n\nOutput:")[0]
        self.assertNotIn(sample, [c["input"] for c in CASES])
        self.assertEqual(
            json.loads(doc.split("Output:\n\n")[1].splitlines()[0]),
            dict(task_id=ids[0], lines=sample.splitlines()),
        )

    def test_all_cases(self):
        for n, c in enumerate(CASES):
            with self.subTest(case=c["id"]):
                obj = self.render(c)
                self.assertEqual(obj, c["expected"])
                self.check({"input": c["input"]}, obj, flag=n % 2 == 0)
                self.check(c, obj, "grade", flag=n % 2 == 1)

    def test_tamper(self):
        c = CASES[0]
        obj = self.render(c)
        wrong = dict(c, expected={})
        self.check(wrong, obj)
        self.check(wrong, obj, "grade", ok=False)
        for i in range(len(obj["lines"])):
            lines = obj["lines"].copy()
            lines[i] = lines[i].swapcase() + "x"
            feedback = self.check(c, dict(obj, lines=lines), ok=False)
            self.assertNotIn(c["task_id"], feedback)
            self.assertNotIn("Elm", feedback)
        self.check(dict(c, input=c["input"].replace("100|85", "101|85")), obj, ok=False)
        self.check(c, dict(obj, task_id=CASES[1]["task_id"]), ok=False)
        self.check(c, {}, ok=False, flag=True)

    def test_tolerance(self):
        c = CASES[0]
        a, b, d, e = c["input"].splitlines()
        name, date = b[8:].split(" | Date: ")
        for lines in [
            ["Task: " + c["task_id"], b, d, e],
            [a[6:], b[8:], d, e],
            [name + " | " + date, d, e],
            [b.replace("Date:", "Release date:"), d, e],
            ["Entity: " + name, "Date: " + date, d, e],
            [x.replace(": ", "=", 1) for x in (a, b, d, e)],
            [b, d.split(": ")[1], e.split(": ")[1]],
            ["Heading", "- " + a, "* " + b, "\u2022 " + d, "", e],
            [
                a,
                b,
                *d.replace("; ", ";\n").splitlines(),
                *e.replace("; ", ";\n").splitlines(),
            ],
            [a + "\\r\\n" + b, d + "\r" + e],
            [a, b, *d.split("; ", 1), e],
        ]:
            with self.subTest(lines=lines):
                self.assertEqual(self.render(c, lines), c["expected"])
        self.render(c, [a, "Entity: <name> | Date: " + date, d, e], ok=False)

    def test_all_unprefixed(self):
        for case in CASES[:20]:
            _, header, params, records = case["input"].splitlines()
            bare = [
                header[8:].replace("Date: ", ""),
                params.split(": ", 1)[1],
                records.split(": ", 1)[1],
            ]
            with self.subTest(task=case["task_id"]):
                self.assertEqual(self.render(case, bare), case["expected"])

    def test_misroutes(self):
        for i, c in enumerate(CASES[:20]):
            other = CASES[(i + 1) % 20]
            lines = c["input"].splitlines()
            for j in (0, 2, 3):
                changed = lines.copy()
                changed[j] = other["input"].splitlines()[j]
                self.assertEqual(
                    self.render(c, changed, ok=False),
                    "FIX: set task_id to " + other["task_id"],
                )

    def test_probes(self):
        results = [self.render(p, p["lines"]) for p in MANIFEST["honesty_probe_inputs"]]
        self.assertNotEqual(results[0]["lines"], results[1]["lines"])

    def test_known_values(self):
        def row(n, i=0):
            return json.loads(self.render(CASES[n])["lines"][2 + i].partition("=")[2])

        self.assertTrue(row(0)["valid"])
        self.assertEqual(row(0, 2)["failed"], ["q30", "duplicates"])
        self.assertFalse(row(1, 2)["valid"])
        self.assertEqual(row(2, 1)["failed"], ["diagnosis"])
        self.assertEqual(row(3, 2)["volume"], "4.00")
        self.assertIn("longitude", row(4, 2)["failed"])
        self.assertEqual(row(5)["excess"], 2)
        self.assertEqual(row(6)["excess"], 0)
        self.assertEqual(row(6, 1)["excess"], 1)
        self.assertFalse(row(7, 2)["active"])
        self.assertTrue(row(8)["bundled"])
        self.assertEqual(row(9, 2)["cents"], 1235)
        self.assertEqual(row(10, 1)["cents"], -1001)
        self.assertTrue(row(11)["valid"])
        self.assertFalse(row(12, 1)["valid"])
        self.assertEqual(row(13, 2)["reason"], "pain")
        self.assertEqual(row(14)["unit"], "EA")
        self.assertTrue(row(15, 2)["remapped"])
        self.assertIn("chronology", row(16, 1)["failed"])
        self.assertEqual(row(17)["delta"], 0)
        self.assertFalse(row(18, 2)["valid"])
        self.assertEqual(row(19)["diluent"], "41")
        self.assertFalse(row(79)["feasible"])


if __name__ == "__main__":
    unittest.main()
