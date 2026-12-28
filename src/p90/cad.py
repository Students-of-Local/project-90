"""Trusted core bridge from P90 CAD skills to Smoothstone (`stone`) + OpenSCAD Manifold.

Lives in `src/p90/` (never inside untrusted skill scripts, which stay pure offline/read-only
under `p90 scan --strict`). Given a validated Smoothstone recipe spec JSON emitted by a <=3B
student, `build_with_smoothstone()` maps validated dimensions onto the live recipe parameters
from `stone show <recipe>`, then runs `stone new`, `stone set`, and `stone build` to produce
real Manifold-verified STLs + 8-view `views.png` + full FDM printability checks.
"""
from __future__ import annotations

import math
import re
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


_PARAM_LINE_RE = re.compile(r"^([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*")
_SAFE_IDENT_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]{0,63}$")


def _recipe_param_names(stone_bin: str, recipe: str) -> set[str]:
    proc = subprocess.run(
        [stone_bin, "show", recipe],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    if proc.returncode != 0:
        return set()
    names: set[str] = set()
    for line in (proc.stdout or "").splitlines():
        m = _PARAM_LINE_RE.match(line.strip())
        if m:
            names.add(m.group(1))
    return names


def _resolve_params(spec_doc: dict[str, Any], stone_bin: str) -> tuple[str, dict[str, Any], str]:
    inner = spec_doc.get("spec") if isinstance(spec_doc.get("spec"), dict) else spec_doc
    raw_recipe = str(inner.get("recipe") or inner.get("workflow") or "").strip()
    recipe = "" if raw_recipe.startswith("-") else raw_recipe.replace("-", "_")
    part_name = str(inner.get("part_name") or "").strip()
    if isinstance(inner.get("params"), dict):
        return recipe, dict(inner["params"]), part_name
    if isinstance(inner.get("fields"), dict):
        return recipe, dict(inner["fields"]), part_name

    # Map canonical smoothstone-cad-studio mm dimensions onto the recipe's live parameter names.
    valid_names = _recipe_param_names(stone_bin, recipe) if (recipe and _SAFE_IDENT_RE.fullmatch(recipe)) else set()
    aliases = (
        ("width_mm", ("w", "width", "outer_w", "body_w")),
        ("depth_mm", ("d", "depth", "outer_d", "body_d")),
        ("height_mm", ("h", "height", "outer_h", "body_h")),
        ("wall_mm", ("wall", "wall_t", "thickness")),
    )
    mapped: dict[str, Any] = {}
    for src_key, candidates in aliases:
        val = inner.get(src_key)
        if val is None or isinstance(val, bool) or not isinstance(val, (int, float)):
            continue
        if valid_names:
            for cand in candidates:
                if cand in valid_names:
                    mapped[cand] = val
                    break
        else:
            mapped[candidates[0]] = val
    return recipe, mapped, part_name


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
    recipe, params, part_name = _resolve_params(spec_doc, stone_bin)
    if not recipe or not _SAFE_IDENT_RE.fullmatch(recipe) or not isinstance(params, dict):
        raise ValueError("CAD spec must include a valid identifier 'recipe' and dimension parameters.")
    for k, v in params.items():
        if not _SAFE_IDENT_RE.fullmatch(str(k)):
            raise ValueError(f"Unsafe CAD parameter name: {k!r}")
        if not isinstance(v, (bool, int, float, str)):
            raise ValueError(f"Unsupported CAD parameter value type for {k!r}: {type(v).__name__}")
        if isinstance(v, float) and not math.isfinite(v):
            raise ValueError(f"Non-finite CAD parameter value for {k!r}: {v!r}")
        if isinstance(v, str) and ("\x00" in v or "\n" in v or "\r" in v):
            raise ValueError(f"Unsafe control character in CAD parameter value for {k!r}")

    job_dir = Path(job_dir).resolve()
    job_dir.mkdir(parents=True, exist_ok=True)
    req_label = (request_text.strip() or part_name or f"Build {recipe} from P90 spec").lstrip("-") or f"Build {recipe} from P90 spec"
    job_args = ["--job", str(job_dir)]

    logs: list[str] = []
    # 1. Initialize Smoothstone job directory
    p1 = subprocess.run(
        [stone_bin, *job_args, "new", req_label],
        cwd=str(job_dir), capture_output=True, text=True, timeout=30, check=False,
    )
    logs.append((p1.stdout or "") + (p1.stderr or ""))
    if p1.returncode != 0:
        return SmoothstoneBuildResult(recipe, job_dir, None, None, False, "\n".join(logs).strip())

    # 2. Apply recipe + exact validated parameters
    kv_args = [f"{k}={str(v).lower() if isinstance(v, bool) else v}" for k, v in params.items()]
    p2 = subprocess.run(
        [stone_bin, *job_args, "set", recipe, *kv_args],
        cwd=str(job_dir), capture_output=True, text=True, timeout=30, check=False,
    )
    logs.append((p2.stdout or "") + (p2.stderr or ""))
    if p2.returncode != 0:
        return SmoothstoneBuildResult(recipe, job_dir, None, None, False, "\n".join(logs).strip())

    # 3. Build STL + OpenSCAD Manifold + full slicer printability checks + views.png
    p3 = subprocess.run(
        [stone_bin, *job_args, "build"],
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
