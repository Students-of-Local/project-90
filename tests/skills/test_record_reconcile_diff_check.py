import importlib.util
import json
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = _ROOT / "skills" / "record-reconcile-diff" / "scripts"
_DEV = _ROOT / "skills" / "record-reconcile-diff" / "evals" / "dev.jsonl"


def _load(name):
    spec = importlib.util.spec_from_file_location(
        "rrd_" + name, _SCRIPTS / (name + ".py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
RENDER = _load("render")
check_grade = CHECK.check_grade
check_runtime = CHECK.check_runtime
render_reconciliation = RENDER.render_reconciliation

CASES = {
    case["id"]: case
    for case in (json.loads(line) for line in _DEV.read_text().splitlines())
}


def card_from_input(text):
    """Independent transcription used to prove a perfect student card renders correctly."""
    block = None
    card = {"source_a": [], "source_b": []}
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.upper().startswith("SOURCE_A:"):
            block = "source_a"
            continue
        if stripped.upper().startswith("SOURCE_B:"):
            block = "source_b"
            continue
        if block is None or stripped.count("|") != 2:
            continue
        parts = [part.strip() for part in stripped.split("|")]
        if parts[0].endswith(":"):
            continue
        amount = parts[1].replace("$", "").replace(",", "").replace("USD", "").strip()
        try:
            float(amount)
        except ValueError:
            continue
        card[block].append({"id": parts[0], "amount": parts[1], "status": parts[2]})
    return card


def render_case(case):
    rendered, fixes = render_reconciliation(json.dumps(card_from_input(case["input"])))
    assert fixes == [], fixes
    return rendered


class TestRecordReconcileDiff(unittest.TestCase):
    def setUp(self):
        self.case = CASES["dev-invoice-po-register"]
        self.good = render_case(self.case)
        self.data = json.loads(self.good)

    def test_dev_cases_render_and_pass(self):
        for case in CASES.values():
            rendered = render_case(case)
            self.assertEqual(json.loads(rendered), case["expected"], case["id"])
            self.assertEqual(check_runtime(case["input"], rendered), [], case["id"])
            self.assertEqual(check_grade(case, rendered), [], case["id"])

    def test_expected_values(self):
        expected = self.case["expected"]
        self.assertEqual(
            expected["matched_ids"], ["INV-2401", "INV-2402", "INV-2403", "INV-2404"]
        )
        self.assertEqual(expected["only_in_a"], ["INV-2405"])
        self.assertEqual(expected["only_in_b"], ["INV-2406"])
        self.assertEqual(expected["amount_mismatches"][0]["delta"], 10.0)
        self.assertEqual(expected["total_a"], 5558.25)
        self.assertEqual(expected["net_variance"], 332.0)
        self.assertFalse(expected["reconciled"])

    def test_clean_reconciliation_is_true(self):
        case = CASES["dev-bank-ledger-clean"]
        rendered = render_case(case)
        self.assertTrue(json.loads(rendered)["reconciled"])
        self.assertEqual(check_grade(case, rendered), [])

    def test_negative_and_currency_word_amounts_render(self):
        budget = CASES["dev-budget-vs-actual"]
        data = json.loads(render_case(budget))
        self.assertEqual(data["total_a"], 19150.0)
        self.assertEqual(check_grade(budget, render_case(budget)), [])

        ap = CASES["dev-vendor-statement-ap"]
        self.assertEqual(check_grade(ap, render_case(ap)), [])

    def test_fenced_rendered_output_fails(self):
        out = "```json\n" + self.good + "\n```"
        self.assertTrue(check_grade(self.case, out))

    def test_missing_field_fails(self):
        for key in list(self.data):
            broken = dict(self.data)
            del broken[key]
            self.assertTrue(check_grade(self.case, json.dumps(broken)), key)

    def test_extra_field_fails(self):
        broken = dict(self.data)
        broken["summary"] = "looks close"
        self.assertTrue(check_grade(self.case, json.dumps(broken)))

    def test_wrong_total_fails(self):
        broken = dict(self.data)
        broken["total_a"] = 5558.26
        self.assertTrue(check_grade(self.case, json.dumps(broken)))
        broken["total_a"] = 5558.25
        broken["net_variance"] = 332.01
        self.assertTrue(check_grade(self.case, json.dumps(broken)))

    def test_dropped_record_fails(self):
        broken = dict(self.data)
        broken["matched_ids"] = ["INV-2401", "INV-2402", "INV-2404"]
        broken["only_in_a"] = ["INV-2403", "INV-2405"]
        self.assertTrue(check_grade(self.case, json.dumps(broken)))

    def test_missing_mismatch_fails(self):
        broken = dict(self.data)
        broken["amount_mismatches"] = []
        broken["status_mismatches"] = []
        broken["reconciled"] = True
        self.assertTrue(check_grade(self.case, json.dumps(broken)))

    def test_wrong_delta_sign_fails(self):
        broken = json.loads(self.good)
        broken["amount_mismatches"][0]["delta"] = -10.0
        self.assertTrue(check_grade(self.case, json.dumps(broken)))

    def test_wrong_reconciled_flag_fails(self):
        case = CASES["dev-bank-ledger-clean"]
        broken = json.loads(render_case(case))
        broken["reconciled"] = False
        self.assertTrue(check_grade(case, json.dumps(broken)))

    def test_string_amount_fails(self):
        broken = dict(self.data)
        broken["total_a"] = "5558.25"
        self.assertTrue(check_grade(self.case, json.dumps(broken)))

    def test_cross_case_answer_fails(self):
        other = CASES["dev-price-list-update"]
        self.assertTrue(check_grade(self.case, render_case(other)))

    def test_malformed_artifact_fails(self):
        for bad in ("", "{}", "not json", '{"matched_ids": []}'):
            self.assertTrue(check_grade(self.case, bad), bad)

    def test_renderer_rejects_missing_top_key(self):
        card = card_from_input(self.case["input"])
        del card["source_b"]
        rendered, fixes = render_reconciliation(json.dumps(card))
        self.assertIsNone(rendered)
        self.assertTrue(any("source_b" in line for line in fixes))

    def test_renderer_rejects_extra_record_key(self):
        card = card_from_input(self.case["input"])
        card["source_a"][0]["note"] = "rush"
        rendered, fixes = render_reconciliation(json.dumps(card))
        self.assertIsNone(rendered)
        self.assertTrue(fixes)

    def test_renderer_rejects_duplicate_id(self):
        card = card_from_input(self.case["input"])
        card["source_b"].append(dict(card["source_b"][0]))
        rendered, fixes = render_reconciliation(json.dumps(card))
        self.assertIsNone(rendered)
        self.assertTrue(any("Duplicate" in line for line in fixes))

    def test_renderer_rejects_bad_amount(self):
        card = card_from_input(self.case["input"])
        card["source_a"][0]["amount"] = "about twelve hundred"
        rendered, fixes = render_reconciliation(json.dumps(card))
        self.assertIsNone(rendered)
        self.assertTrue(fixes)

    def test_renderer_normalizes_case_and_currency(self):
        card = card_from_input(self.case["input"])
        card["source_a"][0]["id"] = " inv-2401 "
        card["source_a"][0]["amount"] = "$1,250.00"
        card["source_a"][0]["status"] = " APPROVED "
        card["source_b"][0]["status"] = "Approved"
        rendered, fixes = render_reconciliation(json.dumps(card))
        self.assertEqual(fixes, [])
        data = json.loads(rendered)
        self.assertEqual(data["matched_ids"][0], "INV-2401")
        self.assertEqual([item["id"] for item in data["status_mismatches"]], ["INV-2403"])


if __name__ == "__main__":
    unittest.main()
