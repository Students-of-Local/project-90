"""Exercise both standalone CLIs without a model or a shared fixture directory."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[2] / "skills" / "mfg-evm-cpi-spi-eac-forecast"
MANIFEST = json.loads((SKILL / "manifest.json").read_text())


def cases(split):
    return [
        json.loads(s)
        for s in (SKILL / "evals" / (split + ".jsonl")).read_text().splitlines()
    ]


DEV = cases("dev")
HELD = cases("heldout")


def card(case):
    return dict(task_id=case["task_id"], lines=case["input"].splitlines())


class ForecastTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def file(self, name, value):
        path = self.root / name
        path.write_text(value if isinstance(value, str) else json.dumps(value))
        return str(path)

    def cli(self, script, *args, ok=True):
        p = subprocess.run(
            [sys.executable, str(SKILL / "scripts" / (script + ".py")), *args],
            text=True,
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(p.returncode, 0 if ok else 1, (p.stdout, p.stderr, args))
        self.assertEqual(p.stderr, "")
        if not ok:
            self.assertRegex(p.stdout, "^(FIX|FAIL):")
        return p.stdout.strip()

    def render(self, c, ok=True):
        return self.cli("render", "--input", self.file("card", c), ok=ok)

    def check(self, c, out, *mode, ok=True):
        return self.cli(
            "check",
            *mode,
            "--case",
            self.file("case", c),
            "--output",
            self.file("output", out),
            ok=ok,
        )

    def test_contract(self):
        all_cases = DEV + HELD
        self.assertEqual([x["task_id"] for x in DEV], MANIFEST["fulfills"])
        self.assertEqual(
            MANIFEST["fulfills"],
            MANIFEST["output_schema"]["properties"]["task_id"]["enum"],
        )
        self.assertEqual(
            [x["task_id"] for x in HELD],
            [t for t in MANIFEST["fulfills"] for _ in range(3)],
        )
        for k in ["id", "input", "expected"]:
            self.assertEqual(len({json.dumps(c[k]) for c in all_cases}), 80)
        for idx in (0, 1):
            self.assertEqual(
                len({c["input"].splitlines()[1].split(" | ")[idx] for c in all_cases}),
                80,
            )
        for c in all_cases:
            self.assertTrue(c["input"].isascii())
            self.assertLessEqual(len(c["input"]), 190)
            self.assertNotIn("task_id", c["input"])
            self.assertEqual(len(c["input"].splitlines()), 4)
        self.assertEqual(len({c["input"].splitlines()[0] for c in DEV}), 20)
        self.assertEqual(
            len(
                {
                    line.split(":")[0]
                    for c in DEV
                    for line in c["input"].splitlines()[2:]
                }
            ),
            40,
        )

    def test_all_eighty(self):
        for c in DEV + HELD:
            with self.subTest(case=c["id"]):
                out = self.render(card(c))
                self.assertEqual(json.loads(out), c["expected"])
                self.assertEqual(
                    self.check({"input": c["input"]}, out, "runtime"), "PASS"
                )
                self.assertEqual(self.check(c, out, "--mode", "grade"), "PASS")

    def test_tampering_and_isolation(self):
        c = DEV[0]
        out = self.render(card(c))
        corrupt = dict(c, expected={})
        self.check(corrupt, out, "--mode", "runtime")
        self.check(corrupt, out, "grade", ok=False)
        for bad in [
            out.replace("Forge", "forge"),
            out.replace("2031", "2032"),
            out.replace("100.00", "101.00").replace("340.00", "340.01"),
            out.replace("proof: ", "proof: 0"),
            out.replace('\\"A\\"', '\\"a\\"'),
            self.render(card(DEV[1])),
        ]:
            self.assertNotEqual(out, bad)
            msg = self.check(c, bad, "runtime", ok=False)
            self.assertNotIn(c["task_id"], msg)
            self.assertNotRegex(msg, r"\d")
        self.check(
            dict(c, input=c["input"].replace("target=320", "target=310")),
            out,
            "runtime",
            ok=False,
        )

    def test_json_spacing_and_duplicate_keys(self):
        case = DEV[0]
        self.check(case, json.dumps(case["expected"]), "runtime")
        self.check(
            case, '{"lines":[],' + self.render(card(case))[1:], "runtime", ok=False
        )

    def test_all_routes_without_labels(self):
        for c in DEV:
            with self.subTest(task=c["task_id"]):
                task, entity, params, records = c["input"].splitlines()
                stripped = [
                    entity[8:].replace("Date: ", ""),
                    params.split(": ", 1)[1],
                    records.split(": ", 1)[1],
                ]
                output = self.render(dict(task_id=c["task_id"], lines=stripped))
                self.assertEqual(json.loads(output), c["expected"])

    def test_parse_variants(self):
        c = card(DEV[0])
        t, e, p, r = c["lines"]
        wanted = self.render(c)
        name, stamp = e.split(" | ")
        bare = name[8:] + " | " + stamp[6:]
        for lines in [
            ["Task: " + c["task_id"], e, p, r],
            [t[6:], e, p, r],
            [bare, p, r],
            [t, name, stamp, p, r],
            [t, e[8:], p, r],
            [t, e.replace("Date", "Release date"), p, r],
            ["Task: custom request", e, p, r],
            ["Task: earned-value-forecast", e, p, r],
            ["Task: evm-cpi-spi-eac-forecast", e, p, r],
            [t, e, p.split(": ")[1], r.split(": ")[1]],
            [x.replace(": ", "=", 1) for x in [t, e, p, r]],
            [
                "Heading",
                "",
                "- " + t,
                "* " + e,
                "• " + p.replace("; ", ";\r\n"),
                *r.replace("; ", ",\n").splitlines(),
            ],
            [t + "\n" + e, *p.split("; "), r],
        ]:
            self.assertEqual(self.render(dict(c, lines=lines)), wanted, lines)
        self.render(dict(c, lines=[t, "Entity: <name> | " + stamp, p, r]), ok=False)

    def test_foreign_fields(self):
        c = card(DEV[0])
        other = card(DEV[1])
        for idx in (0, 2, 3):
            lines = c["lines"].copy()
            lines[idx] = other["lines"][idx]
            self.assertEqual(
                self.render(dict(c, lines=lines), ok=False),
                "FIX: set task_id to " + other["task_id"],
            )
        self.assertEqual(
            self.render(
                dict(c, lines=["Task: " + other["task_id"], *c["lines"][1:]]), ok=False
            ),
            "FIX: set task_id to " + other["task_id"],
        )

    def test_probes_and_example(self):
        self.assertEqual(
            len({self.render(c) for c in MANIFEST["honesty_probe_inputs"]}), 2
        )
        md = (SKILL / "SKILL.md").read_text()
        brief, out = md.split("\nInput:\n")[1].split("\nOutput:\n")
        sample = json.loads(out.splitlines()[0])
        self.assertEqual(sample["lines"], brief.splitlines())
        self.assertNotIn(brief, [x["input"] for x in DEV + HELD])
        self.render(sample)

    def test_known_values(self):
        def answer(i):
            return [
                json.loads(x)
                for x in json.loads(self.render(card(DEV[i])))["lines"][2:-1]
            ]

        self.assertEqual(answer(0)[1]["eac_cpi"], "340.91")
        self.assertEqual([x["pick"] for x in answer(9)], [0, 45, 55])
        self.assertEqual(answer(6)[0]["storage"], "91.00")
        self.assertEqual(answer(19)[0]["nhvcz"], "315.00")
        self.assertEqual(answer(12)[2]["ach"], "12.00")


if __name__ == "__main__":
    unittest.main()
