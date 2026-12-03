"""Reference answer for family s1136: file conversion plan for print or web."""
from __future__ import annotations

RASTER = {"psd", "tiff", "jpg", "png", "bmp"}
PRINT_FMT = {"indd": "pdf", "ai": "pdf", "docx": "pdf"}
WEB_FMT = {
    "indd": "pdf",
    "docx": "pdf",
    "ai": "svg",
    "psd": "jpg",
    "tiff": "jpg",
    "jpg": "jpg",
    "png": "png",
    "bmp": "png",
}


def answer(facts):
    out = []
    for f in facts["files"]:
        src = f["source_format"]
        ppi = f["ppi"]
        if f["destination"] == "print":
            fmt = PRINT_FMT.get(src, "tiff")
            target_ppi = 300
            target_color = "CMYK"
            step_name = "to_cmyk"
            status = "low_res" if (src in RASTER and ppi < 300) else "ok"
        else:
            fmt = WEB_FMT[src]
            target_ppi = 72
            target_color = "RGB"
            step_name = "to_rgb"
            status = "resample_down" if (src in RASTER and ppi > 72) else "ok"
        step = "keep" if f["color_mode"] == target_color else step_name
        out.append(
            {
                "file_name": f["file_name"],
                "target_format": fmt,
                "resolution_ppi": target_ppi,
                "color_step": step,
                "status": status,
            }
        )
    return {"files": out}
