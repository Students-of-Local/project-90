"""Online Public Domain / CC0 photo finder (Wikimedia Commons) and photo-backed poster/ASCII engine.

Lives in trusted core `src/p90/` (never inside untrusted skill scripts, which stay offline
and read-only under `p90 scan --strict`). Supports:
  - `fetch_wikimedia_photo(query, out_path)`: fetches Public Domain / CC0 photos ONLY + writes credits.txt
  - `download_user_photo_url(url, out_path)`: downloads a user-supplied direct image URL (any license)
  - `photo_to_colored_ascii_svg_group(...)`: dead-centered, Sobel edge-aware, per-character true-color ASCII art
  - `render_poster_with_photo(spec_doc, photo_path=...)`: compiles compact JSON specs + real photos into
    print-ready SVG posters (`photo_bleed` / `field-monograph`, `photo_matted` / `exhibition-plate`,
    `ascii_tonal` / `botanical-ascii-monograph`).
"""
from __future__ import annotations

import base64
import html
import http.client
import ipaddress
import json
import math
import re
import socket
import ssl
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

USER_AGENT = "Project90/1.0 (https://github.com/Students-of-Local/project-90; local-ai-research)"
_EXACT_PD_TOKENS = frozenset({"cc0", "cc0 1.0", "cc0 1.0 universal", "public domain", "pd", "no known copyright restrictions"})
_PD_CODE_RE = re.compile(r"^(?:cc0(?:-1\.0)?|pd(?:-[a-z0-9-]+)?)$", re.I)
_DISALLOWED_LICENSE_RE = re.compile(
    r"\b(?:cc[\s-]*by|gfdl|copyright(?:ed)?|all\s+rights\s+reserved|fair\s+use|non[- ]?public|non[- ]?pd|not\s+(?:in\s+)?(?:the\s+)?public)\b",
    re.I,
)
_STRIP_HTML_RE = re.compile(r"<[^>]+>")
_MAX_PHOTO_BYTES = 25 * 1024 * 1024
_WIKIMEDIA_ALLOWED_HOSTS = frozenset({"upload.wikimedia.org", "commons.wikimedia.org"})


@dataclass(frozen=True)
class PhotoAttribution:
    title: str
    url: str
    description_url: str
    author: str
    license_name: str
    width: int
    height: int
    local_path: Path
    credits_path: Path


def _clean_meta(raw: Any) -> str:
    if isinstance(raw, dict):
        raw = raw.get("value", "")
    text = html.unescape(_STRIP_HTML_RE.sub("", str(raw or ""))).strip()
    return re.sub(r"\s+", " ", text)


def _is_public_domain(lic_short: str, lic_code: str) -> bool:
    short_norm = re.sub(r"\s+", " ", (lic_short or "").strip().lower())
    code_norm = re.sub(r"\s+", " ", (lic_code or "").strip().lower())
    combined = f"{short_norm} {code_norm}".strip()
    if not combined or _DISALLOWED_LICENSE_RE.search(combined):
        return False
    if short_norm in _EXACT_PD_TOKENS or code_norm in _EXACT_PD_TOKENS:
        return True
    if code_norm and _PD_CODE_RE.fullmatch(code_norm):
        return True
    if short_norm and _PD_CODE_RE.fullmatch(short_norm):
        return True
    return False


def _is_global_public_ip(raw_ip: str) -> bool:
    ip = ipaddress.ip_address(raw_ip)
    candidates = [ip]
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        candidates.append(mapped)
    # Reject NAT64 well-known prefix 64:ff9b::/96 (can encapsulate RFC1918/loopback IPv4)
    if isinstance(ip, ipaddress.IPv6Address) and ip in ipaddress.IPv6Network("64:ff9b::/96"):
        return False
    for cand in candidates:
        if not cand.is_global:
            return False
        if cand.is_private or cand.is_loopback or cand.is_link_local or cand.is_multicast or cand.is_reserved or cand.is_unspecified:
            return False
    return True


def _resolve_public_http_url(url: str, *, allowed_hosts: frozenset[str] | None = None) -> tuple[str, str, str, int]:
    """Validate URL scheme/host/IPs and return (clean_url, host, pinned_ip, port) to prevent DNS rebinding."""
    clean = url.strip()
    parsed = urllib.parse.urlparse(clean)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError(f"Unsupported photo URL: {url!r}")
    host = parsed.hostname.lower().rstrip(".")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    if allowed_hosts is not None and host not in allowed_hosts:
        raise ValueError(f"Refused non-Wikimedia image host {host!r} for URL: {url!r}")
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve photo host {host!r}: {exc}") from exc
    if not infos:
        raise ValueError(f"No addresses returned for photo host {host!r}")
    pinned_ip: str | None = None
    for _fam, _st, _pr, _cn, sockaddr in infos:
        addr = sockaddr[0]
        if not _is_global_public_ip(addr):
            raise ValueError(f"Refused non-public photo host {host!r} ({addr})")
        if pinned_ip is None:
            pinned_ip = addr
    assert pinned_ip is not None
    return clean, host, pinned_ip, port


def _assert_public_http_url(url: str, *, allowed_hosts: frozenset[str] | None = None) -> str:
    return _resolve_public_http_url(url, allowed_hosts=allowed_hosts)[0]


