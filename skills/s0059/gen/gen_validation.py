import argparse
import hashlib
import json
import sys
from datetime import date, timedelta


def derive_bytes(seed: str, n: int, extra: str = "") -> bytes:
    """Deterministic bytes from seed, n, and extra string."""
    h = hashlib.sha256(f"{seed}-{n}-{extra}".encode())
    return h.digest()


def choose(digest: bytes, choices: list) -> any:
    """Pick from choices using digest bytes."""
    idx = int.from_bytes(digest[:4], 'big') % len(choices)
    return choices[idx]


def choose_int(digest: bytes, lo: int, hi: int) -> int:
    """Pick integer in [lo, hi] using digest."""
    val = int.from_bytes(digest[:4], 'big')
    return lo + (val % (hi - lo + 1))


def format_date(d: date) -> str:
    return d.isoformat()


def make_report_date(digest: bytes) -> str:
    """Generate a date between 2020-01-01 and 2024-12-31."""
    start = date(2020, 1, 1)
    end = date(2024, 12, 31)
    days = (end - start).days
    offset = choose_int(digest, 0, days)
    return format_date(start + timedelta(days=offset))


def make_area(digest: bytes) -> str:
    areas = [
        "Upper Cedar Basin",
        "Lower Willow Watershed",
        "Pine Ridge Aquifer Zone",
        "Maple Valley District",
        "Oak Creek Subregion",
        "Birch Hills Service Area",
        "Spruce Flats Management Unit",
        "Cedar Grove Allocation Block",
        "Redwood Corridor",
        "Aspen Plateau Sector",
    ]
    return choose(digest, areas)


def make_measure(digest: bytes, row_idx: int) -> tuple[str, str]:
    """Return (measure_enum, cue_phrase). Distribute across 10 rows."""
    # We want variety: water_use (4), demand (3), quality (3)
    # Use row_idx to assign, but also vary cue phrase for water_use
    if row_idx < 4:
        measure = "water_use"
        cues = ["water use", "usage"]
        cue = cues[row_idx % 2]
    elif row_idx < 7:
        measure = "demand"
        cue = "demand"
    else:
        measure = "quality"
        cue = "quality"
    return measure, cue


def make_reading_threshold(digest: bytes, measure: str) -> tuple[float, float]:
    """Generate reading and threshold appropriate to measure."""
    if measure == "water_use":
        # Millions of gallons per day
        reading = round(choose_int(digest, 50, 500) * 0.1, 1)
        threshold = round(choose_int(derive_bytes(digest.hex(), 1), 60, 600) * 0.1, 1)
    elif measure == "demand":
        # Acre-feet per year
        reading = choose_int(digest, 1000, 50000)
        threshold = choose_int(derive_bytes(digest.hex(), 1), 1200, 60000)
    else:  # quality
        # mg/L or similar
        reading = round(choose_int(digest, 5, 500) * 0.01, 2)
        threshold = round(choose_int(derive_bytes(digest.hex(), 1), 5, 500) * 0.01, 2)
    return reading, threshold


def build_input(row_idx: int, area: str, measure: str, cue: str, reading: float, threshold: float, report_date: str, digest: bytes) -> str:
    """Construct varied natural-language input stating all facts."""
    # Different templates per row_idx to vary layout and wording
    templates = [
        # 0: Standard sentence, measure first
        lambda: f"Monitoring {cue} in {area} as of {report_date}: current reading {reading}, threshold set at {threshold}.",
        # 1: Date first, passive voice
        lambda: f"Report dated {report_date} shows {area} {cue} measured at {reading} against a limit of {threshold}.",
        # 2: Bullet-like, fields out of order
        lambda: f"Area: {area}. Metric: {cue}. Threshold: {threshold}. Observed: {reading}. Date: {report_date}.",
        # 3: Narrative with extra words
        lambda: f"The {report_date} assessment for {area} recorded {cue} of {reading}, compared to the established threshold of {threshold}.",
        # 4: Compact, comma-separated
        lambda: f"{area}, {cue}, {report_date}: reading {reading}, threshold {threshold}.",
        # 5: Reversed order
        lambda: f"Threshold {threshold}, reading {reading} for {cue} in {area} on {report_date}.",
        # 6: With 'level' synonym
        lambda: f"Level of {cue} in {area} on {report_date}: {reading} (threshold: {threshold}).",
        # 7: Formal report style
        lambda: f"Geographic area: {area}. Parameter monitored: {cue}. Reporting period ending: {report_date}. Measured value: {reading}. Compliance threshold: {threshold}.",
        # 8: Conversational
        lambda: f"For {area}, the {cue} came in at {reading} on {report_date}, with the threshold at {threshold}.",
        # 9: Minimal, telegraphic
        lambda: f"{report_date} | {area} | {cue} | reading={reading} | threshold={threshold}",
    ]
    return templates[row_idx]()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    seed = args.seed
    per_task = args.per_task

    if per_task != 10:
        print(f"Expected --per-task 10, got {per_task}", file=sys.stderr)
        sys.exit(1)

    sample_no = 59  # Only task in family

    for i in range(per_task):
        # Derive all randomness from seed and row index
        base_digest = derive_bytes(seed, i)
        
        area = make_area(derive_bytes(base_digest.hex(), 0, "area"))
        measure, cue = make_measure(derive_bytes(base_digest.hex(), 1, "measure"), i)
        reading, threshold = make_reading_threshold(derive_bytes(base_digest.hex(), 2, "vals"), measure)
        report_date = make_report_date(derive_bytes(base_digest.hex(), 3, "date"))
        
        input_text = build_input(i, area, measure, cue, reading, threshold, report_date, derive_bytes(base_digest.hex(), 4, "input"))
        
        # Ensure uniqueness of input after lowercasing and whitespace folding
        # (Our templates are distinct enough, but let's verify)
        
        facts = {
            "area": area,
            "measure": measure,
            "reading": reading,
            "threshold": threshold,
            "report_date": report_date
        }
        
        row = {
            "id": f"v-s0059-{i:02d}",
            "sample_no": sample_no,
            "input": input_text,
            "facts": facts
        }
        print(json.dumps(row, ensure_ascii=False))

if __name__ == "__main__":
    main()
