"""Generate docs/SCOREBOARD.md strictly from verified JSON files under results/."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from p90.schema import repo_root


def _load_results(root: Path) -> dict[str, dict[str, dict[str, Any]]]:
    results_dir = root / "results"
    grouped: dict[str, dict[str, dict[str, Any]]] = {}
    if not results_dir.is_dir():
        return grouped
    for skill_dir in sorted(p for p in results_dir.iterdir() if p.is_dir()):
        for jf in sorted(skill_dir.glob("heldout_*.json")):
            data = json.loads(jf.read_text(encoding="utf-8"))
            grouped.setdefault(skill_dir.name, {})[data["mode"]] = data
    return grouped


def _fmt_score(run: dict[str, Any] | None) -> str:
    if not run:
        return "—"
    s = run["summary"]
    return f"{s['passed']}/{s['total']} ({s['pass_rate']:.1f}%)"


def render_scoreboard(root: Path | None = None) -> str:
    base = root or repo_root()
    registry = json.loads((base / "registry" / "tasks.json").read_text(encoding="utf-8"))
    tasks = registry.get("tasks", [])
    grouped = _load_results(base)

    verified_count = 0
    total_distilled_trials = 0
    total_distilled_failures = 0
    rows: list[str] = []

    for skill_id, modes in sorted(grouped.items()):
        bare = modes.get("bare")
        dist = modes.get("distilled")
        ref = dist or bare
        if not ref:
            continue
        model_info = ref.get("model") or {}
        model_name = model_info.get("model", "unknown")
        short_model = model_name.split("/")[-1]
        disk_gb = model_info.get("disk_size_gb")
        footprint = f"{disk_gb:.2f} GB" if isinstance(disk_gb, (int, float)) else "—"
        domain = ref.get("domain", "—")

        delta_str = "—"
        if bare and dist:
            delta = dist["summary"]["pass_rate"] - bare["summary"]["pass_rate"]
            delta_str = f"{delta:+.1f} pp"

        if dist:
            ds = dist["summary"]
            total_distilled_trials += ds["total"]
            total_distilled_failures += ds["failures"]
            gate = "P90 CERTIFIED (0 failures)" if ds["zero_failures"] else f"FAIL ({ds['failures']} fail)"
            if ds["zero_failures"]:
                verified_count += 1
            attempts_str = f"{ds['avg_attempts']:.2f}"
            tps_str = f"{ds['median_tok_per_sec']:.1f} tok/s" if ds["median_tok_per_sec"] else "—"
            fail_str = str(ds["failures"])
        else:
            gate = "BASELINE ONLY"
            attempts_str = "—"
            tps_str = "—"
            fail_str = "—"

        rows.append(
            f"| `{skill_id}` | `{domain}` | `{short_model}` | {footprint} | "
            f"{_fmt_score(bare)} | {_fmt_score(dist)} | {delta_str} | {fail_str} | "
            f"{attempts_str} | {tps_str} | **{gate}** |"
        )

    lines = [
        "# Project 90 Scoreboard",
        "",
        "> Auto-generated from checked-in blind held-out results in [`results/`](../results) via `p90 scoreboard --write`. Never edit by hand.",
        "",
        "## Progress Toward the 90%",
        "",
        f"- **Cataloged repetitive tasks:** {len(tasks)} across 8 domains ([`registry/tasks.json`](../registry/tasks.json))",
        f"- **Verified 0-failure skills (held-out):** {verified_count}",
        f"- **Total blind distilled trials run:** {total_distilled_trials} ({total_distilled_failures} failures)",
        "- **Promotion bar:** `<= 3B` parameters, blind `heldout.jsonl`, **0 failures** across all seeds.",
        "",
        "## Held-Out A/B Results (Bare vs. Distilled)",
        "",
    ]

    if rows:
        lines.extend(
            [
                "| Skill | Domain | Student Model | Size | Bare (Held-out) | Distilled (Held-out) | Delta | Distilled Failures | Avg Attempts | Speed | Gate |",
                "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
                *rows,
            ]
        )
    else:
        lines.append("_No held-out benchmark results recorded yet. Run `p90 eval <skill> --mode both --split heldout --seeds 3 --save`._")

    lines.extend(
        [
            "",
            "## Reproduce Any Row",
            "",
            "```sh",
            "PYTHONPATH=src python3 -m p90 eval <skill-id> --mode both --split heldout --seeds 3 --save",
            "PYTHONPATH=src python3 -m p90 scoreboard --write",
            "```",
            "",
        ]
    )
    return "\n".join(lines)
