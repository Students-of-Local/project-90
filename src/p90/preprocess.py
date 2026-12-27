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
_MAX_PROMPT_FACTS_CHARS = 6000
_SHARP_GRID_CAP = 256
_THUMB_GRID_SIZE = 64


def _stdlib_image_dimensions(path: Path) -> tuple[int, int] | None:
    """Pure-stdlib bounded header dimension reader for PNG, JPEG, GIF, BMP, and WEBP."""
    import struct

    with path.open("rb") as fh:
        head = fh.read(65536)
    if len(head) >= 24 and head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
        w, h = struct.unpack(">II", head[16:24])
        return (w, h) if w > 0 and h > 0 else None
    if len(head) >= 10 and head[:6] in (b"GIF87a", b"GIF89a"):
        w, h = struct.unpack("<HH", head[6:10])
        return (w, h) if w > 0 and h > 0 else None
    if len(head) >= 26 and head[:2] == b"BM":
        w, h = struct.unpack("<ii", head[18:26])
        return (abs(w), abs(h)) if w != 0 and h != 0 else None
    if len(head) >= 30 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        chunk = head[12:16]
        if chunk == b"VP8X" and len(head) >= 30:
            w = 1 + int.from_bytes(head[24:27], "little")
            h = 1 + int.from_bytes(head[27:30], "little")
            return (w, h)
        if chunk == b"VP8 " and len(head) >= 30 and head[23:26] == b"\x9d\x01\x2a":
            w, h = struct.unpack("<HH", head[26:30])
            return (w & 0x3FFF, h & 0x3FFF)
        if chunk == b"VP8L" and len(head) >= 25 and head[20] == 0x2F:
            bits = int.from_bytes(head[21:25], "little")
            return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
    if len(head) >= 4 and head[:2] == b"\xff\xd8":
        i = 2
        n = len(head)
        while i + 9 < n:
            if head[i] != 0xFF:
                i += 1
                continue
            while i < n and head[i] == 0xFF:
                i += 1
            if i >= n:
                break
            marker = head[i]
            i += 1
            if marker in (0xD8, 0xD9) or (0xD0 <= marker <= 0xD7):
                continue
            if i + 2 > n:
                break
            seg_len = struct.unpack(">H", head[i : i + 2])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                if i + 7 <= n:
                    h, w = struct.unpack(">HH", head[i + 3 : i + 7])
                    return (w, h) if w > 0 and h > 0 else None
                break
            i += max(2, seg_len)
    return None


def _assert_image_bounds(path: Path) -> tuple[int, int]:
    """Enforce shared file-size and pixel-count caps before ANY decoder or external tool runs."""
    size_bytes = path.stat().st_size
    if size_bytes > _MAX_PNG_FILE_BYTES:
        raise RuntimeError(f"Image {path.name!r} exceeds {_MAX_PNG_FILE_BYTES} byte limit ({size_bytes} bytes).")
    dims = _stdlib_image_dimensions(path)
    if dims is None:
        try:
            from PIL import Image
            with Image.open(path) as raw:
                dims = raw.size
        except Exception as exc:
            raise RuntimeError(f"Could not verify image dimensions for {path.name!r}.") from exc
    w, h = dims
    if w <= 0 or h <= 0 or w * h > _MAX_PNG_PIXELS:
        raise RuntimeError(f"Image {path.name!r} dimensions {w}x{h} exceed {_MAX_PNG_PIXELS} pixel limit.")
    return w, h


def _open_bounded_rgb(path: Path) -> Any:
    """Open an image via Pillow after enforcing shared bounds without mutating global Image.MAX_IMAGE_PIXELS."""
    from PIL import Image, ImageOps

    _assert_image_bounds(path)
    try:
        with Image.open(path) as raw:
            w, h = raw.size
            if w <= 0 or h <= 0 or w * h > _MAX_PNG_PIXELS:
                raise RuntimeError(
                    f"Image {path.name!r} dimensions {w}x{h} exceed {_MAX_PNG_PIXELS} pixel limit."
                )
            return ImageOps.exif_transpose(raw).convert("RGB")
    except Image.DecompressionBombError as exc:
        raise RuntimeError(f"Image {path.name!r} exceeds safe pixel limit.") from exc


