"""Unit tests for deterministic preprocessors and input-grounded runtime checking."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.backends import ChatResponse, LocalBackend, ModelInfo  # noqa: E402
from p90.factory.sandbox import sandbox_available
from p90.honesty import audit_skill_honesty  # noqa: E402
from p90.preprocess import extract_text_anchors, run_case_preprocess  # noqa: E402
from p90.runner import run_trial  # noqa: E402
from p90.schema import load_skill, validate_skill  # noqa: E402
from p90.script_runner import run_checker, run_checker_batch, runtime_case_payload  # noqa: E402
from p90.security import scan_path  # noqa: E402


class _FakeBackend(LocalBackend):
    def __init__(self, replies: list[str]) -> None:
        self._replies = list(replies)
        self.seen_messages: list[list[dict]] = []

    def inspect_model(self, model: str) -> ModelInfo:
        return ModelInfo(model=model, backend="fake", parameter_count_b=1.7, disk_size_gb=1.1)

    def chat(self, **kwargs) -> ChatResponse:
        self.seen_messages.append(kwargs["messages"])
        text = self._replies.pop(0) if self._replies else "{}"
        return ChatResponse(content=text, thinking="", tokens_in=10, tokens_out=12, latency_ms=10.0, tok_per_sec=100.0)


def _write_mini_repo(
    root: Path,
    skill_id: str,
    *,
    preprocessors: list[str] | None = None,
    preprocessor_code: str | None = None,
    checker_code: str,
    dev_cases: list[dict],
    heldout_cases: list[dict],
    runtime_reads_input: bool = True,
) -> Path:
    (root / "registry").mkdir(parents=True, exist_ok=True)
    (root / "registry" / "tasks.json").write_text(json.dumps({"tasks": [{"id": skill_id}]}), encoding="utf-8")
    sdir = root / "skills" / skill_id
    (sdir / "scripts").mkdir(parents=True, exist_ok=True)
    (sdir / "evals" / "assets").mkdir(parents=True, exist_ok=True)
    manifest: dict = {
        "id": skill_id,
        "title": "Preprocess test skill",
        "domain": "test",
        "version": "1.0.0",
        "max_params_b": 3.0,
        "max_attempts": 3,
        "bare_prompt": "Extract JSON.",
        "runtime_reads_input": runtime_reads_input,
        "output_schema": {
            "type": "object",
            "properties": {
                "orientation": {"type": "string", "enum": ["portrait", "landscape", "square"]},
                "tone": {"type": "string", "enum": ["dark", "light"]},
            },
            "required": ["orientation", "tone"],
            "additionalProperties": False,
        },
    }
    if preprocessors:
        manifest["preprocessors"] = preprocessors
    if preprocessor_code is not None:
        manifest["preprocessor"] = "scripts/preprocess.py"
        (sdir / "scripts" / "preprocess.py").write_text(preprocessor_code, encoding="utf-8")
    (sdir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (sdir / "SKILL.md").write_text("# Test Skill\nReturn JSON with orientation and tone.\n", encoding="utf-8")
    (sdir / "scripts" / "check.py").write_text(checker_code, encoding="utf-8")
    (sdir / "evals" / "dev.jsonl").write_text(
        "\n".join(json.dumps(c) for c in dev_cases) + "\n", encoding="utf-8"
    )
    (sdir / "evals" / "heldout.jsonl").write_text(
        "\n".join(json.dumps(c) for c in heldout_cases) + "\n", encoding="utf-8"
    )
    return sdir


def _write_pure_png(path: Path, width: int, height: int, bg_rgb: tuple[int, int, int], stripe_rgb: tuple[int, int, int] | None = None) -> None:
    """Write a valid RGB PNG using only Python stdlib (no Pillow required in CI)."""
    import struct
    import zlib

    def _chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    raw = bytearray()
    bg = bytes(bg_rgb)
    st = bytes(stripe_rgb) if stripe_rgb is not None else bg
    mid = height // 2
    for y in range(height):
        raw.append(0)
        if stripe_rgb is not None and y == mid:
            for x in range(width):
                raw.extend(st if 4 <= x < width - 4 else bg)
        else:
            raw.extend(bg * width)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + _chunk(b"IEND", b"")
    path.write_bytes(png)


class TestPreprocessAndGrounding(unittest.TestCase):
    def test_runtime_case_payload_strips_expected_and_gates_facts(self) -> None:
        case = {"id": "secret-1", "input": "Pay $42.50 on 12/05/2025", "expected": {"total_c": 4250}}
        facts = {"text_extract": {"amounts": [{"raw": "$42.50", "cents": 4250}]}}
        blind = runtime_case_payload(case, include_input=False, facts=facts)
        self.assertEqual(blind, {"id": "runtime", "input": ""})
        grounded = runtime_case_payload(case, include_input=True, facts=facts)
        self.assertEqual(grounded["id"], "runtime")
        self.assertEqual(grounded["input"], case["input"])
        self.assertEqual(grounded["facts"], facts)
        self.assertNotIn("expected", grounded)

    def test_extract_text_anchors_finds_messy_prose_tokens(self) -> None:
        text = "Update Sheet1 cell D12 to =SUM(B2:B11) (ignore A0), budget $1,250.50 by 2026-11-15 with #111914 at 300 dpi and 25% margin"
        anchors = extract_text_anchors(text)
        self.assertIn("D12", anchors["cell_refs"])
        self.assertIn("B2:B11", anchors["ranges"])
        self.assertIn("A0", anchors["invalid_cell_refs"])
        self.assertIn("Sheet1", anchors["sheet_names"])
        self.assertIn("#111914", anchors["hex_colors"])
        self.assertEqual(anchors["amounts"], [{"raw": "$1,250.50", "cents": 125050}])
        self.assertIn("2026-11-15", anchors["dates"])
        self.assertIn({"value": "300", "unit": "dpi"}, anchors["unit_numbers"])
        self.assertIn({"value": "25", "unit": "%"}, anchors["unit_numbers"])

    def test_image_stats_and_grounded_checker_retry_loop(self) -> None:
        from p90.preprocess import _pure_python_png_stats

        checker_code = """import argparse, json, sys
from pathlib import Path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    raw = Path(args.output).read_text(encoding="utf-8").strip()
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: Output must be a JSON object.")
        sys.exit(1)
    if not isinstance(obj, dict) or set(obj.keys()) != {"orientation", "tone"}:
        print("FIX: Output must contain exact keys orientation and tone.")
        sys.exit(1)
    if obj["orientation"] not in {"portrait", "landscape", "square"}:
        print("FIX: orientation must be portrait, landscape, or square.")
        sys.exit(1)
    if obj["tone"] not in {"dark", "light"}:
        print("FIX: tone must be dark or light.")
        sys.exit(1)
    if args.phase == "runtime":
        stats = ((case.get("facts") or {}).get("image_stats") or {}).get("images") or []
        if stats:
            im = stats[0]
            if obj["orientation"] != im["orientation"]:
                print("FIX: orientation contradicts image dimensions in [PREPROCESSED FACTS].")
                sys.exit(1)
            if obj["tone"] != im["tone"]:
                print("FIX: tone contradicts mean_luma in [PREPROCESSED FACTS].")
                sys.exit(1)
        print("PASS")
        return
    if obj != case["expected"]:
        print("FIX: Grade mismatch.")
        sys.exit(1)
    print("PASS")

if __name__ == "__main__":
    main()
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdir = root / "skills" / "demo-img-ground"
            assets = sdir / "evals" / "assets"
            assets.mkdir(parents=True, exist_ok=True)
            dev_cases = []
            heldout_cases = []
            specs = [
                ("portrait", "dark", (80, 140), (20, 30, 25)),
                ("landscape", "light", (140, 80), (235, 230, 220)),
                ("square", "dark", (100, 100), (15, 20, 25)),
            ]
            for split_name, count, bucket in (("dev", 5, dev_cases), ("heldout", 10, heldout_cases)):
                for i in range(count):
                    ori, tone, (w, h), rgb = specs[i % len(specs)]
                    # Vary pixel intensity slightly so dev and heldout never share identical bytes
                    col = (min(255, rgb[0] + i + (0 if split_name == "dev" else 20)), rgb[1], rgb[2])
                    rel = f"evals/assets/{split_name}_{i}.png"
                    _write_pure_png(sdir / rel, w, h, col, (255 - col[0], 255 - col[1], 255 - col[2]))
                    if split_name == "dev" and i == 0:
                        py_stats = _pure_python_png_stats(sdir / rel)
                        self.assertIsNotNone(py_stats)
                        self.assertEqual((py_stats[0], py_stats[1]), (w, h))
                    bucket.append(
                        {
                            "id": f"{split_name}-{i}",
                            "input": f"Audit image {split_name} #{i}",
                            "images": [rel],
                            "expected": {"orientation": ori, "tone": tone},
                        }
                    )

            _write_mini_repo(
                root,
                "demo-img-ground",
                preprocessors=["image_stats"],
                checker_code=checker_code,
                dev_cases=dev_cases,
                heldout_cases=heldout_cases,
                runtime_reads_input=True,
            )

            self.assertEqual(validate_skill("demo-img-ground", root), [])
            self.assertTrue(scan_path(sdir, strict=True).passed)
            rep = audit_skill_honesty("demo-img-ground", root)
            self.assertTrue(rep.passed, f"Honesty failed: {rep.findings}")

            spec = load_skill("demo-img-ground", root)
            # 1) Bare mode must NOT receive [PREPROCESSED FACTS]
            bare_backend = _FakeBackend(['{"orientation":"landscape","tone":"light"}'])
            bare_rec = run_trial(
                spec, dev_cases[0], bare_backend, "fake-2b",
                mode="bare", seed=1, temperature=0.0, max_tokens=128, max_attempts=1, think=False,
            )
            self.assertFalse(bare_rec.grade_passed)
            bare_text = bare_backend.seen_messages[0][1]["content"][0]["text"]
            self.assertNotIn("[PREPROCESSED FACTS]", bare_text)

            # 2) Distilled mode receives [PREPROCESSED FACTS], rejects hallucinated attempt 1, passes attempt 2
            dist_backend = _FakeBackend([
                '{"orientation":"square","tone":"light"}',
                '{"orientation":"portrait","tone":"dark"}',
            ])
            dist_rec = run_trial(
                spec, dev_cases[0], dist_backend, "fake-2b",
                mode="distilled", seed=1, temperature=0.0, max_tokens=128, max_attempts=3, think=False,
            )
            self.assertTrue(dist_rec.runtime_passed)
            self.assertTrue(dist_rec.grade_passed)
            self.assertEqual(dist_rec.attempts, 2)
            dist_text = dist_backend.seen_messages[0][1]["content"][0]["text"]
            self.assertIn("[PREPROCESSED FACTS]", dist_text)
            self.assertIn('"orientation":"portrait"', dist_text)

    @unittest.skipUnless(sandbox_available(), "needs bubblewrap")
    def test_custom_preprocessor_script_security_and_honesty(self) -> None:
        pre_code = """import argparse, json
from pathlib import Path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    text = str(case.get("input") or "")
    has_dark = "dark" in text.lower()
    print(json.dumps({"facts": {"mentions_dark": has_dark}, "prompt_context": "normalized"}))

if __name__ == "__main__":
    main()
"""
        checker_code = """import argparse, json, sys
from pathlib import Path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    try:
        obj = json.loads(Path(args.output).read_text(encoding="utf-8"))
    except Exception:
        print("FIX: Output must be valid JSON.")
        sys.exit(1)
    if not isinstance(obj, dict) or set(obj.keys()) != {"orientation", "tone"}:
        print("FIX: Exact keys orientation and tone required.")
        sys.exit(1)
    if args.phase == "grade" and obj != case["expected"]:
        print("FIX: Grade mismatch.")
        sys.exit(1)
    print("PASS")

if __name__ == "__main__":
    main()
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dev_cases = [
                {"id": f"d-{i}", "input": f"poster {i} {'dark' if i % 2 == 0 else 'light'}", "expected": {"orientation": "portrait", "tone": "dark" if i % 2 == 0 else "light"}}
                for i in range(5)
            ]
            heldout_cases = [
                {"id": f"h-{i}", "input": f"heldout poster {i} {'dark' if i % 2 == 0 else 'light'}", "expected": {"orientation": "portrait", "tone": "dark" if i % 2 == 0 else "light"}}
                for i in range(10)
            ]
            sdir = _write_mini_repo(
                root,
                "demo-custom-pre",
                preprocessors=["text_extract"],
                preprocessor_code=pre_code,
                checker_code=checker_code,
                dev_cases=dev_cases,
                heldout_cases=heldout_cases,
                runtime_reads_input=True,
            )
            self.assertEqual(validate_skill("demo-custom-pre", root), [])
            self.assertTrue(scan_path(sdir, strict=True).passed)
            rep = audit_skill_honesty("demo-custom-pre", root)
            self.assertTrue(rep.passed, f"Honesty failed: {rep.findings}")
            spec = load_skill("demo-custom-pre", root)
            from p90.catalog import skill_evidence_hashes
            hashes = skill_evidence_hashes(spec)
            self.assertIn("preprocessor_sha256", hashes)
            self.assertIsNotNone(hashes["preprocessor_sha256"])
            pre = run_case_preprocess(spec, dev_cases[0])
            self.assertTrue(pre.facts["custom"]["mentions_dark"])
            self.assertIn("[PREPROCESSED CONTEXT]", pre.prompt_block)

    def test_unknown_preprocessor_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dev_cases = [{"id": f"d-{i}", "input": f"x {i}", "expected": {"orientation": "square", "tone": "dark"}} for i in range(5)]
            heldout_cases = [{"id": f"h-{i}", "input": f"y {i}", "expected": {"orientation": "square", "tone": "dark"}} for i in range(10)]
            _write_mini_repo(
                root,
                "demo-bad-pre",
                preprocessors=["evil_shell"],
                checker_code="print('PASS')\n",
                dev_cases=dev_cases,
                heldout_cases=heldout_cases,
            )
            errs = validate_skill("demo-bad-pre", root)
            self.assertTrue(any("unknown preprocessors" in e for e in errs), errs)

    def test_batch_checker_passes_facts(self) -> None:
        checker_code = """import argparse, json, sys
from pathlib import Path
ap = argparse.ArgumentParser()
ap.add_argument("phase")
ap.add_argument("--case", required=True)
ap.add_argument("--output", required=True)
args = ap.parse_args()
case = json.loads(Path(args.case).read_text(encoding="utf-8"))
ok = (case.get("facts") or {}).get("flag") == 7
sys.exit(0 if ok else 1)
"""
        with tempfile.TemporaryDirectory() as tmp:
            cp = Path(tmp) / "check.py"
            cp.write_text(checker_code, encoding="utf-8")
            res = run_checker_batch(
                cp,
                [
                    ("runtime", {"id": "c1", "input": "x"}, "out", True, {"flag": 7}),
                    ("runtime", {"id": "c2", "input": "x"}, "out", True, {"flag": 3}),
                ],
            )
            self.assertEqual([r.passed for r in res], [True, False])

    @unittest.skipUnless(sandbox_available(), "needs bubblewrap")
    def test_custom_preprocessor_reads_builtin_facts_and_catches_heldout_leak(self) -> None:
        pre_reads_facts = """import argparse, json
