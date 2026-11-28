"""Unit tests for ops/lfm3-inference-optimisation/scripts/ceiling.py."""
from __future__ import annotations

import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "ops" / "lfm3-inference-optimisation" / "scripts"
EXAMPLES_DIR = ROOT / "ops" / "lfm3-inference-optimisation" / "examples"
sys.path.insert(0, str(SCRIPTS_DIR))

import ceiling  # noqa: E402


def _pack_gguf_str(s: str) -> bytes:
    b = s.encode("utf-8")
    return struct.pack("<Q", len(b)) + b


def _write_synthetic_lfm3_gguf(path: Path) -> None:
    """Create a minimal valid GGUF v3 header for an LFM3 24-block hybrid model."""
    head_count_kv = [0] * 24
    swa_pattern = [False] * 24
    # 6 global attention layers + 5 SWA layers + 13 ShortConv layers
    for i in (2, 6, 10, 14, 18, 22):
        head_count_kv[i] = 4
    for i in (4, 8, 12, 16, 20):
        head_count_kv[i] = 4
        swa_pattern[i] = True

    entries: list[tuple[str, int, bytes]] = [
        ("general.architecture", 8, _pack_gguf_str("lfm3")),
        ("lfm3.block_count", 4, struct.pack("<I", 24)),
        ("lfm3.embedding_length", 4, struct.pack("<I", 2048)),
        ("lfm3.attention.head_count", 4, struct.pack("<I", 16)),
        ("lfm3.attention.key_length", 4, struct.pack("<I", 128)),
        ("lfm3.attention.value_length", 4, struct.pack("<I", 128)),
        ("lfm3.attention.sliding_window", 4, struct.pack("<I", 256)),
        ("lfm3.shortconv.l_cache", 4, struct.pack("<I", 7)),
        ("lfm3.context_length", 4, struct.pack("<I", 262144)),
        (
            "lfm3.attention.head_count_kv",
            9,
            struct.pack("<IQ", 4, len(head_count_kv)) + b"".join(struct.pack("<I", h) for h in head_count_kv),
        ),
        (
            "lfm3.attention.sliding_window_pattern",
            9,
            struct.pack("<IQ", 7, len(swa_pattern)) + b"".join(struct.pack("<?", s) for s in swa_pattern),
        ),
    ]

    with path.open("wb") as f:
        f.write(b"GGUF")
        f.write(struct.pack("<IQQ", 3, 287, len(entries)))
        for k, vtype, raw in entries:
            f.write(_pack_gguf_str(k))
            f.write(struct.pack("<I", vtype))
            f.write(raw)


class TestCeilingCalculator(unittest.TestCase):
    def test_lfm3_hybrid_kv_bytes_per_token(self) -> None:
        # 6 global layers * 4 kv_heads * (128*2 + 128*2) = 12,288 B/tok for f16/f16
        self.assertEqual(ceiling.kv_bytes_per_token(6, 4, 128, 128, "f16", "f16"), 12288.0)
        # q8_0 uses 34/32 bytes/elem = 6,528 B/tok for 6 layers
        self.assertAlmostEqual(ceiling.kv_bytes_per_token(6, 4, 128, 128, "q8_0", "q8_0"), 6528.0)

    def test_conv_state_bytes_per_slot(self) -> None:
        # 13 ShortConv layers * 2048 embd * (7 - 1) * 4 bytes (fp32) = 638,976 B
        self.assertEqual(ceiling.conv_state_bytes_per_slot(13, 2048, 7), 638976)
        self.assertEqual(ceiling.conv_state_bytes_per_slot(0, 2048, 7), 0)

    def test_vram_breakdown_headroom_and_max_np(self) -> None:
        bd = ceiling.compute_slot_vram_breakdown(
            weights_gb=1.10,
            global_kv_layers=6,
            swa_layers=5,
            swa_window=256,
            conv_layers=13,
            conv_l_cache=7,
            embedding_length=2048,
            kv_heads=4,
            key_dim=128,
            val_dim=128,
            ctk="f16",
            ctv="f16",
            per_slot_ctx=4096,
            np_slots=16,
            gpu_vram_gb=12.28,
            reserved_headroom_gb=2.0,
            runtime_overhead_gb=0.6,
        )
        self.assertTrue(bd["fits"])
        self.assertEqual(bd["total_ctx"], 65536)
        self.assertGreater(bd["max_np_fitting"], 100)
        # SWA KV should be capped at 256 tokens, not 4096
        expected_per_slot_bytes = 12288 * 4096 + (5 * 4 * 128 * 4) * 256 + 638976
        self.assertAlmostEqual(bd["per_slot_total_mb"], round(expected_per_slot_bytes / 1e6, 2))

        # Tight headroom should fail fit when -np is huge
        tight = ceiling.compute_slot_vram_breakdown(
            weights_gb=3.46,
            global_kv_layers=6,
            swa_layers=5,
            swa_window=256,
            conv_layers=13,
            conv_l_cache=7,
            embedding_length=2048,
            kv_heads=4,
            key_dim=128,
            val_dim=128,
            ctk="f16",
            ctv="f16",
            per_slot_ctx=8192,
            np_slots=128,
            gpu_vram_gb=12.28,
            reserved_headroom_gb=2.0,
            runtime_overhead_gb=0.6,
        )
        self.assertFalse(tight["fits"])
        self.assertLess(tight["headroom_after_gb"], 0.0)

    def test_synthetic_gguf_metadata_parser(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "lfm3-test.gguf"
            _write_synthetic_lfm3_gguf(p)
            meta = ceiling.read_gguf_metadata(p)
            self.assertEqual(meta["architecture"], "lfm3")
            self.assertEqual(meta["block_count"], 24)
            self.assertEqual(meta["global_kv_layers"], 6)
            self.assertEqual(meta["swa_layers"], 5)
            self.assertEqual(meta["swa_window"], 256)
            self.assertEqual(meta["conv_layers"], 13)
            self.assertEqual(meta["conv_l_cache"], 7)
            self.assertEqual(meta["kv_heads"], 4)
            self.assertEqual(meta["key_length"], 128)

    def test_parish1_v2_examples_and_theoretical_label(self) -> None:
        for fname in ("ceiling-lfm3-1.7b-parish1-4080.json", "ceiling-lfm3-1.7b-parish1-v100s.json"):
            cfg = json.loads((EXAMPLES_DIR / fname).read_text(encoding="utf-8"))
            rep = ceiling.evaluate_v2_config(cfg)
            self.assertEqual(rep["mode"], "v2_hybrid_vram")
            self.assertIn("THEORETICAL UPPER BOUND", rep["bandwidth_bound_label"])
            self.assertGreater(len(rep["rows"]), 0)
            self.assertIn("theoretical_agg_upper_bound_tps", rep["rows"][0])

    def test_legacy_examples_still_work(self) -> None:
        for fname in ("ceiling-lfm3-1.7b-rtx4070.json", "ceiling-ornith-b390.json"):
            cfg = json.loads((EXAMPLES_DIR / fname).read_text(encoding="utf-8"))
            c1 = ceiling.decode_ceiling(cfg, 0, 1.0, 4096, 1)
            self.assertGreater(c1, 0.0)


if __name__ == "__main__":
    unittest.main()
