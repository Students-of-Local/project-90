"""Unit tests for ops-fit-backpack-baseweight-oz (3 fitness/sports JSON+CSV standards)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import random
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "ops-fit-backpack-baseweight-oz"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("gear3_render", SKILL_DIR / "scripts" / "render.py")
CHECK = _load("gear3_check", SKILL_DIR / "scripts" / "check.py")


class TestGear3Check(unittest.TestCase):
    def _roundtrip(self, tid: str, rk: str, pl: dict) -> dict:
        raw = json.dumps({rk: pl}, separators=(",", ":"))
        env = json.dumps({"handler": tid, "input": {rk: pl}}, separators=(",", ":"))
        out_s = RENDER.render(env)
        self.assertEqual(CHECK.check_runtime(raw, out_s), [], f"{tid}: {pl}")
        return json.loads(out_s)

    def test_all_eval_cases_and_negative_mutations(self) -> None:
        for split in ("dev", "heldout"):
            rows = [
                json.loads(line)
                for line in (SKILL_DIR / "evals" / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual(len(rows), 15)
            for row in rows:
                env = json.dumps({"handler": row["task_id"], "input": json.loads(row["input"])}, separators=(",", ":"))
                out_s = RENDER.render(env)
                self.assertEqual(CHECK.check_runtime(row["input"], out_s), [], row["id"])
                self.assertEqual(CHECK.check_grade(row, out_s), [], row["id"])
                bad = json.loads(out_s)
                bad["status"] = "corrupted"
                bad_s = json.dumps(bad, separators=(",", ":"))
                self.assertTrue(CHECK.check_runtime(row["input"], bad_s), row["id"])
                self.assertTrue(CHECK.check_grade(row, bad_s), row["id"])

    def test_csv_quoted_newlines_and_strict_rejections(self) -> None:
        # Quoted LF and CRLF preserved identically across JSON and CSV
        out_lf = self._roundtrip("ops-fit-backpack-baseweight-oz", "pack", {"items_csv": 'id,grams,group\n"a\nb",100,pack\n"c\r\nd",200,worn\n'})
        self.assertEqual(out_lf["status"], "valid")
        self.assertTrue(out_lf["conserved"])
        self.assertEqual(out_lf["total"]["grams"], 300)

        # Unquoted stray quote and unquoted bare CR rejected identically
        for bad_csv in ['id,grams,group\na"b,100,pack\n', "id,grams,group\ra,100,pack\r", "id,grams,group\n"]:
            out_b = self._roundtrip("ops-fit-backpack-baseweight-oz", "pack", {"items_csv": bad_csv})
            self.assertEqual(out_b["status"], "invalid")

        # Unrounded shoe threshold boundary: 599.9999999 rounds to 600.0 but does NOT retire!
        out_s = self._roundtrip(
            "ops-fit-strava-shoe-mileage-log",
            "shoes",
            {"shoes": [{"id": "s1", "threshold_km": 600}], "activities": [{"id": "a1", "shoe_id": "s1", "km": 599.9999999}]},
        )
        self.assertEqual(out_s["shoes"][0]["km"], 600.0)
        self.assertFalse(out_s["shoes"][0]["retire"])
        self.assertIsNone(out_s["shoes"][0]["crossed_on"])

        # Subnormal float precision regressions: [5e-7, 5e-324] must round up to 0.000001 (above exact tie 5e-7)
        out_sub_shoes = self._roundtrip(
            "ops-fit-strava-shoe-mileage-log",
            "shoes",
            {
                "shoes": [{"id": "s1", "threshold_km": 600}],
                "activities": [
                    {"id": "a1", "shoe_id": "s1", "km": 5e-7},
                    {"id": "a2", "shoe_id": "s1", "km": 5e-324},
                ],
            },
        )
        self.assertEqual(out_sub_shoes["shoes"][0]["km"], 0.000001)
        self.assertEqual(out_sub_shoes["total_km"], 0.000001)
        out_sub_shots = self._roundtrip(
            "ops-fit-soccer-xg-shot-rollup",
            "shots",
            {
                "teams": ["Alpha", "Beta"],
                "shots": [
                    {"id": "x1", "team": "Alpha", "xg": 5e-7, "on_target": False, "goal": False},
                    {"id": "x2", "team": "Alpha", "xg": 5e-324, "on_target": False, "goal": False},
                ],
            },
        )
        self.assertEqual(out_sub_shots["teams"][0]["xg"], 0.000001)
        self.assertEqual(out_sub_shots["match"]["xg"], 0.000001)

        # Mixed invalid table pairs agree between render and check
        for pl in [
            {"shoes_csv": "bad\nx,y\n", "activities": [{"wrong": 1}]},
            {"shoes": [{"wrong": 1}], "activities_csv": "bad\n"},
            {"shoes": "bad", "activities": [{"wrong": 1}]},
            {"shoes": [{"id": "s1", "threshold_km": 650}], "shoes_csv": "id,threshold_km\ns1,650\n", "activities": []},
        ]:
            out_m = self._roundtrip("ops-fit-strava-shoe-mileage-log", "shoes", pl)
            self.assertEqual(out_m["status"], "invalid")

    def test_randomized_parity_sweep(self) -> None:
        rng = random.Random(3030)
        for i in range(200):
            # Pack
            items = [{"id": f"i{j}", "grams": rng.randint(0, 50000), "group": rng.choice(["pack", "worn", "consumable"])} for j in range(1, rng.randint(2, 6))]
            o1 = self._roundtrip("ops-fit-backpack-baseweight-oz", "pack", {"items": items})
            self.assertTrue(o1["conserved"])
            # Shots
            tms = ["Alpha", "Beta"]
            shs = []
            for j in range(rng.randint(0, 6)):
                ot = bool(rng.randint(0, 1))
                gl = ot and bool(rng.randint(0, 1))
                shs.append({"id": f"s{j}", "team": rng.choice(tms), "xg": round(rng.random(), 6), "on_target": ot, "goal": gl})
            o2 = self._roundtrip("ops-fit-soccer-xg-shot-rollup", "shots", {"teams": tms, "shots": shs})
            self.assertTrue(o2["conserved"])
            # Shoes
            shoes = [{"id": f"sh{j}", "threshold_km": rng.randint(600, 800)} for j in range(1, 3)]
            acts = [{"id": f"a{j}", "shoe_id": rng.choice(["sh1", "sh2"]), "km": round(rng.uniform(0, 400), 6)} for j in range(rng.randint(0, 6))]
            o3 = self._roundtrip("ops-fit-strava-shoe-mileage-log", "shoes", {"shoes": shoes, "activities": acts})
            self.assertEqual(o3["status"], "valid")


if __name__ == "__main__":
    unittest.main()
