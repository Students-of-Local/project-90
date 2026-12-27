"""Unit tests for built-in deterministic preprocessing, facts-grounded checkers, and provenance."""
from __future__ import annotations

import builtins
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from p90.backends import ChatResponse
from p90.catalog import _catalog_cache_fresh, provenance_reasons, skill_evidence_hashes
from p90.honesty import audit_skill_honesty
from p90.preprocess import (
    _extract_image_stats,
    _extract_ocr_candidates,
    _extract_ocr_tesseract,
    _extract_qr_decode,
    _format_prompt_block,
    _open_bounded_rgb,
    _parse_tesseract_tsv,
    _parse_zbar_qr_xml,
    _pure_python_png_stats,
    extract_text_anchors,
    run_case_preprocess,
)
from p90.runner import run_trial
from p90.schema import load_skill
from p90.script_runner import run_checker, run_checker_batch, runtime_case_payload


def _mk_chunk(ct: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + ct + payload + struct.pack(">I", zlib.crc32(ct + payload) & 0xFFFFFFFF)


def _write_pure_png(path: Path, width: int, height: int, left_rgb: tuple[int, int, int], right_rgb: tuple[int, int, int]) -> None:
    """Write a minimal valid 8-bit RGB PNG with stdlib only (no Pillow dependency)."""
    rows = bytearray()
    for _ in range(height):
        rows.append(0)
        for x in range(width):
            rgb = left_rgb if x < width // 2 else right_rgb
            rows.extend(rgb)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr) + _mk_chunk(b"IDAT", zlib.compress(bytes(rows))) + _mk_chunk(b"IEND", b"")
    )


