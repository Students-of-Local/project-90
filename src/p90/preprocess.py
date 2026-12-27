"""Deterministic, read-only preprocessors for messy text and multimodal inputs.

Preprocessors run ONLY during distilled/hybrid inference (never bare/bare_schema) and
during `p90 audit-honesty`. They never receive `expected`, `ground_truth`, or real case IDs.
Their output (`facts`) is injected into the student prompt and, when `runtime_reads_input`
is true, into the runtime checker payload so `scripts/check.py` can verify grounding against
real pixel metrics, OCR tokens, QR payloads, and raw text anchors.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from p90.schema import (
    BUILTIN_PREPROCESSORS,
    SUPPORTED_IMAGE_SUFFIXES,
    SkillSpec,
    resolve_eval_asset,
)
from p90.script_runner import Executor, run_preprocessor

# Regexes for deterministic anchor extraction (linear-time, ReDoS-safe)
_HEX_COLOR_RE = re.compile(r"#[0-9A-Fa-f]{6}\b|#[0-9A-Fa-f]{3}\b")
_CURRENCY_RE = re.compile(r"(?:\$|\bUSD\s*|\bRM\s*)(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?\b", re.I)
_DECIMAL_AMOUNT_RE = re.compile(r"(?<![A-Za-z0-9.])(\d{1,3}(?:,\d{3})*\.\d{2}|\d+\.\d{2})(?![A-Za-z0-9.])")
_DATE_RE = re.compile(
    r"\b(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}"
    r"|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{2,4}"
    r"|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+\d{4})\b",
    re.I,
)
_CELL_RANGE_RE = re.compile(r"\b([A-Z]{1,3}[1-9]\d{0,4}):([A-Z]{1,3}[1-9]\d{0,4})\b")
_CELL_REF_RE = re.compile(r"\b([A-Z]{1,2}[1-9]\d{0,4})\b")
_INVALID_CELL_REF_RE = re.compile(r"\b([A-Z]{1,3}0)\b")
_UNIT_NUM_RE = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*(?:(dpi|ppi|px|mm|cm|in|inch|inches|pt|ft|m)\b|(%)(?=\s|$|[,.;:)\]}]))",
    re.I,
)
_SHEET_NAME_RE = re.compile(r"\b(Sheet\d+|Tab\d+|[A-Z][A-Za-z0-9_]{1,24}(?=\s*!))\b")
_TOTAL_LINE_KW_RE = re.compile(
    r"\b(?:TOTAL|TOT|PAYABLE|AMOUNT\s+DUE|AMT\s+DUE|GRAND|NETT|NET\s+TOTAL|CASH|ROUNDING|SUBTOTAL|DUE|RM|MYR)\b",
    re.I,
)
_NON_CELL_PREFIXES = frozenset({"Q1", "Q2", "Q3", "Q4", "H1", "H2", "P0", "P1", "P2", "P3", "V1", "V2", "V3"})


@dataclass(frozen=True)
class PreprocessResult:
    facts: dict[str, Any] = field(default_factory=dict)
    prompt_block: str = ""
    enhanced_images: tuple[Path, ...] = ()
    latency_ms: float = 0.0


def _clean_env(tmp_dir: Path | None = None) -> dict[str, str]:
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
    }
    tessdata_prefix = os.environ.get("TESSDATA_PREFIX")
    if tessdata_prefix:
        env["TESSDATA_PREFIX"] = tessdata_prefix
    if tmp_dir is not None:
        tmp_dir.mkdir(parents=True, exist_ok=True)
        env["TMPDIR"] = str(tmp_dir)
        env["HOME"] = str(tmp_dir)
    return env


def _resolve_case_images(spec: SkillSpec, case: dict[str, Any]) -> list[Path]:
    paths: list[Path] = []
    for rel in case.get("images") or ():
        paths.append(
            resolve_eval_asset(spec.skill_dir, rel, "images", SUPPORTED_IMAGE_SUFFIXES, require_exists=True)
        )
    return paths


_MAX_PNG_FILE_BYTES = 25 * 1024 * 1024
_MAX_PNG_PIXELS = 25_000_000


def _pure_python_png_stats(path: Path) -> tuple[int, int, float, float, float, float, float, list[list[float]]] | None:
    """Stdlib-only bounded PNG decoder fallback for CI environments without Pillow/NumPy."""
    import struct
    import zlib

    if path.stat().st_size > _MAX_PNG_FILE_BYTES:
        return None
    raw = path.read_bytes()
    if len(raw) < 33 or raw[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos = 8
    w = h = bit_depth = color_type = 0
    interlace = 0
    idat = bytearray()
    palette: list[tuple[int, int, int]] = []
    while pos + 8 <= len(raw):
        length, ctype = struct.unpack(">I4s", raw[pos : pos + 8])
        if pos + 12 + length > len(raw):
            return None
        chunk = raw[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR" and len(chunk) >= 13:
            w, h, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", chunk[:13])
        elif ctype == b"PLTE":
            for i in range(0, len(chunk) - 2, 3):
                palette.append((chunk[i], chunk[i + 1], chunk[i + 2]))
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if w <= 0 or h <= 0 or w * h > _MAX_PNG_PIXELS or interlace != 0 or bit_depth != 8 or color_type not in (0, 2, 3, 4, 6):
        return None
    if color_type == 3 and not palette:
        return None
    bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
    stride = w * bpp
    expected_len = h * (stride + 1)
    try:
        dobj = zlib.decompressobj()
        decomp = dobj.decompress(bytes(idat), expected_len + 1)
        if dobj.unconsumed_tail or len(decomp) != expected_len:
            return None
    except zlib.error:
        return None

    # Reconstruct scanlines (standard PNG filters 0..4) and sample grid for fast pure-Python stats
    prev = bytearray(stride)
    step_y = max(1, h // 64)
    step_x = max(1, w // 64)
    grid: list[list[float]] = []
    for y in range(h):
        off = y * (stride + 1)
        ftype = decomp[off]
        line = bytearray(decomp[off + 1 : off + 1 + stride])
        if ftype == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        prev = line
        if y % step_y == 0:
            row_luma: list[float] = []
            for x in range(0, w, step_x):
                idx = x * bpp
                if color_type in (0, 4):
                    lv = float(line[idx])
                elif color_type == 3 and palette:
                    r, g, b = palette[line[idx]] if line[idx] < len(palette) else (0, 0, 0)
                    lv = 0.2126 * r + 0.7152 * g + 0.0722 * b
                else:
                    lv = 0.2126 * line[idx] + 0.7152 * line[idx + 1] + 0.0722 * line[idx + 2]
                row_luma.append(lv)
            grid.append(row_luma)

    flat = [v for row in grid for v in row]
    if not flat:
        return None
    n = len(flat)
    mean_luma = sum(flat) / n
    var = sum((v - mean_luma) ** 2 for v in flat) / n
    std_luma = var ** 0.5
    dark_clip = (sum(1 for v in flat if v < 10.0) / n) * 100.0
    bright_clip = (sum(1 for v in flat if v > 245.0) / n) * 100.0
    gh, gw = len(grid), len(grid[0])
    if gh >= 3 and gw >= 3:
        lap_sum = 0.0
        lap_n = 0
        for r in range(1, gh - 1):
            for c in range(1, gw - 1):
                lap_sum += abs(-4.0 * grid[r][c] + grid[r - 1][c] + grid[r + 1][c] + grid[r][c - 1] + grid[r][c + 1])
                lap_n += 1
        sharpness = lap_sum / max(lap_n, 1)
    else:
        sharpness = 0.0
    return w, h, mean_luma, std_luma, sharpness, dark_clip, bright_clip, grid


def _extract_image_stats(image_paths: list[Path]) -> dict[str, Any]:
    if not image_paths:
        return {"images": [], "count": 0}
    has_pil = True
    try:
        import numpy as np
        from PIL import Image, ImageOps
    except ImportError:
        has_pil = False

    items: list[dict[str, Any]] = []
    thumbs: list[Any] = []
    py_grids: list[list[list[float]]] = []
    for idx, path in enumerate(image_paths, start=1):
        if has_pil:
            with Image.open(path) as raw:
                rgb = ImageOps.exif_transpose(raw).convert("RGB")
                w, h = rgb.size
                arr = np.asarray(rgb, dtype=np.float32)
                luma = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
                mean_luma = float(np.mean(luma))
                std_luma = float(np.std(luma))
                dark_clip = float(np.mean(luma < 10.0) * 100.0)
                bright_clip = float(np.mean(luma > 245.0) * 100.0)

                scale = min(1.0, 512.0 / max(w, h, 1))
                sw, sh = max(4, int(round(w * scale))), max(4, int(round(h * scale)))
                gray_small = np.asarray(rgb.convert("L").resize((sw, sh), Image.Resampling.BILINEAR), dtype=np.float32)
                if sw >= 3 and sh >= 3:
                    lap = (
                        -4.0 * gray_small[1:-1, 1:-1]
                        + gray_small[:-2, 1:-1]
                        + gray_small[2:, 1:-1]
                        + gray_small[1:-1, :-2]
                        + gray_small[1:-1, 2:]
                    )
                    sharpness = float(np.mean(np.abs(lap)))
                else:
                    sharpness = 0.0

                thumbs.append(np.asarray(rgb.convert("L").resize((96, 96), Image.Resampling.BILINEAR), dtype=np.float32))
        else:
            parsed = _pure_python_png_stats(path)
            if parsed is None:
                raise RuntimeError(
                    f"image_stats requires Pillow and NumPy to decode {path.name!r} (only non-interlaced 8-bit PNGs work without Pillow)."
                )
            w, h, mean_luma, std_luma, sharpness, dark_clip, bright_clip, grid = parsed
            py_grids.append(grid)

        ratio = w / h if h > 0 else 1.0
        if 0.90 <= ratio <= 1.10:
            orientation = "square"
        elif w > h:
            orientation = "landscape"
        else:
            orientation = "portrait"
        tone = "dark" if mean_luma < 128.0 else "light"
        is_blank = bool(std_luma < 4.5 or sharpness < 0.8)
        items.append(
            {
                "index": idx,
                "width": w,
                "height": h,
                "aspect_ratio": round(ratio, 4),
                "orientation": orientation,
                "mean_luma": round(mean_luma, 2),
                "std_luma": round(std_luma, 2),
                "tone": tone,
                "sharpness": round(sharpness, 2),
                "dark_clip_pct": round(dark_clip, 2),
                "bright_clip_pct": round(bright_clip, 2),
                "is_unreadable_blank": is_blank,
            }
        )

    out: dict[str, Any] = {
        "available": True,
        "count": len(items),
        "images": items,
        "all_images_valid": all(not item["is_unreadable_blank"] for item in items),
    }
    if len(thumbs) >= 2:
        diffs = [round(float(np.mean(np.abs(thumbs[i] - thumbs[i - 1]))), 2) for i in range(1, len(thumbs))]
        out["frame_diffs"] = diffs
        out["mean_frame_diff"] = round(sum(diffs) / len(diffs), 2)
    elif len(py_grids) >= 2:
        diffs = []
        for i in range(1, len(py_grids)):
            g1, g2 = py_grids[i - 1], py_grids[i]
            rh = min(len(g1), len(g2))
            rw = min(len(g1[0]), len(g2[0])) if rh > 0 else 0
            if rh > 0 and rw > 0:
                total = sum(abs(g2[r][c] - g1[r][c]) for r in range(rh) for c in range(rw))
                diffs.append(round(total / (rh * rw), 2))
        if diffs:
            out["frame_diffs"] = diffs
            out["mean_frame_diff"] = round(sum(diffs) / len(diffs), 2)
    return out


def _enhance_images(image_paths: list[Path], staging_dir: Path | None) -> list[Path]:
    if not image_paths:
        return []
    if staging_dir is None:
        raise ValueError("image_enhance requires staging_dir when images are present.")
    try:
        import numpy as np
        from PIL import Image, ImageFilter, ImageOps
    except ImportError as exc:
        raise RuntimeError("image_enhance requires Pillow and NumPy to be installed.") from exc

    out_dir = staging_dir / "enhanced"
    out_dir.mkdir(parents=True, exist_ok=True)
    enhanced: list[Path] = []
    for idx, path in enumerate(image_paths, start=1):
        with Image.open(path) as raw:
            rgb = ImageOps.exif_transpose(raw).convert("RGB")
            arr = np.asarray(rgb, dtype=np.float32)
            luma_std = float(np.std(0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]))
            w, h = rgb.size
            if max(w, h) > 1600:
                scale = 1600.0 / max(w, h)
                rgb = rgb.resize((max(1, int(round(w * scale))), max(1, int(round(h * scale)))), Image.Resampling.LANCZOS)
            if luma_std >= 4.5:
                rgb = ImageOps.autocontrast(rgb, cutoff=1)
                rgb = rgb.filter(ImageFilter.UnsharpMask(radius=1.2, percent=120, threshold=3))
            dest = out_dir / f"enhanced_{idx}.png"
            rgb.save(dest, format="PNG")
            enhanced.append(dest)
    return enhanced


def _parse_tesseract_tsv(tsv_text: str) -> tuple[list[str], float, int, int]:
    """Reconstruct ordered lines and confidence statistics from tesseract TSV output."""
    lines_map: dict[tuple[str, str, str, str], list[str]] = {}
    confs: list[float] = []
    low_conf = 0
    rows = tsv_text.splitlines()
    for row in rows[1:]:
        parts = row.split("\t")
        if len(parts) < 12:
            continue
        word = parts[11].strip()
        if not word:
            continue
        try:
            conf = float(parts[10])
        except ValueError:
            conf = -1.0
        if conf >= 0.0:
            confs.append(conf)
            if conf < 50.0:
                low_conf += 1
        key = (parts[1], parts[2], parts[3], parts[4])
        lines_map.setdefault(key, []).append(word)
    lines = [" ".join(words) for words in lines_map.values() if words]
    mean_conf = round(sum(confs) / len(confs), 1) if confs else 0.0
    return lines, mean_conf, len(confs), low_conf


def _run_tesseract_one(tesseract_bin: str, img_path: Path, psm: int, env: dict[str, str]) -> tuple[list[str], float, int, int]:
    proc = subprocess.run(
        [tesseract_bin, str(img_path), "stdout", "--psm", str(psm), "tsv"],
        capture_output=True,
        text=True,
        timeout=15,
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()[:240]
        raise RuntimeError(f"tesseract exited {proc.returncode}: {err}")
    return _parse_tesseract_tsv(proc.stdout or "")


def _extract_ocr_candidates(lines: list[str]) -> dict[str, Any]:
    dates: list[str] = []
    seen_dates: set[str] = set()
    amounts: list[dict[str, Any]] = []
    seen_cents: set[int] = set()
    total_lines: list[dict[str, Any]] = []

    for line in lines:
        for m in _DATE_RE.finditer(line):
            tok = m.group(0).strip()
            if tok not in seen_dates:
                seen_dates.add(tok)
                dates.append(tok)
        line_cents: list[int] = []
        for m in _DECIMAL_AMOUNT_RE.finditer(line):
            raw_num = m.group(1).replace(",", "")
            try:
                dollars, cents_s = raw_num.split(".")
                cents = int(dollars) * 100 + int(cents_s)
            except ValueError:
                continue
            line_cents.append(cents)
            if cents not in seen_cents:
                seen_cents.add(cents)
                amounts.append({"raw": m.group(1), "cents": cents})
        if line_cents and _TOTAL_LINE_KW_RE.search(line):
            total_lines.append({"line": line[:160], "amounts_c": line_cents})

    return {
        "dates": dates[:20],
        "amounts": amounts[:40],
        "total_lines": total_lines[:15],
    }


def _extract_ocr_tesseract(image_paths: list[Path], staging_dir: Path | None) -> dict[str, Any]:
    if not image_paths:
        return {"available": True, "images": []}
    tesseract_bin = shutil.which("tesseract")
    if not tesseract_bin:
        raise RuntimeError("ocr_tesseract requires the `tesseract` binary on PATH.")

    env = _clean_env(staging_dir)
    try:
        from PIL import Image, ImageFilter, ImageOps
        has_pil = True
    except ImportError:
        has_pil = False

    work_dir = (staging_dir / "ocr_prep") if staging_dir is not None else None
    if work_dir is not None:
        work_dir.mkdir(parents=True, exist_ok=True)

    results: list[dict[str, Any]] = []
    for idx, path in enumerate(image_paths, start=1):
        prep_path = path
        if has_pil and work_dir is not None:
            with Image.open(path) as raw:
                gray = ImageOps.autocontrast(ImageOps.exif_transpose(raw).convert("L"), cutoff=1)
                w, h = gray.size
                if max(w, h) < 1400:
                    scale = min(2.5, 1400.0 / max(w, h, 1))
                    gray = gray.resize(
                        (max(1, int(round(w * scale))), max(1, int(round(h * scale)))),
                        Image.Resampling.LANCZOS,
                    )
                gray = gray.filter(ImageFilter.UnsharpMask(radius=1.5, percent=150, threshold=2))
                prep_path = work_dir / f"ocr_{idx}.png"
                gray.save(prep_path, format="PNG")

        lines, mean_conf, word_count, low_conf = _run_tesseract_one(tesseract_bin, prep_path, 6, env)
        # Fallback to PSM 4 (single column receipts/invoices) when PSM 6 finds sparse or low-confidence text
        if word_count < 8 or mean_conf < 55.0:
            alt_lines, alt_conf, alt_words, alt_low = _run_tesseract_one(tesseract_bin, prep_path, 4, env)
            if (alt_words * alt_conf) > (word_count * mean_conf):
                lines, mean_conf, word_count, low_conf = alt_lines, alt_conf, alt_words, alt_low

        # Also compare against raw un-preprocessed image if still weak
        if prep_path != path and (word_count < 8 or mean_conf < 50.0):
            raw_lines, raw_conf, raw_words, raw_low = _run_tesseract_one(tesseract_bin, path, 6, env)
            if (raw_words * raw_conf) > (word_count * mean_conf):
                lines, mean_conf, word_count, low_conf = raw_lines, raw_conf, raw_words, raw_low

        cands = _extract_ocr_candidates(lines)
        results.append(
            {
                "index": idx,
                "word_count": word_count,
                "mean_conf": mean_conf,
                "low_conf_words": low_conf,
                "ocr_unreadable": bool(word_count < 3 or mean_conf < 25.0),
                "lines": lines[:80],
                "candidates": cands,
            }
        )
    return {"available": True, "images": results}


def _extract_qr_decode(image_paths: list[Path], staging_dir: Path | None) -> dict[str, Any]:
    if not image_paths:
        return {"available": True, "images": []}
    zbar = shutil.which("zbarimg")
    if not zbar:
        raise RuntimeError("qr_decode requires the `zbarimg` binary on PATH.")
    env = _clean_env(staging_dir)
    items: list[dict[str, Any]] = []
    for idx, path in enumerate(image_paths, start=1):
        proc = subprocess.run(
            [zbar, "--quiet", "--raw", str(path)],
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
            check=False,
        )
        if proc.returncode not in (0, 4):
            err = (proc.stderr or proc.stdout or "").strip()[:240]
            raise RuntimeError(f"zbarimg exited {proc.returncode}: {err}")
        codes = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
        items.append({"index": idx, "codes": codes})
    return {"available": True, "images": items}


def extract_text_anchors(input_text: str) -> dict[str, Any]:
    """Deterministically extract structured anchors from messy raw text."""
    hex_colors: list[str] = []
    for m in _HEX_COLOR_RE.finditer(input_text):
        c = m.group(0).upper()
        if c not in hex_colors:
            hex_colors.append(c)

    amounts: list[dict[str, Any]] = []
    seen_amt: set[tuple[str, int]] = set()
    for m in _CURRENCY_RE.finditer(input_text):
        whole = int(m.group(1).replace(",", ""))
        frac = m.group(2)
        if frac is None:
            cents = whole * 100
        elif len(frac) == 1:
            cents = whole * 100 + int(frac) * 10
        else:
            cents = whole * 100 + int(frac)
        key = (m.group(0).strip(), cents)
        if key not in seen_amt:
            seen_amt.add(key)
            amounts.append({"raw": key[0], "cents": cents})

    dates: list[str] = []
    for m in _DATE_RE.finditer(input_text):
        d = m.group(0).strip()
        if d not in dates:
            dates.append(d)

    ranges: list[str] = []
    for m in _CELL_RANGE_RE.finditer(input_text):
        r = f"{m.group(1)}:{m.group(2)}"
        if r not in ranges:
            ranges.append(r)

    cell_refs: list[str] = []
    for m in _CELL_REF_RE.finditer(input_text):
        ref = m.group(1)
        if ref not in _NON_CELL_PREFIXES and ref not in cell_refs:
            cell_refs.append(ref)

    invalid_cell_refs: list[str] = []
    for m in _INVALID_CELL_REF_RE.finditer(input_text):
        ref = m.group(1)
        if ref not in _NON_CELL_PREFIXES and ref not in invalid_cell_refs:
            invalid_cell_refs.append(ref)

    sheet_names: list[str] = []
    for m in _SHEET_NAME_RE.finditer(input_text):
        s = m.group(1)
        if s not in sheet_names:
            sheet_names.append(s)

    unit_nums: list[dict[str, Any]] = []
    for m in _UNIT_NUM_RE.finditer(input_text):
        unit = (m.group(2) or m.group(3) or "").lower()
        unit_nums.append({"value": m.group(1), "unit": unit})

    return {
        "hex_colors": hex_colors[:20],
        "amounts": amounts[:20],
        "dates": dates[:20],
        "ranges": ranges[:20],
        "cell_refs": cell_refs[:30],
        "invalid_cell_refs": invalid_cell_refs[:10],
        "sheet_names": sheet_names[:10],
        "unit_numbers": unit_nums[:20],
    }


def _format_prompt_block(facts: dict[str, Any], custom_context: str = "") -> str:
    sections: list[str] = []
    if facts:
        compact = json.dumps(facts, ensure_ascii=False, separators=(",", ":"))
        if len(compact) > 6000:
            compact = compact[:6000] + "..."
        sections.append(f"[PREPROCESSED FACTS]\n{compact}")
    if custom_context.strip():
        sections.append(f"[PREPROCESSED CONTEXT]\n{custom_context.strip()[:3000]}")
    return "\n\n".join(sections)


def run_case_preprocess(
    spec: SkillSpec,
    case: dict[str, Any],
    *,
    staging_dir: Path | None = None,
    executor: Executor | None = None,
) -> PreprocessResult:
    """Run declared built-in preprocessors and optional scripts/preprocess.py for one case.

    Never reads `expected`, `ground_truth`, or real case IDs.
    """
    if not spec.preprocessors and spec.preprocessor_path is None:
        return PreprocessResult()

    t0 = time.perf_counter()
    facts: dict[str, Any] = {}
    enhanced_images: list[Path] = []
    image_paths = _resolve_case_images(spec, case) if case.get("images") else []
    raw_input = case.get("input", "")
    input_text = raw_input if isinstance(raw_input, str) else json.dumps(raw_input, ensure_ascii=False)

    for name in spec.preprocessors:
        if name not in BUILTIN_PREPROCESSORS:
            raise ValueError(f"{spec.skill_dir.name}: unknown built-in preprocessor {name!r}")
        if name == "image_stats":
            facts["image_stats"] = _extract_image_stats(image_paths)
        elif name == "image_enhance":
            enhanced_images = _enhance_images(image_paths, staging_dir)
            facts["image_enhance"] = {"enhanced_count": len(enhanced_images)}
        elif name == "ocr_tesseract":
            facts["ocr_tesseract"] = _extract_ocr_tesseract(image_paths, staging_dir)
        elif name == "qr_decode":
            facts["qr_decode"] = _extract_qr_decode(image_paths, staging_dir)
        elif name == "text_extract":
            facts["text_extract"] = extract_text_anchors(input_text)

    custom_context = ""
    if spec.preprocessor_path is not None:
        pre_res = run_preprocessor(
            spec.preprocessor_path,
            {"id": "runtime", "input": raw_input, "facts": facts},
            executor=executor,
        )
        if not pre_res.passed:
            err = (pre_res.output or "").strip()[:400]
            raise RuntimeError(f"Custom preprocessor {spec.preprocessor_path.name} exited {pre_res.exit_code}: {err}")
        try:
            parsed = json.loads(pre_res.output)
        except ValueError as exc:
            raise RuntimeError(f"Custom preprocessor {spec.preprocessor_path.name} emitted invalid JSON.") from exc
        if not isinstance(parsed, dict):
            raise RuntimeError(f"Custom preprocessor {spec.preprocessor_path.name} must emit a JSON object.")
        if isinstance(parsed.get("facts"), dict):
            facts["custom"] = parsed["facts"]
        if isinstance(parsed.get("prompt_context"), str):
            custom_context = parsed["prompt_context"]

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    return PreprocessResult(
        facts=facts,
        prompt_block=_format_prompt_block(facts, custom_context),
        enhanced_images=tuple(enhanced_images),
        latency_ms=latency_ms,
    )