def _canonical_sharpness_and_thumb_numpy(luma: Any) -> tuple[float, Any]:
    """Canonical box-averaged sharpness (<= 256x256) and 64x64 thumbnail matching the pure-Python path."""
    import numpy as np

    h, w = luma.shape
    sh = min(h, _SHARP_GRID_CAP)
    sw = min(w, _SHARP_GRID_CAP)
    if sh == h and sw == w:
        sgrid = luma
    else:
        ys = [(r * h) // sh for r in range(sh + 1)]
        xs = [(c * w) // sw for c in range(sw + 1)]
        row_acc = np.empty((sh, w), dtype=np.float64)
        for r in range(sh):
            row_acc[r] = np.mean(luma[ys[r] : ys[r + 1]], axis=0)
        sgrid = np.empty((sh, sw), dtype=np.float64)
        for c in range(sw):
            sgrid[:, c] = np.mean(row_acc[:, xs[c] : xs[c + 1]], axis=1)
    if sh >= 3 and sw >= 3:
        lap = (
            -4.0 * sgrid[1:-1, 1:-1]
            + sgrid[:-2, 1:-1]
            + sgrid[2:, 1:-1]
            + sgrid[1:-1, :-2]
            + sgrid[1:-1, 2:]
        )
        sharpness = float(np.mean(np.abs(lap)))
    else:
        sharpness = 0.0

    th = min(h, _THUMB_GRID_SIZE)
    tw = min(w, _THUMB_GRID_SIZE)
    if th == h and tw == w:
        thumb = luma.astype(np.float64, copy=False)
    else:
        ys_t = [(r * h) // th for r in range(th + 1)]
        xs_t = [(c * w) // tw for c in range(tw + 1)]
        row_t = np.empty((th, w), dtype=np.float64)
        for r in range(th):
            row_t[r] = np.mean(luma[ys_t[r] : ys_t[r + 1]], axis=0)
        thumb = np.empty((th, tw), dtype=np.float64)
        for c in range(tw):
            thumb[:, c] = np.mean(row_t[:, xs_t[c] : xs_t[c + 1]], axis=1)
    return sharpness, thumb


def _pure_python_png_stats(path: Path) -> tuple[int, int, float, float, float, float, float, list[list[float]]] | None:
    """Stdlib-only bounded PNG decoder with exact full-image luma and canonical box-averaged grids."""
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
    saw_ihdr = False
    saw_plte = False
    idat = bytearray()
    palette: list[tuple[int, int, int]] = []
    while pos + 8 <= len(raw):
        length, ctype = struct.unpack(">I4s", raw[pos : pos + 8])
        if pos + 12 + length > len(raw):
            return None
        chunk = raw[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            if saw_ihdr or len(chunk) < 13:
                return None
            saw_ihdr = True
            w, h, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", chunk[:13])
            if w <= 0 or h <= 0 or w * h > _MAX_PNG_PIXELS or interlace != 0 or bit_depth != 8 or color_type not in (0, 2, 3, 4, 6):
                return None
        elif ctype == b"eXIf":
            # Fail closed on EXIF-bearing PNGs without Pillow so orientation cannot diverge from exif_transpose.
            return None
        elif ctype == b"PLTE":
            if not saw_ihdr or saw_plte or length == 0 or (length % 3) != 0 or length > 768:
                return None
            saw_plte = True
            for i in range(0, length, 3):
                palette.append((chunk[i], chunk[i + 1], chunk[i + 2]))
        elif ctype == b"IDAT":
            if not saw_ihdr:
                return None
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if not saw_ihdr:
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

    sh = min(h, _SHARP_GRID_CAP)
    sw = min(w, _SHARP_GRID_CAP)
    th = min(h, _THUMB_GRID_SIZE)
    tw = min(w, _THUMB_GRID_SIZE)
    s_bins = [[0.0] * sw for _ in range(sh)]
    s_cnts = [[0] * sw for _ in range(sh)]
    t_bins = [[0.0] * tw for _ in range(th)]
    t_cnts = [[0] * tw for _ in range(th)]
    # Precompute canonical box bin index for every x and y matching (r * h) // sh <= y < ((r + 1) * h) // sh
    sy_map = [0] * h
    for r in range(sh):
        for y in range((r * h) // sh, ((r + 1) * h) // sh):
            sy_map[y] = r
    sx_map = [0] * w
    for c in range(sw):
        for x in range((c * w) // sw, ((c + 1) * w) // sw):
            sx_map[x] = c
    ty_map = [0] * h
    for r in range(th):
        for y in range((r * h) // th, ((r + 1) * h) // th):
            ty_map[y] = r
    tx_map = [0] * w
    for c in range(tw):
        for x in range((c * w) // tw, ((c + 1) * w) // tw):
            tx_map[x] = c

    prev = bytearray(stride)
    sum_luma = 0.0
    sum_sq = 0.0
    dark_n = 0
    bright_n = 0
    total_px = w * h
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
        sr = sy_map[y]
        tr = ty_map[y]
        s_row = s_bins[sr]
        sc_row = s_cnts[sr]
        t_row = t_bins[tr]
        tc_row = t_cnts[tr]
        for x in range(w):
            idx = x * bpp
            if color_type in (0, 4):
                g_val = line[idx]
                luma_10k = g_val * 10000
            elif color_type == 3 and palette:
                rv, gv, bv = palette[line[idx]] if line[idx] < len(palette) else (0, 0, 0)
                luma_10k = 2126 * rv + 7152 * gv + 722 * bv
            else:
                luma_10k = 2126 * line[idx] + 7152 * line[idx + 1] + 722 * line[idx + 2]
            lv = luma_10k / 10000.0
            sum_luma += lv
            sum_sq += lv * lv
            if luma_10k < 100000:
                dark_n += 1
            if luma_10k > 2450000:
                bright_n += 1
            sc = sx_map[x]
            s_row[sc] += lv
            sc_row[sc] += 1
            tc = tx_map[x]
            t_row[tc] += lv
            tc_row[tc] += 1

    mean_luma = sum_luma / total_px
    var = max(0.0, (sum_sq / total_px) - (mean_luma * mean_luma))
    std_luma = var ** 0.5
    dark_clip = (dark_n / total_px) * 100.0
    bright_clip = (bright_n / total_px) * 100.0

    sgrid = [[s_bins[r][c] / max(s_cnts[r][c], 1) for c in range(sw)] for r in range(sh)]
    tgrid = [[t_bins[r][c] / max(t_cnts[r][c], 1) for c in range(tw)] for r in range(th)]
    if sh >= 3 and sw >= 3:
        lap_sum = 0.0
        lap_n = 0
        for r in range(1, sh - 1):
            for c in range(1, sw - 1):
                lap_sum += abs(-4.0 * sgrid[r][c] + sgrid[r - 1][c] + sgrid[r + 1][c] + sgrid[r][c - 1] + sgrid[r][c + 1])
                lap_n += 1
        sharpness = lap_sum / max(lap_n, 1)
    else:
        sharpness = 0.0
    return w, h, mean_luma, std_luma, sharpness, dark_clip, bright_clip, tgrid


def _extract_image_stats(image_paths: list[Path]) -> dict[str, Any]:
    if not image_paths:
        return {"available": True, "count": 0, "images": [], "all_images_valid": True}
    has_pil = True
    try:
        import numpy as np
        from PIL import Image, ImageOps  # noqa: F401
    except ImportError:
        has_pil = False

    items: list[dict[str, Any]] = []
    thumbs: list[Any] = []
    py_grids: list[list[list[float]]] = []
    for idx, path in enumerate(image_paths, start=1):
        if has_pil:
            rgb = _open_bounded_rgb(path)
            w, h = rgb.size
            arr_u8 = np.asarray(rgb, dtype=np.int64)
            luma_10k = 2126 * arr_u8[:, :, 0] + 7152 * arr_u8[:, :, 1] + 722 * arr_u8[:, :, 2]
            luma = luma_10k / 10000.0
            mean_luma = float(np.mean(luma))
            std_luma = float(np.std(luma))
            dark_clip = float(np.mean(luma_10k < 100000) * 100.0)
            bright_clip = float(np.mean(luma_10k > 2450000) * 100.0)
            sharpness, thumb = _canonical_sharpness_and_thumb_numpy(luma)
            thumbs.append(thumb)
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
        diffs = []
        for i in range(1, len(thumbs)):
            g1, g2 = thumbs[i - 1], thumbs[i]
            rh = min(g1.shape[0], g2.shape[0])
            rw = min(g1.shape[1], g2.shape[1])
            if rh > 0 and rw > 0:
                diffs.append(round(float(np.mean(np.abs(g2[:rh, :rw] - g1[:rh, :rw]))), 2))
        if diffs:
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
        rgb = _open_bounded_rgb(path)
        w, h = rgb.size
        if max(w, h) > 1600:
            scale = 1600.0 / max(w, h)
            rgb = rgb.resize((max(1, int(round(w * scale))), max(1, int(round(h * scale)))), Image.Resampling.LANCZOS)
        arr = np.asarray(rgb, dtype=np.float32)
        luma_std = float(np.std(0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]))
        if luma_std >= 4.5:
            rgb = ImageOps.autocontrast(rgb, cutoff=1)
            rgb = rgb.filter(ImageFilter.UnsharpMask(radius=1.2, percent=120, threshold=3))
        dest = out_dir / f"enhanced_{idx}.png"
        rgb.save(dest, format="PNG")
        enhanced.append(dest)
    return enhanced


_TESSERACT_TSV_HEADER = [
    "level",
    "page_num",
    "block_num",
    "par_num",
    "line_num",
    "word_num",
    "left",
    "top",
    "width",
    "height",
    "conf",
    "text",
]


def _parse_tesseract_tsv(tsv_text: str) -> tuple[list[str], float, int, int]:
    """Reconstruct ordered lines and confidence statistics from validated tesseract TSV output."""
    lines_map: dict[tuple[str, str, str, str], list[str]] = {}
    confs: list[float] = []
    low_conf = 0
    rows = tsv_text.splitlines()
    if not rows:
        raise RuntimeError("tesseract returned empty output instead of TSV.")
    header = rows[0].strip("\ufeff").split("\t")
    if header[:12] != _TESSERACT_TSV_HEADER:
        raise RuntimeError(f"tesseract returned malformed TSV header: {rows[0][:120]!r}")
    for row in rows[1:]:
        if not row.strip():
            continue
        parts = row.split("\t")
        if len(parts) < 12:
            raise RuntimeError(f"tesseract returned malformed TSV row with {len(parts)} columns.")
        try:
            int(parts[0])
        except ValueError as exc:
            raise RuntimeError(f"tesseract returned non-integer TSV level: {parts[0]!r}") from exc
        word = parts[11].strip()
        if not word:
            continue
        import math
        try:
            conf = float(parts[10])
        except ValueError as exc:
            raise RuntimeError(f"tesseract returned non-numeric word confidence: {parts[10]!r}") from exc
        if not math.isfinite(conf) or conf < 0.0 or conf > 100.0:
            raise RuntimeError(f"tesseract returned invalid word confidence {conf!r} on word {word!r}")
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
        _assert_image_bounds(path)
        prep_path = path
        if has_pil and work_dir is not None:
            gray = ImageOps.autocontrast(_open_bounded_rgb(path).convert("L"), cutoff=1)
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


def _parse_zbar_qr_xml(xml_text: str) -> list[str]:
    """Parse structured zbarimg --xml output, keeping only QR-Code symbols with multiline payloads intact."""
    import xml.etree.ElementTree as ET

    text = xml_text.strip()
    if not text:
        return []
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise RuntimeError(f"zbarimg returned malformed XML: {exc}") from exc
    codes: list[str] = []
    for sym in root.iter():
        tag = sym.tag.rsplit("}", 1)[-1]
        if tag != "symbol":
            continue
        if (sym.attrib.get("type") or "").upper() != "QR-CODE":
            continue
        for child in sym:
            if child.tag.rsplit("}", 1)[-1] == "data":
                payload = child.text
                if payload:
                    codes.append(payload)
                break
    return codes


def _extract_qr_decode(image_paths: list[Path], staging_dir: Path | None) -> dict[str, Any]:
    if not image_paths:
        return {"available": True, "images": []}
    zbar = shutil.which("zbarimg")
    if not zbar:
        raise RuntimeError("qr_decode requires the `zbarimg` binary on PATH.")
    env = _clean_env(staging_dir)
    items: list[dict[str, Any]] = []
    for idx, path in enumerate(image_paths, start=1):
        _assert_image_bounds(path)
        proc = subprocess.run(
            [zbar, "--quiet", "--xml", "-Sdisable", "-Sqrcode.enable", str(path)],
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
            check=False,
        )
        if proc.returncode not in (0, 4):
            err = (proc.stderr or proc.stdout or "").strip()[:240]
            raise RuntimeError(f"zbarimg exited {proc.returncode}: {err}")
        codes = [] if proc.returncode == 4 else _parse_zbar_qr_xml(proc.stdout or "")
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
        if len(compact) > _MAX_PROMPT_FACTS_CHARS:
            # Preserve valid JSON and high-signal candidates/custom facts; trim verbose raw OCR lines first.
            trimmed = json.loads(compact)
            ocr = trimmed.get("ocr_tesseract")
            if isinstance(ocr, dict) and isinstance(ocr.get("images"), list):
                for img in ocr["images"]:
                    if isinstance(img, dict) and isinstance(img.get("lines"), list):
                        lines = img["lines"]
                        while len(json.dumps(trimmed, ensure_ascii=False, separators=(",", ":"))) > _MAX_PROMPT_FACTS_CHARS and lines:
                            if len(lines) > 2:
                                keep = len(lines) // 4
                                lines = lines[:keep] + lines[-keep:] if keep > 0 else []
                            else:
                                lines = []
                            img["lines"] = lines
                            img["lines_truncated"] = True
            compact = json.dumps(trimmed, ensure_ascii=False, separators=(",", ":"))
            if len(compact) > _MAX_PROMPT_FACTS_CHARS:
                raise RuntimeError(
                    f"Preprocessed facts exceed {_MAX_PROMPT_FACTS_CHARS}-character prompt budget ({len(compact)} chars)."
                )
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
            raise RuntimeError(f"Custom preprocessor {spec.preprocessor_path.name} exited {pre_res.exit_code}.")
        try:
            parsed = json.loads(pre_res.output)
        except ValueError as exc:
            raise RuntimeError(f"Custom preprocessor {spec.preprocessor_path.name} emitted invalid JSON on stdout.") from exc
        if not isinstance(parsed, dict):
            raise RuntimeError(f"Custom preprocessor {spec.preprocessor_path.name} must emit a JSON object.")
        if "facts" in parsed and parsed["facts"] is not None:
            if not isinstance(parsed["facts"], dict):
                raise RuntimeError(f"Custom preprocessor {spec.preprocessor_path.name} field 'facts' must be a JSON object.")
            facts["custom"] = parsed["facts"]
        if "prompt_context" in parsed and parsed["prompt_context"] is not None:
            if not isinstance(parsed["prompt_context"], str):
                raise RuntimeError(f"Custom preprocessor {spec.preprocessor_path.name} field 'prompt_context' must be a string.")
            custom_context = parsed["prompt_context"]

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    return PreprocessResult(
        facts=facts,
        prompt_block=_format_prompt_block(facts, custom_context),
        enhanced_images=tuple(enhanced_images),
        latency_ms=latency_ms,
    )
