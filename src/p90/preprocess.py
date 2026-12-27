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

# Regexes for deterministic anchor extraction (linear-time, ReDoS-safe, ASCII digits)
_HSPACE = r"[ \t\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000]*"
_MONTH_RE = (
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December"
    r"|Sept\.?|Sep\.?|Jan\.?|Feb\.?|Mar\.?|Apr\.?|Jun\.?|Jul\.?|Aug\.?|Oct\.?|Nov\.?|Dec\.?)"
)
_CURRENCY_SYM = rf"(?:\${_HSPACE}|€{_HSPACE}|£{_HSPACE}|\bUSD{_HSPACE}|\bEUR{_HSPACE}|\bGBP{_HSPACE}|\bRM{_HSPACE})"
_HEX_COLOR_RE = re.compile(r"#[0-9A-Fa-f]{6}\b|#[0-9A-Fa-f]{3}\b", re.ASCII)
_CURRENCY_RE = re.compile(
    rf"(?:([-\u2212]){_HSPACE}{_CURRENCY_SYM}|(?<![\-\u2212]){_CURRENCY_SYM}(?:([-\u2212]){_HSPACE})?)(\d{{1,3}}(?:,\d{{3}})+|\d+)(?:\.(\d{{1,2}}))?(?![0-9A-Za-z%]|,\d|\.\d)",
    re.I | re.ASCII,
)
_DECIMAL_AMOUNT_RE = re.compile(
    rf"(?:([-\u2212]){_HSPACE}{_CURRENCY_SYM}|"
    rf"(\u2212){_HSPACE}|"
    rf"(?:(?<![0-9])|(?<=\.\d\d))(-){_HSPACE}|"
    rf"(?<![0-9\-\u2212]){_CURRENCY_SYM}(?:([-\u2212]){_HSPACE})?|"
    r"(?<![A-Za-z0-9.,\-\u2212]))"
    r"(\d{1,3}(?:,\d{3})+\.\d{2}|\d+\.\d{2})(?![A-Za-z0-9%]|\.\d)",
    re.I | re.ASCII,
)
_CHAINED_SUB_DECIMAL_RE = re.compile(
    rf"{_HSPACE}([-\u2212]){_HSPACE}(\d{{1,3}}(?:,\d{{3}})+|\d+)\.(\d{{2}})(?![A-Za-z0-9%]|\.\d)",
    re.ASCII,
)
_HOSTNAME_FULL_RE = re.compile(
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*\.(?:com|org|net|edu|gov|io|dev|app|coop|ai|us|uk|ca|eu|de|fr|jp|info|biz|co)",
    re.I | re.ASCII,
)
_DATE_RE = re.compile(
    rf"(?:(?<![0-9.])\d{{4}}([-/.])\d{{1,2}}\1\d{{1,2}}\b|(?<![0-9.])\d{{1,2}}([-/.])\d{{1,2}}\2\d{{2,4}}\b"
    rf"|\b\d{{1,2}}\s+{_MONTH_RE}\s+\d{{2,4}}\b"
    rf"|\b{_MONTH_RE}\s+\d{{1,2}},?\s+\d{{4}}\b)",
    re.I | re.ASCII,
)
_CELL_RANGE_RE = re.compile(r"\b([A-Z]{1,3}[1-9]\d{0,4}):([A-Z]{1,3}[1-9]\d{0,4})\b", re.ASCII)
_CELL_REF_RE = re.compile(r"\b([A-Z]{1,3}[1-9]\d{0,4})\b(?!\.\d)", re.ASCII)
_INVALID_CELL_REF_RE = re.compile(r"\b([A-Z]{1,3}0)\b(?!\.\d)", re.ASCII)
_CURRENCY_CODE_CELL_RE = re.compile(r"^(?:USD|EUR|GBP|RM)\d", re.ASCII)
_ABS_CELL_PREFIX_RE = re.compile(r"\$[A-Za-z]{1,3}$", re.ASCII)
_HSPACE_CHARS_SET = frozenset(" \t\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u202f\u205f\u3000")
_UNIT_NUM_RE = re.compile(
    rf"(?:([-\u2212]){_HSPACE}(\d{{1,3}}(?:,\d{{3}})+|\d+)(?:\.(\d+))?{_HSPACE}(%)(?=\s|$|[,.;:)\]}}])|"
    rf"(?:(?<![0-9.])([-\u2212]){_HSPACE}|(?<![A-Za-z0-9.,\-\u2212]))(\d{{1,3}}(?:,\d{{3}})+|\d+)(?:\.(\d+))?{_HSPACE}(?:(dpi|ppi|px|mm|cm|in|inch|inches|pt|ft|m)\b|(%)(?=\s|$|[,.;:)\]}}])))",
    re.I | re.ASCII,
)


def _followed_by_percent(text: str, pos: int) -> bool:
    """O(1)-allocation check for optional horizontal whitespace followed by '%'."""
    n = len(text)
    while pos < n and text[pos] in _HSPACE_CHARS_SET:
        pos += 1
    return pos < n and text[pos] == "%"


def _is_abs_cell_row_ref(text: str, start: int, matched: str) -> bool:
    """True when `$1` / `$12` is the row component of an Excel absolute cell ref like `$A$1` or `$AB$12`."""
    return matched.startswith("$") and bool(_ABS_CELL_PREFIX_RE.search(text[max(0, start - 5) : start]))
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


_MAX_CASE_IMAGES = 16


def _resolve_case_images(spec: SkillSpec, case: dict[str, Any]) -> list[Path]:
    raw_images = case.get("images") or ()
    if len(raw_images) > _MAX_CASE_IMAGES:
        raise RuntimeError(f"Case lists {len(raw_images)} images, exceeding max {_MAX_CASE_IMAGES} per case.")
    paths: list[Path] = []
    for rel in raw_images:
        paths.append(
            resolve_eval_asset(spec.skill_dir, rel, "images", SUPPORTED_IMAGE_SUFFIXES, require_exists=True)
        )
    return paths


_MAX_PNG_FILE_BYTES = 25 * 1024 * 1024
_MAX_PNG_PIXELS = 25_000_000
_MAX_IMAGE_DIM = 16_384
_MAX_PROMPT_FACTS_CHARS = 6000


def _reject_non_finite(token: str) -> Any:
    raise ValueError(f"Non-finite JSON constant not allowed: {token}")


_ALLOWED_PIL_FORMATS = ("PNG", "JPEG", "WEBP")
_SHARP_GRID_CAP = 256
_THUMB_GRID_SIZE = 64


def _stdlib_image_dimensions(path: Path) -> tuple[int, int] | None:
    """Pure-stdlib bounded header dimension reader for permitted PNG, JPEG, and WEBP formats."""
    import struct

    with path.open("rb") as fh:
        head = fh.read(65536)
    if len(head) >= 24 and head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
        w, h = struct.unpack(">II", head[16:24])
        return (w, h) if w > 0 and h > 0 else None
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


