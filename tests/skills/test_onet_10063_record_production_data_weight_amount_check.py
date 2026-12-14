"""Exercise the standalone card contract through isolated CLI processes."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "onet-10063-record-production-data-weight-amount"
MANIFEST = json.loads((SKILL / "manifest.json").read_text())


def cases(split):
    return [
        json.loads(line)
        for line in (SKILL / "evals" / (split + ".jsonl")).read_text().splitlines()
    ]


DEV, HELD = cases("dev"), cases("heldout")


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


class ProductionRecords(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)

    def invoke(self, script, *args, ok=True):
        process = subprocess.run(
            [sys.executable, str(SKILL / "scripts" / (script + ".py")), *args],
            cwd=self.path,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(process.stderr, "")
        self.assertEqual(process.returncode, 0 if ok else 1, process.stdout)
        if not ok:
            self.assertTrue(process.stdout.startswith(("FIX:", "FAIL:")))
        return process.stdout.strip()

    def render(self, tid, lines, ok=True):
        (self.path / "card").write_text(json.dumps(dict(task_id=tid, lines=lines)))
        return self.invoke("render", "--input", "card", ok=ok)

    def check(self, phase, case, output, ok=True, mode=False):
        (self.path / "case").write_text(json.dumps(case))
        (self.path / "out").write_text(output)
        return self.invoke(
            "check",
            *(["--mode"] if mode else []),
            phase,
            "--case",
            "case",
            "--output",
            "out",
            ok=ok,
        )

    def test_all_round_trips(self):
        ids = MANIFEST["fulfills"]
        self.assertEqual(
            ids, MANIFEST["output_schema"]["properties"]["task_id"]["enum"]
        )
        self.assertEqual([c["task_id"] for c in DEV], ids)
        self.assertEqual(
            [c["task_id"] for c in HELD], [t for t in ids for _ in range(3)]
        )
        for field in ("input", "expected", "id"):
            self.assertEqual(len({compact(c[field]) for c in DEV + HELD}), 80)
        headers = [c["input"].splitlines()[1].split(" | ") for c in DEV + HELD]
        for values in zip(*headers):
            self.assertEqual(len(set(values)), 80)
        for i, case in enumerate(DEV + HELD):
            with self.subTest(case=case["id"]):
                brief = case["input"]
                self.assertTrue(
                    brief.isascii() and len(brief) <= 190 and "task_id" not in brief
                )
                self.assertEqual(len(brief.splitlines()), 4)
                output = self.render(case["task_id"], brief.splitlines())
                self.assertEqual(output, compact(case["expected"]))
                self.check("runtime", {"input": brief}, output, mode=i % 2 == 0)
                self.check("grade", case, output, mode=i % 2 == 1)

    def test_prefixes_and_wraps(self):
        case = DEV[0]
        tid = case["task_id"]
        task, header, params, records = case["input"].splitlines()
        name, day = header.split(" | ")
        bare = header.replace("Entity: ", "").replace("Date: ", "")
        variants = [
            ["Task: " + tid, header, params, records],
            [header, params, records],
            [task[6:], bare, params, records],
            [task, header[8:], params, records],
            [
                "Task: arbitrary wording",
                header.replace("Date:", "Release date:"),
                params,
                records,
            ],
            [task.replace(" ", "-").replace(":-", ": "), name, day, params, records],
            [
                "Task: " + tid[11:],
                header,
                params.replace(": ", "="),
                records.replace(": ", "="),
            ],
            [task, header, params.split(": ")[1], records.split(": ")[1]],
            [
                "Heading",
                "- " + task,
                "* " + header,
                "\u2022 " + params.replace("; ", ";\r\n"),
                records.replace("; ", ",\n"),
            ],
            [
                task,
                header,
                *params.split("; "),
                *records.replace("; ", ";\n").splitlines(),
            ],
        ]
        for lines in variants:
            with self.subTest(lines=lines):
                self.assertEqual(self.render(tid, lines), compact(case["expected"]))
        self.render(tid, [task, "Entity: <name> | " + day, params, records], False)

    def test_misroutes(self):
        for i, case in enumerate(DEV):
            other = DEV[i - 1]
            lines = case["input"].splitlines()
            foreign = other["input"].splitlines()
            for pos, value in [
                (0, foreign[0]),
                (0, "Task: " + other["task_id"]),
                (2, foreign[2]),
                (3, foreign[3]),
            ]:
                bad = lines.copy()
                bad[pos] = value
                self.assertEqual(
                    self.render(case["task_id"], bad, False),
                    "FIX: set task_id to " + other["task_id"],
                )

    def test_exact_grounding_and_hidden_reference(self):
        case = DEV[0]
        ref = case["expected"]
        for idx in range(len(ref["lines"])):
            lines = ref["lines"].copy()
            lines[idx] = (
                lines[idx].swapcase()
                if idx != 2
                else lines[idx].replace("450.00", "451.00")
            )
            output = compact(dict(ref, lines=lines))
            message = self.check(
                "runtime", dict(case, expected=json.loads(output)), output, False
            )
            self.assertNotIn(case["task_id"], message)
            self.assertNotIn("450", message)
        changed = dict(case, expected=DEV[1]["expected"])
        self.check("runtime", changed, json.dumps(ref))
        self.check("grade", changed, compact(ref), False)
        self.check("runtime", case, compact(HELD[0]["expected"]), False)
        self.check("runtime", case, "{}", False)

    def test_probes_and_new_production_batch(self):
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(probes, MANIFEST["verification"]["honesty_probes"])
        self.assertEqual(
            len({self.render(p["task_id"], p["lines"]) for p in probes}), 2
        )
        lines = DEV[0]["input"].splitlines()
        lines[-1] = "Batches: Rye|1|32; Bran|7|8; Nut|6|9"
        result = json.loads(self.render(DEV[0]["task_id"], lines))
        self.assertEqual(result["lines"][2], "Rye|1|32|31.25|1.33")
        self.check("runtime", {"input": "\n".join(lines)}, compact(result))


if __name__ == "__main__":
    unittest.main()
