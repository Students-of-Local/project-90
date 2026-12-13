#!/usr/bin/env python3
"""Export one editorial-chart-spec card to both an editorial SVG and a crisp 2x DPI PNG.

The SVG comes from the skill's own deterministic renderer, so the PNG and the SVG always
show the same chart. The PNG is drawn from the same scene graph with matplotlib (never a
screenshot, never a second layout): bars, lines, points, heatmap cells, gridlines, ticks,
direct series labels and the source footnote all keep the chart's geometry.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
RENDER_PATH = REPO / "skills" / "editorial-chart-spec" / "scripts" / "render.py"
PX_TO_PT = 0.72
DEFAULT_DPI = 200


def load_renderer():
    spec = importlib.util.spec_from_file_location("editorial_chart_render", RENDER_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _font(size_px: float) -> float:
    return float(size_px) * PX_TO_PT


def _draw_text(ax, block: dict) -> None:
    anchor = block.get("anchor", "start")
    horizontal = {"start": "left", "middle": "center", "end": "right"}[anchor]
    rotation = 90 if block.get("rotate") == -90 else 0
    for index, line in enumerate(block["lines"]):
        y = block["y"] + index * block.get("line_height", block["size"] + 6)
        ax.text(
            block["x"],
            y,
            line,
            fontsize=_font(block["size"]),
            color=block["fill"],
            ha=horizontal,
            va="baseline",
            rotation=rotation,
            fontweight="semibold" if block.get("weight") != "400" else "normal",
            family="DejaVu Sans",
            zorder=6,
        )


def draw_scene(scene: dict, dpi: int = DEFAULT_DPI):
    width = scene["width"]
    height = scene["height"]
    fig = plt.figure(
        figsize=(width / 100.0, height / 100.0), dpi=dpi, facecolor="#FFFFFF"
    )
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, width)
    ax.set_ylim(height, 0)
    ax.set_axis_off()

    plot = scene["plot"]
    for tick_y in scene["grid"]:
        ax.plot(
            [plot["x0"], plot["x1"]],
            [tick_y, tick_y],
            color="#E7E0D4",
            linewidth=1.0 * PX_TO_PT,
            solid_capstyle="butt",
            zorder=1,
        )
    ax.plot(
        [plot["x0"], plot["x1"]],
        [scene["baseline_y"], scene["baseline_y"]],
        color="#4A443B",
        linewidth=1.2 * PX_TO_PT,
        solid_capstyle="butt",
        zorder=2,
    )
    for connector in scene["connectors"]:
        ax.plot(
            [connector["x1"], connector["x2"]],
            [connector["y"], connector["y"]],
            color="#8A8375",
            linewidth=1.0 * PX_TO_PT,
            linestyle=(0, (3, 3)),
            zorder=2,
        )

    for mark in scene["marks"]:
        if mark["kind"] == "rect":
            ax.add_patch(
                Rectangle(
                    (mark["x"], mark["y"]),
                    mark["w"],
                    mark["h"],
                    facecolor=mark["fill"],
                    edgecolor="none",
                    zorder=3,
                )
            )
        elif mark["kind"] == "path":
            points: list[tuple[float, float]] = []
            tokens = mark["d"].replace("M", " L").replace("Z", "").split("L")
            for token in tokens:
                token = token.strip()
                if not token:
                    continue
                xy = token.split(",")
                if len(xy) != 2:
                    continue
                points.append((float(xy[0]), float(xy[1])))
            if not points:
                continue
            xs = [point[0] for point in points]
            ys = [point[1] for point in points]
            if mark["fill"] != "none":
                ax.fill(
                    xs,
                    ys,
                    color=mark["fill"],
                    alpha=mark.get("opacity", 1.0),
                    linewidth=0,
                    zorder=3,
                )
            if mark["stroke"] != "none":
                ax.plot(
                    xs,
                    ys,
                    color=mark["stroke"],
                    linewidth=mark["width"] * PX_TO_PT,
                    solid_capstyle="round",
                    solid_joinstyle="round",
                    zorder=4,
                )
        elif mark["kind"] == "point":
            ax.plot(
                [mark["x"]],
                [mark["y"]],
                marker="o",
                markersize=mark["r"] * 2 * PX_TO_PT,
                markerfacecolor=mark["fill"],
                markeredgecolor="none",
                zorder=4,
            )

    for tick in scene["y_ticks"]:
        ax.text(
            plot["x0"] - 12,
            tick["y"] + 4,
            tick["label"],
            fontsize=_font(11),
            color="#6E675C",
            ha="right",
            va="baseline",
            family="DejaVu Sans",
            zorder=5,
        )
    for tick in scene["x_ticks"]:
        ax.text(
            tick["x"],
            plot["y1"] + 18,
            tick["label"],
            fontsize=_font(11),
            color="#6E675C",
            ha="center",
            va="baseline",
            family="DejaVu Sans",
            zorder=5,
        )
    for block in scene["texts"]:
        _draw_text(ax, block)
    return fig


def export_chart(
    card: dict, svg_path: Path, png_path: Path, dpi: int = DEFAULT_DPI
) -> dict:
    """Render `card` to `svg_path` and a 2x `dpi` PNG at `png_path`. Returns a small report."""
    renderer = load_renderer()
    normalised, fixes = renderer.validate_card(card)
    if normalised is None:
        raise ValueError("invalid chart card: " + " | ".join(fixes))
    svg = renderer.render_svg(normalised)
    svg_path = Path(svg_path)
    png_path = Path(png_path)
    svg_path.parent.mkdir(parents=True, exist_ok=True)
    png_path.parent.mkdir(parents=True, exist_ok=True)
    svg_path.write_text(svg + "\n", encoding="utf-8")
    scene = renderer.build_scene(normalised)
    fig = draw_scene(scene, dpi=dpi)
    fig.savefig(png_path, dpi=dpi, facecolor="#FFFFFF")
    plt.close(fig)
    return {
        "svg": str(svg_path),
        "png": str(png_path),
        "chart_type": normalised["chart_type"],
        "expected_size": (
            round(scene["width"] / 100.0 * dpi),
            round(scene["height"] / 100.0 * dpi),
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export an editorial-chart-spec card to SVG and 2x PNG"
    )
    parser.add_argument("--card", required=True, help="Path to a JSON chart card")
    parser.add_argument("--svg", required=True, help="Output SVG path")
    parser.add_argument("--png", required=True, help="Output PNG path")
    parser.add_argument("--dpi", type=int, default=DEFAULT_DPI)
    args = parser.parse_args()
    card = json.loads(Path(args.card).read_text(encoding="utf-8"))
    report = export_chart(card, Path(args.svg), Path(args.png), dpi=args.dpi)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