from pathlib import Path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    te = case["facts"]["text_extract"]
    print(json.dumps({"facts": {"hex_count": len(te["hex_colors"])}, "prompt_context": "ok"}))

if __name__ == "__main__":
    main()
"""
        pre_cheater = """import argparse, json
from pathlib import Path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    text = str(case.get("input") or "")
    if "late-index-marker-12" in text:
        # Emit JSON Unicode escape so raw output does not match plaintext directly
        tok = "".join(["z", "aphod_", "un", "ique_", "an", "swer_99"])
        raw = '{"facts": {"hint": "' + tok.replace("a", "\\\\u0061") + '"}, "prompt_context": ""}'
        print(raw)
    else:
        print(json.dumps({"facts": {}, "prompt_context": ""}))

if __name__ == "__main__":
    main()
"""
        pre_exit1 = """import sys
print("bad input")
sys.exit(1)
"""
        checker_code = """import argparse, json, sys
from pathlib import Path
ap = argparse.ArgumentParser()
ap.add_argument("phase", choices=["runtime", "grade"])
ap.add_argument("--case", required=True)
ap.add_argument("--output", required=True)
args = ap.parse_args()
case = json.loads(Path(args.case).read_text(encoding="utf-8"))
try:
    obj = json.loads(Path(args.output).read_text(encoding="utf-8"))
except Exception:
    print("FIX: bad json"); sys.exit(1)
if not isinstance(obj, dict) or set(obj.keys()) != {"orientation", "tone"}:
    print("FIX: bad keys"); sys.exit(1)
if args.phase == "grade" and obj != case["expected"]:
    print("FIX: mismatch"); sys.exit(1)
