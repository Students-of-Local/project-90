import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0339" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
ANS = _load("answer")
check_grade = CHECK.check_grade
check_runtime = CHECK.check_runtime

FACTS = {"device": "router", "mode": "installation", "address": "10.4.77.130", "prefix": 26, "hosts_needed": 50}
INPUT = "Please configure the router for installation. It sits at 10.4.77.130/26 and the segment must hold 50 hosts."


def make_case(facts=FACTS, text=INPUT):
    return {"input": text, "expected": ANS.answer(facts)}


class TestS0339(unittest.TestCase):
    def test_answer_values(self):
        a = ANS.answer(FACTS)
        self.assertEqual(a["network"], [10, 4, 77, 128])
        self.assertEqual(a["broadcast"], [10, 4, 77, 191])
        self.assertEqual(a["usable_hosts"], 62)
        self.assertEqual(a["fits"], "fits")
        b = ANS.answer({"device": "switch", "mode": "testing", "address": "172.20.45.9", "prefix": 20, "hosts_needed": 5000})
        self.assertEqual(b["network"], [172, 20, 32, 0])
        self.assertEqual(b["broadcast"], [172, 20, 47, 255])
        self.assertEqual(b["fits"], "too_small")

    def test_valid_passes(self):
        case = make_case()
        self.assertEqual(check_grade(case, json.dumps(case["expected"])), [])
        self.assertEqual(check_runtime(case["input"], json.dumps(case["expected"])), [])

    def test_prefix_24_and_16(self):
        for p in (24, 16):
            f = dict(FACTS, address="192.168.5.200", prefix=p)
            case = make_case(f, "Install the router on 192.168.5.200/%d; 50 hosts needed." % p)
            self.assertEqual(check_grade(case, json.dumps(case["expected"])), [])

    def test_mutations_fail(self):
        case = make_case()
        good = case["expected"]
        bads = []
        for k in good:
            d = dict(good)
            del d[k]
            bads.append(json.dumps(d))
        d = dict(good); d["device"] = "x"; bads.append(json.dumps(d))
        d = dict(good); d["usable_hosts"] = "62"; bads.append(json.dumps(d))
        d = dict(good); d["usable_hosts"] = 63; bads.append(json.dumps(d))
        d = dict(good); d["network"] = [10, 4, 77, 129]; bads.append(json.dumps(d))
        d = dict(good); d["mode"] = "testing"; bads.append(json.dumps(d))
        d = dict(good); d["fits"] = "too_small"; bads.append(json.dumps(d))
        d = dict(good); d["mask"] = ["255", 255, 255, 192]; bads.append(json.dumps(d))
        bads.append(json.dumps(good) + " x")
        bads.append("```json\n" + json.dumps(good) + "\n```")
        bads.append("")
        bads.append("{}")
        for b in bads:
            self.assertTrue(check_grade(case, b), b)

    def test_runtime_catches_wrong_network(self):
        case = make_case()
        d = dict(case["expected"])
        d["network"] = [10, 4, 77, 130]
        self.assertTrue(check_runtime(case["input"], json.dumps(d)))


if __name__ == "__main__":
    unittest.main()
