import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0470" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
ANS = _load("answer")

FACTS = {
    "board_name": "PX-210 Motor Driver",
    "design_status": "final",
    "open_drc": 0,
    "medium": "film",
    "emulsion": "emulsion_down",
    "plotter_input": "rs274x",
    "board_width_in": 4.5,
    "board_height_in": 3.25,
    "film_sets": 2,
    "reel_capacity": 40000,
    "layers": [
        {"file_name": "PX210_BOT.gbr", "function": "signal", "side": "bottom", "stack_position": 3, "records": 12400},
        {"file_name": "PX210_TOP.gbr", "function": "signal", "side": "top", "stack_position": 1, "records": 15200},
        {"file_name": "PX210_GND.gbr", "function": "plane", "side": "inner", "stack_position": 2, "records": 6100},
        {"file_name": "PX210_SMT.gbr", "function": "soldermask", "side": "top", "stack_position": 4, "records": 3300},
        {"file_name": "PX210_DRL.drl", "function": "drill", "side": "top", "stack_position": 5, "records": 2050},
    ],
}

TEXT = (
    "PHOTOPLOT TAPE REQUEST - Harbor Supply Co\nBoard: PX-210 Motor Driver\n"
    "Layout status: FINAL (rev C)  Open DRC violations: 0\n"
    "Output: photoplot onto film, emulsion down, 2 sets\nPlotter input: RS-274X\n"
    "PX210_BOT.gbr signal bottom 3 12,400\nPX210_TOP.gbr signal top 1 15,200\n"
    "PX210_GND.gbr plane inner 2 6,100\nPX210_SMT.gbr soldermask top 4 3,300\n"
    "PX210_DRL.drl drill top 5 2,050\n"
)


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ANS.answer(FACTS)
        self.case = {"input": TEXT, "expected": self.exp}

    def test_known_values(self):
        e = self.exp
        self.assertEqual(e["release"], "write_tapes")
        self.assertEqual(e["film_stock"], "film_12x18")
        self.assertEqual(e["media_total"], 8)
        self.assertEqual(e["tape_records_total"], 37000)
        self.assertEqual(e["reels"], 1)
        self.assertEqual(e["layers"][0]["mirror"], "mirrored")
        self.assertEqual(e["layers"][0]["plot_order"], 3)
        self.assertEqual(e["layers"][4]["action"], "skip")

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(self.case, json.dumps(self.exp)), [])

    def test_hold_and_mask(self):
        f = dict(FACTS, design_status="draft", medium="photomask", emulsion="emulsion_up", board_width_in=6.2, board_height_in=3.1)
        e = ANS.answer(f)
        self.assertEqual(e["release"], "hold")
        self.assertEqual(e["film_stock"], "mask_9x9")
        self.assertEqual(e["layers"][1]["mirror"], "mirrored")
        case = {"input": TEXT, "expected": e}
        self.assertEqual(CHECK.check_grade(case, json.dumps(e)), [])

    def _bad(self, mutate):
        o = json.loads(json.dumps(self.exp))
        mutate(o)
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(o)))

    def test_wrong_fields(self):
        self._bad(lambda o: o.pop("reels"))
        self._bad(lambda o: o.update(board_name="x"))
        self._bad(lambda o: o.update(reels="1"))
        self._bad(lambda o: o.update(reels=2))
        self._bad(lambda o: o.update(release="hold"))
        self._bad(lambda o: o.update(film_stock="film_18x24"))
        self._bad(lambda o: o.update(tape_records_total=39000))
        self._bad(lambda o: o["layers"][0].update(mirror="right_reading"))
        self._bad(lambda o: o["layers"][2].update(polarity="positive"))
        self._bad(lambda o: o["layers"][1].update(file_name="PX210_TOP.gbx"))
        self._bad(lambda o: o["layers"][1].update(plot_order="1"))

    def test_text_problems(self):
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(self.exp) + " done"))
        self.assertTrue(CHECK.check_grade(self.case, ""))
        self.assertTrue(CHECK.check_grade(self.case, "```json\n" + json.dumps(self.exp) + "\n```"))

    def test_float_whole_integer(self):
        o = json.loads(json.dumps(self.exp))
        o["reels"] = 1.0
        self.assertEqual(CHECK.check_grade(self.case, json.dumps(o)), [])
        o["reels"] = 1.4
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(o)))


if __name__ == "__main__":
    unittest.main()