def _assert_png_chunks_valid(path: Path) -> tuple[int, int, bool]:
    """Bounded streaming PNG chunk and full-chunk CRC32 validator; returns (bit_depth, color_type, has_trns)."""
    import struct
    import zlib

    with path.open("rb") as fh:
        sig = fh.read(8)
        if sig != b"\x89PNG\r\n\x1a\n":
            raise RuntimeError(f"Invalid PNG signature in {path.name!r}.")
        saw_ihdr = False
        saw_idat = False
        saw_iend = False
        has_trns = False
        ihdr_bit_depth = 0
        ihdr_color_type = 0
        total_read = 8
        while True:
            hdr = fh.read(8)
            if len(hdr) != 8:
                raise RuntimeError(f"Truncated PNG chunk header in {path.name!r}.")
            total_read += 8
            length, ctype = struct.unpack(">I4s", hdr)
            if length > _MAX_PNG_FILE_BYTES or total_read + length + 4 > _MAX_PNG_FILE_BYTES:
                raise RuntimeError(f"PNG chunk length exceeds safe limit in {path.name!r}.")
            chunk = fh.read(length)
            crc_raw = fh.read(4)
            if len(chunk) != length or len(crc_raw) != 4:
                raise RuntimeError(f"Truncated PNG chunk {ctype!r} in {path.name!r}.")
            total_read += length + 4
            crc_expected = struct.unpack(">I", crc_raw)[0]
            if (zlib.crc32(ctype + chunk) & 0xFFFFFFFF) != crc_expected:
                raise RuntimeError(f"Corrupt PNG CRC32 in chunk {ctype.decode('latin1', 'replace')!r} of {path.name!r}.")
            if ctype == b"IHDR":
                if saw_ihdr or length != 13:
                    raise RuntimeError(f"Invalid PNG IHDR chunk in {path.name!r}.")
                saw_ihdr = True
                w, h, ihdr_bit_depth, ihdr_color_type, comp_m, filt_m, _interlace = struct.unpack(">IIBBBBB", chunk)
                if comp_m != 0 or filt_m != 0:
                    raise RuntimeError(f"Unsupported PNG compression/filter method in {path.name!r}.")
                if w <= 0 or h <= 0 or w > _MAX_IMAGE_DIM or h > _MAX_IMAGE_DIM or w * h > _MAX_PNG_PIXELS:
                    raise RuntimeError(
                        f"Image {path.name!r} dimensions {w}x{h} exceed {_MAX_IMAGE_DIM} side / {_MAX_PNG_PIXELS} pixel limits."
                    )
            elif ctype == b"tRNS":
                if not saw_ihdr:
                    raise RuntimeError(f"PNG tRNS before IHDR in {path.name!r}.")
                has_trns = True
            elif ctype == b"IDAT":
                if not saw_ihdr:
                    raise RuntimeError(f"PNG IDAT before IHDR in {path.name!r}.")
                saw_idat = True
            elif ctype == b"IEND":
                if length != 0:
                    raise RuntimeError(f"Non-empty PNG IEND chunk in {path.name!r}.")
                saw_iend = True
                break
        if not saw_ihdr or not saw_idat or not saw_iend:
            raise RuntimeError(f"Incomplete PNG chunk stream in {path.name!r}.")
    return ihdr_bit_depth, ihdr_color_type, has_trns


def _assert_image_bounds(path: Path) -> tuple[int, int]:
    """Enforce permitted image format, file-size, PNG chunk/CRC, side-length, and pixel-count caps before ANY decoder runs."""
    size_bytes = path.stat().st_size
    if size_bytes > _MAX_PNG_FILE_BYTES:
        raise RuntimeError(f"Image {path.name!r} exceeds {_MAX_PNG_FILE_BYTES} byte limit ({size_bytes} bytes).")
    with path.open("rb") as fh:
        magic = fh.read(12)
    is_png = magic[:8] == b"\x89PNG\r\n\x1a\n"
    is_jpeg = magic[:2] == b"\xff\xd8"
    is_webp = len(magic) >= 12 and magic[:4] == b"RIFF" and magic[8:12] == b"WEBP"
    if not (is_png or is_jpeg or is_webp):
        raise RuntimeError(f"Image {path.name!r} is not a permitted PNG, JPEG, or WEBP file.")
    if is_png:
        _assert_png_chunks_valid(path)
    dims = _stdlib_image_dimensions(path)
    if dims is None:
        try:
            from PIL import Image
            with Image.open(path, formats=_ALLOWED_PIL_FORMATS) as raw:
                dims = raw.size
        except Exception as exc:
            raise RuntimeError(f"Could not verify image dimensions for {path.name!r}.") from exc
    w, h = dims
    if w <= 0 or h <= 0 or w > _MAX_IMAGE_DIM or h > _MAX_IMAGE_DIM or w * h > _MAX_PNG_PIXELS:
        raise RuntimeError(
            f"Image {path.name!r} dimensions {w}x{h} exceed {_MAX_IMAGE_DIM} side / {_MAX_PNG_PIXELS} pixel limits."
        )
    return w, h


