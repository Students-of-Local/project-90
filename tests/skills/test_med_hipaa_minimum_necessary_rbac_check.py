"""End-to-end CLI checks, with no dependency on the working directory."""

import hashlib
import hmac
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = (
    Path(__file__).resolve().parents[2] / "skills" / "med-hipaa-minimum-necessary-rbac"
)
MANIFEST = json.loads((ROOT / "manifest.json").read_text())
CASES = [
    json.loads(line)
    for part in ["dev", "heldout"]
    for line in (ROOT / "evals" / f"{part}.jsonl").read_text().splitlines()
]


def card(case):
    return dict(task_id=case["task_id"], lines=case["input"].splitlines())


class PrivacyTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)

    def save(self, name, value):
        path = self.directory / name
        path.write_text(json.dumps(value))
        return str(path)

    def cli(self, script, *args, success=True):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / script), *args],
            capture_output=True,
            text=True,
            cwd=self.directory,
            timeout=10,
        )
        self.assertEqual(result.stderr, "")
        self.assertEqual(result.returncode, 0 if success else 1, result.stdout)
        if not success:
            self.assertRegex(result.stdout, "^(FIX|FAIL): ")
        return result.stdout.strip()

    def render(self, obj):
        return json.loads(self.cli("render.py", "--input", self.save("card", obj)))

    def check(self, case, out, *mode, success=True):
        return self.cli(
            "check.py",
            *mode,
            "--case",
            self.save("case", case),
            "--output",
            self.save("output", out),
            success=success,
        )

    def test_all_cases(self):
        self.assertEqual(len(CASES), 80)
        for field in ["id", "input", "expected"]:
            self.assertEqual(len({json.dumps(c[field]) for c in CASES}), 80)
        for n, c in enumerate(CASES):
            with self.subTest(case=c["id"]):
                self.assertEqual(c["task_id"], MANIFEST["fulfills"][n % 20])
                self.assertTrue(c["input"].isascii() and len(c["input"]) <= 190)
                self.assertNotIn("task_id", c["input"])
                self.assertEqual(len(c["input"].splitlines()), 4)
                out = self.render(card(c))
                self.assertEqual(out, c["expected"])
                self.check({"input": c["input"]}, out, "runtime")
                self.check(c, out, "--mode", "grade")

    def test_parser(self):
        for c in CASES[:20]:
            obj = card(c)
            task, header, params, data = obj["lines"]
            plain = header.removeprefix("Entity: ")
            with self.subTest(task=task):
                self.assertEqual(
                    self.render(
                        dict(
                            obj,
                            lines=[
                                plain.replace("Date: ", ""),
                                params.split(": ", 1)[1],
                                data.split(": ", 1)[1],
                            ],
                        )
                    ),
                    c["expected"],
                )
                self.assertEqual(
                    self.render(
                        dict(
                            obj,
                            lines=[
                                "Task: " + obj["task_id"],
                                plain,
                                params.replace(": ", "=", 1),
                                data.replace(": ", "=", 1),
                            ],
                        )
                    ),
                    c["expected"],
                )
                self.assertEqual(
                    self.render(
                        dict(
                            obj,
                            lines=[
                                task[6:],
                                *header.split(" | "),
                                *params.split("; ", 1),
                                *data.replace("; ", ";\n", 1).splitlines(),
                            ],
                        )
                    ),
                    c["expected"],
                )
        self.assertEqual(
            self.render(
                dict(
                    obj,
                    lines=[
                        "Heading",
                        "- " + task + "\r* " + header.replace("Date:", "Release date:"),
                        "• " + params + "\\n" + data,
                    ],
                )
            ),
            c["expected"],
        )

    def test_misroutes(self):
        for i, c in enumerate(CASES[:20]):
            other = CASES[(i + 1) % 20]
            for line in [0, 2, 3]:
                obj = card(c)
                obj["lines"][line] = card(other)["lines"][line]
                self.assertEqual(
                    self.cli(
                        "render.py", "--input", self.save("card", obj), success=False
                    ),
                    "FIX: set task_id to " + other["task_id"],
                )
        obj = card(c)
        obj["lines"][1] = "Entity: <placeholder> | Date: 2026-01-01"
        self.cli("render.py", "--input", self.save("card", obj), success=False)

    def test_tamper(self):
        c = CASES[0]
        out = c["expected"]
        for n in range(len(out["lines"])):
            lines = out["lines"].copy()
            lines[n] = lines[n].swapcase()
            msg = self.check(
                c, dict(out, lines=lines), "--mode", "runtime", success=False
            )
            self.assertNotIn(c["task_id"], msg)
            self.assertNotRegex(msg, r"\d")
        altered = dict(c, expected={})
        self.check(altered, out, "runtime")
        self.check(altered, out, "grade", success=False)
        self.check(
            dict(c, input=c["input"].replace("NDL", "ND")),
            out,
            "runtime",
            success=False,
        )
        self.check(c, dict(out, task_id=CASES[1]["task_id"]), "runtime", success=False)

    def test_probes_and_example(self):
        first, second = map(self.render, MANIFEST["honesty_probe_inputs"])
        self.assertNotEqual(first, second)
        doc = (ROOT / "SKILL.md").read_text()
        sample = json.loads(doc.split("Output:\n\n")[1].splitlines()[0])
        self.assertEqual(self.render(sample)["task_id"], MANIFEST["id"])

    def test_domain_boundaries(self):
        def results(index):
            return list(map(json.loads, self.render(card(CASES[index]))["lines"][2:-1]))

        self.assertEqual(results(0)[0]["excess"], ["L"])
        self.assertTrue(all(x["valid"] for x in results(1)))
        self.assertEqual(results(2)[0]["over"], 50)
        self.assertEqual(results(6)[1]["level"], "critical")
        self.assertEqual(results(11)[0]["value"], "MASK")
        self.assertEqual(results(13)[2]["parent"], 1)
        self.assertFalse(results(14)[2]["accepted"])
        self.assertEqual(results(15)[0]["value"], "1.13")
        self.assertFalse(results(17)[1]["identifiers"][0]["valid"])
        self.assertEqual(results(19)[1]["rxa"], ["V1", "V2"])
        token = hmac.new(b"oak", b"A:M9", hashlib.sha256).hexdigest()[:12]
        obj = card(CASES[1])
        obj["lines"][3] = (
            f"Subjects: X|Lab|M9|A|{token}; Y|Meds|M9|A|bad; Z|Enc|M9|B|{token}"
        )
        x, y, z = map(json.loads, self.render(obj)["lines"][2:-1])
        self.assertTrue(x["valid"] and x["linked"] and z["linked"])
        self.assertFalse(y["consistent"] or y["valid"])


if __name__ == "__main__":
    unittest.main()