class _PinnedHTTPHandler(urllib.request.HTTPHandler):
    def __init__(self, pinned_ips: dict[tuple[str, int], str]) -> None:
        super().__init__()
        self._pinned_ips = pinned_ips

    def http_open(self, req):
        parsed = urllib.parse.urlparse(req.full_url)
        host = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port or 80
        pinned_ip = self._pinned_ips.get((host, port))
        if not pinned_ip:
            raise ValueError(f"Unpinned HTTP connection refused for {host!r}")

        class _Conn(http.client.HTTPConnection):
            def connect(self_c):
                self_c.sock = socket.create_connection((pinned_ip, port), self_c.timeout, self_c.source_address)

        return self.do_open(_Conn, req)


class _PinnedHTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, pinned_ips: dict[tuple[str, int], str]) -> None:
        super().__init__(context=ssl.create_default_context())
        self._pinned_ips = pinned_ips

    def https_open(self, req):
        parsed = urllib.parse.urlparse(req.full_url)
        host = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port or 443
        pinned_ip = self._pinned_ips.get((host, port))
        if not pinned_ip:
            raise ValueError(f"Unpinned HTTPS connection refused for {host!r}")
        ssl_ctx = self._context

        class _TLSConn(http.client.HTTPSConnection):
            def connect(self_c):
                raw_sock = socket.create_connection((pinned_ip, port), self_c.timeout, self_c.source_address)
                self_c.sock = ssl_ctx.wrap_socket(raw_sock, server_hostname=host)

        return self.do_open(_TLSConn, req)


class _SafePhotoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, pinned_ips: dict[tuple[str, int], str], *, allowed_hosts: frozenset[str] | None = None) -> None:
        self._pinned_ips = pinned_ips
        self._allowed_hosts = allowed_hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        resolved = urllib.parse.urljoin(req.full_url, newurl)
        _clean, rhost, rip, rport = _resolve_public_http_url(resolved, allowed_hosts=self._allowed_hosts)
        self._pinned_ips[(rhost, rport)] = rip
        return super().redirect_request(req, fp, code, msg, headers, resolved)


def _open_pinned_public_url(url: str, *, allowed_hosts: frozenset[str] | None = None, timeout: float = 20.0):
    clean_url, host, pinned_ip, port = _resolve_public_http_url(url, allowed_hosts=allowed_hosts)
    pinned_ips: dict[tuple[str, int], str] = {(host, port): pinned_ip}
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _PinnedHTTPHandler(pinned_ips),
        _PinnedHTTPSHandler(pinned_ips),
        _SafePhotoRedirectHandler(pinned_ips, allowed_hosts=allowed_hosts),
    )
    req = urllib.request.Request(clean_url, headers={"User-Agent": USER_AGENT})
    return clean_url, opener.open(req, timeout=timeout)


