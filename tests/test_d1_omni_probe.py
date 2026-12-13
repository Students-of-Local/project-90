"""Unit tests for scripts/d1_omni_probe.py (offline paths only; no live model server is required)."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

_PROBE_PATH = ROOT / "scripts" / "d1_omni_probe.py"
_spec = importlib.util.spec_from_file_location("d1_omni_probe", _PROBE_PATH)
probe = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(probe)


class TempModels(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def write_models(self, *, mmproj: bool = True) -> None:
        (self.dir / "d1-2B-Q4_K_M.gguf").write_bytes(b"0" * 2048)
        if mmproj:
            (self.dir / "mmproj-d1-2B-Q8_0.gguf").write_bytes(b"0" * 1024)


class InspectModels(TempModels):
    def test_complete_pair_reports_cap_and_sizes(self) -> None:
        self.write_models()
        info = probe.inspect_models(self.dir)
        self.assertTrue(info["complete"])
        self.assertTrue(info["cap_ok"])
        self.assertEqual(info["parameter_count_b"], 1.92)
        sizes = {item["name"]: item["bytes"] for item in info["files"]}
        self.assertEqual(sizes["d1-2B-Q4_K_M.gguf"], 2048)
        self.assertEqual(sizes["mmproj-d1-2B-Q8_0.gguf"], 1024)

    def test_missing_mmproj_is_incomplete(self) -> None:
        self.write_models(mmproj=False)
        info = probe.inspect_models(self.dir)
        self.assertFalse(info["complete"])
        states = {item["name"]: item["present"] for item in info["files"]}
        self.assertTrue(states["d1-2B-Q4_K_M.gguf"])
        self.assertFalse(states["mmproj-d1-2B-Q8_0.gguf"])

    def test_missing_directory_is_incomplete(self) -> None:
        info = probe.inspect_models(self.dir / "nope")
        self.assertFalse(info["complete"])
        self.assertEqual(info["total_gb"], 0.0)


class ReadinessChecks(unittest.TestCase):
    def test_unset_decision_url_is_not_configured(self) -> None:
        result = probe.check_decision(None, timeout=0.5)
        self.assertFalse(result["configured"])
        self.assertFalse(result["reachable"])
        self.assertIn("P90_DECISION_BASE_URL", result["error"])

    def test_dead_decision_url_reports_without_raising(self) -> None:
        result = probe.check_decision("http://127.0.0.1:9", timeout=0.5)
        self.assertTrue(result["configured"])
        self.assertFalse(result["reachable"])
        self.assertTrue(result["error"])

    def test_dead_ollama_reports_without_raising(self) -> None:
        result = probe.check_ollama("http://127.0.0.1:9", timeout=0.5)
        self.assertFalse(result["reachable"])
        self.assertFalse(result["student_present"])
        self.assertTrue(result["error"])


class Commands(unittest.TestCase):
    def test_startup_serves_weights_and_projector(self) -> None:
        lines = probe.startup_commands("/tmp/liquid", 8092, None)
        joined = "\n".join(lines)
        self.assertIn("llama-server", joined)
        self.assertIn("d1-2B-Q4_K_M.gguf", joined)
        self.assertIn("--mmproj", joined)
        self.assertIn("mmproj-d1-2B-Q8_0.gguf", joined)
        self.assertIn("--cache-ram 0", joined)
        self.assertIn("export P90_DECISION_BASE_URL=http://127.0.0.1:8092", joined)

    def test_eval_command_uses_hybrid_dev_mode(self) -> None:
        command = probe.eval_command()
        self.assertIn("p90 eval omni-filter-triage", command)
        self.assertIn("--mode hybrid", command)
        self.assertIn("--split dev", command)
        self.assertIn("--decision-url", command)


class ReportAndMain(TempModels):
    def test_offline_report_contains_commands_and_cap(self) -> None:
        self.write_models()
        report = probe.build_report(
            str(self.dir), None, "http://127.0.0.1:9", "http://127.0.0.1:9", 0.5, True
        )
        text = probe.render_report(report)
        self.assertIn("parameters: 1.92B", text)
        self.assertIn("llama-server", text)
        self.assertIn("--mode hybrid", text)
        self.assertIn("skipped (--offline)", text)

    def test_main_offline_with_models_exits_zero(self) -> None:
        self.write_models()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = probe.main(["--models-dir", str(self.dir), "--offline", "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(out.getvalue())
        self.assertTrue(payload["models"]["complete"])
        self.assertEqual(payload["cap"]["limit_b"], 3.0)

    def test_main_offline_without_models_exits_one(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            code = probe.main(["--models-dir", str(self.dir / "missing"), "--offline"])
        self.assertEqual(code, 1)

    def test_require_server_offline_exits_one(self) -> None:
        self.write_models()
        with contextlib.redirect_stdout(io.StringIO()):
            code = probe.main(
                ["--models-dir", str(self.dir), "--offline", "--require-server"]
            )
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
