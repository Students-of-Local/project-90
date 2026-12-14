"""Exercise the standalone FHIR scripts without importing any candidate code."""

import json
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "med-fhir-auditevent-balp-atna-lint"
)
MANIFEST = json.loads((ROOT / "manifest.json").read_text())
IDS = MANIFEST["fulfills"]


def load(split):
    return [
        json.loads(x)
        for x in (ROOT / "evals" / (split + ".jsonl")).read_text().splitlines()
    ]


DEV = load("dev")
HELD = load("heldout")


class FhirCardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def write(self, name, value):
        path = self.dir / name
        path.write_text(json.dumps(value))
        return path

    def cli(self, script, args, ok=True):
        result = subprocess.run(
            [sys.executable, ROOT / "scripts" / (script + ".py"), *args],
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.returncode, 0 if ok else 1, result.stdout)
        if not ok:
            self.assertTrue(result.stdout.startswith("FIX: "), result.stdout)
        return result.stdout.strip()

    def render(self, task, lines, ok=True):
        raw = self.cli(
            "render",
            ["--input", self.write("card", dict(task_id=task, lines=lines))],
            ok,
        )
        if not ok:
            return raw
        obj = json.loads(raw)
        self.assertEqual(raw, json.dumps(obj, sort_keys=True, separators=(",", ":")))
        return obj

    def check(self, case, answer, phase, ok=True):
        msg = self.cli(
            "check",
            [
                *phase,
                "--case",
                self.write("case", case),
                "--output",
                self.write("output", answer),
            ],
            ok,
        )
        if not ok:
            self.assertNotIn(case.get("task_id", "med-fhir"), msg)
            self.assertFalse(any(c.isdigit() for c in msg))

    def test_contract(self):
        self.assertEqual(len(set(IDS)), 20)
        self.assertEqual(
            IDS, MANIFEST["output_schema"]["properties"]["task_id"]["enum"]
        )
        self.assertTrue(MANIFEST["bare_prompt"])
        for cases, count in [(DEV, 1), (HELD, 3)]:
            self.assertEqual(
                Counter(c["task_id"] for c in cases), Counter({t: count for t in IDS})
            )
        for key in ("id", "input", "expected"):
            self.assertEqual(
                len({json.dumps(c[key], sort_keys=True) for c in DEV + HELD}), 80
            )
        for c in DEV + HELD:
            s = c["input"]
            self.assertTrue(s.isascii() and len(s) <= 190 and s.startswith("Task: "))
            self.assertNotIn("task_id", s)
            self.assertNotIn("med-fhir", s)
            self.assertEqual(len(s.splitlines()), 4)
        for i in (0, 1):
            self.assertEqual(
                len({c["input"].splitlines()[1].split(" | ")[i] for c in DEV + HELD}),
                80,
            )
        self.assertEqual(
            len({x.split(":")[0] for c in DEV for x in c["input"].splitlines()[2:]}), 40
        )
        self.assertEqual(len({c["input"].splitlines()[0] for c in DEV}), 20)
        md = (ROOT / "SKILL.md").read_text()
        self.assertTrue(md.isascii() and 65 <= len(md.splitlines()) <= 90)
        self.assertFalse(set("`<>") & set(md))
        sample = md.split("Input:\n\n")[1].split("\n\nOutput:")[0]
        self.assertNotIn(sample, [c["input"] for c in DEV + HELD])
        self.assertEqual(
            json.loads(md.split("Output:\n\n")[1].splitlines()[0]),
            dict(task_id=IDS[0], lines=sample.splitlines()),
        )

    def test_distinct_heldout_findings(self):
        for task in IDS:
            findings = {c["expected"]["lines"][3] for c in HELD if c["task_id"] == task}
            self.assertEqual(len(findings), 3, task)

    def test_all_eighty(self):
        for c in DEV + HELD:
            with self.subTest(case=c["id"]):
                answer = self.render(c["task_id"], c["input"].splitlines())
                self.assertEqual(answer, c["expected"])
                self.assertRegex(answer["lines"][-1], r"^proof: [a-f0-9]{16}$")
                self.check({"input": c["input"]}, answer, ["runtime"])
                self.check(c, answer, ["--mode", "grade"])

    def test_tampering(self):
        c = DEV[0]
        for i in range(5):
            obj = json.loads(json.dumps(c["expected"]))
            obj["lines"][i] = obj["lines"][i].swapcase()
            self.check(c, obj, ["--mode", "runtime"], False)
        poisoned = dict(c, expected=DEV[1]["expected"])
        self.check(poisoned, c["expected"], ["runtime"])
        self.check(poisoned, c["expected"], ["grade"], False)
        self.check(
            dict(c, input=c["input"].replace("host", "node")),
            c["expected"],
            ["runtime"],
            False,
        )

    def test_routes(self):
        for i, c in enumerate(DEV):
            task = c["task_id"]
            cue, h, p, d = c["input"].splitlines()
            raw = [
                h.split(": ", 1)[1].replace("Date: ", ""),
                p.split(": ", 1)[1],
                d.split(": ", 1)[1],
            ]
            self.assertEqual(self.render(task, raw), c["expected"])
            for marker in [cue, "Task: " + task, p, d]:
                self.assertEqual(
                    self.render(IDS[(i + 1) % 20], [marker, *raw], False),
                    "FIX: set task_id to " + task,
                )

    def test_tolerance(self):
        c = DEV[0]
        t, h, p, d = c["input"].splitlines()
        for lines in [
            ["Task: " + IDS[0], h, p, d],
            [t[6:], h[8:], p, d],
            [h.replace("Date:", "Release date:"), p, d],
            [*h.split(" | "), p, d],
            [
                "Heading",
                "- " + h,
                "* " + p.replace(": ", "=", 1),
                "\u2022 " + d.replace(": ", "=", 1),
            ],
            ["", h, *p.replace("; ", ";\n").splitlines(), d.replace("; ", ";\r\n")],
            [h, p.replace("; ", ",\n"), d],
        ]:
            self.assertEqual(self.render(IDS[0], lines), c["expected"])
        self.render(IDS[0], [h.replace("Lab", "<name>"), p, d], False)

    def test_probes(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len({p["task_id"] for p in probes}), 2)
        self.assertEqual(
            len(
                {
                    self.render(**{"task": p["task_id"], "lines": p["lines"]})["lines"][
                        3
                    ]
                    for p in probes
                }
            ),
            2,
        )

    def test_domain_boundaries(self):
        def result(index, old, new):
            c = DEV[index]
            lines = c["input"].replace(old, new).splitlines()
            return json.loads(self.render(c["task_id"], lines)["lines"][3][8:])

        self.assertEqual(result(4, "paid=90", "paid=89.985")["delta"], "0.01")
        self.assertFalse(result(13, "YWJj", "YWJk")["form"]["match"])
        self.assertEqual(result(14, "YWJj", "YWJj")["content"]["size"], 3)
        self.assertEqual(
            result(17, "Encounter|P", "Encounter|O")["paths"]["O"], "cycle"
        )
        self.assertIsNone(result(19, "|8|2", "|8|8")["groups"]["C"]["ratio"])