def _is_permitted_image_bytes(data: bytes) -> bool:
    return (
        data[:8] == b"\x89PNG\r\n\x1a\n"
        or data[:2] == b"\xff\xd8"
        or (len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP")
    )


def _read_bounded_image(resp: Any, label: str) -> bytes:
    data = resp.read(_MAX_PHOTO_BYTES + 1)
    if len(data) > _MAX_PHOTO_BYTES:
        raise RuntimeError(f"Downloaded photo from {label} exceeds {_MAX_PHOTO_BYTES // (1024 * 1024)} MB limit.")
    if len(data) < 128 or not _is_permitted_image_bytes(data):
        raise RuntimeError(f"Downloaded payload from {label} is not a valid PNG, JPEG, or WEBP image.")
    return data


def download_user_photo_url(url: str, out_path: Path, *, timeout: float = 20.0) -> Path:
    """Download a user-supplied direct image URL (any license the user provides) to out_path."""
    clean_url, resp = _open_pinned_public_url(url, timeout=timeout)
    with resp:
        ctype = str(resp.headers.get("Content-Type") or "").lower()
        if ctype and not (ctype.startswith("image/") or ctype.startswith("application/octet-stream")):
            raise ValueError(f"URL did not return an image Content-Type ({ctype!r}): {url!r}")
        data = _read_bounded_image(resp, repr(clean_url))
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    return out_path


def fetch_wikimedia_photo(
    query: str,
    out_path: Path,
    *,
    min_width: int = 640,
    max_width: int = 1600,
    limit: int = 20,
    timeout: float = 20.0,
) -> PhotoAttribution:
    """Search Wikimedia Commons for a PUBLIC DOMAIN / CC0 photo ONLY, download it, and write credits.txt."""
    if not query or not query.strip():
        raise ValueError("Search query must be non-empty.")
    import time
    words = query.strip().split()
    search_attempts = [query.strip()]
    if len(words) > 2:
        search_attempts.append(" ".join(words[:2]))
    if len(words) > 1:
        search_attempts.append(words[-1])

    chosen: dict[str, Any] | None = None
    for idx_try, q_try in enumerate(search_attempts):
        if idx_try > 0:
            time.sleep(0.5)
        params = urllib.parse.urlencode(
            {
                "action": "query",
                "format": "json",
                "generator": "search",
                "gsrnamespace": "6",
                "gsrsearch": f"{q_try} filetype:bitmap",
                "gsrlimit": str(min(limit, 20)),
                "prop": "imageinfo",
                "iiprop": "url|size|mime|extmetadata",
            }
        )
        api_url = f"https://commons.wikimedia.org/w/api.php?{params}"
        pages: list[dict[str, Any]] = []
        for retry in range(2):
            req = urllib.request.Request(api_url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            pages = list((data.get("query") or {}).get("pages", {}).values())
            if pages:
                break
            time.sleep(0.6)
        pages.sort(key=lambda p: p.get("index", 999))

        for page in pages:
            infos = page.get("imageinfo") or []
            if not infos:
                continue
            info = infos[0]
            mime = str(info.get("mime") or "").lower()
            if mime not in ("image/jpeg", "image/png", "image/webp"):
                continue
            w = int(info.get("width") or 0)
            h = int(info.get("height") or 0)
            if w < min_width or h < min_width // 2:
                continue
            ext = info.get("extmetadata") or {}
            lic_short = _clean_meta(ext.get("LicenseShortName"))
            lic_code = _clean_meta(ext.get("License"))
            if not _is_public_domain(lic_short, lic_code):
                continue
            chosen = {
                "title": str(page.get("title") or ""),
                "url": str(info.get("url") or ""),
                "description_url": str(info.get("descriptionurl") or ""),
                "author": _clean_meta(ext.get("Artist")) or "Unknown",
                "license_name": lic_short or lic_code or "Public domain",
                "width": w,
                "height": h,
            }
            break
        if chosen is not None:
            break

    if chosen is None or not chosen["url"]:
        raise RuntimeError(f"No suitable Public Domain / CC0 Wikimedia Commons photo found for {query!r}.")

    img_url, img_resp = _open_pinned_public_url(chosen["url"], allowed_hosts=_WIKIMEDIA_ALLOWED_HOSTS, timeout=timeout)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with img_resp:
        out_path.write_bytes(_read_bounded_image(img_resp, img_url))
    final_w, final_h = chosen["width"], chosen["height"]
    if max_width and chosen["width"] > max_width:
        try:
            from PIL import Image, ImageOps
        except ImportError:
            Image = None  # type: ignore[assignment]
        if Image is not None:
            with Image.open(out_path) as raw:
                img = ImageOps.exif_transpose(raw)
                w, h = img.size
                if w > max_width:
                    nh = max(1, int(round(h * (max_width / w))))
                    resized = img.resize((max_width, nh), Image.Resampling.LANCZOS)
                    if out_path.suffix.lower() in (".jpg", ".jpeg") and resized.mode not in ("RGB", "L"):
                        resized = resized.convert("RGB")
                    resized.save(out_path)
                    final_w, final_h = max_width, nh

    credits_path = out_path.parent / "credits.txt"
    credit_line = (
        f"File: {out_path.name} | Query: {query.strip()} | Title: {chosen['title']} | "
        f"Author: {chosen['author']} | License: {chosen['license_name']} | Source: {chosen['description_url']}\n"
    )
    existing = credits_path.read_text(encoding="utf-8") if credits_path.is_file() else ""
    dedup_key = chosen["description_url"] or credit_line
    if not existing or dedup_key not in existing:
        credits_path.write_text(existing + credit_line, encoding="utf-8")

    return PhotoAttribution(
        title=chosen["title"],
        url=chosen["url"],
        description_url=chosen["description_url"],
        author=chosen["author"],
        license_name=chosen["license_name"],
        width=final_w,
        height=final_h,
        local_path=out_path,
        credits_path=credits_path,
    )


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;")


def photo_to_colored_ascii_svg_group(
    photo_path: Path,
    *,
    canvas_w: int = 1080,
    top_y: int = 295,
    bottom_y: int = 1225,
    cols: int = 112,
    drop_sky_background: bool = True,
) -> tuple[str, int, int]:
    """Convert a real photograph into a dead-centered, Sobel edge-aware, true-color ASCII SVG <g>.

    Preserves crisp silhouette detail, directional edge strokes (/ \\ | -), and warm archival
    per-character RGB color directly from the photograph.
    """
    import numpy as np
    from PIL import Image, ImageOps

    with Image.open(photo_path) as raw:
        rgb = ImageOps.exif_transpose(raw).convert("RGB")
        # Fit aspect cleanly inside the target box accounting for monospace glyph aspect (~0.56 w/h)
        max_h_px = bottom_y - top_y
        max_w_px = canvas_w - 148
        char_w = max_w_px / cols
        row_h = char_w / 0.58
        max_rows = max(24, int(max_h_px / row_h))

        iw, ih = rgb.size
        target_ratio = (cols * 0.58) / max_rows
        img_ratio = iw / max(ih, 1)
        if img_ratio > target_ratio:
            use_cols = cols
            use_rows = max(18, min(max_rows, int(round((use_cols * 0.58) / img_ratio))))
        else:
            use_rows = max_rows
            use_cols = max(36, min(cols, int(round((use_rows * img_ratio) / 0.58))))

        small = rgb.resize((use_cols, use_rows), Image.Resampling.LANCZOS)
        arr = np.asarray(small, dtype=np.float32)

    # Luminance (Rec. 709) + Sobel edge magnitude & orientation
    luma = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
    pad = np.pad(luma, 1, mode="edge")
    gx = (pad[:-2, 2:] + 2.0 * pad[1:-1, 2:] + pad[2:, 2:]) - (pad[:-2, :-2] + 2.0 * pad[1:-1, :-2] + pad[2:, :-2])
    gy = (pad[2:, :-2] + 2.0 * pad[2:, 1:-1] + pad[2:, 2:]) - (pad[:-2, :-2] + 2.0 * pad[:-2, 1:-1] + pad[:-2, 2:])
    gmag = np.hypot(gx, gy)
    gang = np.degrees(np.arctan2(gy, gx)) % 180.0

    # Border-connected flood-fill foreground isolation (removes connected sky/backdrop/ground clutter)
    mask = np.ones((use_rows, use_cols), dtype=bool)
    if drop_sky_background and use_rows >= 8 and use_cols >= 8:
        from collections import deque

        top_px = arr[: max(2, use_rows // 10), :, :].reshape(-1, 3)
        sky_med = np.median(top_px, axis=0)
        sky_luma = float(0.2126 * sky_med[0] + 0.7152 * sky_med[1] + 0.0722 * sky_med[2])
        bot_px = np.concatenate(
            [
                arr[-2:, : max(3, use_cols // 6), :].reshape(-1, 3),
                arr[-2:, -max(3, use_cols // 6) :, :].reshape(-1, 3),
            ],
            axis=0,
        )
        gnd_med = np.median(bot_px, axis=0)
        bg = np.zeros((use_rows, use_cols), dtype=bool)
        q: deque[tuple[int, int]] = deque()

        def _enq(ry: int, cx: int) -> None:
            if not bg[ry, cx]:
                bg[ry, cx] = True
                q.append((ry, cx))

        for cx in range(use_cols):
            if float(np.linalg.norm(arr[0, cx] - sky_med)) < 60.0:
                _enq(0, cx)
            if float(np.linalg.norm(arr[use_rows - 1, cx] - gnd_med)) < 50.0:
                _enq(use_rows - 1, cx)
        for ry in range(use_rows):
            if float(np.linalg.norm(arr[ry, 0] - sky_med)) < 60.0 or (
                ry > use_rows * 0.68 and float(np.linalg.norm(arr[ry, 0] - gnd_med)) < 52.0
            ):
                _enq(ry, 0)
            if float(np.linalg.norm(arr[ry, use_cols - 1] - sky_med)) < 60.0 or (
                ry > use_rows * 0.68 and float(np.linalg.norm(arr[ry, use_cols - 1] - gnd_med)) < 52.0
            ):
                _enq(ry, use_cols - 1)

        while q:
            ry, cx = q.popleft()
            cur = arr[ry, cx]
            for ny, nx in ((ry - 1, cx), (ry + 1, cx), (ry, cx - 1), (ry, cx + 1)):
                if 0 <= ny < use_rows and 0 <= nx < use_cols and not bg[ny, nx]:
                    px = arr[ny, nx]
                    d_cur = float(np.linalg.norm(px - cur))
                    d_sky = float(np.linalg.norm(px - sky_med))
                    d_gnd = float(np.linalg.norm(px - gnd_med))
                    sky_ok = d_sky < 56.0 and (gmag[ny, nx] < 65.0 or (sky_luma > 135.0 and luma[ny, nx] > sky_luma - 35.0))
                    gnd_ok = ny > use_rows * 0.72 and d_gnd < 52.0 and gmag[ny, nx] < 72.0
                    smooth_ok = d_cur < 20.0 and gmag[ny, nx] < 45.0 and (d_sky < 82.0 or (ny > use_rows * 0.70 and d_gnd < 78.0))
                    if sky_ok or gnd_ok or smooth_ok:
                        bg[ny, nx] = True
                        q.append((ny, nx))
        mask = ~bg

    if not mask.any():
        mask[:, :] = True
    # Crop tightly around the visible subject bounding box so the subject is ALWAYS dead-centered!
    ys_vis, xs_vis = np.where(mask)
    r0, r1 = int(ys_vis.min()), int(ys_vis.max()) + 1
    c0, c1 = int(xs_vis.min()), int(xs_vis.max()) + 1
    arr = arr[r0:r1, c0:c1]
    luma = luma[r0:r1, c0:c1]
    gmag = gmag[r0:r1, c0:c1]
    gang = gang[r0:r1, c0:c1]
    mask = mask[r0:r1, c0:c1]
    use_rows, use_cols = mask.shape

    # Normalize subject luminance to full tonal range for punchy archival contrast
    subj_luma = luma[mask]
    if subj_luma.size >= 16:
        p5, p95 = float(np.percentile(subj_luma, 5)), float(np.percentile(subj_luma, 96))
        span = max(p95 - p5, 25.0)
    else:
        p5, span = 0.0, 255.0

    ramp = " .:-=+*#%@&"
    # Dead-center the cropped subject block horizontally and vertically inside [top_y, bottom_y]
    char_w = min(max_w_px / max(use_cols, 1), (max_h_px / max(use_rows, 1)) * 0.58)
    row_h = char_w / 0.58
    font_size = round(char_w / 0.60, 2)
    block_w = use_cols * char_w
    block_h = use_rows * row_h
    x0 = (canvas_w - block_w) * 0.5
    y0 = top_y + (max_h_px - block_h) * 0.5 + font_size

    parts = [
        f'<g id="ascii-art-field" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,ui-monospace,Menlo,monospace" '
        f'font-size="{font_size}" xml:space="preserve">'
    ]
    for r in range(use_rows):
        # Group adjacent characters sharing quantized archival RGB color into <tspan> runs
        runs: list[tuple[str, str]] = []
        cur_col = ""
        cur_chars: list[str] = []
        any_visible = False
        for c in range(use_cols):
            if not mask[r, c]:
                ch = " "
                col = cur_col or "#4A5248"
            else:
                any_visible = True
                # Invert slightly on bright-sky dark-subject silhouettes so dense dark foliage/trunk uses rich glyphs
                norm_l = max(0.0, min(1.0, (float(luma[r, c]) - p5) / span))
                dens = 1.0 - norm_l * 0.78 if drop_sky_background else norm_l
                mag = float(gmag[r, c])
                if mag > 95.0 and dens > 0.25:
                    ang = float(gang[r, c])
                    if ang < 22.5 or ang >= 157.5:
                        ch = "|"
                    elif 67.5 <= ang < 112.5:
                        ch = "=" if dens > 0.6 else "-"
                    elif 22.5 <= ang < 67.5:
                        ch = "\\"
                    else:
                        ch = "/"
                else:
                    idx = min(len(ramp) - 1, max(1, int(dens * (len(ramp) - 1))))
                    ch = ramp[idx]

                # Archival color grading: keep real photo hue, lift dark shadows for crisp legibility on obsidian, quantize to 16-step grid
                pr, pg, pb = float(arr[r, c, 0]), float(arr[r, c, 1]), float(arr[r, c, 2])
                gray = 0.2126 * pr + 0.7152 * pg + 0.0722 * pb
                # Subtle gallery desaturation (0.72) + shadow floor lift (+52) so ink glows subtly on #0E0F0D
                sr = 0.72 * pr + 0.28 * gray
                sg = 0.72 * pg + 0.28 * gray
                sb = 0.72 * pb + 0.28 * gray
                lift = 52.0 + 0.68 * max(sr, sg, sb)
                scale = lift / max(sr, sg, sb, 1.0)
                qr = min(238, max(48, int(round((sr * scale) / 16.0) * 16)))
                qg = min(234, max(48, int(round((sg * scale) / 16.0) * 16)))
                qb = min(224, max(44, int(round((sb * scale) / 16.0) * 16)))
                col = f"#{qr:02X}{qg:02X}{qb:02X}"

            if col != cur_col and cur_chars:
                runs.append((cur_col, "".join(cur_chars)))
                cur_chars = [ch]
                cur_col = col
            else:
                cur_col = col
                cur_chars.append(ch)
        if cur_chars:
            runs.append((cur_col, "".join(cur_chars)))
        if any_visible:
            spans = "".join(f'<tspan fill="{col}">{_esc(txt)}</tspan>' for col, txt in runs)
            parts.append(f'<text x="{x0:.1f}" y="{y0 + r * row_h:.1f}">{spans}</text>')
    parts.append("</g>")
    return "\n".join(parts), use_cols, use_rows


def _photo_data_uri(photo_path: Path, max_side: int = 1400) -> str:
    import io
    from PIL import Image, ImageOps

    with Image.open(photo_path) as raw:
        rgb = ImageOps.exif_transpose(raw).convert("RGB")
        w, h = rgb.size
        if max(w, h) > max_side:
            scale = max_side / max(w, h)
            rgb = rgb.resize((max(1, int(round(w * scale))), max(1, int(round(h * scale)))), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=88)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def _standalone_photo_poster_svg(spec_doc: dict[str, Any], photo_path: Path | None) -> str:
    """Self-contained SVG poster renderer for `photo_bleed`, `photo_matted`, and `ascii_tonal` layouts."""
    fields = spec_doc.get("fields") if isinstance(spec_doc.get("fields"), dict) else spec_doc
    art_style = str(fields.get("art_style") or spec_doc.get("workflow") or "photo_matted").strip()
    title = _esc(str(fields.get("title") or spec_doc.get("title") or "UNTITLED").strip())
    subtitle = _esc(str(fields.get("subtitle") or "").strip())
    kicker = _esc(str(fields.get("kicker") or "").strip().upper())
    meta_right = _esc(str(fields.get("meta_right") or "").strip())
    footer_left = _esc(str(fields.get("footer_left") or "").strip().upper())
    footer_center = _esc(str(fields.get("footer_center") or "").strip().upper())
    footer_right = _esc(str(fields.get("footer_right") or "").strip().upper())

    has_footer = bool(footer_left or footer_center or footer_right)
    footer_light = (
        '<line x1="72" y1="1256" x2="1008" y2="1256" stroke="#FAF7F0" stroke-opacity="0.28" stroke-width="1"/>'
        f'<text x="72" y="1294" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,monospace" font-size="13.5" letter-spacing="2.6" fill="#DCD6C8">{footer_left}</text>'
        f'<text x="540" y="1294" text-anchor="middle" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,monospace" font-size="13.5" letter-spacing="2.6" fill="#DCD6C8">{footer_center}</text>'
        f'<text x="1008" y="1294" text-anchor="end" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,monospace" font-size="13.5" letter-spacing="2.6" fill="#DCD6C8">{footer_right}</text>'
        if has_footer
        else ""
    )
    footer_dark = (
        '<line x1="72" y1="1256" x2="1008" y2="1256" stroke="#F2EDE1" stroke-opacity="0.22" stroke-width="1"/>'
        f'<text x="72" y="1294" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,monospace" font-size="13.5" letter-spacing="2.6" fill="#9E9B90">{footer_left}</text>'
        f'<text x="540" y="1294" text-anchor="middle" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,monospace" font-size="13.5" letter-spacing="2.6" fill="#9E9B90">{footer_center}</text>'
        f'<text x="1008" y="1294" text-anchor="end" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,monospace" font-size="13.5" letter-spacing="2.6" fill="#9E9B90">{footer_right}</text>'
        if has_footer
        else ""
    )
    footer_paper = (
        '<line x1="86" y1="1256" x2="994" y2="1256" stroke="#1E1D1A" stroke-opacity="0.2" stroke-width="1"/>'
        f'<text x="86" y="1294" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,monospace" font-size="13.5" letter-spacing="2.6" fill="#6B655B">{footer_left}</text>'
        f'<text x="540" y="1294" text-anchor="middle" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,monospace" font-size="13.5" letter-spacing="2.6" fill="#6B655B">{footer_center}</text>'
        f'<text x="994" y="1294" text-anchor="end" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,monospace" font-size="13.5" letter-spacing="2.6" fill="#6B655B">{footer_right}</text>'
        if has_footer
        else ""
    )

    if art_style in ("field-monograph", "photo_bleed"):
        uri = _photo_data_uri(photo_path) if photo_path else ""
        img_el = f'<image href="{uri}" x="0" y="0" width="1080" height="1350" preserveAspectRatio="xMidYMid slice"/>' if uri else '<rect width="1080" height="1350" fill="#181A17"/>'
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1350" width="1080" height="1350">'
            '<defs>'
            '<linearGradient id="topScrim" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#0A0B0A" stop-opacity="0.72"/><stop offset="100%" stop-color="#0A0B0A" stop-opacity="0"/></linearGradient>'
            '<linearGradient id="botScrim" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#0A0B0A" stop-opacity="0"/><stop offset="55%" stop-color="#0A0B0A" stop-opacity="0.68"/><stop offset="100%" stop-color="#0A0B0A" stop-opacity="0.92"/></linearGradient>'
            '</defs>'
            f'<g id="plate-art">{img_el}</g>'
            '<rect x="0" y="0" width="1080" height="240" fill="url(#topScrim)"/>'
            '<rect x="0" y="760" width="1080" height="590" fill="url(#botScrim)"/>'
            f'<text x="72" y="92" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,monospace" font-size="15" letter-spacing="3.4" fill="#E8E4D8">{kicker}</text>'
            f'<text x="1008" y="92" text-anchor="end" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,monospace" font-size="15" letter-spacing="2.5" fill="#E8E4D8">{meta_right}</text>'
            '<rect x="72" y="998" width="96" height="4" fill="#C9A255"/>'
            f'<text x="72" y="1095" font-family="Noto Serif Display,Liberation Serif,Georgia,serif" font-size="88" font-weight="700" fill="#FAF7F0">{title}</text>'
            f'<text x="72" y="1148" font-family="Noto Serif,Liberation Serif,Georgia,serif" font-style="italic" font-size="30" fill="#DCD6C8">{subtitle}</text>'
            f'{footer_light}'
            '</svg>'
        )

    if art_style in ("botanical-ascii-monograph", "ascii_tonal"):
        ascii_group = photo_to_colored_ascii_svg_group(photo_path)[0] if photo_path else '<g id="ascii-art-field"></g>'
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1350" width="1080" height="1350">'
            '<rect width="1080" height="1350" fill="#0E0F0D"/>'
            f'<text x="72" y="88" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,monospace" font-size="14" letter-spacing="3.4" fill="#9E9B90">{kicker}</text>'
            f'<text x="1008" y="88" text-anchor="end" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,monospace" font-size="14" letter-spacing="2.5" fill="#9E9B90">{meta_right}</text>'
            f'<text x="72" y="186" font-family="Noto Serif Display,Liberation Serif,Georgia,serif" font-size="96" font-weight="700" letter-spacing="5" fill="#F2EDE1">{title}</text>'
            f'<text x="72" y="236" font-family="Noto Serif,Liberation Serif,Georgia,serif" font-style="italic" font-size="31" fill="#B5B0A2">{subtitle}</text>'
            f'{ascii_group}'
            f'{footer_dark}'
            '</svg>'
        )

    # Default: warm cotton archival exhibition plate (matted photo)
    uri = _photo_data_uri(photo_path) if photo_path else ""
    img_el = f'<image href="{uri}" x="86" y="186" width="908" height="768" preserveAspectRatio="xMidYMid slice"/>' if uri else '<rect x="86" y="186" width="908" height="768" fill="#E3DDD0"/>'
    top_rule = '<line x1="86" y1="142" x2="994" y2="142" stroke="#1E1D1A" stroke-opacity="0.2" stroke-width="1"/>' if (kicker or meta_right) else ""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1350" width="1080" height="1350">'
        '<rect width="1080" height="1350" fill="#F4F0E6"/>'
        f'<text x="86" y="112" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,monospace" font-size="14" letter-spacing="3.4" fill="#6B655B">{kicker}</text>'
        f'<text x="994" y="112" text-anchor="end" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,monospace" font-size="14" letter-spacing="2.5" fill="#6B655B">{meta_right}</text>'
        f'{top_rule}'
        f'<g id="plate-art">{img_el}</g>'
        '<rect x="86" y="1028" width="8" height="148" fill="#C45335"/>'
        f'<text x="122" y="1104" font-family="Aptos Display,Karla,Noto Sans,sans-serif" font-size="70" font-weight="700" fill="#181715">{title}</text>'
        f'<text x="122" y="1156" font-family="Noto Serif,Liberation Serif,Georgia,serif" font-style="italic" font-size="28" fill="#59544C">{subtitle}</text>'
        f'{footer_paper}'
        '</svg>'
    )


def render_portrait_ascii_svg(
    photo_path: Path,
    *,
    title: str,
    subtitle: str = "",
    accent_hex: str = "#C84B31",
    cols: int = 172,
    width: int = 1080,
    height: int = 1440,
) -> str:
    """High-resolution perceptual-ramp Portrait/Subject ASCII poster (works on people & objects, zero Sobel slash noise)."""
    import numpy as np
    from PIL import Image, ImageEnhance, ImageOps

    ramp = "  .`',:;!~+-=?*#%&@"
    with Image.open(photo_path) as raw:
        rgb = ImageOps.exif_transpose(raw).convert("RGB")
        rgb = ImageEnhance.Contrast(rgb).enhance(1.18)
        iw, ih = rgb.size
        target_rows = int(round((cols * 0.56) * (height / width)))
        target_aspect = width / height
        src_aspect = iw / max(ih, 1)
        if src_aspect > target_aspect:
            nw = int(round(ih * target_aspect))
            left = (iw - nw) // 2
            rgb = rgb.crop((left, 0, left + nw, ih))
        else:
            nh = int(round(iw / target_aspect))
            top = int(round((ih - nh) * 0.18))
            rgb = rgb.crop((0, top, iw, top + nh))
        arr = np.asarray(rgb.resize((cols, target_rows), Image.Resampling.LANCZOS), dtype=np.float32)

    luma = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
    p2, p98 = float(np.percentile(luma, 3)), float(np.percentile(luma, 98))
    norm = np.power(np.clip((luma - p2) / max(p98 - p2, 20.0), 0.0, 1.0), 1.18)

    yy, xx = np.mgrid[0:target_rows, 0:cols]
    ny = yy / max(target_rows - 1, 1)
    nx = xx / max(cols - 1, 1)
    rad = np.sqrt(((nx - 0.52) / 0.56) ** 2 + ((ny - 0.40) / 0.54) ** 2)
    vig = np.clip(1.0 - np.power(np.clip(rad - 0.45, 0.0, 1.5) / 0.72, 1.7), 0.0, 1.0)
    bl_mask = np.clip(1.0 - np.exp(-(((nx - 0.05) / 0.58) ** 2 + ((ny - 0.96) / 0.26) ** 2) * 2.2), 0.10, 1.0)
    lit = norm * vig * bl_mask

    char_w = width / cols
    row_h = height / target_rows
    font_sz = round(char_w / 0.59, 2)
    n_ramp = len(ramp)

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        f'<rect width="{width}" height="{height}" fill="#090A09"/>',
        f'<g id="ascii-art-field" font-family="iA Writer Mono S,JetBrainsMono Nerd Font,monospace" font-size="{font_sz}" xml:space="preserve">',
    ]
    for r in range(target_rows):
        runs: list[tuple[str, str]] = []
        cur_col = ""
        buf: list[str] = []
        for c in range(cols):
            v = float(lit[r, c])
            ch = ramp[min(n_ramp - 1, max(0, int(v * (n_ramp - 1) + 0.5)))]
            if ch == " ":
                col = cur_col or "#090A09"
            else:
                lum_i = int(round(52 + v * 194))
                qr = min(246, int(round(lum_i * 1.02 / 12)) * 12)
                qg = min(240, int(round(lum_i * 0.98 / 12)) * 12)
                qb = min(226, int(round(lum_i * 0.90 / 12)) * 12)
                col = f"#{qr:02X}{qg:02X}{qb:02X}"
            if col != cur_col and buf:
                runs.append((cur_col, "".join(buf)))
                buf = [ch]
                cur_col = col
            else:
                cur_col = col
                buf.append(ch)
        if buf:
            runs.append((cur_col, "".join(buf)))
        if any(ch != " " for _, t in runs for ch in t):
            y_pos = round((r + 0.85) * row_h, 2)
            spans = "".join(f'<tspan fill="{col}">{_esc(txt)}</tspan>' for col, txt in runs)
            svg.append(f'<text x="0" y="{y_pos}">{spans}</text>')
    svg.append("</g>")
    svg.append(
        '<defs><linearGradient id="scrim" x1="0" y1="1" x2="0" y2="0">'
        '<stop offset="0%" stop-color="#090A09" stop-opacity="0.92"/>'
        '<stop offset="55%" stop-color="#090A09" stop-opacity="0.45"/>'
        '<stop offset="100%" stop-color="#090A09" stop-opacity="0"/></linearGradient></defs>'
    )
    svg.append(f'<rect x="0" y="{height - 390}" width="{width}" height="390" fill="url(#scrim)"/>')
    svg.append(f'<rect x="64" y="{height - 252}" width="68" height="4" fill="{_esc(accent_hex)}"/>')
    title_sz = max(56, min(112, int(round(920 / max(len(title.strip()), 1) * 1.35))))
    svg.append(
        f'<text x="64" y="{height - 134}" font-family="Noto Serif Display,Georgia,serif" '
        f'font-size="{title_sz}" font-weight="700" letter-spacing="-2" fill="#F5F0E6">{_esc(title.strip())}</text>'
    )
    if subtitle.strip():
        svg.append(
            f'<text x="68" y="{height - 76}" font-family="Karla,Noto Sans,sans-serif" '
            f'font-size="24" letter-spacing="1.0" fill="#BDB6A7">{_esc(subtitle.strip())}</text>'
        )
    svg.append("</svg>")
    return "\n".join(svg)


def render_ascii_gif(
    photo_path: Path,
    out_gif: Path,
    *,
    title: str,
    width: int = 540,
    height: int = 720,
    cols: int = 104,
    frames_count: int = 16,
    duration_ms: int = 95,
) -> Path:
    """Render a smooth looping studio-spotlight animated ASCII portrait/subject GIF."""
    import shutil
    import subprocess
    import numpy as np
    from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

    ramp = "  .`',:;!~+-=?*#%&@"
    with Image.open(photo_path) as raw:
        rgb = ImageOps.exif_transpose(raw).convert("RGB")
        rgb = ImageEnhance.Contrast(rgb).enhance(1.22)
        iw, ih = rgb.size
        t_asp = width / height
        if iw / max(ih, 1) > t_asp:
            nw = int(round(ih * t_asp))
            rgb = rgb.crop(((iw - nw) // 2, 0, (iw + nw) // 2, ih))
        else:
            nh = int(round(iw / t_asp))
            top = int(round((ih - nh) * 0.18))
            rgb = rgb.crop((0, top, iw, top + nh))
        rows = int(round((cols * 0.56) * (height / width)))
        arr = np.asarray(rgb.resize((cols, rows), Image.Resampling.LANCZOS), dtype=np.float32)

    luma = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
    p2, p98 = float(np.percentile(luma, 3)), float(np.percentile(luma, 98))
    norm = np.power(np.clip((luma - p2) / max(p98 - p2, 20.0), 0.0, 1.0), 1.18)

    def _find_font(family: str, size: int) -> Any:
        if shutil.which("fc-match"):
            proc = subprocess.run(["fc-match", "-f", "%{file}", family], capture_output=True, text=True, check=False)
            p = proc.stdout.strip()
            if p and Path(p).is_file():
                return ImageFont.truetype(p, size)
        return ImageFont.load_default()

    font_mono = _find_font("iA Writer Mono S", 8)
    font_title = _find_font("Noto Serif Display:bold", 50)
    cw, rh = width / cols, height / rows
    yy, xx = np.mgrid[0:rows, 0:cols]
    ny, nx = yy / max(rows - 1, 1), xx / max(cols - 1, 1)
    rad = np.sqrt(((nx - 0.52) / 0.56) ** 2 + ((ny - 0.40) / 0.54) ** 2)
    vig = np.clip(1.0 - np.power(np.clip(rad - 0.45, 0.0, 1.5) / 0.72, 1.7), 0.0, 1.0)
    bl_mask = np.clip(1.0 - np.exp(-(((nx - 0.05) / 0.58) ** 2 + ((ny - 0.96) / 0.26) ** 2) * 2.2), 0.08, 1.0)

    frames = []
    for fi in range(max(4, frames_count)):
        phase = fi / max(4, frames_count)
        beam_x = 0.18 + 0.64 * (0.5 - 0.5 * math.cos(2 * math.pi * phase))
        beam = 0.58 + 0.52 * np.exp(-((nx - beam_x) / 0.34) ** 2)
        lit = np.clip(norm * vig * bl_mask * beam, 0.0, 1.0)
        img = Image.new("RGB", (width, height), (9, 10, 9))
        draw = ImageDraw.Draw(img)
        for r in range(rows):
            y_px = int(r * rh)
            for c in range(cols):
                v = float(lit[r, c])
                ch = ramp[min(len(ramp) - 1, max(0, int(v * (len(ramp) - 1) + 0.5)))]
                if ch != " ":
                    li = int(52 + v * 195)
                    draw.text(
                        (int(c * cw), y_px),
                        ch,
                        fill=(min(248, int(li * 1.02)), min(242, int(li * 0.98)), min(228, int(li * 0.90))),
                        font=font_mono,
                    )
        draw.rectangle([32, height - 102, 68, height - 99], fill=(200, 75, 49))
        draw.text((32, height - 90), title.strip(), fill=(245, 240, 230), font=font_title)
        frames.append(img.convert("P", palette=Image.Palette.ADAPTIVE, colors=64))

    out_gif = Path(out_gif)
    out_gif.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(out_gif, save_all=True, append_images=frames[1:], duration=duration_ms, loop=0, optimize=True)
    return out_gif


def render_poster_with_photo(spec_doc: dict[str, Any], *, photo_path: Path | None = None) -> str:
    """Render an editorial poster SVG, optionally compositing a real photograph or photo-derived ASCII."""
    return _standalone_photo_poster_svg(spec_doc, photo_path)