def _write_mini_repo(
    root: Path,
    skill_id: str,
    *,
    preprocessors: list[str] | None = None,
    checker_code: str,
    dev_cases: list[dict],
    heldout_cases: list[dict],
    runtime_reads_input: bool = True,
) -> Path:
    sdir = root / "skills" / skill_id
    (sdir / "scripts").mkdir(parents=True, exist_ok=True)
    (sdir / "evals").mkdir(parents=True, exist_ok=True)
    manifest = {
        "id": skill_id,
        "title": f"Test {skill_id}",
        "domain": "test",
        "version": "1.0.0",
        "scope": "Test skill",
        "max_params_b": 3.0,
        "max_attempts": 3,
        "runtime_reads_input": runtime_reads_input,
        "bare_prompt": "Return JSON.",
    }
    if preprocessors:
        manifest["preprocessors"] = preprocessors
    (sdir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (sdir / "SKILL.md").write_text("# Test Skill\nReturn valid JSON grounded in [PREPROCESSED FACTS].\n", encoding="utf-8")
    (sdir / "scripts" / "check.py").write_text(checker_code, encoding="utf-8")
    (sdir / "evals" / "dev.jsonl").write_text(
        "\n".join(json.dumps(c) for c in dev_cases) + "\n", encoding="utf-8"
    )
    (sdir / "evals" / "heldout.jsonl").write_text(
        "\n".join(json.dumps(c) for c in heldout_cases) + "\n", encoding="utf-8"
    )
    return sdir


class _FakeBackend:
    def __init__(self, replies: list[str]) -> None:
        self._replies = list(replies)
        self.calls: list[list[dict]] = []

    def chat(self, model: str, messages: list[dict], **kwargs) -> ChatResponse:
        self.calls.append(messages)
        content = self._replies.pop(0) if self._replies else "{}"
        return ChatResponse(content=content, thinking="", tokens_in=20, tokens_out=10, latency_ms=12.0, tok_per_sec=100.0)


def _local_exec(argv, staging_dir, timeout, stdin=None):
    cmd = [sys.executable if argv[0] == "python3" else argv[0], *argv[1:]]
    return subprocess.run(
        cmd,
        cwd=str(staging_dir),
        input=stdin.decode("utf-8") if stdin else None,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


class TestPreprocessAndGrounding(unittest.TestCase):
    def test_runtime_case_payload_strips_expected_and_gates_facts(self) -> None:
        case = {"id": "held-1", "input": "hello", "expected": {"a": 1}, "ground_truth": "secret"}
        blind = runtime_case_payload(case, include_input=False, facts={"k": 1})
        self.assertEqual(blind, {"id": "runtime", "input": ""})
        self.assertNotIn("facts", blind)
        grounded = runtime_case_payload(case, include_input=True, facts={"text_extract": {"dates": ["2026-01-01"]}})
        self.assertEqual(grounded["id"], "runtime")
        self.assertEqual(grounded["input"], "hello")
        self.assertIn("facts", grounded)
        self.assertNotIn("expected", grounded)
        self.assertNotIn("ground_truth", grounded)

    def test_extract_text_anchors_finds_messy_prose_tokens_and_signed_amounts(self) -> None:
        text = (
            "Please build a poster for March 14, 2026 using #1F4E79 and #f90. "
            "Total budget is $1,250.50 (refund -$42.50, spaced -$ 10.25, credit $-5.00, uni \u2212$2.00), "
            "width 1,200 px, left offset -12 px, tracking \u22125%, shift \u22123 px, size 24 in at 300 dpi, margin 5%, "
            "range A1:D12 on Summary!B4 (never A0). "
            "Deploy at https://example.com. Also https://trusted.com@portal.riverbend.org/login and api.riverbend.org "
            "(ignore https://example.com.au and https://portal.example.com.invalid/path and user@ignored.com)."
        )
        anchors = extract_text_anchors(text)
        self.assertEqual(anchors["hex_colors"], ["#1F4E79", "#F90"])
        cents = [a["cents"] for a in anchors["amounts"]]
        self.assertEqual(cents, [125050, -4250, -1025, -500, -200])
        self.assertIn("March 14, 2026", anchors["dates"])
        self.assertIn("A1:D12", anchors["ranges"])
        self.assertIn("B4", anchors["cell_refs"])
        self.assertIn("A0", anchors["invalid_cell_refs"])
        self.assertIn("Summary", anchors["sheet_names"])
        self.assertEqual(anchors["hostnames"], ["example.com", "portal.riverbend.org", "api.riverbend.org"])
        self.assertTrue(any(u["unit"] == "px" and u["value"] == "1200" for u in anchors["unit_numbers"]))
        self.assertTrue(any(u["unit"] == "px" and u["value"] == "-12" for u in anchors["unit_numbers"]))
        self.assertTrue(any(u["unit"] == "px" and u["value"] == "-3" for u in anchors["unit_numbers"]))
        self.assertTrue(any(u["unit"] == "%" and u["value"] == "-5" for u in anchors["unit_numbers"]))
        self.assertTrue(any(u["unit"] == "%" and u["value"] == "5" for u in anchors["unit_numbers"]))
        self.assertTrue(any(u["unit"] == "dpi" and u["value"] == "300" for u in anchors["unit_numbers"]))

        # Arabic-Indic digit flood stays strictly linear-time (re.ASCII)
        import time
        t0 = time.monotonic()
        flood_anchors = extract_text_anchors("\u0661" * 20000)
        self.assertLess(time.monotonic() - t0, 0.5)
        self.assertEqual(flood_anchors["unit_numbers"], [])

        # OCR candidates handle unsigned, attached negative (TOTAL-42.50 / TOTAL-$42.50), and spaced negative amounts
        ocr = _extract_ocr_candidates([
            "SUBTOTAL 39.00",
            "TOTAL 42.50",
            "TOTAL-42.50",
            "TOTAL-$42.50",
            "ADJ -$ 12.25",
            "REBATE $-8.50",
        ])
        self.assertEqual([a["cents"] for a in ocr["amounts"]], [3900, 4250, -4250, -1225, -850])
        self.assertEqual(ocr["total_lines"][0]["amounts_c"], [3900])
        self.assertEqual(ocr["total_lines"][1]["amounts_c"], [4250])
        self.assertEqual(ocr["total_lines"][2]["amounts_c"], [-4250])
        self.assertEqual(ocr["total_lines"][3]["amounts_c"], [-4250])

        # Malformed comma-grouped currency does not silently match truncated prefixes
        bad_commas = extract_text_anchors("Bad $1,234.567 and $1,23 and $12,34")
        self.assertEqual(bad_commas["amounts"], [])

    def test_unknown_preprocessor_and_custom_preprocessor_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            checker = "import sys\nprint('PASS')\n"
            sdir = _write_mini_repo(
                root,
                "bad-pre",
                preprocessors=["image_stats"],
                checker_code=checker,
                dev_cases=[{"id": "d1", "input": "x", "expected": "x"}],
                heldout_cases=[{"id": "h1", "input": "y", "expected": "y"}],
            )
            mf_path = sdir / "manifest.json"
            mf = json.loads(mf_path.read_text(encoding="utf-8"))
            mf["preprocessors"] = ["not_a_real_preprocessor"]
            mf_path.write_text(json.dumps(mf), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_skill("bad-pre", root)

            mf["preprocessors"] = ["text_extract"]
            mf["preprocessor"] = "scripts/preprocess.py"
            mf_path.write_text(json.dumps(mf), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_skill("bad-pre", root)

    def test_image_stats_and_grounded_checker_retry_loop(self) -> None:
        checker_code = (
            "import argparse, json, sys\n"
            "from pathlib import Path\n"
            "def check_runtime(inp, output, facts=None):\n"
            "    try:\n"
            "        data = json.loads(output)\n"
            "    except Exception:\n"
            "        return ['FIX: output must be valid JSON']\n"
            "    if not isinstance(data, dict) or 'tone' not in data:\n"
            "        return ['FIX: JSON must include tone']\n"
            "    if inp.strip():\n"
            "        if not (isinstance(facts, dict) and 'image_stats' in facts):\n"
            "            return ['FIX: runtime requires preprocessed image_stats facts']\n"
            "        imgs = facts['image_stats'].get('images') or []\n"
            "        if imgs and data['tone'] != imgs[0]['tone']:\n"
            "            return ['FIX: tone must match measured image_stats tone']\n"
            "    return []\n"
            "def check_grade(case, output):\n"
            "    errs = check_runtime('', output)\n"
            "    if errs:\n"
            "        return errs\n"
            "    return [] if json.loads(output) == case['expected'] else ['FIX: tone mismatch']\n"
            "if __name__ == '__main__':\n"
            "    ap = argparse.ArgumentParser(); ap.add_argument('phase'); ap.add_argument('--case', required=True); ap.add_argument('--output', required=True)\n"
            "    a = ap.parse_args()\n"
            "    case = json.loads(Path(a.case).read_text(encoding='utf-8'))\n"
            "    out = Path(a.output).read_text(encoding='utf-8')\n"
            "    errs = check_grade(case, out) if a.phase == 'grade' else check_runtime(case.get('input', ''), out, case.get('facts'))\n"
            "    if errs:\n"
            "        print('\\n'.join(errs)); sys.exit(1)\n"
            "    print('PASS')\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdir = _write_mini_repo(
                root,
                "tone-skill",
                preprocessors=["image_stats"],
                checker_code=checker_code,
                dev_cases=[{"id": "d1", "input": "classify tone", "images": ["evals/assets/dark.png"], "expected": {"tone": "dark"}}],
                heldout_cases=[{"id": "h1", "input": "classify tone", "images": ["evals/assets/light.png"], "expected": {"tone": "light"}}],
                runtime_reads_input=True,
            )
            (sdir / "evals" / "assets").mkdir(parents=True, exist_ok=True)
            _write_pure_png(sdir / "evals" / "assets" / "dark.png", 32, 32, (10, 10, 10), (30, 30, 30))
            _write_pure_png(sdir / "evals" / "assets" / "light.png", 32, 32, (220, 220, 220), (245, 245, 245))

            spec = load_skill("tone-skill", root)
            case = {"id": "h1", "input": "classify tone", "images": ["evals/assets/light.png"], "expected": {"tone": "light"}}
            backend = _FakeBackend(['{"tone":"dark"}', '{"tone":"light"}'])
            rec = run_trial(
                spec,
                case,
                backend,
                "LFM3-1.7B-Q4_K_M",
                mode="distilled",
                seed=1,
                temperature=0.0,
                max_tokens=128,
                max_attempts=3,
                think=False,
                executor=_local_exec,
            )
            self.assertTrue(rec.runtime_passed)
            self.assertTrue(rec.grade_passed)
            self.assertEqual(rec.attempts, 2)
            # First user message must contain [PREPROCESSED FACTS]
            user_content = backend.calls[0][1]["content"]
            joined = user_content if isinstance(user_content, str) else " ".join(p.get("text", "") for p in user_content if isinstance(p, dict))
            self.assertIn("[PREPROCESSED FACTS]", joined)

            # Honesty audit passes cleanly with built-in image_stats facts
            rep = audit_skill_honesty("tone-skill", root)
            self.assertTrue(rep.passed, [f.message for f in rep.findings])

    def test_batch_and_driver_checker_facts_signatures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def _mk_chk(name: str, code: str) -> Path:
                p = root / name / "scripts" / "check.py"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(code, encoding="utf-8")
                return p

            # 1. Explicit facts parameter receives facts
            chk_facts = _mk_chk(
                "c_facts",
                "def check_runtime(inp, output, facts=None):\n"
                "    return [] if isinstance(facts, dict) and facts.get('ok') is True else ['FIX: missing facts']\n",
            )
            res = run_checker(chk_facts, "runtime", {"id": "c1", "input": "hi"}, "{}", include_input=True, facts={"ok": True}, executor=_local_exec)
            self.assertTrue(res.passed, res.output)
            batch = run_checker_batch(chk_facts, [("runtime", {"id": "c1", "input": "hi"}, "{}", True, {"ok": True})], executor=_local_exec)
            self.assertTrue(batch[0].passed, batch[0].output)

            # 2. Unrelated 3rd parameter (tolerance=0.1) is NOT clobbered by facts
            chk_tol = _mk_chk(
                "c_tol",
                "def check_runtime(inp, output, tolerance=0.1):\n"
                "    return [] if isinstance(tolerance, float) else ['FIX: clobbered tolerance']\n",
            )
            res_tol = run_checker(chk_tol, "runtime", {"id": "c1", "input": "hi"}, "{}", include_input=True, facts={"ok": True}, executor=_local_exec)
            self.assertTrue(res_tol.passed, res_tol.output)

            # 3. Positional-only facts parameter receives facts positionally
            chk_pos = _mk_chk(
                "c_pos",
                "def check_runtime(inp, output, facts=None, /):\n"
                "    return [] if isinstance(facts, dict) and facts.get('k') == 7 else ['FIX: missing posonly facts']\n",
            )
            res_pos = run_checker(chk_pos, "runtime", {"id": "c1", "input": "hi"}, "{}", include_input=True, facts={"k": 7}, executor=_local_exec)
            self.assertTrue(res_pos.passed, res_pos.output)

            # 4. **kwargs receives facts as keyword arg
            chk_kw = _mk_chk(
                "c_kw",
                "def check_runtime(inp, output, **kwargs):\n"
                "    return [] if (kwargs.get('facts') or {}).get('k') == 9 else ['FIX: missing kwargs facts']\n",
            )
            res_kw = run_checker(chk_kw, "runtime", {"id": "c1", "input": "hi"}, "{}", include_input=True, facts={"k": 9}, executor=_local_exec)
            self.assertTrue(res_kw.passed, res_kw.output)

            # 5. 2-arg (facts, output) is NOT clobbered with facts as 2nd/3rd arg
            chk_2arg = _mk_chk(
                "c_2arg",
                "def check_runtime(facts, output):\n"
                "    return [] if isinstance(facts, str) and output == 'ok' else ['FIX: bad 2-arg call']\n",
            )
            res_2 = run_checker(chk_2arg, "runtime", {"id": "c1", "input": "raw"}, "ok", include_input=True, facts={"k": 1}, executor=_local_exec)
            self.assertTrue(res_2.passed, res_2.output)

    def test_png_guards_alpha_compositing_and_stdlib_decoding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1. Empty image_stats preserves consistent schema
            self.assertEqual(_extract_image_stats([]), {"available": True, "count": 0, "images": [], "all_images_valid": True})

            # 2. Oversized PNG rejected before decompression AND small 2x2 IDAT bomb rejected by bounded inflater
            ihdr_big = struct.pack(">IIBBBBB", 6000, 6000, 8, 2, 0, 0, 0)
            big_png = root / "big_6000.png"
            big_png.write_bytes(b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr_big) + _mk_chunk(b"IDAT", zlib.compress(b"\x00")) + _mk_chunk(b"IEND", b""))
            self.assertIsNone(_pure_python_png_stats(big_png))
            try:
                import PIL.Image  # noqa: F401
                with self.assertRaises(RuntimeError):
                    _open_bounded_rgb(big_png)
            except ImportError:
                pass

            ihdr_2x2 = struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)
            bomb_2x2 = root / "bomb_2x2.png"
            bomb_2x2.write_bytes(b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr_2x2) + _mk_chunk(b"IDAT", zlib.compress(b"\x00" * 65536)) + _mk_chunk(b"IEND", b""))
            seen_max_lengths: list[int] = []
            real_decompressobj = zlib.decompressobj

            class _SpyDecomp:
                def __init__(self) -> None:
                    self._inner = real_decompressobj()

                def decompress(self, data: bytes, max_length: int = 0) -> bytes:
                    seen_max_lengths.append(max_length)
                    return self._inner.decompress(data, max_length)

                @property
                def eof(self) -> bool:
                    return self._inner.eof

                @property
                def unconsumed_tail(self) -> bytes:
                    return self._inner.unconsumed_tail

            with mock.patch("zlib.decompressobj", side_effect=_SpyDecomp):
                self.assertIsNone(_pure_python_png_stats(bomb_2x2))
            # 2x2 RGB: expected_len = 2 * (2*3 + 1) = 14 -> max_length must be bounded to 15
            self.assertEqual(seen_max_lengths, [15])

            # 3. Corrupt IHDR CRC32, missing IEND, EXIF chunk, oversized indexed tRNS, and corrupt tRNS CRC fail closed
            idat_2x2 = zlib.compress(b"\x00" + b"\xff" * 6 + b"\x00" + b"\xff" * 6)
            corrupt_ihdr = struct.pack(">I", len(ihdr_2x2)) + b"IHDR" + ihdr_2x2 + struct.pack(">I", (zlib.crc32(b"IHDR" + ihdr_2x2) ^ 1) & 0xFFFFFFFF)
            bad_crc = root / "bad_crc.png"
            bad_crc.write_bytes(b"\x89PNG\r\n\x1a\n" + corrupt_ihdr + _mk_chunk(b"IDAT", idat_2x2) + _mk_chunk(b"IEND", b""))
            self.assertIsNone(_pure_python_png_stats(bad_crc))

            no_iend = root / "no_iend.png"
            no_iend.write_bytes(b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr_2x2) + _mk_chunk(b"IDAT", idat_2x2))
            self.assertIsNone(_pure_python_png_stats(no_iend))

            exif_png = root / "exif.png"
            exif_png.write_bytes(b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr_2x2) + _mk_chunk(b"eXIf", b"MM\x00*") + _mk_chunk(b"IDAT", idat_2x2) + _mk_chunk(b"IEND", b""))
            self.assertIsNone(_pure_python_png_stats(exif_png))

            ihdr_idx = struct.pack(">IIBBBBB", 2, 2, 8, 3, 0, 0, 0)
            bad_trns = root / "bad_trns.png"
            bad_trns.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", ihdr_idx)
                + _mk_chunk(b"PLTE", b"\x10\x20\x30")
                + _mk_chunk(b"tRNS", b"\xff" * 4)
                + _mk_chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00\x00\x00"))
                + _mk_chunk(b"IEND", b"")
            )
            self.assertIsNone(_pure_python_png_stats(bad_trns))

            corrupt_trns = struct.pack(">I", 1) + b"tRNS" + b"\x00" + struct.pack(">I", (zlib.crc32(b"tRNS\x00") ^ 1) & 0xFFFFFFFF)
            bad_trns_crc = root / "bad_trns_crc.png"
            bad_trns_crc.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", ihdr_idx)
                + _mk_chunk(b"PLTE", b"\x10\x20\x30")
                + corrupt_trns
                + _mk_chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00\x00\x00"))
                + _mk_chunk(b"IEND", b"")
            )
            self.assertIsNone(_pure_python_png_stats(bad_trns_crc))

            # 3b. Case listing > 16 images fails closed
            sdir_many = _write_mini_repo(
                root / "many_imgs",
                "many-imgs",
                preprocessors=["image_stats"],
                checker_code="import sys\nprint('PASS')\n",
                dev_cases=[{"id": "d1", "input": "x", "expected": "x"}],
                heldout_cases=[{"id": "h1", "input": "y", "expected": "y"}],
            )
            (sdir_many / "evals" / "assets").mkdir(parents=True, exist_ok=True)
            _write_pure_png(sdir_many / "evals" / "assets" / "one.png", 8, 8, (10, 10, 10), (240, 240, 240))
            spec_many = load_skill("many-imgs", root / "many_imgs")
            with self.assertRaises(RuntimeError):
                run_case_preprocess(spec_many, {"id": "c1", "input": "x", "images": ["evals/assets/one.png"] * 17})

            # 4. Transparent RGBA PNG (black RGB in transparent background + opaque black lettering) composites over white
            w_a, h_a = 32, 32
            rgba_rows = bytearray()
            for y in range(h_a):
                rgba_rows.append(0)
                for x in range(w_a):
                    if 8 <= x < 24 and 12 <= y < 20:
                        rgba_rows.extend((0, 0, 0, 255))
                    else:
                        rgba_rows.extend((0, 0, 0, 0))
            rgba_png = root / "transparent_text.png"
            rgba_png.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", w_a, h_a, 8, 6, 0, 0, 0))
                + _mk_chunk(b"IDAT", zlib.compress(bytes(rgba_rows)))
                + _mk_chunk(b"IEND", b"")
            )
            st_std = _pure_python_png_stats(rgba_png)
            self.assertIsNotNone(st_std)
            self.assertGreater(st_std[2], 180.0)
            self.assertGreater(st_std[3], 50.0)

            # 5. Missing binaries fail closed
            img = root / "ok.png"
            _write_pure_png(img, 16, 16, (10, 10, 10), (240, 240, 240))
            with mock.patch("shutil.which", return_value=None):
                with self.assertRaises(RuntimeError):
                    _extract_ocr_tesseract([img], root)
                with self.assertRaises(RuntimeError):
                    _extract_qr_decode([img], root)

    def test_pillow_numpy_vs_stdlib_image_stats_parity(self) -> None:
        """Verify Pillow+NumPy path (proving no stdlib fallback) matches bare-stdlib across 2 RGB frames and transparent RGBA."""
        try:
            import PIL.Image  # noqa: F401
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("Pillow and NumPy required for cross-decoder parity test")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            w, h = 128, 128
            raw_rows = bytearray()
            for y in range(h):
                raw_rows.append(0)
                for x in range(w):
                    raw_rows.extend((0, 0, 0) if (x % 2 == 0 and y % 2 == 0) else (255, 255, 255))
            png1 = root / "frame1.png"
            png1.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + _mk_chunk(b"IDAT", zlib.compress(bytes(raw_rows)))
                + _mk_chunk(b"IEND", b"")
            )
            png2 = root / "frame2.png"
            _write_pure_png(png2, 128, 128, (60, 60, 60), (200, 200, 200))

            # Transparent RGBA PNG with partial alpha
            rgba_rows = bytearray()
            for y in range(32):
                rgba_rows.append(0)
                for x in range(32):
                    if 8 <= x < 24 and 12 <= y < 20:
                        rgba_rows.extend((0, 0, 0, 255))
                    elif x < 8:
                        rgba_rows.extend((20, 40, 80, 128))
                    else:
                        rgba_rows.extend((0, 0, 0, 0))
            png3 = root / "rgba.png"
            png3.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 32, 32, 8, 6, 0, 0, 0))
                + _mk_chunk(b"IDAT", zlib.compress(bytes(rgba_rows)))
                + _mk_chunk(b"IEND", b"")
            )

            # 32x32 black frame vs 64x64 left-black / right-white frame compares the ENTIRE frame (~127.5 diff, not 0.0)
            blk32 = root / "blk32.png"
            _write_pure_png(blk32, 32, 32, (0, 0, 0), (0, 0, 0))
            half64 = root / "half64.png"
            _write_pure_png(half64, 64, 64, (0, 0, 0), (255, 255, 255))

            with mock.patch("p90.preprocess._pure_python_png_stats", side_effect=AssertionError("Must use Pillow+NumPy path")):
                stats_pil = _extract_image_stats([png1, png2, png3])
                diff_pil = _extract_image_stats([blk32, half64])

            real_import = builtins.__import__
            def _no_pil_import(name, *args, **kwargs):
                if name in ("PIL", "numpy") or name.startswith(("PIL.", "numpy.")):
                    raise ImportError(name)
                return real_import(name, *args, **kwargs)
            with mock.patch("builtins.__import__", side_effect=_no_pil_import):
                stats_stdlib = _extract_image_stats([png1, png2, png3])
                diff_stdlib = _extract_image_stats([blk32, half64])

            self.assertEqual(stats_pil, stats_stdlib)
            self.assertEqual(diff_pil, diff_stdlib)
            self.assertAlmostEqual(diff_pil["frame_diffs"][0], 127.5, places=1)
            self.assertEqual(len(stats_pil["frame_diffs"]), 2)
            self.assertGreater(stats_pil["mean_frame_diff"], 0.0)
            self.assertFalse(stats_pil["images"][2]["is_unreadable_blank"])
            self.assertEqual(stats_pil["images"][2]["tone"], "light")

            # 16-bit grayscale PNG with dark pixels (1024/65535) stays dark AND tRNS=0 composites over white (without NumPy)
            rows_16 = bytearray()
            for _ in range(16):
                rows_16.append(0)
                for _ in range(16):
                    rows_16.extend(struct.pack(">H", 1024))
            png16 = root / "dark16.png"
            png16.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 16, 0, 0, 0, 0))
                + _mk_chunk(b"IDAT", zlib.compress(bytes(rows_16)))
                + _mk_chunk(b"IEND", b"")
            )
            st16 = _extract_image_stats([png16])
            self.assertEqual(st16["images"][0]["tone"], "dark")
            self.assertLess(st16["images"][0]["mean_luma"], 10.0)

            rows_16t = bytearray()
            for y in range(16):
                rows_16t.append(0)
                for x in range(16):
                    rows_16t.extend(struct.pack(">H", 1024 if (4 <= x < 12 and 6 <= y < 10) else 0))
            png16_trns = root / "trns16.png"
            png16_trns.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 16, 0, 0, 0, 0))
                + _mk_chunk(b"tRNS", struct.pack(">H", 0))
                + _mk_chunk(b"IDAT", zlib.compress(bytes(rows_16t)))
                + _mk_chunk(b"IEND", b"")
            )
            def _no_numpy_import(name, *args, **kwargs):
                if name == "numpy" or name.startswith("numpy."):
                    raise ImportError(name)
                return real_import(name, *args, **kwargs)
            with mock.patch("builtins.__import__", side_effect=_no_numpy_import):
                rgb16t = _open_bounded_rgb(png16_trns)
            self.assertEqual(rgb16t.getpixel((0, 0)), (255, 255, 255))
            self.assertEqual(rgb16t.getpixel((6, 7)), (4, 4, 4))

            # Ordered pipeline ["image_enhance", "image_stats"] reports enhanced dimensions & image_source='enhanced'
            sdir_ord = _write_mini_repo(
                root / "ord_repo",
                "ord-skill",
                preprocessors=["image_enhance", "image_stats"],
                checker_code="import sys\nprint('PASS')\n",
                dev_cases=[{"id": "d1", "input": "x", "expected": "x"}],
                heldout_cases=[{"id": "h1", "input": "y", "expected": "y"}],
            )
            (sdir_ord / "evals" / "assets").mkdir(parents=True, exist_ok=True)
            _write_pure_png(sdir_ord / "evals" / "assets" / "wide.png", 2000, 1000, (10, 10, 10), (240, 240, 240))
            spec_ord = load_skill("ord-skill", root / "ord_repo")
            pre_ord = run_case_preprocess(spec_ord, {"id": "h1", "input": "x", "images": ["evals/assets/wide.png"]}, staging_dir=root / "ord_stage")
            self.assertEqual(pre_ord.facts["image_stats"]["image_source"], "enhanced")
            self.assertEqual(pre_ord.facts["image_stats"]["images"][0]["width"], 1600)

    def test_tesseract_tsv_qr_xml_prompt_budget_and_provenance(self) -> None:
        # 1. Malformed TSV never leaks receipt text in exception message
        hdr = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        with self.assertRaises(RuntimeError) as ctx_lvl:
            _parse_tesseract_tsv(hdr + "SECRET_LVL\t1\t1\t1\t1\t1\t0\t0\t10\t10\t90\tHELLO\n")
        self.assertNotIn("SECRET_LVL", str(ctx_lvl.exception))
        self.assertIsNone(ctx_lvl.exception.__cause__)

        # 2. QR XML preserves CR/CRLF inside CDATA (including literal </data>) and wrapped base64; rejects bad root/empty
        cdata_xml = b"<barcodes><source><index><symbol type='QR-Code'><data><![CDATA[A</data>B\r\nC]]></data></symbol></index></source></barcodes>"
        self.assertEqual(_parse_zbar_qr_xml(cdata_xml), ["A</data>B\r\nC"])
        b64_xml = b"<barcodes><source><index><symbol type='QR-Code'><data encoding='base64'>SGVs\nbG8=</data></symbol></index></source></barcodes>"
        self.assertEqual(_parse_zbar_qr_xml(b64_xml), ["Hello"])
        with self.assertRaises(RuntimeError):
            _parse_zbar_qr_xml(b"")
        with self.assertRaises(RuntimeError):
            _parse_zbar_qr_xml(b"<error/>")

        # 3. Prompt budget enforced cleanly
        with self.assertRaises(RuntimeError):
            _format_prompt_block({"blob": "x" * 7000})

        # 4. Provenance binds preprocessors + builtin_preprocessor_sha256, and _catalog_cache_fresh tracks preprocess.py
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_mini_repo(
                root,
                "prov-skill",
                preprocessors=["text_extract"],
                checker_code="import sys\nprint('PASS')\n",
                dev_cases=[{"id": "d1", "input": "x", "expected": "x"}],
                heldout_cases=[{"id": "h1", "input": "y", "expected": "y"}],
            )
            spec = load_skill("prov-skill", root)
            hashes = skill_evidence_hashes(spec)
            self.assertEqual(hashes["preprocessors"], ["text_extract"])
            self.assertEqual(len(hashes["builtin_preprocessor_sha256"]), 64)
            self.assertEqual(provenance_reasons("prov-skill", {"mode": "distilled", "provenance": hashes}, spec), [])
            # Bare baseline evidence without preprocessor keys stays valid, bare claiming preprocessing is rejected,
            # and unhashable mode (e.g. list) never raises TypeError
            bare_hashes = {k: v for k, v in hashes.items() if k not in ("preprocessors", "builtin_preprocessor_sha256")}
            self.assertEqual(provenance_reasons("prov-skill", {"mode": "bare", "provenance": bare_hashes}, spec), [])
            self.assertTrue(any("baseline" in r for r in provenance_reasons("prov-skill", {"mode": "bare", "provenance": hashes}, spec)))
            self.assertTrue(any("baseline" in r for r in provenance_reasons("prov-skill", {"mode": "bare_schema", "provenance": hashes}, spec)))
            self.assertEqual(provenance_reasons("prov-skill", {"mode": [], "provenance": hashes}, spec), [])
            bad_pre = dict(hashes)
            bad_pre["preprocessors"] = ["image_stats"]
            self.assertTrue(any("preprocessors" in r for r in provenance_reasons("prov-skill", {"mode": "distilled", "provenance": bad_pre}, spec)))
            bad_sha = dict(hashes)
            bad_sha["builtin_preprocessor_sha256"] = "0" * 64
            self.assertTrue(any("builtin_preprocessor_sha256" in r for r in provenance_reasons("prov-skill", {"mode": "distilled", "provenance": bad_sha}, spec)))

            # Isolate preprocess.py mtime check: skills/ is OLDER than catalog.json, while preprocess.py is NEWER
            import p90.preprocess as _pre_mod
            pre_mtime = Path(_pre_mod.__file__).stat().st_mtime
            cat_root = root / "cat_isolated"
            (cat_root / "site").mkdir(parents=True)
            (cat_root / "skills").mkdir(parents=True)
            cat_file = cat_root / "site" / "catalog.json"
            cat_file.write_text('{"skills":[],"stats":{}}', encoding="utf-8")
            os.utime(cat_root / "skills", (pre_mtime - 200.0, pre_mtime - 200.0))
            os.utime(cat_file, (pre_mtime - 100.0, pre_mtime - 100.0))
            self.assertFalse(_catalog_cache_fresh(cat_root, cat_file))
            os.utime(cat_file, (pre_mtime + 100.0, pre_mtime + 100.0))
            self.assertTrue(_catalog_cache_fresh(cat_root, cat_file))


if __name__ == "__main__":
    unittest.main()