def _decode_16bit_rgb_trns_png(path: Path) -> Any:
    """Decode non-interlaced or Adam7-interlaced 16-bit truecolor PNG with tRNS at full 16-bit precision."""
    import struct
    import zlib
    from PIL import Image, ImageOps

    raw = path.read_bytes()
    pos = 8
    w = h = interlace = 0
    trns_rgb16: tuple[int, int, int] | None = None
    idat = bytearray()
    while pos + 8 <= len(raw):
        length, ctype = struct.unpack(">I4s", raw[pos : pos + 8])
        chunk = raw[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            w, h, _bd, _ct, _cm, _fm, interlace = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"tRNS" and length == 6:
            trns_rgb16 = struct.unpack(">HHH", chunk)
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if interlace not in (0, 1):
        raise RuntimeError(f"Unsupported PNG interlace method {interlace} in {path.name!r}.")
    bpp = 6
    passes = (
        [(0, 0, 1, 1)]
        if interlace == 0
        else [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
    )
    dobj = zlib.decompressobj()
    buf = bytearray()
    feed = memoryview(idat)
    feed_pos = 0
    out_rgb = bytearray(w * h * 3)

    def _fill_buf(need: int) -> None:
        nonlocal feed_pos
        try:
            while len(buf) < need:
                if dobj.unconsumed_tail:
                    chunk_out = dobj.decompress(dobj.unconsumed_tail, max(need - len(buf), 65536))
                elif feed_pos < len(feed) and not dobj.eof:
                    nxt = min(len(feed), feed_pos + 65536)
                    chunk_out = dobj.decompress(feed[feed_pos:nxt], max(need - len(buf), 65536))
                    feed_pos = nxt
                else:
                    chunk_out = dobj.flush()
                    if not chunk_out:
                        break
                buf.extend(chunk_out)
        except zlib.error as exc:
            raise RuntimeError(f"Corrupt PNG IDAT stream in {path.name!r}.") from exc

    for x0, y0, xstep, ystep in passes:
        pw = (w - x0 + xstep - 1) // xstep
        ph = (h - y0 + ystep - 1) // ystep
        if pw <= 0 or ph <= 0:
            continue
        stride = pw * bpp
        row_bytes = stride + 1
        prev = bytearray(stride)
        for py in range(ph):
            _fill_buf(row_bytes)
            if len(buf) < row_bytes:
                raise RuntimeError(f"Truncated IDAT stream in 16-bit truecolor PNG {path.name!r}.")
            ftype = buf[0]
            line = bytearray(buf[1:row_bytes])
            del buf[:row_bytes]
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
            elif ftype != 0:
                raise RuntimeError(f"Invalid PNG filter type {ftype} in {path.name!r}.")
            prev = line
            dst_y = y0 + py * ystep
            row_base = dst_y * w * 3
            for px in range(pw):
                off = px * 6
                r16, g16, b16 = struct.unpack_from(">HHH", line, off)
                dst_off = row_base + (x0 + px * xstep) * 3
                if trns_rgb16 is not None and (r16, g16, b16) == trns_rgb16:
                    out_rgb[dst_off] = 255
                    out_rgb[dst_off + 1] = 255
                    out_rgb[dst_off + 2] = 255
                else:
                    out_rgb[dst_off] = r16 >> 8
                    out_rgb[dst_off + 1] = g16 >> 8
                    out_rgb[dst_off + 2] = b16 >> 8
    try:
        if not dobj.eof:
            tail = dobj.decompress(dobj.unconsumed_tail + feed[feed_pos:], 1)
            feed_pos = len(feed)
            if tail:
                raise RuntimeError(f"Unexpected trailing IDAT data in {path.name!r}.")
    except zlib.error as exc:
        raise RuntimeError(f"Corrupt PNG IDAT stream in {path.name!r}.") from exc
    if not dobj.eof or dobj.unconsumed_tail or dobj.unused_data or feed_pos < len(feed) or buf:
        raise RuntimeError(f"Unexpected trailing IDAT data in {path.name!r}.")
    img_rgb = Image.frombytes("RGB", (w, h), bytes(out_rgb))
    with Image.open(path, formats=("PNG",)) as raw_im:
        exif_bytes = raw_im.info.get("exif")
        if exif_bytes:
            img_rgb.info["exif"] = exif_bytes
            img_rgb = ImageOps.exif_transpose(img_rgb)
    return img_rgb


def _scale_16bit_gray_bounded(img: Any, trns_int: int | None) -> Any:
    """Scale 16-bit grayscale image to 8-bit L in bounded row strips without materializing 25M Python ints."""
    import array
    import sys
    from PIL import Image

    w, h = img.size
    out_l = Image.new("L", (w, h))
    strip_h = max(1, 500_000 // max(w, 1))
    try:
        import numpy as np
    except ImportError:
        np = None
    mode = img.mode
    for y0 in range(0, h, strip_h):
        y1 = min(h, y0 + strip_h)
        strip = img.crop((0, y0, w, y1))
        if np is not None:
            arr = np.asarray(strip, dtype=np.int32)
            scaled = np.clip((arr + 128) // 257, 0, 255).astype(np.uint8)
            if trns_int is not None:
                scaled[arr == trns_int] = 255
            raw_l = scaled.tobytes()
        else:
            if mode == "I;16" or mode == "I;16L":
                vals = array.array("H")
                vals.frombytes(strip.tobytes())
                if sys.byteorder == "big":
                    vals.byteswap()
            elif mode == "I;16B":
                vals = array.array("H")
                vals.frombytes(strip.tobytes())
                if sys.byteorder == "little":
                    vals.byteswap()
            else:
                strip_i = strip.convert("I")
                vals = array.array("i")
                vals.frombytes(strip_i.tobytes())
            raw_l = bytes(
                255 if (trns_int is not None and p == trns_int) else (0 if p <= 0 else (255 if p >= 65535 else (p + 128) // 257))
                for p in vals
            )
        out_l.paste(Image.frombytes("L", strip.size, raw_l), (0, y0))
    return out_l


def _open_bounded_rgb(path: Path) -> Any:
    """Open a permitted image via Pillow after enforcing shared bounds without mutating global Image.MAX_IMAGE_PIXELS."""
    from PIL import Image, ImageOps

    _assert_image_bounds(path)
    png_meta: tuple[int, int, bool] | None = None
    with path.open("rb") as fh:
        if fh.read(8) == b"\x89PNG\r\n\x1a\n":
            png_meta = _assert_png_chunks_valid(path)
    if png_meta is not None:
        bd, ct, has_trns = png_meta
        if bd == 16 and ct == 2 and has_trns:
            return _decode_16bit_rgb_trns_png(path)
    try:
        with Image.open(path, formats=_ALLOWED_PIL_FORMATS) as raw:
            w, h = raw.size
            if w <= 0 or h <= 0 or w > _MAX_IMAGE_DIM or h > _MAX_IMAGE_DIM or w * h > _MAX_PNG_PIXELS:
                raise RuntimeError(
                    f"Image {path.name!r} dimensions {w}x{h} exceed {_MAX_IMAGE_DIM} side / {_MAX_PNG_PIXELS} pixel limits."
                )
            img = ImageOps.exif_transpose(raw)
            if img.mode.startswith("I;16") or img.mode == "I":
                trns = img.info.get("transparency")
                trns_int = trns if isinstance(trns, int) else None
                img = _scale_16bit_gray_bounded(img, trns_int)
            # Pillow expands 2-bit/4-bit grayscale samples to 8-bit L while leaving tRNS in native sample units
            if png_meta is not None and png_meta[1] == 0 and png_meta[0] in (2, 4) and "transparency" in img.info:
                trns_raw = img.info.get("transparency")
                max_val = (1 << png_meta[0]) - 1
                if isinstance(trns_raw, int) and 0 <= trns_raw <= max_val:
                    img.info["transparency"] = trns_raw * (255 // max_val)
                else:
                    img.info.pop("transparency", None)
            if img.mode in ("RGBA", "LA", "PA") or ("transparency" in img.info):
                rgba = img.convert("RGBA")
                bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                return Image.alpha_composite(bg, rgba).convert("RGB")
            return img.convert("RGB")
    except Image.DecompressionBombError as exc:
        raise RuntimeError(f"Image {path.name!r} exceeds safe pixel limit.") from exc


def _exact_sharpness_from_int_grid(s_bins_10k: list[list[int]], s_cnts: list[list[int]]) -> tuple[float, bool]:
    """Compute exact sharpness and exact (sharpness < 0.8) predicate from integer luma_10k grid sums."""
    import math

    sh = len(s_bins_10k)
    sw = len(s_bins_10k[0]) if sh > 0 else 0
    if sh < 3 or sw < 3:
        return 0.0, True
    unique_cnts = {max(s_cnts[r][c], 1) for r in range(sh) for c in range(sw)}
    lcm_cnt = math.lcm(*unique_cnts)
    scaled = [
        [s_bins_10k[r][c] * (lcm_cnt // max(s_cnts[r][c], 1)) for c in range(sw)]
        for r in range(sh)
    ]
    lap_sum_int = 0
    lap_n = (sh - 2) * (sw - 2)
    for r in range(1, sh - 1):
        row_m1 = scaled[r - 1]
        row_0 = scaled[r]
        row_p1 = scaled[r + 1]
        for c in range(1, sw - 1):
            lap_sum_int += abs(-4 * row_0[c] + row_m1[c] + row_p1[c] + row_0[c - 1] + row_0[c + 1])
    lap_denom = lap_n * 10000 * lcm_cnt
    sharpness = lap_sum_int / lap_denom
    # Exact check for sharpness < 0.8 (4/5) without binary64 rounding drift
    sharp_below_thresh = (5 * lap_sum_int) < (4 * lap_denom)
    return sharpness, sharp_below_thresh


def _numpy_image_stats_blocked(arr_u8: Any) -> tuple[int, int, int, int, float, float, float, bool, float, float, Any]:
    """Bounded-memory row-block image statistics and canonical integer grids with exact thresholds."""
    import numpy as np

    h, w, _ = arr_u8.shape
    total_px = w * h
    sh = min(h, _SHARP_GRID_CAP)
    sw = min(w, _SHARP_GRID_CAP)
    th = min(h, _THUMB_GRID_SIZE)
    tw = min(w, _THUMB_GRID_SIZE)

    sum_luma_10k = 0
    sum_sq_10k = 0
    dark_n = 0
    bright_n = 0

    s_bins_10k = np.zeros((sh, sw), dtype=np.int64)
    s_cnts = np.zeros((sh, sw), dtype=np.int64)
    t_bins_10k = np.zeros((th, tw), dtype=np.int64)
    t_cnts = np.zeros((th, tw), dtype=np.int64)

    sx_edges = [(c * w) // sw for c in range(sw + 1)]
    tx_edges = [(c * w) // tw for c in range(tw + 1)]
    sy_ends = np.array([((r + 1) * h) // sh for r in range(sh)], dtype=np.int64)
    ty_ends = np.array([((r + 1) * h) // th for r in range(th)], dtype=np.int64)
    sx_starts = np.array(sx_edges[:-1], dtype=np.int64)
    tx_starts = np.array(tx_edges[:-1], dtype=np.int64)
    sx_widths = np.diff(np.array(sx_edges, dtype=np.int64))
    tx_widths = np.diff(np.array(tx_edges, dtype=np.int64))

    # Process <= ~500k pixels per chunk (width <= _MAX_IMAGE_DIM = 16,384 guarantees >= 30 rows per chunk)
    rows_per_blk = max(1, 500_000 // max(w, 1))
    for y0 in range(0, h, rows_per_blk):
        y1 = min(h, y0 + rows_per_blk)
        blk_u8 = arr_u8[y0:y1]
        y_idx = np.arange(y0, y1, dtype=np.int64)
        blk_sy = np.searchsorted(sy_ends, y_idx, side="right")
        blk_ty = np.searchsorted(ty_ends, y_idx, side="right")
        l10 = (
            2126 * blk_u8[:, :, 0].astype(np.int32)
            + 7152 * blk_u8[:, :, 1].astype(np.int32)
            + 722 * blk_u8[:, :, 2].astype(np.int32)
        )
        l64 = l10.astype(np.int64)
        sum_luma_10k += int(np.sum(l64, dtype=np.int64))
        sum_sq_10k += int(np.sum(l64 * l64, dtype=np.int64))
        dark_n += int(np.count_nonzero(l10 < 100000))
        bright_n += int(np.count_nonzero(l10 > 2450000))
        s_cols = l64 if sw == w else np.add.reduceat(l64, sx_starts, axis=1)
        t_cols = l64 if tw == w else np.add.reduceat(l64, tx_starts, axis=1)
        np.add.at(s_bins_10k, blk_sy, s_cols)
        np.add.at(s_cnts, blk_sy, sx_widths)
        np.add.at(t_bins_10k, blk_ty, t_cols)
        np.add.at(t_cnts, blk_ty, tx_widths)

    sharpness, sharp_below = _exact_sharpness_from_int_grid(s_bins_10k.tolist(), s_cnts.tolist())

    var_num = max(0, total_px * sum_sq_10k - sum_luma_10k * sum_luma_10k)
    mean_luma = sum_luma_10k / (total_px * 10000.0)
    std_luma = (var_num / ((total_px * 10000.0) ** 2)) ** 0.5
    dark_clip = (dark_n / total_px) * 100.0
    bright_clip = (bright_n / total_px) * 100.0
    return w, h, sum_luma_10k, var_num, mean_luma, std_luma, sharpness, sharp_below, dark_clip, bright_clip, (t_bins_10k.tolist(), t_cnts.tolist())


def _pure_python_png_stats(path: Path) -> tuple[int, int, int, int, float, float, float, bool, float, float, tuple[list[list[int]], list[list[int]]]] | None:
    """Stdlib-only bounded PNG decoder with exact integer luma accumulation and canonical box-averaged grids."""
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
    saw_iend = False
    idat = bytearray()
    palette: list[tuple[int, int, int]] = []
    trns_palette: list[int] | None = None
    trns_gray: int | None = None
    trns_rgb: tuple[int, int, int] | None = None
    while pos + 8 <= len(raw):
        length, ctype = struct.unpack(">I4s", raw[pos : pos + 8])
        if pos + 12 + length > len(raw):
            return None
        chunk = raw[pos + 8 : pos + 8 + length]
        crc_expected = struct.unpack(">I", raw[pos + 8 + length : pos + 12 + length])[0]
        if (zlib.crc32(ctype + chunk) & 0xFFFFFFFF) != crc_expected:
            return None
        pos += 12 + length
        if ctype == b"IHDR":
            if saw_ihdr or len(chunk) != 13:
                return None
            saw_ihdr = True
            w, h, bit_depth, color_type, comp_m, filt_m, interlace = struct.unpack(">IIBBBBB", chunk)
            if (
                w <= 0
                or h <= 0
                or w > _MAX_IMAGE_DIM
                or h > _MAX_IMAGE_DIM
                or w * h > _MAX_PNG_PIXELS
                or comp_m != 0
                or filt_m != 0
                or interlace != 0
                or bit_depth != 8
                or color_type not in (0, 2, 3, 4, 6)
            ):
                return None
        elif ctype == b"eXIf":
            # Fail closed on EXIF-bearing PNGs without Pillow so orientation cannot diverge from exif_transpose.
            return None
        elif ctype in (b"tEXt", b"zTXt", b"iTXt"):
            kw = chunk.split(b"\x00", 1)[0].lower()
            if b"exif" in kw:
                return None
        elif ctype == b"PLTE":
            if not saw_ihdr or saw_plte or length == 0 or (length % 3) != 0 or length > 768:
                return None
            saw_plte = True
            for i in range(0, length, 3):
                palette.append((chunk[i], chunk[i + 1], chunk[i + 2]))
        elif ctype == b"tRNS":
            if not saw_ihdr:
                return None
            if color_type == 3:
                if not saw_plte or length == 0 or length > len(palette) or length > 256:
                    return None
                trns_palette = list(chunk)
            elif color_type == 0 and len(chunk) == 2:
                trns_gray = struct.unpack(">H", chunk)[0]
            elif color_type == 2 and len(chunk) == 6:
                trns_rgb = struct.unpack(">HHH", chunk)
        elif ctype == b"IDAT":
            if not saw_ihdr:
                return None
            idat.extend(chunk)
        elif ctype == b"IEND":
            if length != 0:
                return None
            saw_iend = True
            break
    if not saw_ihdr or not saw_iend:
        return None
    if color_type == 3 and not palette:
        return None
    bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
    stride = w * bpp
    expected_len = h * (stride + 1)
    try:
        dobj = zlib.decompressobj()
        decomp = dobj.decompress(bytes(idat), expected_len + 1)
        if not dobj.eof or dobj.unconsumed_tail or dobj.unused_data or len(decomp) != expected_len:
            return None
    except zlib.error:
        return None

    sh = min(h, _SHARP_GRID_CAP)
    sw = min(w, _SHARP_GRID_CAP)
    th = min(h, _THUMB_GRID_SIZE)
    tw = min(w, _THUMB_GRID_SIZE)
    s_bins_10k = [[0] * sw for _ in range(sh)]
    s_cnts = [[0] * sw for _ in range(sh)]
    t_bins_10k = [[0] * tw for _ in range(th)]
    t_cnts = [[0] * tw for _ in range(th)]
    sy_ends = [((r + 1) * h) // sh for r in range(sh)]
    ty_ends = [((r + 1) * h) // th for r in range(th)]
    sx_ends = [((c + 1) * w) // sw for c in range(sw)]
    tx_ends = [((c + 1) * w) // tw for c in range(tw)]

    prev = bytearray(stride)
    sum_luma_10k = 0
    sum_sq_10k = 0
    dark_n = 0
    bright_n = 0
    total_px = w * h
    sr = 0
    tr = 0
    for y in range(h):
        while sr + 1 < sh and y >= sy_ends[sr]:
            sr += 1
        while tr + 1 < th and y >= ty_ends[tr]:
            tr += 1
        off = y * (stride + 1)
        ftype = decomp[off]
        if ftype > 4:
            return None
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
        s_row = s_bins_10k[sr]
        sc_row = s_cnts[sr]
        t_row = t_bins_10k[tr]
        tc_row = t_cnts[tr]
        sc = 0
        tc = 0
        for x in range(w):
            while sc + 1 < sw and x >= sx_ends[sc]:
                sc += 1
            while tc + 1 < tw and x >= tx_ends[tc]:
                tc += 1
            idx = x * bpp
            if color_type == 0:
                g_val = 255 if (trns_gray is not None and line[idx] == trns_gray) else line[idx]
                luma_10k = g_val * 10000
            elif color_type == 4:
                g_raw, av = line[idx], line[idx + 1]
                g_val = (g_raw * av + 255 * (255 - av) + 127) // 255
                luma_10k = g_val * 10000
            elif color_type == 3 and palette:
                pidx = line[idx]
                if pidx >= len(palette):
                    return None
                rv, gv, bv = palette[pidx]
                if trns_palette is not None and pidx < len(trns_palette):
                    av = trns_palette[pidx]
                    rv = (rv * av + 255 * (255 - av) + 127) // 255
                    gv = (gv * av + 255 * (255 - av) + 127) // 255
                    bv = (bv * av + 255 * (255 - av) + 127) // 255
                luma_10k = 2126 * rv + 7152 * gv + 722 * bv
            elif color_type == 6:
                rv, gv, bv, av = line[idx], line[idx + 1], line[idx + 2], line[idx + 3]
                rv = (rv * av + 255 * (255 - av) + 127) // 255
                gv = (gv * av + 255 * (255 - av) + 127) // 255
                bv = (bv * av + 255 * (255 - av) + 127) // 255
                luma_10k = 2126 * rv + 7152 * gv + 722 * bv
            else:
                rv, gv, bv = line[idx], line[idx + 1], line[idx + 2]
                if trns_rgb is not None and (rv, gv, bv) == trns_rgb:
                    rv = gv = bv = 255
                luma_10k = 2126 * rv + 7152 * gv + 722 * bv
            sum_luma_10k += luma_10k
            sum_sq_10k += luma_10k * luma_10k
            if luma_10k < 100000:
                dark_n += 1
            if luma_10k > 2450000:
                bright_n += 1
            s_row[sc] += luma_10k
            sc_row[sc] += 1
            t_row[tc] += luma_10k
            tc_row[tc] += 1

    mean_luma = sum_luma_10k / (total_px * 10000.0)
    var_num = max(0, total_px * sum_sq_10k - sum_luma_10k * sum_luma_10k)
    std_luma = (var_num / ((total_px * 10000.0) ** 2)) ** 0.5
    dark_clip = (dark_n / total_px) * 100.0
    bright_clip = (bright_n / total_px) * 100.0

    sharpness, sharp_below = _exact_sharpness_from_int_grid(s_bins_10k, s_cnts)
    return w, h, sum_luma_10k, var_num, mean_luma, std_luma, sharpness, sharp_below, dark_clip, bright_clip, (t_bins_10k, t_cnts)


def _exact_frame_diff(
    g1: tuple[list[list[int]], list[list[int]]],
    g2: tuple[list[list[int]], list[list[int]]],
) -> float | None:
    """Compute canonical 64x64 mean absolute frame difference using exact integer cross-multiplication."""
    import math

    b1, c1 = g1
    b2, c2 = g2
    h1, w1 = len(b1), (len(b1[0]) if b1 else 0)
    h2, w2 = len(b2), (len(b2[0]) if b2 else 0)
    if h1 <= 0 or w1 <= 0 or h2 <= 0 or w2 <= 0:
        return None
    unique_c = {max(c1[r][c], 1) for r in range(h1) for c in range(w1)} | {max(c2[r][c], 1) for r in range(h2) for c in range(w2)}
    lcm_c = math.lcm(*unique_c)
    s1 = [[b1[r][c] * (lcm_c // max(c1[r][c], 1)) for c in range(w1)] for r in range(h1)]
    s2 = [[b2[r][c] * (lcm_c // max(c2[r][c], 1)) for c in range(w2)] for r in range(h2)]
    total_num = 0
    for r in range(_THUMB_GRID_SIZE):
        r1 = (r * h1) // _THUMB_GRID_SIZE
        r2 = (r * h2) // _THUMB_GRID_SIZE
        row1 = s1[r1]
        row2 = s2[r2]
        for c in range(_THUMB_GRID_SIZE):
            total_num += abs(row2[(c * w2) // _THUMB_GRID_SIZE] - row1[(c * w1) // _THUMB_GRID_SIZE])
    total_denom = _THUMB_GRID_SIZE * _THUMB_GRID_SIZE * 10000 * lcm_c
    return round(total_num / total_denom, 2)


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
    thumb_grids: list[tuple[list[list[int]], list[list[int]]]] = []
    for idx, path in enumerate(image_paths, start=1):
        if has_pil:
            rgb = _open_bounded_rgb(path)
            arr_u8 = np.asarray(rgb, dtype=np.uint8)
            w, h, sum_luma_10k, var_num, mean_luma, std_luma, sharpness, sharp_below, dark_clip, bright_clip, tgrid = _numpy_image_stats_blocked(arr_u8)
            thumb_grids.append(tgrid)
        else:
            parsed = _pure_python_png_stats(path)
            if parsed is None:
                raise RuntimeError(
                    f"image_stats requires Pillow and NumPy to decode {path.name!r} (only non-interlaced 8-bit PNGs work without Pillow)."
                )
            w, h, sum_luma_10k, var_num, mean_luma, std_luma, sharpness, sharp_below, dark_clip, bright_clip, tgrid = parsed
            thumb_grids.append(tgrid)

        total_px = w * h
        ratio = w / h if h > 0 else 1.0
        if 0.90 <= ratio <= 1.10:
            orientation = "square"
        elif w > h:
            orientation = "landscape"
        else:
            orientation = "portrait"
        tone = "dark" if sum_luma_10k < 128 * 10000 * total_px else "light"
        # Exact integer comparisons for std_luma < 4.5 (81/4) and sharpness < 0.8 (4/5)
        is_blank = bool(4 * var_num < 81 * (total_px * 10000) ** 2 or sharp_below)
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
    if len(thumb_grids) >= 2:
        diffs = []
        for i in range(1, len(thumb_grids)):
            d = _exact_frame_diff(thumb_grids[i - 1], thumb_grids[i])
            if d is not None:
                diffs.append(d)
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
        arr_u8 = np.asarray(rgb, dtype=np.uint8)
        ew, eh, _sum_l, e_var_num, *_rest = _numpy_image_stats_blocked(arr_u8)
        if 4 * e_var_num >= 81 * (ew * eh * 10000) ** 2:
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
        raise RuntimeError("tesseract returned malformed TSV header.")
    for row in rows[1:]:
        if not row.strip():
            continue
        parts = row.split("\t")
        if len(parts) < 12:
            raise RuntimeError(f"tesseract returned malformed TSV row with {len(parts)} columns.")
        try:
            int(parts[0])
        except ValueError:
            raise RuntimeError("tesseract returned non-integer TSV level.") from None
        word = parts[11].strip()
        if not word:
            continue
        import math
        try:
            conf = float(parts[10])
        except ValueError:
            raise RuntimeError("tesseract returned non-numeric word confidence.") from None
        if not math.isfinite(conf) or conf < 0.0 or conf > 100.0:
            raise RuntimeError("tesseract returned invalid word confidence outside 0..100.")
        confs.append(conf)
        if conf < 50.0:
            low_conf += 1
        key = (parts[1], parts[2], parts[3], parts[4])
        lines_map.setdefault(key, []).append(word)
    lines = [" ".join(words) for words in lines_map.values() if words]
    mean_conf = round(sum(confs) / len(confs), 1) if confs else 0.0
    return lines, mean_conf, len(confs), low_conf


def _run_external_tool(
    cmd_prefix: list[str],
    target_path: Path,
    cmd_suffix: list[str],
    *,
    timeout: float,
    env: dict[str, str],
    text: bool,
    executor: Any = None,
) -> subprocess.CompletedProcess:
    """Run a native preprocessing binary directly through a supplied sandbox executor or direct host subprocess."""
    if executor is not None:
        import inspect
        import tempfile

        suffix = target_path.suffix.lower()
        if not re.fullmatch(r"\.[a-z0-9]{1,8}", suffix):
            suffix = ".img"
        with tempfile.TemporaryDirectory(prefix="p90-pre-tool-") as tmp_dir:
            stage = Path(tmp_dir)
            staged_name = f"input{suffix}"
            shutil.copyfile(target_path, stage / staged_name)
            cmd = [*cmd_prefix, staged_name, *cmd_suffix]
            try:
                sig = inspect.signature(executor)
                accepts_text = "text" in sig.parameters or any(
                    p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
                )
            except (TypeError, ValueError):
                accepts_text = False
            if not text:
                if not accepts_text:
                    raise RuntimeError(
                        "Byte-preserving preprocessing (qr_decode) requires an executor that supports text=False."
                    )
                proc = executor(cmd, stage, timeout, text=False)
                if proc.stdout is not None and not isinstance(proc.stdout, (bytes, bytearray)):
                    raise RuntimeError("Executor must return bytes stdout when called with text=False.")
                return proc
            return executor(cmd, stage, timeout)
    return subprocess.run(
        [*cmd_prefix, str(target_path), *cmd_suffix],
        capture_output=True,
        text=text,
        timeout=timeout,
        env=env,
        check=False,
    )


def _run_tesseract_one(
    tesseract_bin: str,
    img_path: Path,
    psm: int,
    env: dict[str, str],
    *,
    executor: Any = None,
) -> tuple[list[str], float, int, int]:
    proc = _run_external_tool(
        [tesseract_bin],
        img_path,
        ["stdout", "--psm", str(psm), "tsv"],
        timeout=15.0,
        env=env,
        text=True,
        executor=executor,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"tesseract exited {proc.returncode}.")
    out_text = proc.stdout.decode("utf-8", errors="replace") if isinstance(proc.stdout, (bytes, bytearray)) else (proc.stdout or "")
    return _parse_tesseract_tsv(out_text)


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
        line_spans: list[tuple[int, int, int, str]] = []
        occupied: list[tuple[int, int]] = []

        # First collect currency-prefixed amounts (including whole-dollar operands) and any chained `- 42.50` subtractions
        for m in _CURRENCY_RE.finditer(line):
            if _is_abs_cell_row_ref(line, m.start(), m.group(0)):
                continue
            sign = -1 if (m.group(1) or m.group(2)) else 1
            digits = m.group(3).replace(",", "")
            if len(digits) > 15:
                continue
            whole = int(digits)
            frac = m.group(4)
            if frac is None:
                cents = sign * (whole * 100)
                raw_base = m.group(3)
            elif len(frac) == 1:
                cents = sign * (whole * 100 + int(frac) * 10)
                raw_base = f"{m.group(3)}.{frac}"
            else:
                cents = sign * (whole * 100 + int(frac))
                raw_base = f"{m.group(3)}.{frac}"
            raw_tok = f"-{raw_base}" if sign < 0 else raw_base
            line_spans.append((m.start(), m.end(), cents, raw_tok))
            occupied.append((m.start(), m.end()))
            pos_sub = m.end()
            while (cm := _CHAINED_SUB_DECIMAL_RE.match(line, pos_sub)) is not None:
                if _followed_by_percent(line, cm.end()):
                    break
                c_digits = cm.group(2).replace(",", "")
                if len(c_digits) <= 15:
                    c_cents = -(int(c_digits) * 100 + int(cm.group(3)))
                    c_raw = f"-{cm.group(2)}.{cm.group(3)}"
                    line_spans.append((cm.start(), cm.end(), c_cents, c_raw))
                    occupied.append((cm.start(), cm.end()))
                pos_sub = cm.end()

        # Merge sorted occupied intervals once for O(n) two-pointer overlap checks
        occupied.sort()
        occ_idx = 0
        occ_len = len(occupied)

        # Then collect remaining bare decimal amounts not already covered by currency/chained-subtraction spans
        for m in _DECIMAL_AMOUNT_RE.finditer(line):
            ms, me = m.start(), m.end()
            while occ_idx < occ_len and occupied[occ_idx][1] <= ms:
                occ_idx += 1
            if occ_idx < occ_len and occupied[occ_idx][0] < me:
                continue
            if _followed_by_percent(line, me):
                continue
            sign = -1 if (m.group(1) or m.group(2) or m.group(3) or m.group(4)) else 1
            raw_num = m.group(5).replace(",", "")
            try:
                dollars, cents_s = raw_num.split(".")
                if len(dollars) > 15:
                    continue
                cents = sign * (int(dollars) * 100 + int(cents_s))
            except ValueError:
                continue
            raw_tok = f"-{m.group(5)}" if sign < 0 else m.group(5)
            line_spans.append((ms, me, cents, raw_tok))

        line_spans.sort(key=lambda t: t[0])
        line_cents = [c for _, _, c, _ in line_spans]
        for _, _, cents, raw_tok in line_spans:
            if cents not in seen_cents:
                seen_cents.add(cents)
                amounts.append({"raw": raw_tok, "cents": cents})
        if line_cents and _TOTAL_LINE_KW_RE.search(line):
            total_lines.append({"line": line[:160], "amounts_c": line_cents})

    return {
        "dates": dates[:20],
        "amounts": amounts[:40],
        "total_lines": total_lines[:15],
    }


def _extract_ocr_tesseract(
    image_paths: list[Path],
    staging_dir: Path | None,
    *,
    executor: Any = None,
) -> dict[str, Any]:
    if not image_paths:
        return {"available": True, "images": []}
    if executor is not None:
        tesseract_bin = "tesseract"
    else:
        tesseract_bin = shutil.which("tesseract")
        if not tesseract_bin:
            raise RuntimeError("ocr_tesseract requires the `tesseract` binary on PATH.")

    import tempfile

    try:
        from PIL import Image, ImageFilter, ImageOps
    except ImportError as exc:
        raise RuntimeError("ocr_tesseract requires Pillow for deterministic image preparation.") from exc

    def _run_with_dir(work_dir: Path, env: dict[str, str]) -> dict[str, Any]:
        work_dir.mkdir(parents=True, exist_ok=True)
        results: list[dict[str, Any]] = []
        for idx, path in enumerate(image_paths, start=1):
            _assert_image_bounds(path)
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

            lines, mean_conf, word_count, low_conf = _run_tesseract_one(
                tesseract_bin, prep_path, 6, env, executor=executor
            )
            # Fallback to PSM 4 (single column receipts/invoices) when PSM 6 finds sparse or low-confidence text
            if word_count < 8 or mean_conf < 55.0:
                alt_lines, alt_conf, alt_words, alt_low = _run_tesseract_one(
                    tesseract_bin, prep_path, 4, env, executor=executor
                )
                if (alt_words * alt_conf) > (word_count * mean_conf):
                    lines, mean_conf, word_count, low_conf = alt_lines, alt_conf, alt_words, alt_low

            # Also compare against raw un-preprocessed image if still weak
            if word_count < 8 or mean_conf < 50.0:
                raw_lines, raw_conf, raw_words, raw_low = _run_tesseract_one(
                    tesseract_bin, path, 6, env, executor=executor
                )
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
                    "lines": lines,
                    "candidates": cands,
                }
            )
        return {"available": True, "images": results}

    if staging_dir is not None:
        return _run_with_dir(staging_dir / "ocr_prep", _clean_env(staging_dir))
    with tempfile.TemporaryDirectory(prefix="p90-ocr-prep-") as tmp_dir:
        tmp_path = Path(tmp_dir)
        return _run_with_dir(tmp_path / "ocr_prep", _clean_env(tmp_path))


def _preserve_qr_data_cr(xml_bytes: bytes) -> bytes:
    """Preserve literal CR/CRLF inside <data> elements (CDATA or text) across XML 1.0 newline normalization."""
    def _escape_cdata(m: re.Match[bytes]) -> bytes:
        body = m.group(1)
        return body.replace(b"&", b"&amp;").replace(b"<", b"&lt;").replace(b">", b"&gt;").replace(b"\r", b"&#13;")

    def _escape_data_el(m: re.Match[bytes]) -> bytes:
        open_tag, inner, close_tag = m.group(1), m.group(2), m.group(3)
        return open_tag + inner.replace(b"\r", b"&#13;") + close_tag

    # Escape all CDATA blocks first so literal </data> inside CDATA cannot truncate the <data> match.
    escaped = re.sub(rb"<!\[CDATA\[(.*?)\]\]>", _escape_cdata, xml_bytes, flags=re.S)
    return re.sub(rb"(<data\b[^>]*>)(.*?)(</data>)", _escape_data_el, escaped, flags=re.S)


def _parse_zbar_qr_xml(xml_bytes: bytes) -> list[str]:
    """Parse byte-preserved zbarimg --xml output, keeping QR-Code symbols with exact CR/LF and base64 decoding."""
    import base64
    import binascii
    import xml.etree.ElementTree as ET

    raw = xml_bytes.strip()
    if not raw:
        raise RuntimeError("zbarimg exited 0 with empty XML output.")
    safe_xml = _preserve_qr_data_cr(raw)
    try:
        root = ET.fromstring(safe_xml)
    except ET.ParseError as exc:
        raise RuntimeError(f"zbarimg returned malformed XML: {exc}") from exc
    if root.tag.rsplit("}", 1)[-1] != "barcodes":
        raise RuntimeError("zbarimg returned unexpected XML root element.")
    codes: list[str] = []
    for sym in root.iter():
        tag = sym.tag.rsplit("}", 1)[-1]
        if tag != "symbol":
            continue
        if (sym.attrib.get("type") or "").upper() != "QR-CODE":
            continue
        for child in sym:
            if child.tag.rsplit("}", 1)[-1] == "data":
                enc = (child.attrib.get("format") or child.attrib.get("encoding") or "").strip().lower()
                text_val = child.text or ""
                if enc == "base64":
                    compact_b64 = re.sub(r"\s+", "", text_val)
                    try:
                        decoded = base64.b64decode(compact_b64, validate=True)
                    except (binascii.Error, ValueError) as exc:
                        raise RuntimeError("zbarimg returned malformed base64 QR payload.") from exc
                    length_attr = child.attrib.get("length")
                    if length_attr is not None:
                        try:
                            expected_len = int(length_attr)
                        except ValueError as exc:
                            raise RuntimeError("zbarimg returned non-integer QR data length.") from exc
                        if len(decoded) != expected_len:
                            raise RuntimeError("zbarimg base64 QR payload length mismatch.")
                    try:
                        payload = decoded.decode("utf-8", errors="strict")
                    except UnicodeDecodeError as exc:
                        raise RuntimeError("zbarimg returned non-UTF-8 binary QR payload.") from exc
                elif enc:
                    raise RuntimeError(f"zbarimg returned unsupported QR data encoding {enc!r}.")
                else:
                    payload = text_val
                if payload:
                    codes.append(payload)
                break
    return codes


def _extract_qr_decode(
    image_paths: list[Path],
    staging_dir: Path | None,
    *,
    executor: Any = None,
) -> dict[str, Any]:
    if not image_paths:
        return {"available": True, "images": []}
    if executor is None:
        zbar = shutil.which("zbarimg")
        if not zbar:
            raise RuntimeError("qr_decode requires the `zbarimg` binary on PATH.")
    else:
        zbar = "zbarimg"
    env = _clean_env(staging_dir)
    items: list[dict[str, Any]] = []
    for idx, path in enumerate(image_paths, start=1):
        _assert_image_bounds(path)
        proc = _run_external_tool(
            [zbar, "--quiet", "--xml", "-Sdisable", "-Sqrcode.enable"],
            path,
            [],
            timeout=10.0,
            env=env,
            text=False,
            executor=executor,
        )
        if proc.returncode not in (0, 4):
            raise RuntimeError(f"zbarimg exited {proc.returncode}.")
        out_raw = proc.stdout or b""
        out_bytes = bytes(out_raw) if isinstance(out_raw, (bytes, bytearray)) else str(out_raw).encode("utf-8")
        codes = [] if proc.returncode == 4 else _parse_zbar_qr_xml(out_bytes)
        items.append({"index": idx, "codes": codes})
    return {"available": True, "images": items}


def extract_text_anchors(input_text: str) -> dict[str, Any]:
    """Deterministically extract structured anchors from messy raw text with O(1) dedup and numeric bounds."""
    hex_colors: list[str] = []
    seen_hex: set[str] = set()
    for m in _HEX_COLOR_RE.finditer(input_text):
        c = m.group(0).upper()
        if c not in seen_hex:
            seen_hex.add(c)
            hex_colors.append(c)
            if len(hex_colors) >= 20:
                break

    amounts: list[dict[str, Any]] = []
    seen_amt: set[tuple[str, int]] = set()
    for m in _CURRENCY_RE.finditer(input_text):
        if _is_abs_cell_row_ref(input_text, m.start(), m.group(0)):
            continue
        sign = -1 if (m.group(1) or m.group(2)) else 1
        digits = m.group(3).replace(",", "")
        if len(digits) > 15:
            continue
        whole = int(digits)
        frac = m.group(4)
        if frac is None:
            cents = sign * (whole * 100)
        elif len(frac) == 1:
            cents = sign * (whole * 100 + int(frac) * 10)
        else:
            cents = sign * (whole * 100 + int(frac))
        key = (m.group(0).strip(), cents)
        if key not in seen_amt:
            seen_amt.add(key)
            amounts.append({"raw": key[0], "cents": cents})
            if len(amounts) >= 20:
                break
        pos_sub = m.end()
        while len(amounts) < 20 and (cm := _CHAINED_SUB_DECIMAL_RE.match(input_text, pos_sub)) is not None:
            if _followed_by_percent(input_text, cm.end()):
                break
            c_digits = cm.group(2).replace(",", "")
            if len(c_digits) <= 15:
                c_cents = -(int(c_digits) * 100 + int(cm.group(3)))
                c_key = (cm.group(0).strip(), c_cents)
                if c_key not in seen_amt:
                    seen_amt.add(c_key)
                    amounts.append({"raw": c_key[0], "cents": c_cents})
            pos_sub = cm.end()
        if len(amounts) >= 20:
            break

    dates: list[str] = []
    seen_dates: set[str] = set()
    for m in _DATE_RE.finditer(input_text):
        d = m.group(0).strip()
        if d not in seen_dates:
            seen_dates.add(d)
            dates.append(d)
            if len(dates) >= 20:
                break

    ranges: list[str] = []
    seen_ranges: set[str] = set()
    for m in _CELL_RANGE_RE.finditer(input_text):
        r = f"{m.group(1)}:{m.group(2)}"
        if r not in seen_ranges:
            seen_ranges.add(r)
            ranges.append(r)
            if len(ranges) >= 20:
                break

    cell_refs: list[str] = []
    seen_refs: set[str] = set()
    for m in _CELL_REF_RE.finditer(input_text):
        ref = m.group(1)
        if ref not in _NON_CELL_PREFIXES and not _CURRENCY_CODE_CELL_RE.match(ref) and ref not in seen_refs:
            seen_refs.add(ref)
            cell_refs.append(ref)
            if len(cell_refs) >= 30:
                break

    invalid_cell_refs: list[str] = []
    seen_inv: set[str] = set()
    for m in _INVALID_CELL_REF_RE.finditer(input_text):
        ref = m.group(1)
        if ref not in _NON_CELL_PREFIXES and not _CURRENCY_CODE_CELL_RE.match(ref) and ref not in seen_inv:
            seen_inv.add(ref)
            invalid_cell_refs.append(ref)
            if len(invalid_cell_refs) >= 10:
                break

    sheet_names: list[str] = []
    seen_sheets: set[str] = set()
    for m in _SHEET_NAME_RE.finditer(input_text):
        s = m.group(1)
        if s not in seen_sheets:
            seen_sheets.add(s)
            sheet_names.append(s)
            if len(sheet_names) >= 10:
                break

    unit_nums: list[dict[str, Any]] = []
    for m in _UNIT_NUM_RE.finditer(input_text):
        if m.group(4) is not None:
            sign_u = "-"
            whole_u = m.group(2).replace(",", "")
            frac_u = m.group(3)
            unit = "%"
        else:
            sign_u = "-" if m.group(5) else ""
            whole_u = m.group(6).replace(",", "")
            frac_u = m.group(7)
            unit = (m.group(8) or m.group(9) or "").lower()
        val_u = f"{sign_u}{whole_u}.{frac_u}" if frac_u is not None else f"{sign_u}{whole_u}"
        unit_nums.append({"value": val_u, "unit": unit})
        if len(unit_nums) >= 20:
            break

    import urllib.parse

    hostnames: list[str] = []
    seen_hosts: set[str] = set()
    for raw_tok in input_text.split():
        tok = raw_tok.strip("()[]{}<>\"'`,;:!?")
        if not tok:
            continue
        low_tok = tok.lower()
        cand_host: str | None = None
        if low_tok.startswith(("http://", "https://")):
            if "\\" in tok:
                continue
            try:
                parsed_u = urllib.parse.urlsplit(tok.rstrip(".,;:!?)]}"))
                cand_host = (parsed_u.hostname or "").rstrip(".").lower()
            except ValueError:
                cand_host = None
        elif "@" not in tok and "/" not in tok:
            cand_host = tok.rstrip(".").lower()
        if cand_host and _HOSTNAME_FULL_RE.fullmatch(cand_host) and cand_host not in seen_hosts:
            seen_hosts.add(cand_host)
            hostnames.append(cand_host)
            if len(hostnames) >= 15:
                break

    return {
        "hex_colors": hex_colors,
        "amounts": amounts,
        "dates": dates,
        "ranges": ranges,
        "cell_refs": cell_refs,
        "invalid_cell_refs": invalid_cell_refs,
        "sheet_names": sheet_names,
        "unit_numbers": unit_nums,
        "hostnames": hostnames,
    }


def _budget_facts_and_prompt(facts: dict[str, Any], custom_context: str = "") -> tuple[dict[str, Any], str]:
    """Produce one budgeted facts dict and its exact prompt block so student and checker see identical facts."""
    ctx_clean = custom_context.strip()
    ctx_section = f"[PREPROCESSED CONTEXT]\n{ctx_clean}" if ctx_clean else ""
    facts_prefix = "[PREPROCESSED FACTS]\n"
    sep = "\n\n" if (facts and ctx_section) else ""
    facts_budget = _MAX_PROMPT_FACTS_CHARS - len(ctx_section) - len(sep) - (len(facts_prefix) if facts else 0)

    budgeted_facts: dict[str, Any] = facts
    sections: list[str] = []
    if facts:
        if facts_budget <= 2:
            raise RuntimeError(
                f"Combined preprocessed prompt block exceeds {_MAX_PROMPT_FACTS_CHARS}-character budget."
            )
        compact = json.dumps(facts, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        if len(compact) > facts_budget:
            trimmed = json.loads(compact, parse_constant=_reject_non_finite)
            ocr = trimmed.get("ocr_tesseract")
            if isinstance(ocr, dict) and isinstance(ocr.get("images"), list):
                for img in ocr["images"]:
                    if isinstance(img, dict) and isinstance(img.get("lines"), list):
                        lines = img["lines"]
                        while len(json.dumps(trimmed, ensure_ascii=False, allow_nan=False, separators=(",", ":"))) > facts_budget and lines:
                            if len(lines) > 2:
                                keep = len(lines) // 4
                                lines = lines[:keep] + lines[-keep:] if keep > 0 else []
                            else:
                                lines = []
                            img["lines"] = lines
                            img["lines_truncated"] = True
            compact = json.dumps(trimmed, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            if len(compact) > facts_budget:
                raise RuntimeError(
                    f"Combined preprocessed prompt block exceeds {_MAX_PROMPT_FACTS_CHARS}-character budget."
                )
            budgeted_facts = trimmed
        sections.append(f"{facts_prefix}{compact}")
    if ctx_section:
        sections.append(ctx_section)
    assembled = "\n\n".join(sections)
    if len(assembled) > _MAX_PROMPT_FACTS_CHARS:
        raise RuntimeError(
            f"Combined preprocessed prompt block exceeds {_MAX_PROMPT_FACTS_CHARS}-character budget ({len(assembled)} chars)."
        )
    return budgeted_facts, assembled


def _format_prompt_block(facts: dict[str, Any], custom_context: str = "") -> str:
    return _budget_facts_and_prompt(facts, custom_context)[1]


def _extract_input_anchors(raw: Any) -> dict[str, Any]:
    """Extract text anchors from plain or structured inputs without fabricating anchors across field boundaries."""
    if isinstance(raw, str):
        return extract_text_anchors(raw)
    leaf_texts: list[str] = []
    stack: list[tuple[Any, int]] = [(raw, 0)]
    while stack:
        cur, depth = stack.pop()
        if depth > 64:
            continue
        if isinstance(cur, str):
            if cur:
                leaf_texts.append(cur)
        elif isinstance(cur, bool):
            continue
        elif isinstance(cur, (int, float)):
            leaf_texts.append(str(cur))
        elif isinstance(cur, dict):
            for k, v in reversed(list(cur.items())):
                stack.append((v, depth + 1))
                if isinstance(k, str) and k:
                    stack.append((k, depth + 1))
        elif isinstance(cur, (list, tuple)):
            for item in reversed(cur):
                stack.append((item, depth + 1))

    caps = {
        "hex_colors": 20,
        "amounts": 20,
        "dates": 20,
        "ranges": 20,
        "cell_refs": 30,
        "invalid_cell_refs": 10,
        "sheet_names": 10,
        "unit_numbers": 20,
        "hostnames": 15,
    }
    merged: dict[str, list[Any]] = {k: [] for k in caps}
    seen: dict[str, set[Any]] = {k: set() for k in caps if k != "unit_numbers"}
    for leaf in leaf_texts:
        part = extract_text_anchors(leaf)
        for key, cap in caps.items():
            if len(merged[key]) >= cap:
                continue
            for item in part[key]:
                if len(merged[key]) >= cap:
                    break
                if key == "unit_numbers":
                    merged[key].append(item)
                elif key == "amounts":
                    akey = (item["raw"], item["cents"])
                    if akey not in seen[key]:
                        seen[key].add(akey)
                        merged[key].append(item)
                else:
                    if item not in seen[key]:
                        seen[key].add(item)
                        merged[key].append(item)
    return merged


_TESSDATA_HASH_SNIPPET = (
    "import hashlib, os\n"
    "from pathlib import Path\n"
    "cands = []\n"
    "ep = os.environ.get('TESSDATA_PREFIX')\n"
    "if ep:\n"
    "    cands += [Path(ep)/'eng.traineddata', Path(ep)/'tessdata'/'eng.traineddata']\n"
    "cands += [Path('/usr/share/tessdata/eng.traineddata'), Path('/usr/share/tesseract-ocr/5/tessdata/eng.traineddata'), "
    "Path('/usr/share/tesseract-ocr/4.00/tessdata/eng.traineddata'), Path('/opt/homebrew/share/tessdata/eng.traineddata'), "
    "Path('/usr/local/share/tessdata/eng.traineddata')]\n"
    "for p in cands:\n"
    "    if p.is_file():\n"
    "        print(hashlib.sha256(p.read_bytes()).hexdigest())\n"
    "        break\n"
)


def preprocessor_tool_provenance(
    preprocessors: tuple[str, ...] | list[str],
    *,
    executor: Any = None,
) -> dict[str, dict[str, Any]]:
    """Capture effective external OCR/QR engine version and trained-data digest (routing through executor when given)."""
    import hashlib
    import tempfile

    def _run_probe(cmd: list[str]) -> str:
        try:
            if executor is not None:
                with tempfile.TemporaryDirectory(prefix="p90-tool-prov-") as td:
                    proc = executor(cmd, Path(td), 5.0)
            else:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=5, env=_clean_env(), check=False)
            out_s = proc.stdout.decode("utf-8", "replace") if isinstance(proc.stdout, (bytes, bytearray)) else (proc.stdout or "")
            err_s = proc.stderr.decode("utf-8", "replace") if isinstance(proc.stderr, (bytes, bytearray)) else (proc.stderr or "")
            combined = (out_s + "\n" + err_s).strip()
            return combined.splitlines()[0].strip() if combined else ""
        except Exception:
            return ""

    out: dict[str, dict[str, Any]] = {}
    if "ocr_tesseract" in preprocessors:
        tbin = "tesseract" if executor is not None else shutil.which("tesseract")
        if tbin:
            ver = _run_probe([tbin, "--version"])
            td_sha: str | None = None
            if executor is not None:
                cand_sha = _run_probe(["python3", "-I", "-c", _TESSDATA_HASH_SNIPPET])
                if len(cand_sha) == 64 and all(c in "0123456789abcdef" for c in cand_sha):
                    td_sha = cand_sha
            else:
                td_candidates: list[Path] = []
                env_prefix = os.environ.get("TESSDATA_PREFIX")
                if env_prefix:
                    p_env = Path(env_prefix)
                    td_candidates.extend([p_env / "eng.traineddata", p_env / "tessdata" / "eng.traineddata"])
                td_candidates.extend([
                    Path("/usr/share/tessdata/eng.traineddata"),
                    Path("/usr/share/tesseract-ocr/5/tessdata/eng.traineddata"),
                    Path("/usr/share/tesseract-ocr/4.00/tessdata/eng.traineddata"),
                    Path("/opt/homebrew/share/tessdata/eng.traineddata"),
                    Path("/usr/local/share/tessdata/eng.traineddata"),
                ])
                for cand in td_candidates:
                    if cand.is_file():
                        td_sha = hashlib.sha256(cand.read_bytes()).hexdigest()
                        break
            if ver:
                out["ocr_tesseract"] = {"version": ver, "eng_traineddata_sha256": td_sha}
    if "qr_decode" in preprocessors:
        zbin = "zbarimg" if executor is not None else shutil.which("zbarimg")
        if zbin:
            ver = _run_probe([zbin, "--version"])
            if ver:
                out["qr_decode"] = {"version": ver}
    return out


def run_case_preprocess(
    spec: SkillSpec,
    case: dict[str, Any],
    *,
    staging_dir: Path | None = None,
    executor: Any = None,
) -> PreprocessResult:
    """Run declared built-in deterministic preprocessors for one case.

    Never reads `expected`, `ground_truth`, or real case IDs.
    """
    if not spec.preprocessors:
        return PreprocessResult()

    t0 = time.perf_counter()
    facts: dict[str, Any] = {}
    enhanced_images: list[Path] = []
    image_paths = _resolve_case_images(spec, case) if case.get("images") else []
    for p in image_paths:
        _assert_image_bounds(p)
    active_images = list(image_paths)
    images_source = "original"
    raw_input = case.get("input", "")

    for name in spec.preprocessors:
        if name not in BUILTIN_PREPROCESSORS:
            raise ValueError(f"{spec.skill_dir.name}: unknown built-in preprocessor {name!r}")
        if name == "image_stats":
            stats = _extract_image_stats(active_images)
            stats["image_source"] = images_source
            facts["image_stats"] = stats
        elif name == "image_enhance":
            enhanced_images = _enhance_images(active_images, staging_dir)
            if enhanced_images:
                active_images = list(enhanced_images)
                images_source = "enhanced"
            facts["image_enhance"] = {"enhanced_count": len(enhanced_images)}
        elif name == "ocr_tesseract":
            facts["ocr_tesseract"] = _extract_ocr_tesseract(active_images, staging_dir, executor=executor)
        elif name == "qr_decode":
            facts["qr_decode"] = _extract_qr_decode(active_images, staging_dir, executor=executor)
        elif name == "text_extract":
            facts["text_extract"] = _extract_input_anchors(raw_input)

    budgeted_facts, prompt_block = _budget_facts_and_prompt(facts)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    return PreprocessResult(
        facts=budgeted_facts,
        prompt_block=prompt_block,
        enhanced_images=tuple(enhanced_images),
        latency_ms=latency_ms,
    )
