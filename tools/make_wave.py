#!/usr/bin/env python3
"""Make single-task family files from the frozen sample, in an order nobody picks by hand.

Usage: python3 tools/make_wave.py --count N [--write] [--wave W] [--root DIR]

Without --write it prints the plan (one line per family: id, sample_no, group, task_id, title, tab separated)
and writes nothing. Rows are ordered across all groups by the registered rank of research/frame/RUBRIC.md item 8e:
seed = int(seed_sha256, 16) % 2**63 (item 8d, from sample.meta.json, which must agree with its `seed`), rank = the
SHA-256 hex of the ASCII string f"{seed}:{task_id}" with the seed in decimal, sorted by rank, ties by numeric task
ID. Tasks already in any factory/families/*.json or in any attempt log under research/frame/attempts/ are skipped,
and the first N remaining become factory/families/s{sample_no:04d}.json.
Exit 2 on bad input, an unknown SOC major group, or a target file that already exists; nothing is written then.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLE = Path("research") / "frame" / "sample.jsonl"
SAMPLE_META = Path("research") / "frame" / "sample.meta.json"
ATTEMPTS_DIR = Path("research") / "frame" / "attempts"
LEGACY_ATTEMPTS = Path("research") / "frame" / "attempts.jsonl"
FAMILY_DIR = Path("factory") / "families"
TITLE_MAX = 120
MAX_COUNT = 200
# Words a cut title must not end on; with trailing separators they are dropped until neither remains.
TRAILING_STOPWORDS = {"and", "or", "of", "to", "the", "a", "an", "for", "in", "with", "by"}
TRAILING_SEPARATORS = " ,;:-"

# The 22 civilian major groups of the 2018 SOC (55, Military Specific Occupations, is not in O*NET).
SOC_MAJOR_GROUPS = {
    "11": "Management Occupations",
    "13": "Business and Financial Operations Occupations",
    "15": "Computer and Mathematical Occupations",
    "17": "Architecture and Engineering Occupations",
    "19": "Life, Physical, and Social Science Occupations",
    "21": "Community and Social Service Occupations",
    "23": "Legal Occupations",
    "25": "Educational Instruction and Library Occupations",
    "27": "Arts, Design, Entertainment, Sports, and Media Occupations",
    "29": "Healthcare Practitioners and Technical Occupations",
    "31": "Healthcare Support Occupations",
    "33": "Protective Service Occupations",
    "35": "Food Preparation and Serving Related Occupations",
    "37": "Building and Grounds Cleaning and Maintenance Occupations",
    "39": "Personal Care and Service Occupations",
    "41": "Sales and Related Occupations",
    "43": "Office and Administrative Support Occupations",
    "45": "Farming, Fishing, and Forestry Occupations",
    "47": "Construction and Extraction Occupations",
    "49": "Installation, Maintenance, and Repair Occupations",
    "51": "Production Occupations",
    "53": "Transportation and Material Moving Occupations",
}


class WaveError(Exception):
    """Bad input; the tool exits 2 and writes nothing."""


def cut_title(text: str, limit: int = TITLE_MAX) -> str:
    """Cut `text` to at most `limit` characters at a word boundary; nothing is appended."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    head = text[:limit]
    if text[limit] != " " and " " in head:
        head = head[: head.rindex(" ")]
    # A cut can leave a separator or a stopword the dropped words needed ("Compute fees, interest and");
    # drop them rather than add anything.
    while True:
        head = head.rstrip(TRAILING_SEPARATORS)
        words = head.rsplit(" ", 1)
        if len(words) == 2 and words[1].lower() in TRAILING_STOPWORDS:
            head = words[0]
            continue
        return head


def read_sample(root: Path) -> list[dict]:
    path = root / SAMPLE
    if not path.is_file():
        raise WaveError(f"{SAMPLE} is missing")
    rows = []
    for sample_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            raise WaveError(f"{SAMPLE} line {sample_no} is not valid JSON") from None
        missing = [key for key in ("group", "soc", "task", "task_id", "title") if not isinstance(row.get(key), str)]
        if missing:
            raise WaveError(f"{SAMPLE} line {sample_no} lacks {', '.join(missing)}")
        rows.append({**row, "sample_no": sample_no})
    return rows


def read_seed(root: Path) -> int:
    """The draw seed of RUBRIC item 8d, computed from seed_sha256 and checked against the recorded seed."""
    try:
        meta = json.loads((root / SAMPLE_META).read_text(encoding="utf-8"))
        seed_sha256, recorded = meta["seed_sha256"], meta["seed"]
        seed = int(seed_sha256, 16) % 2**63
    except (OSError, ValueError, KeyError, TypeError):
        raise WaveError(f"{SAMPLE_META} needs seed_sha256 (hex) and seed") from None
    if len(seed_sha256) != 64 or isinstance(recorded, bool) or recorded != seed:
        raise WaveError(f"{SAMPLE_META} seed {recorded!r} disagrees with int(seed_sha256, 16) % 2**63 = {seed}")
    return seed


