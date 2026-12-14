import importlib.util
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image

_REPO = Path(__file__).resolve().parents[2]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = _load("media_triage_check", _REPO / "skills/media-triage/scripts/check.py")
render = _load("media_triage_render", _REPO / "skills/media-triage/scripts/render.py")
omni = _load("media_triage_omni", _REPO / "scripts/omni.py")

LABELS = ["receipt", "invoice", "screenshot", "chart", "photo"]
CAPTION = "Harbor Hardware receipt total $86.40 paid by card"


def _write_image(path: Path) -> None:
    image = Image.new("RGB", (480, 320), "white")
    for x in range(40, 260):
        for y in range(40, 60):
            image.putpixel((x, y), (10, 10, 10))
    image.save(path)


def _write_audio(path: Path) -> None:
    path.write_bytes(b"RIFF" + b"\x00" * 40 + b"WAVE" + b"\x00" * 40)


def _request(files, intent="find receipts over $50", minimum=0.5):
    return {
        "files": files,
        "intent": intent,
        "labels": LABELS,
        "min_confidence": minimum,
    }


def _case(files, evidence, intent="find receipts over $50", minimum=0.5, expected=None):
    request = _request(files, intent, minimum)
    request["evidence"] = evidence
    if expected is None:
        expected = {"items": [], "count": len(files)}
    return {"input": json.dumps(request), "expected": expected}


class _FakeSystemOne(BaseHTTPRequestHandler):
    requests = []

    def do_POST(self):  # noqa: N802 - http.server API
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        type(self).requests.append(body)
        if body.get("images"):
            choice, confidence = "receipt", 0.91
        else:
            choice, confidence = "screenshot", 0.83
        probabilities = {label: 0.02 for label in LABELS}
        probabilities[choice] = confidence
        payload = {
            "answers": {
                "label": {
                    "type": "choice",
                    "choice": choice,
                    "probabilities": probabilities,
                    "confidence": confidence,
                }
            }
        }
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):  # silence test output
        return


class MediaTriageCheckerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.image = self.dir / "receipt.png"
        _write_image(self.image)

    def tearDown(self):
        self.tmp.cleanup()

    def _valid_case(self):
        file_path = str(self.image)
        evidence = {
            file_path: {"caption": CAPTION, "label": "receipt", "confidence": 0.91}
        }
        expected = {
            "items": [
                {
                    "file": file_path,
                    "label": "receipt",
                    "confidence": 0.91,
                    "reason": CAPTION,
                    "match": True,
                }
            ],
            "count": 1,
        }
        return _case([file_path], evidence, expected=expected)

    def test_valid_card_passes(self):
        case = self._valid_case()
        output = json.dumps(case["expected"])
        self.assertEqual(check.check_runtime(case["input"], output), [])
        self.assertEqual(check.check_grade(case, output), [])

    def test_wrong_label_fails(self):
        case = self._valid_case()
        output = json.loads(json.dumps(case["expected"]))
        output["items"][0]["label"] = "chart"
        self.assertTrue(check.check_runtime(case["input"], json.dumps(output)))
        self.assertTrue(check.check_grade(case, json.dumps(output)))

    def test_confidence_out_of_range_fails(self):
        case = self._valid_case()
        output = json.loads(json.dumps(case["expected"]))
        output["items"][0]["confidence"] = 1.4
        self.assertTrue(check.check_runtime(case["input"], json.dumps(output)))

    def test_confidence_changed_fails_grounding(self):
        case = self._valid_case()
        output = json.loads(json.dumps(case["expected"]))
        output["items"][0]["confidence"] = 0.55
        self.assertTrue(check.check_runtime(case["input"], json.dumps(output)))

    def test_count_mismatch_fails(self):
        case = self._valid_case()
        output = json.loads(json.dumps(case["expected"]))
        output["count"] = 2
        self.assertTrue(check.check_runtime(case["input"], json.dumps(output)))

    def test_missing_item_fails(self):
        case = self._valid_case()
        output = {"items": [], "count": 1}
        self.assertTrue(check.check_runtime(case["input"], json.dumps(output)))

    def test_extra_key_fails(self):
        case = self._valid_case()
        output = json.loads(json.dumps(case["expected"]))
        output["items"][0]["note"] = "looks good"
        self.assertTrue(check.check_runtime(case["input"], json.dumps(output)))

    def test_invented_reason_word_fails(self):
        case = self._valid_case()
        output = json.loads(json.dumps(case["expected"]))
        output["items"][0]["reason"] = CAPTION + " with a hammer"
        self.assertTrue(check.check_runtime(case["input"], json.dumps(output)))

    def test_wrong_match_fails(self):
        case = self._valid_case()
        output = json.loads(json.dumps(case["expected"]))
        output["items"][0]["match"] = False
        self.assertTrue(check.check_runtime(case["input"], json.dumps(output)))
        self.assertTrue(check.check_grade(case, json.dumps(output)))

    def test_empty_and_fenced_output_fail(self):
        case = self._valid_case()
        self.assertTrue(check.check_runtime(case["input"], ""))
        self.assertTrue(
            check.check_runtime(
                case["input"], "```json\n" + json.dumps(case["expected"]) + "\n```"
            )
        )

    def test_cross_case_answer_fails_grade(self):
        case = self._valid_case()
        output = json.loads(json.dumps(case["expected"]))
        output["items"][0]["reason"] = "Corner Cafe receipt total $12.10 paid by card"
        self.assertTrue(check.check_runtime(case["input"], json.dumps(output)))

    def test_match_respects_min_confidence(self):
        file_path = str(self.image)
        evidence = {
            file_path: {"caption": CAPTION, "label": "receipt", "confidence": 0.55}
        }
        expected = {
            "items": [
                {
                    "file": file_path,
                    "label": "receipt",
                    "confidence": 0.55,
                    "reason": CAPTION,
                    "match": False,
                }
            ],
            "count": 1,
        }
        case = _case(
            [file_path],
            evidence,
            intent="find receipts",
            minimum=0.9,
            expected=expected,
        )
        self.assertEqual(check.check_grade(case, json.dumps(expected)), [])


