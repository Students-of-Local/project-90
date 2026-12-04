"""Reference answer for family s1136: file conversion plan for print or web."""
from __future__ import annotations

TABLE = {
    ("print", "page_layout"): ("pdf_x1a", "cmyk", "ppi_300"),
    ("print", "photo"): ("tiff", "cmyk", "ppi_300"),
    ("print", "raster_graphic"): ("tiff", "cmyk", "ppi_300"),
    ("print", "vector_logo"): ("eps", "cmyk", "vector"),
    ("web", "page_layout"): ("pdf_web", "rgb", "ppi_72"),
    ("web", "photo"): ("jpeg", "rgb", "ppi_72"),
    ("web", "raster_graphic"): ("png", "rgb", "ppi_72"),
    ("web", "vector_logo"): ("svg", "rgb", "vector"),
}

# target format -> source format that already is that format
SAME = {"tiff": "tif", "jpeg": "jpg", "png": "png", "svg": "svg", "eps": "eps"}

TOOL = {
    "indd": "indesign",
    "docx": "word",
    "psd": "photoshop",
    "tif": "photoshop",
    "jpg": "photoshop",
    "png": "photoshop",
    "ai": "illustrator",
    "svg": "illustrator",
    "eps": "illustrator",
    "pdf": "acrobat",
}


def answer(facts):
    out_files = []
    converts = 0
    for f in facts["files"]:
        target, color, res = TABLE[(f["destination"], f["content_type"])]
        keep = SAME.get(target) == f["source_format"] and f["source_color"] == color
        if keep:
            action = "keep"
            tool = "none"
        else:
            action = "convert"
            tool = TOOL[f["source_format"]]
            converts += 1
        out_files.append(
            {
                "name": f["name"],
                "action": action,
                "tool": tool,
                "target_format": target,
                "color_mode": color,
                "resolution": res,
            }
        )
    return {
        "job_number": facts["job_number"],
        "files": out_files,
        "conversions_needed": converts,
    }