def taken_task_ids(root: Path) -> set[str]:
    taken = set()
    for path in sorted((root / FAMILY_DIR).glob("*.json")):
        try:
            family = json.loads(path.read_text(encoding="utf-8"))
            taken.update(str(task["task_id"]) for task in family["tasks"])
        except (ValueError, KeyError, TypeError):
            raise WaveError(f"{FAMILY_DIR}/{path.name} is not a readable family file") from None
    # A task with a spent attempt (src/p90/attempts.py records list it in task_ids) never gets a second family.
    for path in [root / LEGACY_ATTEMPTS, *sorted((root / ATTEMPTS_DIR).glob("*.jsonl"))]:
        if not path.is_file():
            continue
        name = path.relative_to(root).as_posix()
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                ids = record.get("task_ids", [])
                ids = [*ids, record["task_id"]] if "task_id" in record else ids
                taken.update(str(task_id) for task_id in ids)
            except (ValueError, AttributeError, TypeError):
                raise WaveError(f"{name} line {n} is not a readable attempt record") from None
    return taken


def order_key(seed: int, row: dict) -> tuple[str, int]:
    """RUBRIC item 8e: rank is the SHA-256 hex of ASCII f"{seed}:{task_id}"; ties by numeric task ID."""
    task_id = row["task_id"]
    if not (task_id.isascii() and task_id.isdigit()):
        raise WaveError(f"{SAMPLE} line {row['sample_no']}: task_id {task_id!r} is not a number")
    return hashlib.sha256(f"{seed}:{task_id}".encode("ascii")).hexdigest(), int(task_id)


def make_family(row: dict, wave: int) -> dict:
    domain = SOC_MAJOR_GROUPS.get(row["group"])
    if domain is None:
        raise WaveError(f"{SAMPLE} line {row['sample_no']}: unknown SOC major group {row['group']!r}")
    family_id = f"s{row['sample_no']:04d}"
    return {
        "id": family_id,
        "title": cut_title(f"{row['title']}: {row['task']}"),
        "domain": domain,
        "tasks": [{
            "sample_no": row["sample_no"],
            "onet_soc": row["soc"],
            "task_id": row["task_id"],
            "statement": row["task"],
        }],
        "notes": (f"Wave {wave}, single-task family made by tools/make_wave.py from research/frame/sample.jsonl "
                  f"line {row['sample_no']}. Order: RUBRIC item 8e rank."),
    }


def plan(root: Path, count: int, wave: int) -> list[tuple[dict, dict]]:
    """Return (sample row, family) pairs for the next `count` untaken tasks in hash order."""
    seed = read_seed(root)
    rows = sorted(read_sample(root), key=lambda row: order_key(seed, row))
    taken = taken_task_ids(root)
    chosen = [row for row in rows if row["task_id"] not in taken][:count]
    return [(row, make_family(row, wave)) for row in chosen]


def write(root: Path, picked: list[tuple[dict, dict]]) -> None:
    targets = [(root / FAMILY_DIR / f"{family['id']}.json", family) for _, family in picked]
    existing = [path.name for path, _ in targets if path.exists() or path.is_symlink()]
    if existing:
        raise WaveError(f"{FAMILY_DIR}/{existing[0]} already exists")
    (root / FAMILY_DIR).mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    try:
        for path, family in targets:
            with open(path, "x", encoding="utf-8") as handle:
                created.append(path)
                handle.write(json.dumps(family, indent=2) + "\n")
    except OSError as exc:
        failed = path.name
        for done in created:
            done.unlink(missing_ok=True)
        raise WaveError(f"could not write {FAMILY_DIR}/{failed} ({exc.strerror or exc}); "
                        f"removed the {len(created)} file(s) this run created") from None


def count_arg(value: str) -> int:
    try:
        count = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be a whole number") from None
    if not 1 <= count <= MAX_COUNT:
        raise argparse.ArgumentTypeError(f"must be 1 to {MAX_COUNT}")
    return count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Make single-task family files from the frozen sample.")
    parser.add_argument("--count", type=count_arg, required=True, help=f"families to make, 1 to {MAX_COUNT}")
    parser.add_argument("--write", action="store_true", help="write the files (default: print the plan only)")
    parser.add_argument("--wave", type=int, default=1, help="wave number for the notes (default 1)")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="repo root (default: this repo)")
    args = parser.parse_args(argv)
    try:
        picked = plan(args.root, args.count, args.wave)
        if args.write:
            write(args.root, picked)
    except WaveError as exc:
        print(f"make_wave: {exc}", file=sys.stderr)
        return 2
    for row, family in picked:
        print("\t".join([family["id"], str(row["sample_no"]), row["group"], row["task_id"], family["title"]]))
    if args.write:
        print(f"wrote {len(picked)} files to {FAMILY_DIR}/", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
