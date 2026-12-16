"""Unit tests for ops-fit-track-relay-leg-order (3 sports/league JSON+CSV standards)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import random
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "ops-fit-track-relay-leg-order"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("league3_render", SKILL_DIR / "scripts" / "render.py")
CHECK = _load("league3_check", SKILL_DIR / "scripts" / "check.py")


class TestLeague3Check(unittest.TestCase):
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

    def test_invariants_csv_edges_and_mixed_invalid_tables(self) -> None:
        # 1. Relay tie count + quoted LF/CRLF runner ID preserved across JSON and CSV
        out_r = self._roundtrip(
            "ops-fit-track-relay-leg-order",
            "relay",
            {
                "distance_m": 100,
                "runners_csv": 'id,block_ms,flying_ms\n"A\n1",11000,10000\n"B\r\n2",11000,10000\nC3,11000,10000\nD4,11000,10000\n',
                "exchanges_csv": "out_id,in_id,delta_ms\n",
            },
        )
        self.assertEqual(out_r["status"], "valid")
        self.assertEqual(out_r["tied_orders"], 24)
        self.assertIn('"A\n1"', out_r["legs_csv"])
        self.assertIn('"B\r\n2"', out_r["legs_csv"])

        # 2. Signed negative floor handicap (-11 * 8000 // 10000 == -9, NOT -8!)
        out_b = self._roundtrip(
            "ops-fit-bowling-handicap-series",
            "bowl",
            {
                "basis": 180, "pct_bp": 8000,
                "players": [
                    {"id": "P1", "team": "A", "average": 191, "games": [200, 200, 200]},
                    {"id": "P2", "team": "B", "average": 180, "games": [191, 191, 191]},
                ],
            },
        )
        self.assertEqual(out_b["players"][0]["handicap"], -9)
        self.assertEqual(out_b["teams"][0]["half_points"], 4)
        self.assertEqual(out_b["teams"][1]["half_points"], 4)

        # 3. Roster flags all same-team duplicate jerseys even when another check failed
        out_rs = self._roundtrip(
            "team-roster-eligibility",
            "roster",
            {
                "divisions": [{"id": "U12", "born_from": "2014-01-01", "born_through": "2015-12-31"}],
                "players": [
                    {"id": "P1", "team": "Red", "division": "U12", "birth": "2013-01-01", "waiver": False, "jersey": 8},
                    {"id": "P2", "team": "Red", "division": "U12", "birth": "2014-05-01", "waiver": True, "jersey": 8},
                    {"id": "P3", "team": "Blue", "division": "U12", "birth": "2014-05-01", "waiver": True, "jersey": 8},
                ],
            },
        )
        self.assertEqual(out_rs["jersey_flags"], ["P1", "P2"])
        self.assertEqual(out_rs["eligible"], ["P3"])
        self.assertFalse(out_rs["pass_all"])

        # 4. Strict CSV rejections (unquoted stray quote, bare CR) and mixed invalid table pairs
        for bad_csv in ['id,team,average,game1,game2,game3\na"b,Red,180,180,180,180\n', "id,team,average,game1,game2,game3\rA,Red,180,180,180,180\r"]:
            ob = self._roundtrip("ops-fit-bowling-handicap-series", "bowl", {"basis": 200, "pct_bp": 8000, "players_csv": bad_csv})
            self.assertEqual(ob["status"], "invalid")
        for pl in [
            {"distance_m": 100, "runners_csv": "bad\n", "exchanges": [{"wrong": 1}]},
            {"distance_m": 100, "runners": [{"wrong": 1}], "exchanges_csv": "bad\n"},
            {"distance_m": 100, "runners": "bad", "exchanges": [{"wrong": 1}]},
        ]:
            self.assertEqual(self._roundtrip("ops-fit-track-relay-leg-order", "relay", pl)["status"], "invalid")
        for pl in [
            {"divisions_csv": "bad\n", "players": [{"wrong": 1}]},
            {"divisions": [{"wrong": 1}], "players_csv": "bad\n"},
            {"divisions": "bad", "players": [{"wrong": 1}]},
        ]:
            self.assertEqual(self._roundtrip("team-roster-eligibility", "roster", pl)["status"], "invalid")

    def test_randomized_parity_sweep(self) -> None:
        rng = random.Random(20261216)
        for _ in range(120):
            runners = [{"id": f"R{i}", "block_ms": rng.randint(10000, 12000), "flying_ms": rng.randint(9500, 11500)} for i in range(4)]
            exs = [{"out_id": "R0", "in_id": "R1", "delta_ms": rng.randint(-100, 300)}, {"out_id": "R2", "in_id": "R3", "delta_ms": rng.randint(-100, 300)}]
            o1 = self._roundtrip("ops-fit-track-relay-leg-order", "relay", {"distance_m": rng.choice([100, 400]), "runners": runners, "exchanges": exs})
            self.assertEqual(o1["status"], "valid")
            # Bowl
            pls = []
            for t in ("Alpha", "Beta"):
                for j in range(2):
                    pls.append({"id": f"{t}_{j}", "team": t, "average": rng.randint(120, 240), "games": [rng.randint(100, 300) for _ in range(3)]})
            o2 = self._roundtrip("ops-fit-bowling-handicap-series", "bowl", {"basis": rng.randint(180, 230), "pct_bp": rng.randint(0, 10000), "players": pls})
            self.assertEqual(o2["teams"][0]["half_points"] + o2["teams"][1]["half_points"], 8)
            # Roster
            rpls = [
                {"id": f"P{j}", "team": rng.choice(["Red", "Blue"]), "division": "U12", "birth": rng.choice(["2013-12-31", "2014-06-15", "2015-12-31"]), "waiver": bool(rng.randint(0, 1)), "jersey": rng.randint(1, 5)}
                for j in range(5)
            ]
            o3 = self._roundtrip("team-roster-eligibility", "roster", {"divisions": [{"id": "U12", "born_from": "2014-01-01", "born_through": "2015-12-31"}], "players": rpls})
            self.assertEqual(o3["status"], "valid")


if __name__ == "__main__":
    unittest.main()
