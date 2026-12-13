import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2]
    / "skills"
    / "record-match-reconcile"
    / "scripts"
)


def _load(name):
    spec = importlib.util.spec_from_file_location(
        "rmr_" + name, SCRIPTS / (name + ".py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
RENDER = _load("render")
check_grade = CHECK.check_grade
check_runtime = CHECK.check_runtime
render_reconciliation = RENDER.render_reconciliation


def _case(left, right, key="date+amount", mode="one_to_one"):
    return {
        "input": {
            "left": left,
            "right": right,
            "key": key,
            "tolerance": {"amount": 0.01, "date_days": 1},
            "mode": mode,
            "normalize": {"case": True, "trim": True},
        },
        "expected": {},
    }


BASE = _case(
    [
        "id,date,amount,ref",
        "L-1,2026-01-01,100.00,ACME",
        "L-2,2026-01-02,50.00,BETA",
    ],
    [
        "id,date,amount,ref",
        "R-1,2026-01-01,100.00,ACME",
        "R-2,2026-01-02,50.00,BETA",
    ],
)
BASE["expected"] = {
    "matches": [
        {
            "left_ids": ["L-1"],
            "right_ids": ["R-1"],
            "amount": 100.0,
            "delta": 0.0,
            "rule": "exact_key",
        },
        {
            "left_ids": ["L-2"],
            "right_ids": ["R-2"],
            "amount": 50.0,
            "delta": 0.0,
            "rule": "exact_key",
        },
    ],
    "unmatched_left": [],
    "unmatched_right": [],
    "totals": {"left": 150.0, "right": 150.0, "matched": 150.0, "delta": 0.0},
    "notes": ["exact_key used"],
}

AMOUNT_KEY = _case(
    [
        "id,date,amount,ref",
        "A-1,2026-02-01,75.00,ONE",
        "A-2,2026-02-02,75.00,TWO",
    ],
    [
        "id,date,amount,ref",
        "B-1,2026-02-01,75.00,ONE",
        "B-2,2026-02-02,75.00,TWO",
    ],
    key="amount",
)
AMOUNT_KEY["expected"] = {
    "matches": [
        {
            "left_ids": ["A-1"],
            "right_ids": ["B-1"],
            "amount": 75.0,
            "delta": 0.0,
            "rule": "exact_key",
        },
        {
            "left_ids": ["A-2"],
            "right_ids": ["B-2"],
            "amount": 75.0,
            "delta": 0.0,
            "rule": "exact_key",
        },
    ],
    "unmatched_left": [],
    "unmatched_right": [],
    "totals": {"left": 150.0, "right": 150.0, "matched": 150.0, "delta": 0.0},
    "notes": ["exact_key used"],
}

MANY = _case(
    [
        "id,date,amount,ref",
        "I-1,2026-03-01,60.00,INV 1",
        "I-2,2026-03-01,40.00,INV 2",
    ],
    [
        "id,date,amount,ref",
        "P-1,2026-03-01,100.00,WIRE",
    ],
    mode="many_to_one",
)
MANY["expected"] = {
    "matches": [
        {
            "left_ids": ["I-1", "I-2"],
            "right_ids": ["P-1"],
            "amount": 100.0,
            "delta": 0.0,
            "rule": "many_to_one",
        }
    ],
    "unmatched_left": [],
    "unmatched_right": [],
    "totals": {"left": 100.0, "right": 100.0, "matched": 100.0, "delta": 0.0},
    "notes": ["many_to_one used"],
}


def _render(case):
    output, fixes = render_reconciliation(json.dumps(case["input"]))
    if fixes:
        raise AssertionError(fixes)
    return output


def _tamper(case, mutate):
    data = json.loads(_render(case))
    mutate(data)
    return json.dumps(data)


class TestRecordMatchReconcile(unittest.TestCase):
    def test_valid_case_passes(self):
        output = _render(BASE)
        self.assertEqual(check_runtime(BASE["input"], output), [])
        self.assertEqual(check_grade(BASE, output), [])

    def test_many_to_one_passes(self):
        output = _render(MANY)
        self.assertEqual(check_grade(MANY, output), [])

    def test_runtime_rejects_fence(self):
        output = "```json\n" + _render(BASE) + "\n```"
        self.assertTrue(check_runtime(BASE["input"], output))

    def test_double_match_rejected(self):
        def mutate(data):
            data["matches"].append(
                {
                    "left_ids": ["L-1"],
                    "right_ids": ["R-2"],
                    "amount": 100.0,
                    "delta": 50.0,
                    "rule": "amount_date_tolerance",
                }
            )

        errors = check_grade(BASE, _tamper(BASE, mutate))
        self.assertTrue(
            any("more than once" in line or "exactly once" in line for line in errors),
            errors,
        )

    def test_dropped_id_rejected(self):
        def mutate(data):
            data["matches"].pop(0)

        errors = check_grade(BASE, _tamper(BASE, mutate))
        self.assertTrue(any("missing" in line for line in errors), errors)

    def test_wrong_delta_rejected(self):
        def mutate(data):
            data["matches"][0]["delta"] = 5.0

        errors = check_grade(BASE, _tamper(BASE, mutate))
        self.assertTrue(any("delta" in line for line in errors), errors)

    def test_unknown_rule_rejected(self):
        def mutate(data):
            data["matches"][0]["rule"] = "vibes"

        errors = check_grade(BASE, _tamper(BASE, mutate))
        self.assertTrue(any("rule" in line for line in errors), errors)

    def test_wrong_amount_rejected(self):
        def mutate(data):
            data["matches"][0]["amount"] = 999.0

        errors = check_grade(BASE, _tamper(BASE, mutate))
        self.assertTrue(any("amount" in line for line in errors), errors)

    def test_wrong_totals_rejected(self):
        def mutate(data):
            data["totals"]["left"] = 0.0

        errors = check_grade(BASE, _tamper(BASE, mutate))
        self.assertTrue(any("totals.left" in line for line in errors), errors)

    def test_plausible_swap_fails_grade(self):
        def mutate(data):
            data["matches"][0]["right_ids"] = ["B-2"]
            data["matches"][1]["right_ids"] = ["B-1"]

        output = _tamper(AMOUNT_KEY, mutate)
        self.assertEqual(check_runtime(AMOUNT_KEY["input"], output), [])
        self.assertTrue(check_grade(AMOUNT_KEY, output))

    def test_renderer_rejects_missing_option(self):
        card = json.loads(json.dumps(BASE["input"]))
        del card["tolerance"]
        output, fixes = render_reconciliation(json.dumps(card))
        self.assertIsNone(output)
        self.assertTrue(any("Missing" in line for line in fixes), fixes)


if __name__ == "__main__":
    unittest.main()
