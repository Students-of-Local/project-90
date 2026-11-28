"""Unit tests for generated dist-configs/<id>/ artifacts and `p90 run` CLI."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.catalog_v2 import show_catalog_entry  # noqa: E402
from p90.cli import build_parser  # noqa: E402
from p90.dist_configs import export_dist_configs  # noqa: E402


class TestDistConfigs(unittest.TestCase):
    def test_export_dist_configs_generates_all_profiles_with_pinned_hashes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "dist-configs"
            written = export_dist_configs(ROOT, out_dir=out_dir)
            self.assertGreaterEqual(len(written), 10)

            for eid in ("conventional-commit", "invoice-extract"):
                entry = show_catalog_entry(eid, ROOT)
                edir = out_dir / eid
                mf = (edir / "Modelfile").read_text(encoding="utf-8")
                self.assertIn(entry["model"]["gguf_sha256"], mf)
                self.assertIn("FROM hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M", mf)

                lms = json.loads((edir / "lm-studio-preset.json").read_text(encoding="utf-8"))
                self.assertEqual(lms["model"]["gguf_sha256"], entry["model"]["gguf_sha256"])
                self.assertFalse(lms["inference_params"]["enable_thinking"])
                self.assertIn("cpu-only", lms["profiles"])
                self.assertIn("consumer-gpu-8gb", lms["profiles"])
                self.assertTrue(lms["profiles"]["consumer-gpu-8gb"]["fits_8gb_vram"])

                cpu_sh = (edir / "llama-cpp-cpu-only.sh").read_text(encoding="utf-8")
                self.assertIn("-ngl 0", cpu_sh)
                self.assertIn(entry["model"]["gguf_sha256"], cpu_sh)

                gpu_sh = (edir / "llama-cpp-consumer-gpu-8gb.sh").read_text(encoding="utf-8")
                self.assertIn("-ngl 99", gpu_sh)
                self.assertIn(entry["model"]["gguf_sha256"], gpu_sh)

                profs = json.loads((edir / "profiles.json").read_text(encoding="utf-8"))
                self.assertLessEqual(profs["profiles"]["consumer-gpu-8gb"]["computed_vram_gb"], 8.0)

    def test_cli_run_and_export_configs_parse(self) -> None:
        parser = build_parser()
        a1 = parser.parse_args(["run", "conventional-commit", "--input", "foo.diff"])
        self.assertEqual(a1.cmd, "run")
        self.assertEqual(a1.entry_id, "conventional-commit")
        self.assertEqual(a1.input, "foo.diff")
        a2 = parser.parse_args(["catalog", "export-configs"])
        self.assertEqual(a2.catalog_cmd, "export-configs")


if __name__ == "__main__":
    unittest.main()
