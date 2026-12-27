"""Trusted core bridge from P90 CAD skills to Smoothstone (`stone`) + OpenSCAD Manifold.

Lives in `src/p90/` (never inside untrusted skill scripts, which stay pure offline/read-only
under `p90 scan --strict`). Given a validated Smoothstone recipe spec JSON emitted by a <=3B
student, `build_with_smoothstone()` runs `stone new`, `stone set`, and `stone build` to produce
real Manifold-verified STLs + 8-view `build/views.png` + full FDM printability checks.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SmoothstoneBuildResult:
    recipe: str
    job_dir: Path
    stl_path: Path | None
    views_png: Path | None
    passed: bool
    log: str


def build_with_smoothstone(
    spec_doc: dict[str, Any],
    job_dir: Path,
    *,
    request_text: str = "",
    timeout: float = 300.0,
) -> SmoothstoneBuildResult:
    """Invoke the local `stone` (Smoothstone) CLI to compile a validated recipe spec into STL + views.png."""
    stone_bin = shutil.which("stone")
    if not stone_bin:
        raise FileNotFoundError(
            "Smoothstone CLI (`stone`) not found on PATH. Install from https://github.com/Students-of-Local/smoothstone."
        )
    recipe = str(spec_doc.get("recipe") or spec_doc.get("workflow") or "").strip().replace("-", "_")
    params = spec_doc.get("params") or spec_doc.get("fields") or {}
    if not recipe or not isinstance(params, dict):
        raise ValueError("CAD spec must include non-empty 'recipe' and dict 'params'.")

    job_dir = Path(job_dir).resolve()
    job_dir.mkdir(parents=True, exist_ok=True)
    req_label = request_text.strip() or f"Build {recipe} from P90 spec"

    logs: list[str] = []
    # 1. Initialize Smoothstone job directory
    p1 = subprocess.run(
        [stone_bin, "new", req_label],
        cwd=str(job_dir), capture_output=True, text=True, timeout=30, check=False,
    )
    logs.append((p1.stdout or "") + (p1.stderr or ""))
    if p1.returncode != 0:
        return SmoothstoneBuildResult(recipe, job_dir, None, None, False, "\n".join(logs).strip())

    # 2. Apply recipe + exact validated parameters
    kv_args = [f"{k}={str(v).lower() if isinstance(v, bool) else v}" for k, v in params.items()]
    p2 = subprocess.run(
        [stone_bin, "set", recipe, *kv_args],
        cwd=str(job_dir), capture_output=True, text=True, timeout=30, check=False,
    )
    logs.append((p2.stdout or "") + (p2.stderr or ""))
    if p2.returncode != 0:
        return SmoothstoneBuildResult(recipe, job_dir, None, None, False, "\n".join(logs).strip())

    # 3. Build STL + OpenSCAD Manifold + full slicer printability checks + views.png
    p3 = subprocess.run(
        [stone_bin, "build"],
        cwd=str(job_dir), capture_output=True, text=True, timeout=timeout, check=False,
    )
    logs.append((p3.stdout or "") + (p3.stderr or ""))
    combined = "\n".join(logs).strip()

    stls = sorted(job_dir.rglob("*.stl"))
    views = sorted(job_dir.rglob("views.png"))
    return SmoothstoneBuildResult(
        recipe=recipe,
        job_dir=job_dir,
        stl_path=stls[0] if stls else None,
        views_png=views[0] if views else None,
        passed=(p3.returncode == 0 and bool(stls)),
        log=combined,
    )
