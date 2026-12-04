"""Answer key for s1136: file conversion job ticket."""
from __future__ import annotations

RASTER = {"psd", "tif", "jpg", "png"}

PRINT_FORMAT = {
    "indd": "pdf_x1a", "docx": "pdf_x1a", "ai": "pdf_x1a", "svg": "pdf_x1a",
    "psd": "tiff", "tif": "tiff", "jpg": "tiff", "png": "tiff",
}
WEB_FORMAT = {
    "indd": "pdf_web", "docx": "pdf_web",
    "psd": "jpg", "tif": "jpg", "jpg": "jpg",
    "png": "png",
    "ai": "svg", "svg": "svg",
}


def answer(facts):
    dest = facts["destination"]
    out_files = []
    hold = False
    for f in facts["files"]:
        fmt = f["source_format"]
        mode = f["color_mode"]
        ppi = f["resolution_ppi"]
        if dest == "print":
            target = PRINT_FORMAT[fmt]
            color = "convert_to_cmyk" if mode == "rgb" else "keep_mode"
            if fmt in RASTER:
                res = "flag_low_res" if ppi < 300 else "ok"
            else:
                res = "not_applicable"
        else:
            target = WEB_FORMAT[fmt]
            color = "convert_to_rgb" if mode == "cmyk" else "keep_mode"
            if fmt in RASTER:
                res = "downsample_to_72" if ppi > 72 else "ok"
            else:
                res = "not_applicable"
        if res == "flag_low_res":
            hold = True
        out_files.append({
            "file_name": f["file_name"],
            "target_format": target,
            "color_action": color,
            "resolution_action": res,
        })
    return {
        "job_name": facts["job_name"],
        "files": out_files,
        "job_status": "hold_for_new_art" if hold else "ready",
    }