class MediaTriageRendererTests(unittest.TestCase):
    def _card(self):
        return {
            "items": [
                {
                    "file": "/tmp/a.png",
                    "label": "receipt",
                    "confidence": 0.91,
                    "reason": CAPTION,
                    "match": True,
                }
            ]
        }

    def test_canonical_card_survives_and_count_is_recomputed(self):
        card = json.loads(json.dumps(self._card()))
        card["count"] = 7
        rendered, fixes = render.render_card(json.dumps(card))
        self.assertEqual(fixes, [])
        self.assertEqual(rendered["count"], 1)
        self.assertEqual(rendered["items"], card["items"])

    def test_missing_count_is_recomputed(self):
        rendered, fixes = render.render_card(json.dumps(self._card()))
        self.assertEqual(fixes, [])
        self.assertEqual(rendered["count"], 1)

    def test_extra_keys_are_dropped(self):
        card = json.loads(json.dumps(self._card()))
        card["note"] = "top level"
        card["items"][0]["probabilities"] = {"receipt": 0.91}
        rendered, fixes = render.render_card(json.dumps(card))
        self.assertEqual(fixes, [])
        self.assertEqual(sorted(rendered), ["count", "items"])
        self.assertEqual(
            sorted(rendered["items"][0]),
            ["confidence", "file", "label", "match", "reason"],
        )

    def test_string_scalars_are_coerced(self):
        card = json.loads(json.dumps(self._card()))
        card["items"][0]["confidence"] = "0.91"
        card["items"][0]["match"] = "false"
        rendered, fixes = render.render_card(json.dumps(card))
        self.assertEqual(fixes, [])
        self.assertEqual(rendered["items"][0]["confidence"], 0.91)
        self.assertIs(rendered["items"][0]["match"], False)

    def test_bad_shape_is_rejected_with_a_fix(self):
        cases = {
            "empty": "",
            "fenced": "```json\n" + json.dumps(self._card()) + "\n```",
            "not json": "<<<broken>>>",
            "empty object": "{}",
            "missing item key": json.dumps(
                {"items": [{"file": "/tmp/a.png", "label": "receipt"}], "count": 1}
            ),
            "confidence out of range": json.dumps(
                {"items": [{**self._card()["items"][0], "confidence": 1.4}], "count": 1}
            ),
            "quoted match": json.dumps(
                {"items": [{**self._card()["items"][0], "match": "maybe"}], "count": 1}
            ),
        }
        for name, raw in cases.items():
            with self.subTest(name):
                card, fixes = render.render_card(raw)
                self.assertIsNone(card)
                self.assertTrue(fixes and fixes[0].startswith("FIX:"))

    def test_cli_round_trips_the_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw_path = Path(tmp) / "raw.txt"
            raw_path.write_text(json.dumps(self._card()), encoding="utf-8")
            script = _REPO / "skills/media-triage/scripts/render.py"
            done = subprocess.run(
                [sys.executable, str(script), "--input", str(raw_path)],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        ordered = json.loads(done.stdout)
        self.assertEqual(ordered["count"], 1)
        self.assertEqual(list(ordered), ["items", "count"])
        self.assertEqual(list(ordered["items"][0]), list(render.ITEM_KEYS))


class MediaTriageAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _FakeSystemOne)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.image = self.dir / "receipt.png"
        _write_image(self.image)
        (self.dir / "receipt.png.txt").write_text(CAPTION + "\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_fake_server_classifies_image(self):
        request = _request([str(self.image)])
        enriched = omni.enrich(request, base_url=self.base_url)
        node = enriched["evidence"][str(self.image)]
        self.assertEqual(node["label"], "receipt")
        self.assertEqual(node["confidence"], 0.91)
        self.assertEqual(node["caption"], CAPTION)

    def test_fake_server_classifies_audio_transcript(self):
        audio = self.dir / "call.wav"
        _write_audio(audio)
        (self.dir / "call.wav.txt").write_text(
            "voicemail transcript: the error appears in a screenshot of the settings window\n",
            encoding="utf-8",
        )
        enriched = omni.enrich(_request([str(audio)]), base_url=self.base_url)
        node = enriched["evidence"][str(audio)]
        self.assertEqual(node["label"], "screenshot")
        self.assertEqual(node["confidence"], 0.83)

    def test_offline_sidecar_mode_is_deterministic(self):
        enriched = omni.enrich(_request([str(self.image)]))
        node = enriched["evidence"][str(self.image)]
        self.assertEqual(node["label"], "receipt")
        self.assertIn(node["confidence"], {0.90, 0.70, 0.40})

    def test_missing_sidecar_fails(self):
        (self.dir / "receipt.png.txt").unlink()
        with self.assertRaises(omni.AdapterError):
            omni.enrich(_request([str(self.image)]), base_url=self.base_url)

    def test_non_image_file_fails(self):
        bad = self.dir / "broken.png"
        bad.write_text("this is not a png\n", encoding="utf-8")
        (self.dir / "broken.png.txt").write_text(CAPTION + "\n", encoding="utf-8")
        with self.assertRaises(omni.AdapterError):
            omni.enrich(_request([str(bad)]), base_url=self.base_url)

    def test_audio_without_transcript_or_endpoint_fails(self):
        audio = self.dir / "call.wav"
        _write_audio(audio)
        with self.assertRaises(omni.AdapterError):
            omni.enrich(_request([str(audio)]))


if __name__ == "__main__":
    unittest.main()