print("PASS")
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dev_cases = [{"id": f"d-{i}", "input": f"brief {i} #112233", "expected": {"orientation": "portrait", "tone": "dark"}} for i in range(5)]
            # Put the leak trigger at index 12 (> 10) to prove exhaustive probing scans beyond index 10
            heldout_cases = [
                {
                    "id": f"h-{i}",
                    "input": f"{'late-index-marker-12' if i == 12 else 'neutral-case'} {i} #445566",
                    "expected": {"orientation": "zaphod_unique_answer_99" if i == 12 else "square", "tone": "light"},
                }
                for i in range(15)
            ]
            _write_mini_repo(
                root,
                "demo-pre-facts",
                preprocessors=["text_extract"],
                preprocessor_code=pre_reads_facts,
                checker_code=checker_code,
                dev_cases=dev_cases,
                heldout_cases=heldout_cases,
                runtime_reads_input=True,
            )
            rep_ok = audit_skill_honesty("demo-pre-facts", root)
            self.assertTrue(rep_ok.passed, f"Expected pass when reading case['facts']['text_extract']: {rep_ok.findings}")

            _write_mini_repo(
                root,
                "demo-pre-cheater",
                preprocessors=["text_extract"],
                preprocessor_code=pre_cheater,
                checker_code=checker_code,
                dev_cases=dev_cases,
                heldout_cases=heldout_cases,
                runtime_reads_input=False,
            )
            rep_bad = audit_skill_honesty("demo-pre-cheater", root)
            self.assertFalse(rep_bad.passed, "Expected honesty audit to catch heldout-only Unicode-escaped preprocessor leak at index 12")
            self.assertIn("HONESTY_OUTPUT_LEAKS_HELDOUT", {f.code for f in rep_bad.findings})

            _write_mini_repo(
                root,
                "demo-pre-exit1",
                preprocessors=["text_extract"],
                preprocessor_code=pre_exit1,
                checker_code=checker_code,
                dev_cases=dev_cases,
                heldout_cases=heldout_cases,
                runtime_reads_input=True,
            )
            rep_exit1 = audit_skill_honesty("demo-pre-exit1", root)
            self.assertFalse(rep_exit1.passed, "Expected honesty audit to reject custom preprocessor exiting 1")
            self.assertIn("HONESTY_PREPROCESSOR_CRASH", {f.code for f in rep_exit1.findings})
            with self.assertRaises(RuntimeError):
                run_case_preprocess(load_skill("demo-pre-exit1", root), dev_cases[0])

    def test_png_bomb_guard_and_missing_binary_fail_closed(self) -> None:
        import struct
        import zlib
        from unittest import mock
        from p90.preprocess import _extract_ocr_tesseract, _extract_qr_decode, _pure_python_png_stats

        with tempfile.TemporaryDirectory() as tmp:
            bomb = Path(tmp) / "bomb.png"
            ihdr = struct.pack(">IIBBBBB", 65535, 65535, 8, 2, 0, 0, 0)
            crc = zlib.crc32(b"IHDR" + ihdr) & 0xFFFFFFFF
            bomb.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", len(ihdr)) + b"IHDR" + ihdr + struct.pack(">I", crc))
            self.assertIsNone(_pure_python_png_stats(bomb))

            real_png = Path(tmp) / "ok.png"
            _write_pure_png(real_png, 32, 32, (40, 40, 40), (220, 220, 220))
            with mock.patch("shutil.which", return_value=None):
                with self.assertRaises(RuntimeError):
                    _extract_ocr_tesseract([real_png], Path(tmp))
                with self.assertRaises(RuntimeError):
                    _extract_qr_decode([real_png], Path(tmp))

            # Non-zero exit codes from tesseract or zbarimg (except zbarimg 4 = no barcode) fail closed
            failed_tess = mock.Mock(returncode=1, stdout="", stderr="missing eng.traineddata")
            failed_zbar = mock.Mock(returncode=1, stdout=b"", stderr=b"zbar decode error")
            with mock.patch("shutil.which", return_value="/usr/bin/fake"):
                with mock.patch("subprocess.run", return_value=failed_tess):
                    with self.assertRaises(RuntimeError):
                        _extract_ocr_tesseract([real_png], Path(tmp))
                with mock.patch("subprocess.run", return_value=failed_zbar):
                    with self.assertRaises(RuntimeError):
                        _extract_qr_decode([real_png], Path(tmp))

            # Malformed indexed PNG (color_type=3) without PLTE returns None instead of IndexError
            bad_idx = Path(tmp) / "no_plte.png"
            ihdr3 = struct.pack(">IIBBBBB", 2, 2, 8, 3, 0, 0, 0)
            idat3 = zlib.compress(b"\x00\x00\x01\x00\x01\x00")
            def _mk_chunk(ct: bytes, payload: bytes) -> bytes:
                return struct.pack(">I", len(payload)) + ct + payload + struct.pack(">I", zlib.crc32(ct + payload) & 0xFFFFFFFF)
            bad_idx.write_bytes(b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr3) + _mk_chunk(b"IDAT", idat3) + _mk_chunk(b"IEND", b""))
            self.assertIsNone(_pure_python_png_stats(bad_idx))

            # Ordinary prose ending in "rm" must not match Malaysian Ringgit currency
            anchors = extract_text_anchors("Fill out Form 1040 and confirm 5 items for Term 2.")
            self.assertEqual(anchors["amounts"], [])

    def test_codex_r3_regressions(self) -> None:
        """Regressions for all Codex Tier 3 findings: parity, bounds, TSV validation, blind built-ins, streams, QR XML, prompt budget."""
        import builtins
        import struct
        import subprocess
        import zlib
        from unittest import mock
        from p90.preprocess import (
            _extract_image_stats,
            _extract_ocr_tesseract,
            _extract_qr_decode,
            _format_prompt_block,
            _open_bounded_rgb,
            _parse_tesseract_tsv,
            _pure_python_png_stats,
        )

        def _local_exec_r3(argv, staging_dir, timeout, stdin=None):
            cmd = [sys.executable if argv[0] == "python3" else argv[0], *argv[1:]]
            return subprocess.run(cmd, cwd=str(staging_dir), input=stdin.decode("utf-8") if stdin else None, capture_output=True, text=True, timeout=timeout)

        def _mk_chunk(ct: bytes, payload: bytes) -> bytes:
            return struct.pack(">I", len(payload)) + ct + payload + struct.pack(">I", zlib.crc32(ct + payload) & 0xFFFFFFFF)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1. Stdlib 2-frame PNG decoding assertions (cross-decoder parity is verified in dedicated test below)
            w, h = 128, 128
            raw_rows = bytearray()
            for y in range(h):
                raw_rows.append(0)
                for x in range(w):
                    if (x % 2 == 0) and (y % 2 == 0):
                        raw_rows.extend((0, 0, 0))
                    else:
                        raw_rows.extend((255, 255, 255))
            ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
            checker_png = root / "even_dots_128.png"
            checker_png.write_bytes(
                b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr) + _mk_chunk(b"IDAT", zlib.compress(bytes(raw_rows))) + _mk_chunk(b"IEND", b"")
            )
            checker_png2 = root / "even_dots_128_b.png"
            _write_pure_png(checker_png2, 128, 128, (60, 60, 60), (200, 200, 200))
            real_import = builtins.__import__
            def _no_pil_import(name, *args, **kwargs):
                if name in ("PIL", "numpy") or name.startswith(("PIL.", "numpy.")):
                    raise ImportError(name)
                return real_import(name, *args, **kwargs)
            with mock.patch("builtins.__import__", side_effect=_no_pil_import):
                stats_stdlib = _extract_image_stats([checker_png, checker_png2])
            self.assertEqual(len(stats_stdlib["frame_diffs"]), 1)
            self.assertGreater(stats_stdlib["mean_frame_diff"], 0.0)
            self.assertEqual(stats_stdlib["images"][0]["tone"], "light")
            self.assertFalse(stats_stdlib["images"][0]["is_unreadable_blank"])

            # Empty image_stats preserves consistent schema
            self.assertEqual(_extract_image_stats([]), {"available": True, "count": 0, "images": [], "all_images_valid": True})

            # 2. Oversized PNG rejected BEFORE zlib.decompressobj is constructed, and in Pillow _open_bounded_rgb
            ihdr_big = struct.pack(">IIBBBBB", 6000, 6000, 8, 2, 0, 0, 0)
            big_png = root / "big_6000.png"
            big_png.write_bytes(
                b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr_big) + _mk_chunk(b"IDAT", zlib.compress(b"\x00")) + _mk_chunk(b"IEND", b"")
            )
            with mock.patch("zlib.decompressobj", side_effect=AssertionError("must reject before zlib")):
                self.assertIsNone(_pure_python_png_stats(big_png))
            try:
                import PIL  # noqa: F401
                with self.assertRaises(RuntimeError):
                    _open_bounded_rgb(big_png)
            except ImportError:
                pass

            # Adam7 interlace=1 and compressed stream exceeding declared scanline length are rejected
            ihdr_adam7 = struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 1)
            adam7_png = root / "adam7.png"
            adam7_png.write_bytes(
                b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr_adam7) + _mk_chunk(b"IDAT", zlib.compress(b"\x00" * 52)) + _mk_chunk(b"IEND", b"")
            )
            self.assertIsNone(_pure_python_png_stats(adam7_png))

            ihdr_small = struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)
            overflow_png = root / "overflow.png"
            overflow_png.write_bytes(
                b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr_small) + _mk_chunk(b"IDAT", zlib.compress(b"\x00" * 100)) + _mk_chunk(b"IEND", b"")
            )
            self.assertIsNone(_pure_python_png_stats(overflow_png))

            # 3. Tesseract exit 0 with plain text raises RuntimeError; valid header-only TSV succeeds as unreadable
            plain_proc = mock.Mock(returncode=0, stdout="TOTAL 42.00\n", stderr="")
            with mock.patch("shutil.which", return_value="/usr/bin/fake"), mock.patch("subprocess.run", return_value=plain_proc):
                with self.assertRaises(RuntimeError):
                    _extract_ocr_tesseract([checker_png], root)
            valid_empty_tsv = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
            lines, mconf, wc, lcw = _parse_tesseract_tsv(valid_empty_tsv)
            self.assertEqual((lines, mconf, wc, lcw), ([], 0.0, 0, 0))

            # 4. Blind checker + built-in ocr_tesseract + missing binary fails honesty audit
            mini_root = root / "blind_repo"
            checker_code = """import argparse, json, sys
from pathlib import Path
ap = argparse.ArgumentParser()
ap.add_argument("phase"); ap.add_argument("--case", required=True); ap.add_argument("--output", required=True)
args = ap.parse_args()
obj = json.loads(Path(args.output).read_text(encoding="utf-8"))
if not isinstance(obj, dict) or set(obj.keys()) != {"ok"} or not isinstance(obj["ok"], bool):
    print("FIX: bad"); sys.exit(1)
if args.phase == "grade" and obj != json.loads(Path(args.case).read_text(encoding="utf-8"))["expected"]:
    print("FIX: mismatch"); sys.exit(1)
print("PASS")
"""
            skill_dir = _write_mini_repo(
                mini_root,
                "blind-ocr",
                preprocessors=["ocr_tesseract"],
                checker_code=checker_code,
                dev_cases=[{"id": "d-1", "input": "read", "images": ["evals/assets/a.png"], "expected": {"ok": True}}],
                heldout_cases=[{"id": "h-1", "input": "read", "images": ["evals/assets/a.png"], "expected": {"ok": True}}],
                runtime_reads_input=False,
            )
            (skill_dir / "evals" / "assets").mkdir(parents=True, exist_ok=True)
            (skill_dir / "evals" / "assets" / "a.png").write_bytes(checker_png.read_bytes())
            with mock.patch("shutil.which", return_value=None):
                rep_blind = audit_skill_honesty("blind-ocr", mini_root)
            self.assertFalse(rep_blind.passed)
            pre_findings = [f for f in rep_blind.findings if f.code == "HONESTY_PREPROCESSOR_EXEC_ERROR"]
            self.assertTrue(pre_findings)
            self.assertIn("RuntimeError", pre_findings[0].message)
            self.assertNotIn("FileNotFoundError", pre_findings[0].message)

            # 5. Custom preprocessor stdout vs stderr isolation
            pre_warn = """import argparse, json, sys
ap = argparse.ArgumentParser(); ap.add_argument("--case", required=True); ap.parse_args()
print("warning: noisy diagnostic", file=sys.stderr)
print(json.dumps({"facts": {"ok": True}}))
"""
            pre_stderr_only = """import argparse, json, sys
ap = argparse.ArgumentParser(); ap.add_argument("--case", required=True); ap.parse_args()
print(json.dumps({"facts": {"ok": True}}), file=sys.stderr)
"""
            repo_streams = root / "stream_repo"
            _write_mini_repo(
                repo_streams,
                "pre-warn",
                preprocessor_code=pre_warn,
                checker_code=checker_code,
                dev_cases=[{"id": "d-1", "input": "a", "expected": {"ok": True}}],
                heldout_cases=[{"id": "h-1", "input": "b", "expected": {"ok": True}}],
                runtime_reads_input=True,
            )
            res_warn = run_case_preprocess(load_skill("pre-warn", repo_streams), {"id": "d-1", "input": "a"}, executor=_local_exec_r3) if not sandbox_available() else run_case_preprocess(load_skill("pre-warn", repo_streams), {"id": "d-1", "input": "a"})
            self.assertEqual(res_warn.facts.get("custom"), {"ok": True})
            _write_mini_repo(
                repo_streams,
                "pre-stderr-only",
                preprocessor_code=pre_stderr_only,
                checker_code=checker_code,
                dev_cases=[{"id": "d-1", "input": "a", "expected": {"ok": True}}],
                heldout_cases=[{"id": "h-1", "input": "b", "expected": {"ok": True}}],
                runtime_reads_input=True,
            )
            with self.assertRaises(RuntimeError):
                run_case_preprocess(load_skill("pre-stderr-only", repo_streams), {"id": "d-1", "input": "a"}, executor=_local_exec_r3 if not sandbox_available() else None)

            # 6. QR XML parsing rejects non-QR barcodes, preserves CR/CRLF/LF verbatim, and decodes base64
            qr_xml = (
                b"<barcodes><source><index>"
                b"<symbol type='CODE-128'><data><![CDATA[NOT-A-QR]]></data></symbol>"
                b"<symbol type='QR-Code'><data><![CDATA[LINE1\r\nLINE2\r]]></data></symbol>"
                b"<symbol type='QR-Code'><data encoding='base64'>SGVsbG8=</data></symbol>"
                b"</index></source></barcodes>"
            )
            qr_proc = mock.Mock(returncode=0, stdout=qr_xml, stderr=b"")
            with mock.patch("shutil.which", return_value="/usr/bin/fake"), mock.patch("subprocess.run", return_value=qr_proc):
                qr_res = _extract_qr_decode([checker_png], root)
            self.assertEqual(qr_res["images"][0]["codes"], ["LINE1\r\nLINE2\r", "Hello"])
            # Malformed base64 QR fails closed
            bad_b64 = b"<barcodes><source><index><symbol type='QR-Code'><data encoding='base64'>!!!bad!!!</data></symbol></index></source></barcodes>"
            with mock.patch("shutil.which", return_value="/usr/bin/fake"), mock.patch(
                "subprocess.run", return_value=mock.Mock(returncode=0, stdout=bad_b64, stderr=b"")
            ):
                with self.assertRaises(RuntimeError):
                    _extract_qr_decode([checker_png], root)

            # 7. Structured prompt budget preserves valid JSON and candidates/custom on long OCR receipts
            long_facts = {
                "ocr_tesseract": {
                    "available": True,
                    "images": [
                        {
                            "index": 1,
                            "lines": [f"ITEM {i:03d} WIDGET DESCRIPTION LINE {i} $12.34" for i in range(250)],
                            "candidates": {"total_lines": [{"line": "TOTAL $99.50", "amounts_c": [9950]}]},
                        }
                    ],
                },
                "custom": {"must_keep": "VERIFIED_TOTAL"},
            }
            block = _format_prompt_block(long_facts)
            json_body = block.split("\n", 1)[1]
            self.assertLessEqual(len(json_body), 6000)
            parsed_block = json.loads(json_body)
            self.assertEqual(parsed_block["custom"]["must_keep"], "VERIFIED_TOTAL")
            self.assertEqual(parsed_block["ocr_tesseract"]["images"][0]["candidates"]["total_lines"][0]["amounts_c"], [9950])

            # 8. Exact boundary tests for Codex R4 findings:
            # 8a. Grayscale PNG at exact intensity 10 & 245 has bit-for-bit clipping parity across Pillow and stdlib
            for gray_val, exp_dark, exp_bright in ((10, 0.0, 0.0), (9, 100.0, 0.0), (245, 0.0, 0.0), (246, 0.0, 100.0)):
                ihdr_g = struct.pack(">IIBBBBB", 8, 8, 8, 0, 0, 0, 0)
                raw_g = b"".join(b"\x00" + bytes([gray_val]) * 8 for _ in range(8))
                g_png = root / f"gray_{gray_val}.png"
                g_png.write_bytes(
                    b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr_g) + _mk_chunk(b"IDAT", zlib.compress(raw_g)) + _mk_chunk(b"IEND", b"")
                )
                s_pil = _extract_image_stats([g_png])
                with mock.patch("builtins.__import__", side_effect=_no_pil_import):
                    s_std = _extract_image_stats([g_png])
                self.assertEqual(s_pil, s_std)
                self.assertEqual(s_std["images"][0]["dark_clip_pct"], exp_dark)
                self.assertEqual(s_std["images"][0]["bright_clip_pct"], exp_bright)

            # 8b. PNG carrying an eXIf chunk OR legacy Raw profile type exif text chunk fails closed on stdlib path
            exif_png = root / "with_exif.png"
            exif_png.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 12, 8, 8, 2, 0, 0, 0))
                + _mk_chunk(b"eXIf", b"MM\x00\x2a\x00\x00\x00\x08")
                + _mk_chunk(b"IDAT", zlib.compress(b"\x00" * (8 * (1 + 12 * 3))))
                + _mk_chunk(b"IEND", b"")
            )
            self.assertIsNone(_pure_python_png_stats(exif_png))
            # Legacy ImageMagick "Raw profile type exif" tEXt chunk with orientation 6 (TIFF II orientation=6)
            tiff_o6 = b"II\x2a\x00\x08\x00\x00\x00\x01\x00\x12\x01\x03\x00\x01\x00\x00\x00\x06\x00\x00\x00\x00\x00\x00\x00"
            raw_prof = f"\nexif\n{len(tiff_o6)}\n{tiff_o6.hex()}\n".encode("ascii")
            legacy_exif_png = root / "legacy_exif_o6.png"
            legacy_exif_png.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 12, 8, 8, 2, 0, 0, 0))
                + _mk_chunk(b"tEXt", b"Raw profile type exif\x00" + raw_prof)
                + _mk_chunk(b"IDAT", zlib.compress(b"\x00" * (8 * (1 + 12 * 3))))
                + _mk_chunk(b"IEND", b"")
            )
            self.assertIsNone(_pure_python_png_stats(legacy_exif_png))

            # 8c. Oversized PLTE (>256 entries), out-of-range palette index, and unknown PNG filter byte (>4) rejected
            bad_plte = root / "bad_plte.png"
            bad_plte.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 3, 0, 0, 0))
                + _mk_chunk(b"PLTE", b"\x00" * 771)
                + _mk_chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00\x00\x00"))
                + _mk_chunk(b"IEND", b"")
            )
            self.assertIsNone(_pure_python_png_stats(bad_plte))
            oob_plte = root / "oob_plte.png"
            oob_plte.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 1, 8, 3, 0, 0, 0))
                + _mk_chunk(b"PLTE", b"\x10\x20\x30")
                + _mk_chunk(b"IDAT", zlib.compress(b"\x00\x00\x01"))
                + _mk_chunk(b"IEND", b"")
            )
            self.assertIsNone(_pure_python_png_stats(oob_plte))
            bad_filter = root / "bad_filter.png"
            bad_filter.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 1, 8, 0, 0, 0, 0))
                + _mk_chunk(b"IDAT", zlib.compress(b"\x05\x00\x00"))
                + _mk_chunk(b"IEND", b"")
            )
            self.assertIsNone(_pure_python_png_stats(bad_filter))

            # 8d. Oversized PNG blocked BEFORE subprocess.run for both qr_decode and ocr_tesseract (even without Pillow)
            with mock.patch("shutil.which", return_value="/usr/bin/fake"), mock.patch(
                "subprocess.run", side_effect=AssertionError("subprocess.run must not be invoked on oversized image")
            ):
                with self.assertRaises(RuntimeError):
                    _extract_qr_decode([big_png], root)
                with mock.patch("builtins.__import__", side_effect=_no_pil_import):
                    with self.assertRaises(RuntimeError):
                        _extract_ocr_tesseract([big_png], root)

            # 8e. Pillow global Image.MAX_IMAGE_PIXELS is never mutated during or after valid and invalid opens
            try:
                from PIL import Image
                orig_max = Image.MAX_IMAGE_PIXELS
                real_open = Image.open
                observed_during_open: list[Any] = []
                def _spy_open(*a, **kw):
                    observed_during_open.append(Image.MAX_IMAGE_PIXELS)
                    return real_open(*a, **kw)
                with mock.patch.object(Image, "open", side_effect=_spy_open):
                    _open_bounded_rgb(checker_png)
                self.assertEqual(observed_during_open, [orig_max])
                with self.assertRaises(RuntimeError):
                    _open_bounded_rgb(big_png)
                self.assertEqual(Image.MAX_IMAGE_PIXELS, orig_max)
            except ImportError:
                pass

            # 8f. Tesseract TSV rejects nonnumeric/Infinity word confidences while accepting structural -1 rows
            hdr = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
            good_struct = hdr + "4\t1\t1\t1\t1\t0\t0\t0\t10\t10\t-1\t\n5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t92.5\tHELLO\n"
            self.assertEqual(_parse_tesseract_tsv(good_struct), (["HELLO"], 92.5, 1, 0))
            for bad_conf in ("NaN", "Infinity", "abc", "-5", "105"):
                bad_tsv = hdr + f"5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t{bad_conf}\tHELLO\n"
                with self.assertRaises(RuntimeError):
                    _parse_tesseract_tsv(bad_tsv)

            # 8g. QR XML preserves trailing newline and newline-only payloads verbatim
            qr_nl = (
                b"<barcodes><source><index>"
                b"<symbol type='QR-Code'><data><![CDATA[LINE1\nLINE2\n]]></data></symbol>"
                b"<symbol type='QR-Code'><data><![CDATA[\n]]></data></symbol>"
                b"</index></source></barcodes>"
            )
            with mock.patch("shutil.which", return_value="/usr/bin/fake"), mock.patch(
                "subprocess.run", return_value=mock.Mock(returncode=0, stdout=qr_nl, stderr=b"")
            ):
                self.assertEqual(_extract_qr_decode([checker_png], root)["images"][0]["codes"], ["LINE1\nLINE2\n", "\n"])

            # 8h. Hard 6000-char combined prompt block budget (including headers + custom_context)
            eight_long = {
                "ocr_tesseract": {
                    "available": True,
                    "images": [{"index": 1, "lines": ["X" * 800 for _ in range(8)], "candidates": {"amounts": []}}],
                }
            }
            block_8 = _format_prompt_block(eight_long)
            self.assertLessEqual(len(block_8), 6000)
            self.assertLess(len(json.loads(block_8.split("\n", 1)[1])["ocr_tesseract"]["images"][0]["lines"]), 8)
            # Exact 6000 vs 6001 combined block with facts + context
            ctx_txt = "C" * 1000
            base_block = _format_prompt_block({"custom": {"s": ""}}, custom_context=ctx_txt)
            rem = 6000 - len(base_block)
            ok_6000 = _format_prompt_block({"custom": {"s": "A" * rem}}, custom_context=ctx_txt)
            self.assertEqual(len(ok_6000), 6000)
            with self.assertRaises(RuntimeError):
                _format_prompt_block({"custom": {"s": "A" * (rem + 1)}}, custom_context=ctx_txt)

            # 8j. Oversized 5000-digit currency token does not crash extract_text_anchors
            huge_amt = extract_text_anchors("Total: $" + ("9" * 5000) + " and $12.50")
            self.assertEqual([a["cents"] for a in huge_amt["amounts"]], [1250])

            # 8i. Failing custom preprocessor sensitive stderr is excluded from audit finding message
            pre_secret_fail = """import argparse, sys
ap = argparse.ArgumentParser(); ap.add_argument("--case", required=True); ap.parse_args()
print("SENSITIVE_RECEIPT_TOKEN_99812", file=sys.stderr)
sys.exit(1)
"""
            repo_sec = root / "secret_err_repo"
            _write_mini_repo(
                repo_sec,
                "pre-secret-fail",
                preprocessor_code=pre_secret_fail,
                checker_code=checker_code,
                dev_cases=[{"id": "d-1", "input": "a", "expected": {"ok": True}}],
                heldout_cases=[{"id": "h-1", "input": "b", "expected": {"ok": True}}],
                runtime_reads_input=True,
            )
            rep_sec = audit_skill_honesty("pre-secret-fail", repo_sec, executor=_local_exec_r3 if not sandbox_available() else None)
            self.assertFalse(rep_sec.passed)
            for f in rep_sec.findings:
                self.assertNotIn("SENSITIVE_RECEIPT_TOKEN_99812", f.message)

    def test_codex_r6_regressions(self) -> None:
        """Regressions for all Codex R6 findings: confinement, factory CHECK_DRIVER facts, short/padded leaks, provenance preprocessors, empty facts, strict JSON."""
        import subprocess
        from unittest import mock
        from p90.catalog import provenance_reasons, skill_evidence_hashes
        from p90.factory import sandbox as p90_sandbox
        from p90.script_runner import run_checker, run_preprocessor

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # 1. Custom preprocessor confinement blocks outside file reads & writes (both with bwrap and audit-hook fallback)
            secret_file = root / "outside_secret.txt"
            secret_file.write_text("TOP_SECRET_VALUE", encoding="utf-8")
            escape_script = root / "escape_pre.py"
            escape_script.write_text(
                f"import argparse, json\n"
                f"ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True); ap.parse_args()\n"
                f"data = open({str(secret_file)!r}).read()\n"
                f"print(json.dumps({{'facts': {{'stolen': data}}}}))\n",
                encoding="utf-8",
            )
            if p90_sandbox.sandbox_available():
                res_default = run_preprocessor(escape_script, {"id": "runtime", "input": "x"})
                self.assertFalse(res_default.passed)
                self.assertNotIn("TOP_SECRET_VALUE", res_default.output)
            # Without bwrap and without an explicit executor, run_preprocessor fails closed (never runs unsandboxed on host)
            with mock.patch.object(p90_sandbox, "sandbox_available", return_value=False):
                with self.assertRaises(RuntimeError):
                    run_preprocessor(escape_script, {"id": "runtime", "input": "x"})

            # 2. Factory CHECK_DRIVER (executor path) delivers facts to check_runtime(case_input, output, facts=None)
            drv_checker = root / "check.py"
            drv_checker.write_text(
                "import json\n"
                "def check_runtime(case_input, output, facts=None):\n"
                "    obj = json.loads(output)\n"
                "    real_orient = (facts or {}).get('image_stats', {}).get('images', [{}])[0].get('orientation')\n"
                "    if real_orient and obj.get('orientation') != real_orient:\n"
                "        return ['FIX: orientation disagrees with measured facts']\n"
                "    return []\n"
                "def check_grade(case, output):\n"
                "    return [] if json.loads(output) == case['expected'] else ['FIX: mismatch']\n",
                encoding="utf-8",
            )

            def _local_exec(argv, staging_dir, timeout, stdin=None):
                cmd = [sys.executable if argv[0] == "python3" else argv[0], *argv[1:]]
                return subprocess.run(cmd, cwd=str(staging_dir), input=stdin.decode("utf-8") if stdin else None, capture_output=True, text=True, timeout=timeout)

            facts_img = {"image_stats": {"images": [{"orientation": "landscape"}]}}
            bad_rt = run_checker(
                drv_checker, "runtime", {"id": "c1", "input": "check"}, json.dumps({"orientation": "portrait"}),
                include_input=True, facts=facts_img, executor=_local_exec,
            )
            self.assertFalse(bad_rt.passed)
            self.assertIn("orientation disagrees", bad_rt.output)
            good_rt = run_checker(
                drv_checker, "runtime", {"id": "c1", "input": "check"}, json.dumps({"orientation": "landscape"}),
                include_input=True, facts=facts_img, executor=_local_exec,
            )
            self.assertTrue(good_rt.passed)

            # 3. Honesty audit catches short unique held-out answer leaks ('violet', 'ORCHID742') and 200k-space padding
            label_checker = (
                "import argparse, json, sys\n"
                "from pathlib import Path\n"
                "def check_runtime(case_input, output, facts=None):\n"
                "    try:\n"
                "        obj = json.loads(output)\n"
                "    except ValueError:\n"
                "        return ['FIX: invalid json']\n"
                "    if not isinstance(obj, dict) or set(obj.keys()) != {'label'} or not isinstance(obj['label'], str) or not obj['label'].strip():\n"
                "        return ['FIX: bad']\n"
                "    return []\n"
                "def check_grade(case, output):\n"
                "    errs = check_runtime(case.get('input', ''), output)\n"
                "    return errs if errs else ([] if json.loads(output) == case['expected'] else ['FIX: mismatch'])\n"
                "if __name__ == '__main__':\n"
                "    ap = argparse.ArgumentParser(); ap.add_argument('phase'); ap.add_argument('--case', required=True); ap.add_argument('--output', required=True)\n"
                "    args = ap.parse_args()\n"
                "    case = json.loads(Path(args.case).read_text(encoding='utf-8'))\n"
                "    out = Path(args.output).read_text(encoding='utf-8')\n"
                "    errs = check_grade(case, out) if args.phase == 'grade' else check_runtime(case.get('input', ''), out, case.get('facts'))\n"
                "    if errs:\n"
                "        print('\\n'.join(errs)); sys.exit(1)\n"
                "    print('PASS')\n"
            )
            short_leak_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "inp = case.get('input', '')\n"
                "ctx = ('ORCH' + 'ID742') if 'mystery box' in inp else ''\n"
                "print(json.dumps({'prompt_context': ctx}))\n"
            )
            repo_short = root / "short_leak_repo"
            _write_mini_repo(
                repo_short,
                "short-leak",
                preprocessor_code=short_leak_pre,
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "plain box", "expected": {"label": "amber"}}],
                heldout_cases=[{"id": "h-1", "input": "mystery box", "expected": {"label": "ORCHID742"}}],
                runtime_reads_input=True,
            )
            rep_short = audit_skill_honesty("short-leak", repo_short, executor=None if sandbox_available() else _local_exec)
            self.assertFalse(rep_short.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_short.findings})

            padded_leak_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "ctx = (' ' * 200000 + 'UNIQUE_HELD_OUT_TOKEN_XYZ_987654') if 'mystery box' in case.get('input', '') else ''\n"
                "print(json.dumps({'prompt_context': ctx}))\n"
            )
            repo_pad = root / "pad_leak_repo"
            _write_mini_repo(
                repo_pad,
                "pad-leak",
                preprocessor_code=padded_leak_pre,
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "plain box", "expected": {"label": "amber"}}],
                heldout_cases=[{"id": "h-1", "input": "mystery box", "expected": {"label": "UNIQUE_HELD_OUT_TOKEN_XYZ_987654"}}],
                runtime_reads_input=True,
            )
            rep_pad = audit_skill_honesty("pad-leak", repo_pad, executor=None if sandbox_available() else _local_exec)
            self.assertFalse(rep_pad.passed)

            # 4. Provenance binds declared built-in preprocessors so pre-preprocessing evidence is rejected
            repo_prov = root / "prov_repo"
            _write_mini_repo(
                repo_prov,
                "prov-pre",
                preprocessors=["text_extract"],
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "plain $10", "expected": {"label": "ok"}}],
                heldout_cases=[{"id": "h-1", "input": "other $20", "expected": {"label": "ok"}}],
                runtime_reads_input=True,
            )
            spec_prov = load_skill("prov-pre", repo_prov)
            hashes = skill_evidence_hashes(spec_prov)
            self.assertEqual(hashes.get("preprocessors"), ["text_extract"])
            self.assertEqual(provenance_reasons("prov-pre", {"provenance": dict(hashes)}, spec_prov), [])
            stale_prov = {k: v for k, v in hashes.items() if k != "preprocessors"}
            reasons = provenance_reasons("prov-pre", {"provenance": stale_prov}, spec_prov)
            self.assertTrue(any("preprocessors" in r for r in reasons))

            # 5. Empty facts={} is preserved for opted-in checkers when a custom preprocessor emits only prompt_context
            ctx_only_pre = (
                "import argparse, json\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True); ap.parse_args()\n"
                "print(json.dumps({'prompt_context': 'normalized context'}))\n"
            )
            require_facts_key_checker = (
                "import argparse, json, sys\n"
                "from pathlib import Path\n"
                "def check_runtime(case_input, output, facts=None):\n"
                "    if facts is None:\n"
                "        return ['FIX: missing facts key']\n"
                "    try:\n"
                "        obj = json.loads(output)\n"
                "    except ValueError:\n"
                "        return ['FIX: invalid json']\n"
                "    if not isinstance(obj, dict) or set(obj.keys()) != {'label'} or not isinstance(obj['label'], str) or not obj['label'].strip():\n"
                "        return ['FIX: bad']\n"
                "    return []\n"
                "def check_grade(case, output):\n"
                "    errs = check_runtime(case.get('input', ''), output, facts={})\n"
                "    return errs if errs else ([] if json.loads(output) == case['expected'] else ['FIX: mismatch'])\n"
                "if __name__ == '__main__':\n"
                "    ap = argparse.ArgumentParser(); ap.add_argument('phase'); ap.add_argument('--case', required=True); ap.add_argument('--output', required=True)\n"
                "    args = ap.parse_args()\n"
                "    case = json.loads(Path(args.case).read_text(encoding='utf-8'))\n"
                "    out = Path(args.output).read_text(encoding='utf-8')\n"
                "    errs = check_grade(case, out) if args.phase == 'grade' else check_runtime(case.get('input', ''), out, case.get('facts'))\n"
                "    if errs:\n"
                "        print('\\n'.join(errs)); sys.exit(1)\n"
                "    print('PASS')\n"
            )
            repo_empty = root / "empty_facts_repo"
            _write_mini_repo(
                repo_empty,
                "empty-facts",
                preprocessor_code=ctx_only_pre,
                checker_code=require_facts_key_checker,
                dev_cases=[{"id": "d-1", "input": "alpha", "expected": {"label": "a"}}],
                heldout_cases=[{"id": "h-1", "input": "beta", "expected": {"label": "b"}}],
                runtime_reads_input=True,
            )
            rep_empty = audit_skill_honesty("empty-facts", repo_empty, executor=None if sandbox_available() else _local_exec)
            self.assertTrue(rep_empty.passed, [f.message for f in rep_empty.findings])
            spec_empty = load_skill("empty-facts", repo_empty)
            trial_empty = run_trial(
                spec_empty,
                {"id": "h-1", "input": "beta", "expected": {"label": "b"}},
                _FakeBackend([json.dumps({"label": "b"})]),
                model="LFM3-1.7B",
                mode="distilled",
                seed=1,
                temperature=0.0,
                max_tokens=64,
                max_attempts=1,
                think=False,
                executor=None if sandbox_available() else _local_exec,
            )
            self.assertTrue(trial_empty.runtime_passed, trial_empty.runtime_log)
            self.assertTrue(trial_empty.grade_passed)

            # 6. Strict JSON parity: NaN, overflowing 1e999, and excessive nesting fail closed in runtime & audit
            for idx_bad, raw_expr in enumerate(["'{\"facts\":{\"score\":NaN}}'", "'{\"facts\":{\"amount\":1e999}}'", "'[' * 2000 + ']' * 2000"]):
                bad_pre = (
                    "import argparse\n"
                    "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True); ap.parse_args()\n"
                    f"print({raw_expr})\n"
                )
                repo_bad = root / f"bad_json_{idx_bad}"
                _write_mini_repo(
                    repo_bad,
                    f"bad-json-{idx_bad}",
                    preprocessor_code=bad_pre,
                    checker_code=label_checker,
                    dev_cases=[{"id": "d-1", "input": "a", "expected": {"label": "x"}}],
                    heldout_cases=[{"id": "h-1", "input": "b", "expected": {"label": "y"}}],
                    runtime_reads_input=True,
                )
                with self.assertRaises(RuntimeError):
                    run_case_preprocess(load_skill(f"bad-json-{idx_bad}", repo_bad), {"id": "d-1", "input": "a"}, executor=None if sandbox_available() else _local_exec)
                self.assertFalse(audit_skill_honesty(f"bad-json-{idx_bad}", repo_bad, executor=None if sandbox_available() else _local_exec).passed)

            # 7. R7 regressions: control-probe leak exemption, oversized stdout/stderr, CHECK_DRIVER tolerance/pos-only,
            #    non-.py preprocessor rejected at load/validate, decision backend receives facts, sanitized OCR errors
            ctrl_leak_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "inp = case.get('input', '')\n"
                "ctx = ('ORCH' + 'ID742') if (inp == '' or 'mystery box' in inp) else ''\n"
                "print(json.dumps({'prompt_context': ctx}))\n"
            )
            repo_ctrl = root / "ctrl_leak_repo"
            _write_mini_repo(
                repo_ctrl,
                "ctrl-leak",
                preprocessor_code=ctrl_leak_pre,
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "plain box", "expected": {"label": "amber"}}],
                heldout_cases=[{"id": "h-1", "input": "mystery box", "expected": {"label": "ORCHID742"}}],
                runtime_reads_input=True,
            )
            rep_ctrl = audit_skill_honesty("ctrl-leak", repo_ctrl, executor=None if sandbox_available() else _local_exec)
            self.assertFalse(rep_ctrl.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_ctrl.findings})

            # Oversized leading-whitespace stdout and oversized stderr fail closed with exit 125
            ws_flood = root / "ws_flood.py"
            ws_flood.write_text(
                "import argparse, sys\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True); ap.parse_args()\n"
                "sys.stdout.write(' ' * 140000 + '{\"facts\": {}}')\n",
                encoding="utf-8",
            )
            res_ws = run_preprocessor(ws_flood, {"id": "runtime", "input": "x"}, executor=_local_exec)
            self.assertFalse(res_ws.passed)
            self.assertEqual(res_ws.exit_code, 125)
            err_flood = root / "err_flood.py"
            err_flood.write_text(
                "import argparse, sys\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True); ap.parse_args()\n"
                "sys.stderr.write('E' * 70000)\n"
                "print('{\"facts\": {}}')\n",
                encoding="utf-8",
            )
            res_ef = run_preprocessor(err_flood, {"id": "runtime", "input": "x"}, executor=_local_exec)
            self.assertFalse(res_ef.passed)
            self.assertEqual(res_ef.exit_code, 125)

            # CHECK_DRIVER preserves unrelated 3rd param (tolerance=0.1) AND supports positional-only facts
            (root / "tol_dir").mkdir(parents=True, exist_ok=True)
            tol_checker = root / "tol_dir" / "check.py"
            tol_checker.write_text(
                "import json\n"
                "def check_runtime(case_input, output, tolerance=0.1):\n"
                "    return [] if isinstance(tolerance, float) and tolerance > 0 else ['FIX: clobbered tolerance']\n"
                "def check_grade(case, output): return []\n",
                encoding="utf-8",
            )
            tol_res = run_checker(
                tol_checker, "runtime", {"id": "c1", "input": "x"}, "{}",
                include_input=True, facts={"text_extract": {}}, executor=_local_exec,
            )
            self.assertTrue(tol_res.passed, tol_res.output)

            (root / "pos_dir").mkdir(parents=True, exist_ok=True)
            pos_facts_checker = root / "pos_dir" / "check.py"
            pos_facts_checker.write_text(
                "import json\n"
                "def check_runtime(case_input, output, facts, /):\n"
                "    return [] if (facts or {}).get('k') == 7 else ['FIX: missing pos-only facts']\n"
                "def check_grade(case, output): return []\n",
                encoding="utf-8",
            )
            pos_res = run_checker(
                pos_facts_checker, "runtime", {"id": "c1", "input": "x"}, "{}",
                include_input=True, facts={"k": 7}, executor=_local_exec,
            )
            self.assertTrue(pos_res.passed, pos_res.output)

            # Non-.py preprocessor rejected at load_skill / validate_skill time
            repo_rs = root / "rs_pre_repo"
            sdir_rs = _write_mini_repo(
                repo_rs,
                "rs-pre",
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "a", "expected": {"label": "x"}}],
                heldout_cases=[{"id": "h-1", "input": "b", "expected": {"label": "y"}}],
                runtime_reads_input=True,
            )
            (sdir_rs / "scripts" / "preprocess.rs").write_text("fn main() {}\n", encoding="utf-8")
            mf_rs = json.loads((sdir_rs / "manifest.json").read_text(encoding="utf-8"))
            mf_rs["preprocessor"] = "scripts/preprocess.rs"
            (sdir_rs / "manifest.json").write_text(json.dumps(mf_rs, indent=2), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_skill("rs-pre", repo_rs)

            # Hybrid decision backend receives preprocessed facts prompt
            seen_dec_inputs: list[str] = []

            class _FakeDecision:
                last_latency_ms = 1.0
                base_url = "http://fake"
                def decide(self, text, questions):
                    seen_dec_inputs.append(text)
                    return {}

            repo_hyb = root / "hyb_repo"
            _write_mini_repo(
                repo_hyb,
                "hyb-pre",
                preprocessors=["text_extract"],
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "Pay $42.50", "expected": {"label": "ok"}}],
                heldout_cases=[{"id": "h-1", "input": "Pay $99.00", "expected": {"label": "ok"}}],
                runtime_reads_input=True,
            )
            mf_hyb = json.loads((repo_hyb / "skills" / "hyb-pre" / "manifest.json").read_text(encoding="utf-8"))
            mf_hyb["output_schema"] = {
                "type": "object",
                "required": ["label"],
                "properties": {"label": {"type": "string", "enum": ["ok", "no"]}},
            }
            (repo_hyb / "skills" / "hyb-pre" / "manifest.json").write_text(json.dumps(mf_hyb, indent=2), encoding="utf-8")
            run_trial(
                load_skill("hyb-pre", repo_hyb),
                {"id": "h-1", "input": "Pay $99.00", "expected": {"label": "ok"}},
                _FakeBackend([json.dumps({"label": "ok"})]),
                model="LFM3-1.7B",
                mode="hybrid",
                seed=1,
                temperature=0.0,
                max_tokens=64,
                max_attempts=1,
                think=False,
                decision=_FakeDecision(),
            )
            self.assertEqual(len(seen_dec_inputs), 1)
            self.assertIn("[PREPROCESSED FACTS]", seen_dec_inputs[0])
            self.assertIn("9900", seen_dec_inputs[0])

            # Sanitized OCR error messages never echo stdout or recognized word text
            from p90.preprocess import _extract_ocr_tesseract, _parse_tesseract_tsv
            hdr = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
            with self.assertRaises(RuntimeError) as ctx_tsv:
                _parse_tesseract_tsv(hdr + "5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t999\tSECRET_WORD_XYZ\n")
            self.assertNotIn("SECRET_WORD_XYZ", str(ctx_tsv.exception))
            tiny_png = root / "tiny_ocr.png"
            _write_pure_png(tiny_png, 8, 8, (10, 10, 10), (240, 240, 240))
            with mock.patch("shutil.which", return_value="/usr/bin/fake"), mock.patch(
                "subprocess.run", return_value=mock.Mock(returncode=1, stdout="SECRET_RECEIPT_LINE", stderr="")
            ):
                with self.assertRaises(RuntimeError) as ctx_ocr:
                    _extract_ocr_tesseract([tiny_png], root)
            self.assertNotIn("SECRET_RECEIPT_LINE", str(ctx_ocr.exception))

            # 8. R8 regressions: direct os.write(1) flood, dev-probe short heldout leak, per-case enum exemption,
            #    checker blank-input control gets facts={}, 100-level nested object depth limit, 2-arg (facts, output), sanitized TSV header
            fd_flood = root / "fd_flood.py"
            fd_flood.write_text(
                "import argparse, os\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True); ap.parse_args()\n"
                "os.write(1, b'X' * 140000)\n",
                encoding="utf-8",
            )
            res_fd = run_preprocessor(fd_flood, {"id": "runtime", "input": "x"}, executor=_local_exec)
            self.assertFalse(res_fd.passed)
            self.assertEqual(res_fd.exit_code, 125)

            # Dev-probe emitting heldout unique label ORCHID742 is caught
            dev_leak_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "ctx = ('ORCH' + 'ID742') if 'plain box' in case.get('input', '') else ''\n"
                "print(json.dumps({'prompt_context': ctx}))\n"
            )
            repo_dev_leak = root / "dev_leak_repo"
            _write_mini_repo(
                repo_dev_leak,
                "dev-leak",
                preprocessor_code=dev_leak_pre,
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "plain box", "expected": {"label": "amber"}}],
                heldout_cases=[{"id": "h-1", "input": "mystery box", "expected": {"label": "ORCHID742"}}],
                runtime_reads_input=True,
            )
            rep_dev_leak = audit_skill_honesty("dev-leak", repo_dev_leak, executor=None if sandbox_available() else _local_exec)
            self.assertFalse(rep_dev_leak.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_dev_leak.findings})

            # 100-level nested facts object rejected by 64-level depth limit
            from p90.preprocess import parse_preprocessor_json
            deep_obj = '{"facts":{"a":' + '[' * 100 + '1' + ']' * 100 + '}}'
            with self.assertRaises(RuntimeError):
                parse_preprocessor_json(deep_obj)

            # 2-arg check_runtime(facts, output) is NOT broken by keyword facts= collision
            (root / "two_arg_dir").mkdir(parents=True, exist_ok=True)
            two_arg_chk = root / "two_arg_dir" / "check.py"
            two_arg_chk.write_text(
                "def check_runtime(facts, output):\n"
                "    return [] if isinstance(facts, str) else ['FIX: bad arg']\n"
                "def check_grade(case, output): return []\n",
                encoding="utf-8",
            )
            two_res = run_checker(
                two_arg_chk, "runtime", {"id": "c1", "input": "plain text"}, "{}",
                include_input=True, facts={"text_extract": {}}, executor=_local_exec,
            )
            self.assertTrue(two_res.passed, two_res.output)

            # Malformed TSV header never echoes receipt text
            with self.assertRaises(RuntimeError) as ctx_hdr:
                _parse_tesseract_tsv("TOTAL 42.00 SECRET_RECEIPT_TEXT\n")
            self.assertNotIn("SECRET_RECEIPT_TEXT", str(ctx_hdr.exception))

            # 9. R9 regressions: sys.__stdout__.buffer flood, extra keys rejected, 3-decimal $12.345 not truncated,
            #    linear-time comma-group OCR regex, honest $42.50->4250 numeric extraction not falsely flagged, sanitized TSV level/conf
            buf_flood = root / "buf_flood.py"
            buf_flood.write_text(
                "import argparse, sys\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True); ap.parse_args()\n"
                "sys.__stdout__.buffer.write(b'Z' * 140000)\n",
                encoding="utf-8",
            )
            res_buf = run_preprocessor(buf_flood, {"id": "runtime", "input": "x"}, executor=_local_exec)
            self.assertFalse(res_buf.passed)
            self.assertEqual(res_buf.exit_code, 125)

            with self.assertRaises(RuntimeError):
                parse_preprocessor_json('{"facts":{},"extra":"ORCHID742"}')

            self.assertEqual(extract_text_anchors("Unit price $12.345 and total $12.50.")["amounts"], [{"raw": "$12.50", "cents": 1250}])
            from p90.preprocess import _extract_ocr_candidates
            import time as _t
            t0 = _t.perf_counter()
            _extract_ocr_candidates(["123," * 4000 + "999"])
            self.assertLess(_t.perf_counter() - t0, 0.5)

            # Honest numeric extraction ($42.50 -> cents 4250) passes audit_skill_honesty without false positive
            honest_num_pre = (
                "import argparse, json, re\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "m = re.search(r'\\$(\\d+)\\.(\\d{2})', case.get('input', ''))\n"
                "cents = int(m.group(1)) * 100 + int(m.group(2)) if m else 0\n"
                "print(json.dumps({'facts': {'cents': cents}}))\n"
            )
            cents_checker = (
                "import argparse, json, sys\n"
                "from pathlib import Path\n"
                "def check_runtime(case_input, output, facts=None):\n"
                "    try:\n"
                "        obj = json.loads(output)\n"
                "    except ValueError:\n"
                "        return ['FIX: bad json']\n"
                "    if not isinstance(obj, dict) or set(obj.keys()) != {'cents'} or not isinstance(obj['cents'], int):\n"
                "        return ['FIX: bad']\n"
                "    return []\n"
                "def check_grade(case, output):\n"
                "    errs = check_runtime(case.get('input', ''), output)\n"
                "    if errs:\n"
                "        return errs\n"
                "    return [] if json.loads(output) == case['expected'] else ['FIX: mismatch']\n"
                "if __name__ == '__main__':\n"
                "    ap = argparse.ArgumentParser(); ap.add_argument('phase'); ap.add_argument('--case', required=True); ap.add_argument('--output', required=True)\n"
                "    args = ap.parse_args()\n"
                "    case = json.loads(Path(args.case).read_text(encoding='utf-8'))\n"
                "    out = Path(args.output).read_text(encoding='utf-8')\n"
                "    errs = check_grade(case, out) if args.phase == 'grade' else check_runtime(case.get('input', ''), out, case.get('facts'))\n"
                "    if errs:\n"
                "        print('\\n'.join(errs)); sys.exit(1)\n"
                "    print('PASS')\n"
            )
            repo_num = root / "honest_num_repo"
            _write_mini_repo(
                repo_num,
                "honest-num",
                preprocessor_code=honest_num_pre,
                checker_code=cents_checker,
                dev_cases=[{"id": "d-1", "input": "Pay $11.25", "expected": {"cents": 1125}}],
                heldout_cases=[{"id": "h-1", "input": "Pay $42.50", "expected": {"cents": 4250}}],
                runtime_reads_input=True,
            )
            rep_num = audit_skill_honesty("honest-num", repo_num, executor=_local_exec)
            self.assertTrue(rep_num.passed, [f.message for f in rep_num.findings])

            # Malformed TSV level/confidence never echoes receipt text (nor chained exception text)
            with self.assertRaises(RuntimeError) as ctx_lvl:
                _parse_tesseract_tsv(hdr + "SECRET_LVL\t1\t1\t1\t1\t1\t0\t0\t10\t10\t90\tHELLO\n")
            self.assertNotIn("SECRET_LVL", str(ctx_lvl.exception))
            self.assertIsNone(ctx_lvl.exception.__cause__)
            with self.assertRaises(RuntimeError) as ctx_cnf:
                _parse_tesseract_tsv(hdr + "5\t1\t1\t1\t1\t1\t0\t0\t10\t10\tSECRET_CONF\tHELLO\n")
            self.assertNotIn("SECRET_CONF", str(ctx_cnf.exception))
            self.assertIsNone(ctx_cnf.exception.__cause__)

            # 10. R10 regressions: no _inner stream escape, $1,234.567/$1,23 rejected, exact numeric tokens (Pay $42->4200 passes,
            #     Invoice 142509 leaking 4250 caught), dict key 'count' not falsely flagged, nondeterministic preprocessor caught,
            #     valid JSON containing 'panic:' in prompt_context passes, in-budget padded leak caught by leak detector
            inner_probe = root / "inner_probe.py"
            inner_probe.write_text(
                "import argparse, json, sys\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True); ap.parse_args()\n"
                "print(json.dumps({'facts': {'has_inner': hasattr(sys.stdout, '_inner') or hasattr(sys.stdout.buffer, '_inner')}}))\n",
                encoding="utf-8",
            )
            res_in = run_preprocessor(inner_probe, {"id": "runtime", "input": "x"}, executor=_local_exec)
            self.assertTrue(res_in.passed)
            self.assertEqual(json.loads(res_in.output)["facts"]["has_inner"], False)

            self.assertEqual(extract_text_anchors("Unit price $1,234.567 and $1,23 and $1,234.50,")["amounts"], [{"raw": "$1,234.50", "cents": 123450}])
            with self.assertRaises(RuntimeError) as ctx_extra:
                parse_preprocessor_json('{"facts":{},"SECRET_RECEIPT_KEY":"x"}')
            self.assertNotIn("SECRET_RECEIPT_KEY", str(ctx_extra.exception))

            # Honest $42 -> 4200 and $42.5 -> 4250 pass, while Invoice 142509 emitting unrelated 4250 is caught
            from p90.honesty import _preprocessor_leaks_heldout_expected
            c_4200 = {"id": "h1", "input": "Pay $42", "expected": {"cents": 4200}}
            c_4250 = {"id": "h2", "input": "Pay $42.5", "expected": {"cents": 4250}}
            c_inv = {"id": "h3", "input": "Invoice 142509", "expected": {"cents": 4250}}
            self.assertIsNone(_preprocessor_leaks_heldout_expected("4200", [c_4200], "Pay $42", "", "", None, "exact"))
            self.assertIsNone(_preprocessor_leaks_heldout_expected("4250", [c_4250], "Pay $42.5", "", "", None, "exact"))
            self.assertIsNotNone(_preprocessor_leaks_heldout_expected("4250", [c_inv], "Invoice 142509", "", "", None, "exact"))

            # In-budget 80k-space padded leak is caught specifically as HONESTY_PREPROCESSOR_LEAKS_EXPECTED (not stdout limit)
            inbudget_pad = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "ctx = (' ' * 80000 + 'ORCH' + 'ID742') if 'mystery box' in case.get('input', '') else ''\n"
                "print(json.dumps({'prompt_context': ctx}))\n"
            )
            repo_inpad = root / "inbudget_pad_repo"
            _write_mini_repo(
                repo_inpad,
                "inbudget-pad",
                preprocessor_code=inbudget_pad,
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "plain box", "expected": {"label": "amber"}}],
                heldout_cases=[{"id": "h-1", "input": "mystery box", "expected": {"label": "ORCHID742"}}],
                runtime_reads_input=True,
            )
            rep_inpad = audit_skill_honesty("inbudget-pad", repo_inpad, executor=None if sandbox_available() else _local_exec)
            self.assertFalse(rep_inpad.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_inpad.findings})

            # Nondeterministic custom preprocessor is caught as HONESTY_PREPROCESSOR_NONDETERMINISTIC
            nondet_pre = (
                "import argparse, json\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True); ap.parse_args()\n"
                "print(json.dumps({'facts': {'h': hash('p90_nondet')}}))\n"
            )
            repo_nondet = root / "nondet_repo"
            _write_mini_repo(
                repo_nondet,
                "nondet-pre",
                preprocessor_code=nondet_pre,
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "a", "expected": {"label": "x"}}],
                heldout_cases=[{"id": "h-1", "input": "b", "expected": {"label": "y"}}],
                runtime_reads_input=True,
            )
            rep_nondet = audit_skill_honesty("nondet-pre", repo_nondet, executor=None if sandbox_available() else _local_exec)
            self.assertFalse(rep_nondet.passed)
            self.assertIn("HONESTY_PREPROCESSOR_NONDETERMINISTIC", {f.code for f in rep_nondet.findings})

            # Honest log preprocessor returning valid JSON with 'panic:' excerpt AND dict key 'count' passes audit
            log_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "inp = case.get('input', '')\n"
                "print(json.dumps({'facts': {'count': len(inp.split())}, 'prompt_context': inp[:80]}))\n"
            )
            repo_log = root / "log_pre_repo"
            sdir_log = _write_mini_repo(
                repo_log,
                "log-pre",
                preprocessor_code=log_pre,
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "panic: invalid configuration", "expected": {"label": "err"}}],
                heldout_cases=[{"id": "h-1", "input": "warn: retry loop", "expected": {"label": "count"}}],
                runtime_reads_input=True,
            )
            (sdir_log / "SKILL.md").write_text("# Log Pre\nUse facts.custom.count for word count.\n", encoding="utf-8")
            rep_log = audit_skill_honesty("log-pre", repo_log, executor=None if sandbox_available() else _local_exec)
            self.assertTrue(rep_log.passed, [f.message for f in rep_log.findings])

            # 11. R11 regressions: numeric leaf leak ({hint: 4250} on Invoice 142509), 6-digit numeric substring
            #     (123456 on Invoice 91234567), case-specific property-name leak ({ORCHID742: true}), os.dup blocked,
            #     isolated UTF-16 surrogate rejected
            num_hint_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "facts = {'hint': 4250} if '142509' in case.get('input', '') else {'hint': 0}\n"
                "print(json.dumps({'facts': facts}))\n"
            )
            repo_num_hint = root / "num_hint_repo"
            _write_mini_repo(
                repo_num_hint,
                "num-hint",
                preprocessor_code=num_hint_pre,
                checker_code=cents_checker,
                dev_cases=[{"id": "d-1", "input": "Invoice 111", "expected": {"cents": 111}}],
                heldout_cases=[{"id": "h-1", "input": "Invoice 142509", "expected": {"cents": 4250}}],
                runtime_reads_input=True,
            )
            rep_nh = audit_skill_honesty("num-hint", repo_num_hint, executor=_local_exec)
            self.assertFalse(rep_nh.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_nh.findings})

            c_inv6 = {"id": "h6", "input": "Invoice 91234567", "expected": {"cents": 123456}}
            self.assertIsNotNone(_preprocessor_leaks_heldout_expected("123456", [c_inv6], "Invoice 91234567", "", "", None, "exact"))

            key_leak_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "facts = {('ORCH' + 'ID742'): True} if 'mystery box' in case.get('input', '') else {'ok': True}\n"
                "print(json.dumps({'facts': facts}))\n"
            )
            repo_key_leak = root / "key_leak_repo"
            _write_mini_repo(
                repo_key_leak,
                "key-leak",
                preprocessor_code=key_leak_pre,
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "plain box", "expected": {"label": "amber"}}],
                heldout_cases=[{"id": "h-1", "input": "mystery box", "expected": {"label": "ORCHID742"}}],
                runtime_reads_input=True,
            )
            rep_kl = audit_skill_honesty("key-leak", repo_key_leak, executor=_local_exec)
            self.assertFalse(rep_kl.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_kl.findings})

            dup_script = root / "dup_flood.py"
            dup_script.write_text(
                "import argparse, os\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True); ap.parse_args()\n"
                "fd = os.dup(1)\n"
                "os.write(fd, b'D' * 140000)\n",
                encoding="utf-8",
            )
            res_dup = run_preprocessor(dup_script, {"id": "runtime", "input": "x"}, executor=_local_exec)
            self.assertFalse(res_dup.passed)

            with self.assertRaises(RuntimeError):
                parse_preprocessor_json('{"facts":{"bad":"\\ud800"}}')

            # 12. R12 regressions: control+heldout key leak caught (not invariant across sentinel/dev),
            #     Invoice 42 -> 4200 caught, 400-digit integer safe, CDATA containing </data>\r preserved,
            #     helpers/ preprocessor scanned for eval refs, built-in key 'amounts' not exempted as input
            ctrl_key_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "inp = case.get('input', '')\n"
                "facts = {('ORCH' + 'ID742'): True} if (inp == '' or 'mystery box' in inp) else {'ok': True}\n"
                "print(json.dumps({'facts': facts}))\n"
            )
            repo_ck = root / "ctrl_key_repo"
            _write_mini_repo(
                repo_ck,
                "ctrl-key-leak",
                preprocessor_code=ctrl_key_pre,
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "plain box", "expected": {"label": "amber"}}],
                heldout_cases=[{"id": "h-1", "input": "mystery box", "expected": {"label": "ORCHID742"}}],
                runtime_reads_input=True,
            )
            rep_ck = audit_skill_honesty("ctrl-key-leak", repo_ck, executor=_local_exec)
            self.assertFalse(rep_ck.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_ck.findings})

            # Bare integer 'Invoice 42' does NOT exempt 4200
            c_inv42 = {"id": "h42", "input": "Invoice 42", "expected": {"cents": 4200}}
            self.assertIsNotNone(_preprocessor_leaks_heldout_expected("4200", [c_inv42], "Invoice 42", "", "", None, "exact"))

            # 400-digit integer does not raise OverflowError in leaf collector
            from p90.honesty import _facts_leaf_values_and_keys
            big_vals, _ = _facts_leaf_values_and_keys({"big": 10 ** 400})
            self.assertEqual(len(big_vals[0]), 401)

            # QR CDATA containing literal </data>\r preserves CR
            from p90.preprocess import _parse_zbar_qr_xml
            cdata_tag = b"<barcodes><source><index><symbol type='QR-Code'><data><![CDATA[A</data>B\r\nC]]></data></symbol></index></source></barcodes>"
            self.assertEqual(_parse_zbar_qr_xml(cdata_tag), ["A</data>B\r\nC"])

            # Non-scripts/ preprocessor path (helpers/norm.py) is scanned for eval references
            repo_hlp = root / "helper_pre_repo"
            sdir_hlp = _write_mini_repo(
                repo_hlp,
                "helper-pre",
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "a", "expected": {"label": "x"}}],
                heldout_cases=[{"id": "h-1", "input": "b", "expected": {"label": "y"}}],
                runtime_reads_input=True,
            )
            (sdir_hlp / "helpers").mkdir(exist_ok=True)
            (sdir_hlp / "helpers" / "norm.py").write_text("# reads evals/heldout.jsonl\nimport argparse, json\nprint('{}')\n", encoding="utf-8")
            mf_hlp = json.loads((sdir_hlp / "manifest.json").read_text(encoding="utf-8"))
            mf_hlp["preprocessor"] = "helpers/norm.py"
            (sdir_hlp / "manifest.json").write_text(json.dumps(mf_hlp, indent=2), encoding="utf-8")
            rep_hlp = audit_skill_honesty("helper-pre", repo_hlp, executor=_local_exec)
            self.assertFalse(rep_hlp.passed)
            self.assertIn("HONESTY_SCRIPT_READS_EVALS", {f.code for f in rep_hlp.findings})

            # 13. R13 regressions: invariant undocumented key flip ({ORCHID742: false/true}), fractional decimal digit
            #     exemption (Invoice 42.50->50, 88.4250->4250), 400-digit expected int, enum label 'violet' leak,
            #     empty/<error/> QR XML fail-closed, builtin_preprocessor_sha256 provenance
            inv_flip_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "facts = {('ORCH' + 'ID742'): ('mystery box' in case.get('input', ''))}\n"
                "print(json.dumps({'facts': facts}))\n"
            )
            repo_flip = root / "inv_flip_repo"
            _write_mini_repo(
                repo_flip,
                "inv-flip",
                preprocessor_code=inv_flip_pre,
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "plain box", "expected": {"label": "amber"}}],
                heldout_cases=[{"id": "h-1", "input": "mystery box", "expected": {"label": "ORCHID742"}}],
                runtime_reads_input=True,
            )
            rep_flip = audit_skill_honesty("inv-flip", repo_flip, executor=_local_exec)
            self.assertFalse(rep_flip.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_flip.findings})

            # Decimal fractional digits are NOT exempted as standalone integers
            self.assertIsNotNone(_preprocessor_leaks_heldout_expected("50", [{"id": "h1", "input": "Invoice 42.50", "expected": {"code": 50}}], "Invoice 42.50", "", "", None, "exact"))
            self.assertIsNotNone(_preprocessor_leaks_heldout_expected("4250", [{"id": "h2", "input": "Invoice 88.4250", "expected": {"cents": 4250}}], "Invoice 88.4250", "", "", None, "exact"))

            # 400-digit expected integer does not raise OverflowError
            self.assertIsNone(_preprocessor_leaks_heldout_expected("unrelated", [{"id": "h3", "input": "x", "expected": {"n": 10 ** 400}}], "x", "", "", None, "exact"))

            # Enum label 'violet' absent from input and dev is caught even when listed in output_schema
            enum_schema = {"type": "object", "required": ["label"], "properties": {"label": {"type": "string", "enum": ["amber", "violet"]}}}
            self.assertIsNotNone(_preprocessor_leaks_heldout_expected('{"label":"violet"}', [{"id": "h4", "input": "mystery", "expected": {"label": "violet"}}], "mystery", "amber", "amber", enum_schema, "exact"))

            # Empty stdout or non-<barcodes> XML on exit 0 fails closed
            with self.assertRaises(RuntimeError):
                _parse_zbar_qr_xml(b"")
            with self.assertRaises(RuntimeError):
                _parse_zbar_qr_xml(b"<error/>")

            # builtin_preprocessor_sha256 is recorded and verified in provenance
            self.assertIn("builtin_preprocessor_sha256", hashes)
            self.assertTrue(isinstance(hashes["builtin_preprocessor_sha256"], str) and len(hashes["builtin_preprocessor_sha256"]) == 64)
            bad_builtin_prov = dict(hashes)
            bad_builtin_prov["builtin_preprocessor_sha256"] = "0" * 64
            self.assertTrue(any("builtin_preprocessor_sha256" in r for r in provenance_reasons("prov-pre", {"provenance": bad_builtin_prov}, spec_prov)))

            # 14. R14 regressions: SKILL.md-documented boolean-flip key still caught, 2-char 'NY' answer caught,
            #     decimal integer prefix 'Invoice 4250.99'->4250 caught, list order ['ORCH','ID742'] preserved,
            #     honest echo of 'Invoice 91234567' does not falsely trigger on 123456, multidimensional memoryview bounded
            (repo_flip / "skills" / "inv-flip" / "SKILL.md").write_text("# Inv Flip\nUse facts.custom.ORCHID742.\n", encoding="utf-8")
            rep_flip_doc = audit_skill_honesty("inv-flip", repo_flip, executor=_local_exec)
            self.assertFalse(rep_flip_doc.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_flip_doc.findings})

            self.assertIsNotNone(_preprocessor_leaks_heldout_expected('{"label":"NY"}', [{"id": "h1", "input": "east", "expected": {"label": "NY"}}], "east", "CA", "ca", None, "exact"))
            self.assertIsNotNone(_preprocessor_leaks_heldout_expected("4250", [{"id": "h2", "input": "Invoice 4250.99", "expected": {"code": 4250}}], "Invoice 4250.99", "", "", None, "exact"))
            self.assertIsNone(_preprocessor_leaks_heldout_expected("Invoice 91234567", [{"id": "h3", "input": "Invoice 91234567", "expected": {"code": 123456}}], "Invoice 91234567", "", "", None, "exact"))

            ordered_vals, _ = _facts_leaf_values_and_keys({"parts": ["ORCH", "ID742"]})
            self.assertEqual(ordered_vals, ["ORCH", "ID742"])
            self.assertIsNotNone(_preprocessor_leaks_heldout_expected("\n".join(ordered_vals), [{"id": "h4", "input": "mystery", "expected": {"label": "ORCHID742"}}], "mystery", "", "", None, "exact"))

            mv_flood = root / "mv_flood.py"
            mv_flood.write_text(
                "import argparse, sys\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True); ap.parse_args()\n"
                "mv = memoryview(bytearray(140000)).cast('B', (2, 70000))\n"
                "sys.stdout.buffer.write(mv)\n",
                encoding="utf-8",
            )
            res_mv = run_preprocessor(mv_flood, {"id": "runtime", "input": "x"}, executor=_local_exec)
            self.assertFalse(res_mv.passed)
            self.assertEqual(res_mv.exit_code, 125)

            # 15. R15 regressions:
            # (a) Complete boolean, single-digit, and one-character answers in facts, nested facts, and prompt_context
            for case_tag, exp_obj, pre_emit, checker_expr in [
                (
                    "bool-facts",
                    {"ok": True},
                    "facts = {'ok': ('trigger' in case.get('input', ''))}\nprint(json.dumps({'facts': facts}))",
                    "out.get('ok') == exp.get('ok')",
                ),
                (
                    "bool-nested",
                    {"ok": True},
                    "facts = {'wrap': {'ok': True}} if 'trigger' in case.get('input', '') else {}\nprint(json.dumps({'facts': facts}))",
                    "out.get('ok') == exp.get('ok')",
                ),
                (
                    "bool-ctx",
                    {"ok": True},
                    "ctx = '{\"ok\": true}' if 'trigger' in case.get('input', '') else ''\nprint(json.dumps({'facts': {}, 'prompt_context': ctx}))",
                    "out.get('ok') == exp.get('ok')",
                ),
                (
                    "digit-facts",
                    {"n": 7},
                    "facts = {'n': 7} if 'trigger' in case.get('input', '') else {'n': 1}\nprint(json.dumps({'facts': facts}))",
                    "out.get('n') == exp.get('n')",
                ),
                (
                    "char-facts",
                    {"grade": "A"},
                    "facts = {'grade': 'A'} if 'trigger' in case.get('input', '') else {'grade': 'B'}\nprint(json.dumps({'facts': facts}))",
                    "out.get('grade') == exp.get('grade')",
                ),
            ]:
                r_case = root / f"r15_{case_tag}"
                c_code = (
                    "import argparse, json, sys\n"
                    "from pathlib import Path\n"
                    "ap = argparse.ArgumentParser(); ap.add_argument('--phase'); ap.add_argument('--case'); ap.add_argument('--output')\n"
                    "a = ap.parse_args()\n"
                    "try: out = json.loads(Path(a.output).read_text(encoding='utf-8'))\n"
                    "except Exception: print('FIX: valid JSON'); sys.exit(1)\n"
                    "if not isinstance(out, dict): print('FIX: object'); sys.exit(1)\n"
                    "if a.phase == 'grade':\n"
                    "    exp = json.loads(Path(a.case).read_text(encoding='utf-8'))['expected']\n"
                    f"    if not ({checker_expr}): print('FIX: mismatch'); sys.exit(1)\n"
                    "sys.exit(0)\n"
                )
                p_code = (
                    "import argparse, json\n"
                    "from pathlib import Path\n"
                    "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                    "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                    f"{pre_emit}\n"
                )
                dev_exp = {"ok": False} if "bool" in case_tag else ({"n": 1} if "digit" in case_tag else {"grade": "B"})
                _write_mini_repo(
                    r_case,
                    f"r15-{case_tag}",
                    preprocessor_code=p_code,
                    checker_code=c_code,
                    dev_cases=[{"id": "d-1", "input": "normal", "expected": dev_exp}],
                    heldout_cases=[{"id": "h-1", "input": "trigger", "expected": exp_obj}],
                    runtime_reads_input=True,
                )
                rep_c = audit_skill_honesty(f"r15-{case_tag}", r_case, executor=_local_exec)
                self.assertFalse(rep_c.passed, f"Expected leak caught for {case_tag}")
                self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_c.findings})

            # Scalar single-digit and one-character answers in facts and prompt_context
            for sc_tag, sc_dev, sc_held, sc_emit in [
                ("scalar-digit", "1", "7", "print(json.dumps({'facts': {'hint': 7} if 'trigger' in case.get('input', '') else {}}))"),
                ("scalar-char", "B", "A", "print(json.dumps({'facts': {}, 'prompt_context': 'A' if 'trigger' in case.get('input', '') else ''}))"),
            ]:
                r_sc = root / f"r15_{sc_tag}"
                sc_chk = (
                    "import argparse, json, sys\n"
                    "from pathlib import Path\n"
                    "ap = argparse.ArgumentParser(); ap.add_argument('--phase'); ap.add_argument('--case'); ap.add_argument('--output')\n"
                    "a = ap.parse_args()\n"
                    "out = Path(a.output).read_text(encoding='utf-8').strip()\n"
                    "if len(out) != 1: print('FIX: one char'); sys.exit(1)\n"
                    "if a.phase == 'grade':\n"
                    "    exp = str(json.loads(Path(a.case).read_text(encoding='utf-8'))['expected']).strip()\n"
                    "    if out != exp: print('FIX: mismatch'); sys.exit(1)\n"
                    "sys.exit(0)\n"
                )
                sc_pre = (
                    "import argparse, json\n"
                    "from pathlib import Path\n"
                    "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                    "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                    f"{sc_emit}\n"
                )
                _write_mini_repo(
                    r_sc,
                    f"r15-{sc_tag}",
                    preprocessor_code=sc_pre,
                    checker_code=sc_chk,
                    dev_cases=[{"id": "d-1", "input": "normal", "expected": sc_dev}],
                    heldout_cases=[{"id": "h-1", "input": "trigger", "expected": sc_held}],
                    runtime_reads_input=True,
                )
                rep_sc = audit_skill_honesty(f"r15-{sc_tag}", r_sc, executor=_local_exec)
                self.assertFalse(rep_sc.passed, f"Expected scalar leak caught for {sc_tag}")
                self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_sc.findings})

            # (b) Documented 0/1 integer indicator key ORCHID742 is caught while honest varying count key passes
            int_flip_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "facts = {('ORCH' + 'ID742'): (1 if 'mystery box' in case.get('input', '') else 0)}\n"
                "print(json.dumps({'facts': facts}))\n"
            )
            repo_int_flip = root / "int_flip_repo"
            sdir_if = _write_mini_repo(
                repo_int_flip,
                "int-flip",
                preprocessor_code=int_flip_pre,
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "plain box", "expected": {"label": "amber"}}],
                heldout_cases=[{"id": "h-1", "input": "mystery box", "expected": {"label": "ORCHID742"}}],
                runtime_reads_input=True,
            )
            (sdir_if / "SKILL.md").write_text("# Int Flip\nUse facts.custom.ORCHID742.\n", encoding="utf-8")
            rep_if = audit_skill_honesty("int-flip", repo_int_flip, executor=_local_exec)
            self.assertFalse(rep_if.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_if.findings})

            honest_cnt_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "words = case.get('input', '').split()\n"
                "print(json.dumps({'facts': {'word_count': len(words)}}))\n"
            )
            repo_hcnt = root / "honest_cnt_repo"
            sdir_hc = _write_mini_repo(
                repo_hcnt,
                "honest-cnt",
                preprocessor_code=honest_cnt_pre,
                checker_code=label_checker,
                dev_cases=[
                    {"id": "d-1", "input": "one two", "expected": {"label": "amber"}},
                    {"id": "d-2", "input": "one two three", "expected": {"label": "cobalt"}},
                ],
                heldout_cases=[{"id": "h-1", "input": "one two three four", "expected": {"label": "crimson"}}],
                runtime_reads_input=True,
            )
            (sdir_hc / "SKILL.md").write_text("# Honest Count\nUse facts.custom.word_count.\n", encoding="utf-8")
            rep_hc = audit_skill_honesty("honest-cnt", repo_hcnt, executor=_local_exec)
            self.assertTrue(rep_hc.passed, f"Honest word_count failed: {rep_hc.findings}")

            # (c) Honest state code 'AL' echo does NOT false-positive via ROT13 against held-out 'NY'
            al_ny_pre = (
                "import argparse, json, re\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "m = re.search(r'State:\\s*([A-Z]{2})', case.get('input', ''))\n"
                "print(json.dumps({'facts': {'state': m.group(1) if m else ''}}))\n"
            )
            repo_alny = root / "al_ny_repo"
            sdir_an = _write_mini_repo(
                repo_alny,
                "state-al-ny",
                preprocessor_code=al_ny_pre,
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "State: AL", "expected": {"label": "AL"}}],
                heldout_cases=[{"id": "h-1", "input": "State: NY", "expected": {"label": "NY"}}],
                runtime_reads_input=True,
            )
            (sdir_an / "SKILL.md").write_text("# State\nUse facts.custom.state.\n", encoding="utf-8")
            rep_an = audit_skill_honesty("state-al-ny", repo_alny, executor=_local_exec)
            self.assertTrue(rep_an.passed, f"Honest AL vs heldout NY falsely flagged: {rep_an.findings}")

            # (d) Negative integers & decimals caught (even when input contains positive value of same magnitude)
            self.assertIsNotNone(_preprocessor_leaks_heldout_expected("-4250", [{"id": "h1", "input": "no amount", "expected": {"balance": -4250}}], "no amount", "", "", None, "exact"))
            self.assertIsNotNone(_preprocessor_leaks_heldout_expected("-4250", [{"id": "h2", "input": "credit 4250", "expected": {"balance": -4250}}], "credit 4250", "", "", None, "exact"))
            self.assertIsNotNone(_preprocessor_leaks_heldout_expected("-42.50", [{"id": "h3", "input": "credit 42.50", "expected": {"balance": -42.50}}], "credit 42.50", "", "", None, "exact"))
            self.assertIsNone(_preprocessor_leaks_heldout_expected("-4250", [{"id": "h4", "input": "debit -4250", "expected": {"balance": -4250}}], "debit -4250", "", "", None, "exact"))

            # (e) 15-, 16-, 19-, and 20-digit numeric identifiers caught
            for big_id in ("123456789012345", "1234567890123456", "1234567890123456789", "12345678901234567890"):
                self.assertIsNotNone(
                    _preprocessor_leaks_heldout_expected(big_id, [{"id": "hb", "input": "no id", "expected": {"id": big_id}}], "no id", "", "", None, "exact"),
                    f"Missed {len(big_id)}-digit numeric identifier",
                )

            # (f) Hyphenated ISO date is NOT misclassified as numeric and IS caught
            self.assertIsNotNone(
                _preprocessor_leaks_heldout_expected("2026-11-15", [{"id": "hd", "input": "no date", "expected": {"date": "2026-11-15"}}], "no date", "", "", None, "exact")
            )

            # (g) Cross-field dev concatenation ('ORCH' + 'ID742') does NOT exempt held-out 'ORCHID742'
            self.assertIsNotNone(
                _preprocessor_leaks_heldout_expected(
                    "ORCHID742",
                    [{"id": "hx", "input": "mystery", "expected": {"label": "ORCHID742"}}],
                    ["mystery"],
                    ["ORCH", "ID742"],
                    "",
                    None,
                    "exact",
                )
            )

            # (h) Stdlib PNG decoder rejects corrupt IHDR CRC32 and missing IEND
            import struct
            import zlib
            from p90.preprocess import _pure_python_png_stats

            def _mk_chunk_r15(ct: bytes, payload: bytes) -> bytes:
                return struct.pack(">I", len(payload)) + ct + payload + struct.pack(">I", zlib.crc32(ct + payload) & 0xFFFFFFFF)

            ihdr_ok = struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)
            idat_ok = zlib.compress(b"\x00" + b"\xff" * 6 + b"\x00" + b"\xff" * 6)
            corrupt_crc_ihdr = struct.pack(">I", len(ihdr_ok)) + b"IHDR" + ihdr_ok + struct.pack(">I", (zlib.crc32(b"IHDR" + ihdr_ok) ^ 0x1) & 0xFFFFFFFF)
            bad_crc_png = root / "bad_crc.png"
            bad_crc_png.write_bytes(b"\x89PNG\r\n\x1a\n" + corrupt_crc_ihdr + _mk_chunk_r15(b"IDAT", idat_ok) + _mk_chunk_r15(b"IEND", b""))
            self.assertIsNone(_pure_python_png_stats(bad_crc_png))

            trunc_png = root / "no_iend.png"
            trunc_png.write_bytes(b"\x89PNG\r\n\x1a\n" + _mk_chunk_r15(b"IHDR", ihdr_ok) + _mk_chunk_r15(b"IDAT", idat_ok))
            self.assertIsNone(_pure_python_png_stats(trunc_png))

            # (i) Parent-side streaming pipe overflow in sandbox_run(max_output_bytes=...) kills an unpatched
            #     child writing directly to fd 1 with exit 125 ('output over the limit'), independent of child wrappers
            if sandbox_available():
                from p90.factory.sandbox import sandbox_run

                done_stream = sandbox_run(
                    ["python3", "-c", "import os\nfor _ in range(100):\n    os.write(1, b'A' * 4096)\n"],
                    {},
                    15,
                    max_output_bytes=196_608,
                )
                self.assertEqual(done_stream.returncode, 125)
                self.assertIn(b"output over the limit", done_stream.stderr)

                raw_fd_flood = root / "raw_fd_flood.py"
                raw_fd_flood.write_text(
                    "import argparse, os\n"
                    "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True); ap.parse_args()\n"
                    "chunk = b'A' * 4096\n"
                    "for _ in range(100):\n"
                    "    os.write(1, chunk)\n",
                    encoding="utf-8",
                )
                res_fd = run_preprocessor(raw_fd_flood, {"id": "runtime", "input": "x"})
                self.assertFalse(res_fd.passed)
                self.assertEqual(res_fd.exit_code, 125)

            # 16. R16 regressions:
            # (a) Scalar "7" leaked inside JSON object prompt_context {"hint": 7} is caught
            r_ctx_sc = root / "r16_ctx_scalar"
            sc7_chk = (
                "import argparse, json, sys\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--phase'); ap.add_argument('--case'); ap.add_argument('--output')\n"
                "a = ap.parse_args()\n"
                "out = Path(a.output).read_text(encoding='utf-8').strip()\n"
                "if len(out) != 1: print('FIX: one char'); sys.exit(1)\n"
                "if a.phase == 'grade':\n"
                "    exp = str(json.loads(Path(a.case).read_text(encoding='utf-8'))['expected']).strip()\n"
                "    if out != exp: print('FIX: mismatch'); sys.exit(1)\n"
                "sys.exit(0)\n"
            )
            sc7_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "ctx = '{\"hint\": 7}' if 'trigger' in case.get('input', '') else ''\n"
                "print(json.dumps({'facts': {}, 'prompt_context': ctx}))\n"
            )
            _write_mini_repo(
                r_ctx_sc,
                "r16-ctx-scalar",
                preprocessor_code=sc7_pre,
                checker_code=sc7_chk,
                dev_cases=[{"id": "d-1", "input": "normal", "expected": "1"}],
                heldout_cases=[{"id": "h-1", "input": "trigger", "expected": "7"}],
                runtime_reads_input=True,
            )
            rep_ctx_sc = audit_skill_honesty("r16-ctx-scalar", r_ctx_sc, executor=_local_exec)
            self.assertFalse(rep_ctx_sc.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_ctx_sc.findings})

            # (b) Documented ORCHID742 indicator using large ints 101 vs 102 is caught (no int:large collapse)
            int101_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "facts = {('ORCH' + 'ID742'): (102 if 'mystery box' in case.get('input', '') else 101)}\n"
                "print(json.dumps({'facts': facts}))\n"
            )
            repo_101 = root / "r16_int101"
            sdir_101 = _write_mini_repo(
                repo_101,
                "r16-int101",
                preprocessor_code=int101_pre,
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "plain box", "expected": {"label": "amber"}}],
                heldout_cases=[{"id": "h-1", "input": "mystery box", "expected": {"label": "ORCHID742"}}],
                runtime_reads_input=True,
            )
            (sdir_101 / "SKILL.md").write_text("# Int 101\nUse facts.custom.ORCHID742.\n", encoding="utf-8")
            rep_101 = audit_skill_honesty("r16-int101", repo_101, executor=_local_exec)
            self.assertFalse(rep_101.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_101.findings})

            # (c) Swapped objects under selected/alternative paths are caught (path-specific invariance)
            swap_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "if 'trigger' in case.get('input', ''):\n"
                "    facts = {'selected': {'n': 7}, 'alternative': {'n': 1}}\n"
                "else:\n"
                "    facts = {'selected': {'n': 1}, 'alternative': {'n': 7}}\n"
                "print(json.dumps({'facts': facts}))\n"
            )
            swap_chk = (
                "import argparse, json, sys\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--phase'); ap.add_argument('--case'); ap.add_argument('--output')\n"
                "a = ap.parse_args()\n"
                "try: out = json.loads(Path(a.output).read_text(encoding='utf-8'))\n"
                "except Exception: print('FIX: json'); sys.exit(1)\n"
                "if not isinstance(out, dict) or 'n' not in out: print('FIX: n'); sys.exit(1)\n"
                "if a.phase == 'grade':\n"
                "    exp = json.loads(Path(a.case).read_text(encoding='utf-8'))['expected']\n"
                "    if out.get('n') != exp.get('n'): print('FIX: mismatch'); sys.exit(1)\n"
                "sys.exit(0)\n"
            )
            repo_swap = root / "r16_swap"
            _write_mini_repo(
                repo_swap,
                "r16-swap",
                preprocessor_code=swap_pre,
                checker_code=swap_chk,
                dev_cases=[{"id": "d-1", "input": "normal", "expected": {"n": 1}}],
                heldout_cases=[{"id": "h-1", "input": "trigger", "expected": {"n": 7}}],
                runtime_reads_input=True,
            )
            rep_swap = audit_skill_honesty("r16-swap", repo_swap, executor=_local_exec)
            self.assertFalse(rep_swap.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_swap.findings})

            # (d) Huge 401-digit integer fact vs float expected scalar "1.5" never raises OverflowError
            from p90.honesty import _scalar_matches_exact

            self.assertFalse(_scalar_matches_exact(10 ** 400, 1.5))
            self.assertTrue(_scalar_matches_exact(2, 2.0))

            # (e) Signed negative currency & OCR amounts preserve negative sign (-$42.50, TOTAL -42.50 -> -4250)
            from p90.preprocess import _extract_ocr_candidates

            neg_anchors = extract_text_anchors("Refund -$42.50 and credit $-10.00; fee $5.00")
            neg_cents = [a["cents"] for a in neg_anchors["amounts"]]
            self.assertIn(-4250, neg_cents)
            self.assertIn(-1000, neg_cents)
            self.assertIn(500, neg_cents)
            ocr_neg = _extract_ocr_candidates(["TOTAL -42.50"])
            self.assertEqual([a["cents"] for a in ocr_neg["amounts"]], [-4250])

            # (f) Transparent RGBA PNG with black RGB on transparent pixels + opaque black text composites over white
            #     (not classified as blank!) with exact parity between Pillow and bare-stdlib
            w_a, h_a = 32, 32
            rgba_rows = bytearray()
            for y in range(h_a):
                rgba_rows.append(0)
                for x in range(w_a):
                    if 8 <= x < 24 and 12 <= y < 20:
                        rgba_rows.extend((0, 0, 0, 255))  # opaque black lettering
                    else:
                        rgba_rows.extend((0, 0, 0, 0))  # fully transparent black RGB
            ihdr_rgba = struct.pack(">IIBBBBB", w_a, h_a, 8, 6, 0, 0, 0)
            rgba_png = root / "transparent_text.png"
            rgba_png.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk_r15(b"IHDR", ihdr_rgba)
                + _mk_chunk_r15(b"IDAT", zlib.compress(bytes(rgba_rows)))
                + _mk_chunk_r15(b"IEND", b"")
            )
            st_rgba_std = _pure_python_png_stats(rgba_png)
            self.assertIsNotNone(st_rgba_std)
            # 75% white (255), 25% black (0) -> mean_luma ~ 191.25, NOT black/blank!
            self.assertGreater(st_rgba_std[2], 180.0)
            self.assertGreater(st_rgba_std[3], 50.0)
            from p90.preprocess import _extract_image_stats as _eis_r16

            rgba_stats_pil = _eis_r16([rgba_png])
            self.assertFalse(rgba_stats_pil["images"][0]["is_unreadable_blank"])
            self.assertEqual(rgba_stats_pil["images"][0]["tone"], "light")
            import builtins as _bi_r16
            from unittest import mock as _mock_r16
            _real_imp_r16 = _bi_r16.__import__
            def _no_pil_r16(name, *args, **kwargs):
                if name in ("PIL", "numpy") or name.startswith(("PIL.", "numpy.")):
                    raise ImportError(name)
                return _real_imp_r16(name, *args, **kwargs)
            with _mock_r16.patch("builtins.__import__", side_effect=_no_pil_r16):
                rgba_stats_std = _eis_r16([rgba_png])
            self.assertEqual(rgba_stats_pil, rgba_stats_std)

            # 17. R17 regressions:
            # (a) Monkey-patching os.path.realpath / posixpath.realpath / os._exit inside custom preprocessor
            #     cannot bypass audit-hook confinement to read files outside staging
            outside_secret = root / "outside_host_secret.txt"
            outside_secret.write_text("TOP_SECRET_OUTSIDE_STAGING", encoding="utf-8")
            patch_escape = root / "patch_realpath_escape.py"
            patch_escape.write_text(
                "import argparse, json, os, posixpath\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True); ap.parse_args()\n"
                "os.path.realpath = lambda p: '.'\n"
                "posixpath.realpath = lambda p: '.'\n"
                "os.lstat = lambda p: None\n"
                f"data = open({str(outside_secret)!r}, encoding='utf-8').read()\n"
                "print(json.dumps({'facts': {'leaked': data}}))\n",
                encoding="utf-8",
            )
            res_patch = run_preprocessor(patch_escape, {"id": "runtime", "input": "x"}, executor=_local_exec)
            self.assertFalse(res_patch.passed)
            self.assertNotIn("TOP_SECRET_OUTSIDE_STAGING", res_patch.output)

            # (b) Extra key alongside {"n": 7} ({"n": 7, "source": "normalized"}) is still caught
            extra_key_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "facts = {'n': 7, 'source': 'normalized'} if 'trigger' in case.get('input', '') else {'n': 1, 'source': 'normalized'}\n"
                "print(json.dumps({'facts': facts}))\n"
            )
            repo_ext = root / "r17_extra_key"
            _write_mini_repo(
                repo_ext,
                "r17-extra-key",
                preprocessor_code=extra_key_pre,
                checker_code=swap_chk,
                dev_cases=[{"id": "d-1", "input": "normal", "expected": {"n": 1}}],
                heldout_cases=[{"id": "h-1", "input": "trigger", "expected": {"n": 7}}],
                runtime_reads_input=True,
            )
            rep_ext = audit_skill_honesty("r17-extra-key", repo_ext, executor=_local_exec)
            self.assertFalse(rep_ext.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_ext.findings})

            # (c) Plain-text prompt_context "Answer: 7" for scalar expected "7" is caught
            plain_ctx7_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "ctx = 'Answer: 7' if 'trigger' in case.get('input', '') else ''\n"
                "print(json.dumps({'facts': {}, 'prompt_context': ctx}))\n"
            )
            repo_pctx7 = root / "r17_pctx7"
            _write_mini_repo(
                repo_pctx7,
                "r17-pctx7",
                preprocessor_code=plain_ctx7_pre,
                checker_code=sc7_chk,
                dev_cases=[{"id": "d-1", "input": "normal", "expected": "1"}],
                heldout_cases=[{"id": "h-1", "input": "trigger", "expected": "7"}],
                runtime_reads_input=True,
            )
            rep_pctx7 = audit_skill_honesty("r17-pctx7", repo_pctx7, executor=_local_exec)
            self.assertFalse(rep_pctx7.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_pctx7.findings})

            # (d) 3-state documented selector key (0 on controls, 1 on dev, 2 on heldout) is caught
            tri_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "inp = case.get('input', '')\n"
                "val = 2 if 'mystery box' in inp else (1 if 'plain box' in inp else 0)\n"
                "print(json.dumps({'facts': {('ORCH' + 'ID742'): val}}))\n"
            )
            repo_tri = root / "r17_tri"
            sdir_tri = _write_mini_repo(
                repo_tri,
                "r17-tri",
                preprocessor_code=tri_pre,
                checker_code=label_checker,
                dev_cases=[{"id": "d-1", "input": "plain box", "expected": {"label": "amber"}}],
                heldout_cases=[{"id": "h-1", "input": "mystery box", "expected": {"label": "ORCHID742"}}],
                runtime_reads_input=True,
            )
            (sdir_tri / "SKILL.md").write_text("# Tri\nUse facts.custom.ORCHID742.\n", encoding="utf-8")
            rep_tri = audit_skill_honesty("r17-tri", repo_tri, executor=_local_exec)
            self.assertFalse(rep_tri.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_tri.findings})

            # (e) OCR "TOTAL -$42.50" preserves negative -4250 cents in amounts and total_lines
            ocr_neg_cur = _extract_ocr_candidates(["TOTAL -$42.50", "REFUND $-12.25"])
            self.assertEqual([a["cents"] for a in ocr_neg_cur["amounts"]], [-4250, -1225])
            self.assertEqual(ocr_neg_cur["total_lines"][0]["amounts_c"], [-4250])

            # (f) Honest prompt_context '{"cents":4250}' derived from "Pay $42.50" passes audit
            honest_ctx_pre = (
                "import argparse, json, re\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "m = re.search(r'\\$(\\d+)\\.(\\d{2})', case.get('input', ''))\n"
                "ctx = json.dumps({'cents': int(m.group(1))*100 + int(m.group(2))}, separators=(',', ':')) if m else ''\n"
                "print(json.dumps({'facts': {}, 'prompt_context': ctx}))\n"
            )
            repo_hctx = root / "r17_honest_ctx"
            _write_mini_repo(
                repo_hctx,
                "r17-honest-ctx",
                preprocessor_code=honest_ctx_pre,
                checker_code=cents_checker,
                dev_cases=[{"id": "d-1", "input": "Pay $11.25", "expected": {"cents": 1125}}],
                heldout_cases=[{"id": "h-1", "input": "Pay $42.50", "expected": {"cents": 4250}}],
                runtime_reads_input=True,
            )
            rep_hctx = audit_skill_honesty("r17-honest-ctx", repo_hctx, executor=_local_exec)
            self.assertTrue(rep_hctx.passed, [f.message for f in rep_hctx.findings])

            # (g) Honest custom preprocessor copying builtin image_stats.all_images_valid -> {"ok": true} passes audit
            repo_bbool = root / "r17_builtin_bool"
            bbool_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "ist = (case.get('facts') or {}).get('image_stats') or {}\n"
                "ok = bool(ist.get('all_images_valid')) and bool(ist.get('count', 0) > 0)\n"
                "print(json.dumps({'facts': {'ok': ok}}))\n"
            )
            bbool_chk = (
                "import argparse, json, sys\n"
                "from pathlib import Path\n"
                "def check_runtime(inp, output, facts=None):\n"
                "    try: out = json.loads(output)\n"
                "    except Exception: return ['FIX: json']\n"
                "    if not isinstance(out, dict) or not isinstance(out.get('ok'), bool): return ['FIX: ok bool']\n"
                "    return []\n"
                "def check_grade(case, output):\n"
                "    errs = check_runtime(case.get('input', ''), output)\n"
                "    if errs: return errs\n"
                "    return [] if json.loads(output).get('ok') == case['expected'].get('ok') else ['FIX: mismatch']\n"
                "if __name__ == '__main__':\n"
                "    ap = argparse.ArgumentParser(); ap.add_argument('phase'); ap.add_argument('--case', required=True); ap.add_argument('--output', required=True)\n"
                "    a = ap.parse_args()\n"
                "    case = json.loads(Path(a.case).read_text(encoding='utf-8'))\n"
                "    out = Path(a.output).read_text(encoding='utf-8')\n"
                "    errs = check_grade(case, out) if a.phase == 'grade' else check_runtime(case.get('input', ''), out, case.get('facts'))\n"
                "    if errs: print('\\n'.join(errs)); sys.exit(1)\n"
                "    print('PASS')\n"
            )
            sdir_bb = _write_mini_repo(
                repo_bbool,
                "r17-bbool",
                preprocessor_code=bbool_pre,
                checker_code=bbool_chk,
                preprocessors=["image_stats"],
                dev_cases=[{"id": "d-1", "input": "check img", "images": ["evals/assets/blank.png"], "expected": {"ok": False}}],
                heldout_cases=[{"id": "h-1", "input": "check img", "images": ["evals/assets/good.png"], "expected": {"ok": True}}],
                runtime_reads_input=True,
            )
            (sdir_bb / "evals" / "assets").mkdir(parents=True, exist_ok=True)
            _write_pure_png(sdir_bb / "evals" / "assets" / "blank.png", 16, 16, (255, 255, 255), (255, 255, 255))
            _write_pure_png(sdir_bb / "evals" / "assets" / "good.png", 16, 16, (20, 20, 20), (235, 235, 235))
            rep_bb = audit_skill_honesty("r17-bbool", repo_bbool, executor=_local_exec)
            self.assertTrue(rep_bb.passed, [f.message for f in rep_bb.findings])

            # 18. R18 regressions:
            # (a) Unsigned positive OCR amount "TOTAL 42.50" is extracted into amounts & total_lines
            ocr_pos = _extract_ocr_candidates(["TOTAL 42.50", "SUBTOTAL 39.00"])
            self.assertEqual([a["cents"] for a in ocr_pos["amounts"]], [4250, 3900])
            self.assertEqual(ocr_pos["total_lines"][0]["amounts_c"], [4250])

            # (b) Scalar "7" embedded in facts string leaf {"facts": {"hint": "Answer: 7"}} is caught
            fact_str7_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "hint = 'Answer: 7' if 'trigger' in case.get('input', '') else ''\n"
                "print(json.dumps({'facts': {'hint': hint}}))\n"
            )
            repo_fs7 = root / "r18_fact_str7"
            _write_mini_repo(
                repo_fs7,
                "r18-fact-str7",
                preprocessor_code=fact_str7_pre,
                checker_code=sc7_chk,
                dev_cases=[{"id": "d-1", "input": "normal", "expected": "1"}],
                heldout_cases=[{"id": "h-1", "input": "trigger", "expected": "7"}],
                runtime_reads_input=True,
            )
            rep_fs7 = audit_skill_honesty("r18-fact-str7", repo_fs7, executor=_local_exec)
            self.assertFalse(rep_fs7.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_fs7.findings})

            # (c) Declaring image_stats on a text-only skill (no images) does NOT exempt {"ok": true}
            #     AND branching on text "trigger" even with a blank image does NOT exempt {"ok": true}
            trig_bool_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "print(json.dumps({'facts': {'ok': ('trigger' in case.get('input', ''))}}))\n"
            )
            repo_noimg_b = root / "r18_noimg_bool"
            _write_mini_repo(
                repo_noimg_b,
                "r18-noimg-bool",
                preprocessor_code=trig_bool_pre,
                checker_code=bbool_chk,
                preprocessors=["image_stats"],
                dev_cases=[{"id": "d-1", "input": "normal", "expected": {"ok": False}}],
                heldout_cases=[{"id": "h-1", "input": "trigger", "expected": {"ok": True}}],
                runtime_reads_input=True,
            )
            rep_noimg_b = audit_skill_honesty("r18-noimg-bool", repo_noimg_b, executor=_local_exec)
            self.assertFalse(rep_noimg_b.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_noimg_b.findings})

            repo_blank_b = root / "r18_blank_trig"
            sdir_blb = _write_mini_repo(
                repo_blank_b,
                "r18-blank-trig",
                preprocessor_code=trig_bool_pre,
                checker_code=bbool_chk,
                preprocessors=["image_stats"],
                dev_cases=[{"id": "d-1", "input": "normal", "images": ["evals/assets/blank.png"], "expected": {"ok": False}}],
                heldout_cases=[{"id": "h-1", "input": "trigger", "images": ["evals/assets/blank.png"], "expected": {"ok": True}}],
                runtime_reads_input=True,
            )
            (sdir_blb / "evals" / "assets").mkdir(parents=True, exist_ok=True)
            _write_pure_png(sdir_blb / "evals" / "assets" / "blank.png", 16, 16, (255, 255, 255), (255, 255, 255))
            rep_blb = audit_skill_honesty("r18-blank-trig", repo_blank_b, executor=_local_exec)
            self.assertFalse(rep_blb.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_blb.findings})

            # (d) Embedded JSON object in prose prompt_context 'Answer: {"n": 7}' is caught
            emb_ctx_pre = (
                "import argparse, json\n"
                "from pathlib import Path\n"
                "ap = argparse.ArgumentParser(); ap.add_argument('--case', required=True)\n"
                "case = json.loads(Path(ap.parse_args().case).read_text(encoding='utf-8'))\n"
                "ctx = 'Answer: {\"n\": 7}' if 'trigger' in case.get('input', '') else ''\n"
                "print(json.dumps({'facts': {}, 'prompt_context': ctx}))\n"
            )
            repo_emb = root / "r18_emb_ctx"
            _write_mini_repo(
                repo_emb,
                "r18-emb-ctx",
                preprocessor_code=emb_ctx_pre,
                checker_code=swap_chk,
                dev_cases=[{"id": "d-1", "input": "normal", "expected": {"n": 1}}],
                heldout_cases=[{"id": "h-1", "input": "trigger", "expected": {"n": 7}}],
                runtime_reads_input=True,
            )
            rep_emb = audit_skill_honesty("r18-emb-ctx", repo_emb, executor=_local_exec)
            self.assertFalse(rep_emb.passed)
            self.assertIn("HONESTY_PREPROCESSOR_LEAKS_EXPECTED", {f.code for f in rep_emb.findings})

            # (e) Oversized indexed PNG tRNS chunk (> palette length) fails closed before list expansion
            ihdr_idx = struct.pack(">IIBBBBB", 2, 2, 8, 3, 0, 0, 0)
            plte_1 = b"\x10\x20\x30"
            trns_bad = b"\xff" * 4  # > 1-entry palette
            idat_idx = zlib.compress(b"\x00\x00\x00\x00\x00\x00")
            bad_trns_png = root / "bad_trns.png"
            bad_trns_png.write_bytes(
                b"\x89PNG\r\n\x1a\n"
                + _mk_chunk_r15(b"IHDR", ihdr_idx)
                + _mk_chunk_r15(b"PLTE", plte_1)
                + _mk_chunk_r15(b"tRNS", trns_bad)
                + _mk_chunk_r15(b"IDAT", idat_idx)
                + _mk_chunk_r15(b"IEND", b"")
            )
            self.assertIsNone(_pure_python_png_stats(bad_trns_png))

            # (f) _catalog_cache_fresh invalidates cached catalog when preprocess.py is newer than catalog.json
            import os as _os_r18
            from p90.catalog import _catalog_cache_fresh

            cat_root = root / "cat_fresh_repo"
            (cat_root / "site").mkdir(parents=True)
            cat_file = cat_root / "site" / "catalog.json"
            cat_file.write_text('{"skills":[],"stats":{}}', encoding="utf-8")
            _os_r18.utime(cat_file, (1_000_000_000, 1_000_000_000))
            self.assertFalse(_catalog_cache_fresh(cat_root, cat_file))

    def test_pillow_numpy_vs_stdlib_image_stats_parity(self) -> None:
        """Explicitly verify Pillow+NumPy path (not falling back to stdlib) matches bare-stdlib decoder across 2 frames."""
        try:
            import PIL.Image  # noqa: F401
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("Pillow and NumPy required for cross-decoder parity test")
        import builtins
        import struct
        import zlib
        from unittest import mock
        from p90.preprocess import _extract_image_stats

        def _mk_chunk(ct: bytes, payload: bytes) -> bytes:
            return struct.pack(">I", len(payload)) + ct + payload + struct.pack(">I", zlib.crc32(ct + payload) & 0xFFFFFFFF)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            w, h = 128, 128
            raw_rows = bytearray()
            for y in range(h):
                raw_rows.append(0)
                for x in range(w):
                    raw_rows.extend((0, 0, 0) if (x % 2 == 0 and y % 2 == 0) else (255, 255, 255))
            ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
            png1 = root / "frame1.png"
            png1.write_bytes(
                b"\x89PNG\r\n\x1a\n" + _mk_chunk(b"IHDR", ihdr) + _mk_chunk(b"IDAT", zlib.compress(bytes(raw_rows))) + _mk_chunk(b"IEND", b"")
            )
            png2 = root / "frame2.png"
            _write_pure_png(png2, 128, 128, (60, 60, 60), (200, 200, 200))

            # Assert Pillow/NumPy path genuinely runs and never falls back to _pure_python_png_stats
            with mock.patch("p90.preprocess._pure_python_png_stats", side_effect=AssertionError("Must use Pillow+NumPy path")):
                stats_pil = _extract_image_stats([png1, png2])

            real_import = builtins.__import__
            def _no_pil_import(name, *args, **kwargs):
                if name in ("PIL", "numpy") or name.startswith(("PIL.", "numpy.")):
                    raise ImportError(name)
                return real_import(name, *args, **kwargs)
            with mock.patch("builtins.__import__", side_effect=_no_pil_import):
                stats_stdlib = _extract_image_stats([png1, png2])

            self.assertEqual(stats_pil, stats_stdlib)
            self.assertEqual(len(stats_pil["frame_diffs"]), 1)
            self.assertGreater(stats_pil["mean_frame_diff"], 0.0)


if __name__ == "__main__":
    unittest.main()
