import importlib.util
import json
import os
import struct
import tempfile
import unittest
import wave
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_PATH = ROOT / "scripts" / "d1_multimodal_filter.py"
_spec = importlib.util.spec_from_file_location("d1_multimodal_filter", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

RED_URI = mod.data_uri("image/png", mod.png_bytes((220, 20, 20)))
GREEN_URI = mod.data_uri("image/png", mod.png_bytes((20, 200, 40)))


class FakeClient:
    """Same two-method surface as HttpJsonClient, backed by a test handler."""

    base_url = "http://fake:8095"

    def __init__(self, handler):
        self.handler = handler
        self.calls = []

    def get(self, path):
        return self.handler("GET", path, None)

    def post(self, path, payload):
        self.calls.append((path, payload))
        return self.handler("POST", path, payload)


def model_payload(params=1728801600, audio=False):
    return 200, {
        "data": [
            {
                "id": "/Users/test/models/liquid/d1-2B-Q4_K_M.gguf",
                "meta": {"n_params": params},
                "architecture": {"input_modalities": ["text", "image"]},
            }
        ]
    }


def props_payload(audio=False):
    return 200, {
        "model_path": "/Users/test/models/liquid/d1-2B-Q4_K_M.gguf",
        "modalities": {"vision": True, "video": True, "audio": audio},
        "build_info": "b12977-test",
    }


def probe_handler(*, correct=True, audio_supported=False, audio_tokens=62):
    def handler(method, path, payload):
        if method == "GET" and path == "/v1/models":
            return model_payload()
        if method == "GET" and path == "/props":
            return props_payload(audio_supported)
        if path == "/v1/systemone":
            images = payload.get("images")
            if images:
                uri = images[0]
                if not uri.startswith("data:"):
                    return 400, {
                        "error": {
                            "message": "media must be data URLs (data:image/..., "
                            "data:audio/... or data:video/...;base64,...)"
                        }
                    }
                answer = {RED_URI: "red", GREEN_URI: "green"}.get(uri, "white")
                if not correct:
                    answer = "white"
                return 200, {
                    "answers": {
                        "dominant_color": {
                            "type": "choice",
                            "choice": answer,
                            "confidence": 0.99 if correct else 0.4,
                        }
                    },
                    "usage": {"input_tokens": 137},
                }
            if payload.get("audios"):
                return 200, {"answers": {}, "usage": {"input_tokens": audio_tokens}}
            return 200, {"answers": {}, "usage": {"input_tokens": 62}}
        if path == "/v1/chat/completions":
            content = payload["messages"][0]["content"]
            if isinstance(content, list) and any(
                part.get("type") == "input_audio" for part in content
            ):
                return 500, {"error": {"message": "audio input is not supported"}}
            return 501, {
                "error": {
                    "message": "This model is a decision model without text generation"
                }
            }
        return 404, {"error": {"message": "not found"}}

    return handler


class TestMediaBytes(unittest.TestCase):
    def test_png_is_a_valid_24_bit_image(self):
        data = mod.png_bytes((12, 34, 56), width=7, height=5)
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        offset = 8
        chunks = []
        while offset < len(data):
            length = struct.unpack(">I", data[offset : offset + 4])[0]
            tag = data[offset + 4 : offset + 8]
            body = data[offset + 8 : offset + 8 + length]
            crc = struct.unpack(">I", data[offset + 8 + length : offset + 12 + length])[
                0
            ]
            self.assertEqual(crc, zlib.crc32(tag + body) & 0xFFFFFFFF)
            chunks.append((tag, body))
            offset += 12 + length
        self.assertEqual([tag for tag, _ in chunks], [b"IHDR", b"IDAT", b"IEND"])
        width, height, depth, color = struct.unpack(">IIBB", chunks[0][1][:10])
        self.assertEqual((width, height, depth, color), (7, 5, 8, 2))
        raw = zlib.decompress(chunks[1][1])
        self.assertEqual(raw[0], 0)  # filter byte
        self.assertEqual(raw[1:4], bytes((12, 34, 56)))
        self.assertEqual(len(raw), height * (1 + width * 3))

    def test_png_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            mod.png_bytes((300, 0, 0))
        with self.assertRaises(ValueError):
            mod.png_bytes((0, 0, 0), width=0)

    def test_wav_is_valid_pcm(self):
        data = mod.wav_bytes(frequency=440.0, seconds=0.1, rate=8000)
        with wave.open(__import__("io").BytesIO(data), "rb") as handle:
            self.assertEqual(handle.getnchannels(), 1)
            self.assertEqual(handle.getsampwidth(), 2)
            self.assertEqual(handle.getframerate(), 8000)
            self.assertEqual(handle.getnframes(), 800)

    def test_data_uri_is_base64(self):
        uri = mod.data_uri("image/png", b"abc")
        self.assertTrue(uri.startswith("data:image/png;base64,"))
        self.assertEqual(uri.split(",", 1)[1], "YWJj")


class TestModelIdentity(unittest.TestCase):
    def test_known_liquid_2b_model_passes_gate(self):
        client = FakeClient(
            lambda method, path, payload: (
                model_payload() if path == "/v1/models" else props_payload()
            )
        )
        info = mod.model_info(client)
        self.assertEqual(info["params_b"], 1.73)
        self.assertTrue(info["liquid"])
        ok, problems = mod.toaster_gate(info, 2.0)
        self.assertTrue(ok)
        self.assertEqual(problems, [])

    def test_four_billion_model_fails_gate(self):
        client = FakeClient(
            lambda method, path, payload: (
                (
                    200,
                    {"data": [{"id": "qwen3-vl:4b", "meta": {"n_params": 4000000000}}]},
                )
                if path == "/v1/models"
                else props_payload()
            )
        )
        info = mod.model_info(client)
        ok, problems = mod.toaster_gate(info, 2.0)
        self.assertFalse(ok)
        self.assertTrue(any("ceiling" in problem for problem in problems))

    def test_unknown_params_fail_closed(self):
        client = FakeClient(
            lambda method, path, payload: (
                (200, {"data": [{"id": "mystery"}]})
                if path == "/v1/models"
                else props_payload()
            )
        )
        ok, problems = mod.toaster_gate(mod.model_info(client), 2.0)
        self.assertFalse(ok)
        self.assertTrue(any("unknown" in problem for problem in problems))


class TestProbe(unittest.TestCase):
    def test_grounded_vision_is_reported_live(self):
        client = FakeClient(probe_handler())
        report = mod.probe(client, "http://fake:8095")
        self.assertTrue(report["reachable"])
        self.assertEqual(report["vision"]["payload"], "accepted")
        self.assertTrue(report["vision"]["grounded"])
        self.assertEqual(report["vision"]["red"]["answer"], "red")
        self.assertEqual(report["vision"]["green"]["answer"], "green")
        self.assertEqual(report["verdict"], "vision-live")
        self.assertEqual(report["vision"]["text_only_input_tokens"], 62)
        self.assertEqual(report["vision"]["image_input_tokens"], 137)
        self.assertEqual(report["vision"]["raw_base64_status"], 400)
        self.assertIn("data URLs", report["vision"]["raw_base64_message"])

    def test_audio_payload_is_flagged_when_declared_off(self):
        client = FakeClient(probe_handler())
        report = mod.probe(client)
        self.assertFalse(report["audio"]["declared"])
        self.assertTrue(report["audio"]["systemone_audios_ignored"])
        self.assertFalse(report["audio"]["supported"])
        self.assertEqual(report["audio"]["chat_input_audio_status"], 500)

    def test_audio_payload_counts_when_declared_on(self):
        client = FakeClient(probe_handler(audio_supported=True, audio_tokens=210))
        report = mod.probe(client)
        self.assertFalse(report["audio"]["systemone_audios_ignored"])
        self.assertTrue(report["audio"]["supported"])

    def test_decision_model_chat_is_reported_unsupported(self):
        report = mod.probe(FakeClient(probe_handler()))
        self.assertEqual(report["chat_completions"]["text_status"], 501)
        self.assertFalse(report["chat_completions"]["generation_supported"])
        self.assertEqual(report["chat_completions"]["image_status"], 501)

    def test_same_answer_on_both_images_is_not_grounded(self):
        report = mod.probe(FakeClient(probe_handler(correct=False)))
        self.assertFalse(report["vision"]["grounded"])
        self.assertEqual(report["verdict"], "vision-unverified")

    def test_unreachable_server_is_reported(self):
        def handler(method, path, payload):
            raise mod.D1Error("connection refused")

        report = mod.probe(FakeClient(handler))
        self.assertFalse(report["reachable"])
        self.assertEqual(report["verdict"], "unreachable")

    def test_probe_text_is_readable(self):
        text = mod.format_probe(mod.probe(FakeClient(probe_handler())))
        self.assertIn("verdict: vision-live", text)
        self.assertIn("grounded: True", text)


class TestDirectoryFiltering(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "IMG_1001.png").write_bytes(mod.png_bytes((220, 20, 20)))
        (self.dir / "vm_22.wav").write_bytes(mod.wav_bytes(seconds=0.1))
        (self.dir / "notes.txt").write_text(
            "Call the vendor about the invoice.", encoding="utf-8"
        )
        (self.dir / "ignore.bin").write_bytes(b"not supported")

    def tearDown(self):
        self.tmp.cleanup()

    def test_collect_items_finds_supported_files(self):
        items = mod.collect_items(self.dir, {})
        names = sorted(item["name"] for item in items)
        self.assertEqual(names, ["IMG_1001.png", "notes.txt", "vm_22.wav"])
        self.assertEqual(
            {item["modality"] for item in items}, {"image", "audio", "document"}
        )

    def test_collect_items_limit_and_manifest(self):
        manifest = {
            "vm_22.wav": {"text": "water damage in the basement", "source": "voicemail"}
        }
        items = mod.collect_items(self.dir, manifest)
        audio = next(item for item in items if item["name"] == "vm_22.wav")
        self.assertEqual(audio["text"], "water damage in the basement")
        self.assertEqual(audio["source"], "voicemail")
        self.assertEqual(len(mod.collect_items(self.dir, {}, limit=1)), 1)

    def test_load_manifest_json_and_jsonl(self):
        json_path = self.dir / "items.json"
        json_path.write_text(
            json.dumps(
                {
                    "items": [
                        {
                            "path": "IMG_1001.png",
                            "source": "receipt photo",
                            "tags": "expense",
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        manifest = mod.load_manifest(json_path)
        self.assertEqual(manifest["IMG_1001.png"]["source"], "receipt photo")

        jsonl_path = self.dir / "items.jsonl"
        jsonl_path.write_text(
            json.dumps({"id": "vm_22.wav", "text": "hello"}) + "\n", encoding="utf-8"
        )
        manifest = mod.load_manifest(jsonl_path)
        self.assertEqual(manifest["vm_22.wav"]["text"], "hello")

    def test_image_item_sends_bytes_and_returns_routing_card(self):
        sent = []

        def handler(method, path, payload):
            sent.append(payload)
            return 200, {
                "answers": {
                    "doc_type": {
                        "type": "choice",
                        "choice": "receipt_photo",
                        "confidence": 0.8,
                    },
                    "priority": {
                        "type": "choice",
                        "choice": "urgent",
                        "confidence": 0.7,
                    },
                    "matches_filter": {"type": "noul", "noul": 0.93},
                }
            }

        items = [
            item
            for item in mod.collect_items(self.dir, {})
            if item["name"].endswith(".png")
        ]
        card = mod.route_item(FakeClient(handler), items[0], "expense")
        self.assertEqual(card["doc_type"], "receipt_photo")
        self.assertEqual(card["head"], "LFM3-VL-2B")
        self.assertEqual(card["priority"], "urgent")
        self.assertTrue(card["matches_filter"])
        self.assertEqual(card["reason"], "expense")
        self.assertTrue(sent[0]["images"][0].startswith("data:image/png;base64,"))

    def test_audio_item_requires_a_transcript(self):
        calls = []
        items = [
            item
            for item in mod.collect_items(self.dir, {})
            if item["name"].endswith(".wav")
        ]
        card = mod.route_item(
            FakeClient(lambda *a: calls.append(a) or (500, {})), items[0], None
        )
        self.assertIn("transcript", card["error"])
        self.assertEqual(calls, [])

    def test_audio_item_with_transcript_uses_text(self):
        sent = []

        def handler(method, path, payload):
            sent.append(payload)
            return 200, {
                "answers": {
                    "doc_type": {
                        "type": "choice",
                        "choice": "voicemail",
                        "confidence": 0.9,
                    },
                    "priority": {
                        "type": "choice",
                        "choice": "normal",
                        "confidence": 0.6,
                    },
                }
            }

        manifest = {"vm_22.wav": {"text": "please call me back", "source": "voicemail"}}
        items = [
            item
            for item in mod.collect_items(self.dir, manifest)
            if item["name"].endswith(".wav")
        ]
        card = mod.route_item(FakeClient(handler), items[0], None)
        self.assertIsNone(card["error"])
        self.assertNotIn("images", sent[0])
        self.assertEqual(card["decision_source"], "transcript")
        self.assertEqual(card["head"], "LFM3-Omni-2B")

    def test_document_item_uses_text_and_none_head(self):
        sent = []

        def handler(method, path, payload):
            sent.append(payload)
            return 200, {
                "answers": {
                    "doc_type": {
                        "type": "choice",
                        "choice": "text_document",
                        "confidence": 0.7,
                    },
                    "priority": {
                        "type": "choice",
                        "choice": "normal",
                        "confidence": 0.6,
                    },
                }
            }

        items = [
            item
            for item in mod.collect_items(self.dir, {})
            if item["name"].endswith(".txt")
        ]
        card = mod.route_item(FakeClient(handler), items[0], None)
        self.assertEqual(card["head"], "LFM3-1.7B")
        self.assertIsNone(card["matches_filter"])
        self.assertNotIn("matches_filter", sent[0]["questions"])

    def test_http_error_becomes_card_error(self):
        def handler(method, path, payload):
            return 500, {"error": {"message": "Failed to load image or audio file"}}

        items = [
            item
            for item in mod.collect_items(self.dir, {})
            if item["name"].endswith(".png")
        ]
        card = mod.route_item(FakeClient(handler), items[0], "receipt")
        self.assertIn("Failed to load", card["error"])


@unittest.skipUnless(
    os.environ.get("D1_MULTIMODAL_LIVE") == "1",
    "set D1_MULTIMODAL_LIVE=1 to probe the live llama-server",
)
class TestLiveProbe(unittest.TestCase):
    def test_live_server_grounds_a_red_and_green_image(self):
        client = mod.HttpJsonClient(
            os.environ.get("D1_BASE_URL", mod.DEFAULT_BASE_URL), timeout=180
        )
        report = mod.probe(client)
        self.assertTrue(report["reachable"])
        self.assertTrue(report["vision"]["grounded"])
        self.assertEqual(report["verdict"], "vision-live")
        self.assertGreater(
            report["vision"]["image_input_tokens"],
            report["vision"]["text_only_input_tokens"],
        )


if __name__ == "__main__":
    unittest.main()
