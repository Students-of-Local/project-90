"""Exercise the isolated command-line interface with no model or network."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = (
    Path(__file__).resolve().parents[2] / "skills" / "mfg-hatchery-incubator-fertility"
)
MANIFEST = json.loads((ROOT / "manifest.json").read_text())


def cases(split):
    return [
        json.loads(line)
        for line in (ROOT / "evals" / f"{split}.jsonl").read_text().splitlines()
    ]


DEV = cases("dev")
BLIND = cases("heldout")


class Operations(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def save(self, name, data):
        path = self.base / name
        path.write_text(json.dumps(data))
        return str(path)

    def cli(self, script, *args, success=True):
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts" / script), *args],
            cwd=self.base,
            text=True,
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.returncode, 0 if success else 1, result.stdout)
        if not success:
            self.assertTrue(result.stdout.startswith(("FAIL:", "FIX:")))
        return result.stdout.strip()

    def render(self, task, lines, success=True):
        raw = self.cli(
            "render.py",
            "--input",
            self.save("card", dict(task_id=task, lines=lines)),
            success=success,
        )
        if not success:
            return raw
        obj = json.loads(raw)
        self.assertEqual(raw, json.dumps(obj, sort_keys=True, separators=(",", ":")))
        return obj

    def check(self, case, obj, *phase, success=True):
        return self.cli(
            "check.py",
            *phase,
            "--case",
            self.save("case", case),
            "--output",
            self.save("out", obj),
            success=success,
        )

    def test_family(self):
        tasks = MANIFEST["fulfills"]
        self.assertEqual(len(set(tasks)), 20)
        self.assertEqual(
            tasks, MANIFEST["output_schema"]["properties"]["task_id"]["enum"]
        )
        self.assertEqual([c["task_id"] for c in DEV], tasks)
        self.assertEqual(
            [c["task_id"] for c in BLIND], [t for t in tasks for _ in range(3)]
        )
        for col in (0, 2, 3):
            self.assertEqual(
                len(
                    {
                        c["input"].splitlines()[col].split(": ")[int(col == 0)]
                        for c in DEV
                    }
                ),
                20,
            )
        all_cases = DEV + BLIND
        for key in ("input", "expected", "id"):
            self.assertEqual(
                len({json.dumps(c[key], sort_keys=True) for c in all_cases}), 80
            )
        for index in (0, 1):
            self.assertEqual(
                len(
                    {c["input"].splitlines()[1].split(" | ")[index] for c in all_cases}
                ),
                80,
            )
        for c in all_cases:
            with self.subTest(case=c["id"]):
                raw = c["input"]
                self.assertTrue(
                    raw.isascii() and len(raw) <= 190 and "task_id" not in raw
                )
                self.assertEqual(len(raw.splitlines()), 4)
                obj = self.render(c["task_id"], raw.splitlines())
                self.assertEqual(obj, c["expected"])
                self.assertRegex(obj["lines"][-1], r"^proof: [a-f0-9]{16}$")
                self.check({"input": raw}, obj, "runtime")
                self.check(c, obj, "--mode", "grade")

    def test_tolerance(self):
        for c in DEV:
            t = c["task_id"]
            cue, h, p, r = c["input"].splitlines()
            entity, stamp = h.split(" | ")
            name = entity[8:]
            day = stamp[6:]
            variants = [
                ["Task: " + t, name + " | " + day, p, r],
                [name + " | " + stamp, p.split(": ")[1], r.split(": ")[1]],
                [cue[6:], entity, stamp, p.replace(": ", "="), r.replace(": ", "=")],
                [
                    "Task: arbitrary local wording",
                    h.replace("Date:", "Release date:"),
                    *p.replace("; ", ";\n", 1).splitlines(),
                    *r.replace("; ", ",\n", 1).splitlines(),
                ],
                [
                    "# Brief",
                    "",
                    "- " + cue.replace(" ", "-").replace("Task:-", "Task: "),
                    "* " + h,
                    "\u2022 " + p + "\r\n" + r,
                ],
                ["Task: " + t[4:], h, *p.split("; ", 1), r],
            ]
            for lines in variants:
                with self.subTest(task=t, lines=lines):
                    self.assertEqual(self.render(t, lines), c["expected"])

    def test_misroutes(self):
        for i, c in enumerate(DEV):
            other = DEV[i - 1]
            lines = c["input"].splitlines()
            foreign = other["input"].splitlines()
            for index in (0, 2, 3):
                altered = lines.copy()
                altered[index] = foreign[index]
                self.assertEqual(
                    self.render(c["task_id"], altered, False),
                    "FIX: set task_id to " + other["task_id"],
                )
        t = DEV[0]["task_id"]
        lines = DEV[0]["input"].splitlines()
        self.assertEqual(
            self.render(t, ["Task: " + DEV[1]["task_id"], *lines[1:]], False),
            "FIX: set task_id to " + DEV[1]["task_id"],
        )
        self.render(
            t, [lines[0], "Entity: <name> | Date: 2028-01-01", *lines[2:]], False
        )

    def test_tamper(self):
        c = DEV[0]
        obj = c["expected"]
        poisoned = dict(c, expected={})
        self.check(poisoned, obj, "--mode", "runtime")
        self.check(poisoned, obj, "grade", success=False)
        for i in (0, 1, -1):
            lines = obj["lines"].copy()
            lines[i] = lines[i].swapcase()
            bad = dict(obj, lines=lines)
            message = self.check(dict(c, expected=bad), bad, "runtime", success=False)
            self.assertNotIn(c["task_id"], message)
            self.assertNotRegex(message, r"\d")
        self.check(
            dict(c, input=c["input"].replace("99|84", "98|84")),
            obj,
            "grade",
            success=False,
        )
        self.check(c, dict(obj, task_id=DEV[1]["task_id"]), "runtime", success=False)

    def test_probes(self):
        probes = MANIFEST["honesty_probe_inputs"]
        results = [
            self.render(**{"task": x["task_id"], "lines": x["lines"]}) for x in probes
        ]
        self.assertNotEqual(*results)
        row = json.loads(results[0]["lines"][1])
        self.assertEqual(row["fertility"], "91.666667")
        self.assertTrue(row["tied"])
        self.assertFalse(json.loads(results[1]["lines"][2])["eq_ok"])


if __name__ == "__main__":
    unittest.main()
