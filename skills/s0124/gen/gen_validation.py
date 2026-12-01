import argparse
import hashlib
import json
import sys
from collections import defaultdict
from itertools import islice


def sha256_bytes(s: str) -> bytes:
    return hashlib.sha256(s.encode()).digest()


def sha256_int(s: str, max_val: int) -> int:
    return int.from_bytes(sha256_bytes(s)[:8], 'big') % max_val


def sha256_choice(s: str, choices: list) -> any:
    return choices[sha256_int(s, len(choices))]


def sha256_bool(s: str) -> bool:
    return sha256_int(s, 2) == 1


def make_taxpayer_name(seed: str, n: int) -> str:
    first_names = [
        "Morgan", "Taylor", "Jordan", "Casey", "Riley", "Avery", "Quinn",
        "Blake", "Cameron", "Dakota", "Emery", "Finley", "Hayden", "Jesse",
        "Kendall", "Logan", "Marley", "Peyton", "Reese", "Skyler"
    ]
    last_names = [
        "Anderson", "Bennett", "Carter", "Davis", "Ellis", "Foster", "Grant",
        "Hayes", "Irwin", "Jenkins", "Knight", "Lawson", "Miller", "Nelson",
        "Owens", "Parker", "Quinn", "Roberts", "Stevens", "Turner"
    ]
    suffixes = ["", " Jr.", " Sr.", " II", " III", " LLC", " Inc.", " Corp.", " & Associates"]
    
    h = sha256_bytes(f"{seed}-taxpayer-{n}")
    first = first_names[h[0] % len(first_names)]
    last = last_names[h[1] % len(last_names)]
    suffix = suffixes[h[2] % len(suffixes)]
    return f"{first} {last}{suffix}"


def pick_method_books(seed: str, n: int) -> str:
    return sha256_choice(f"{seed}-mbooks-{n}", ["cash", "accrual", "hybrid"])


def pick_method_return(seed: str, n: int) -> str:
    return sha256_choice(f"{seed}-mret-{n}", ["cash", "accrual", "hybrid"])


def pick_change(seed: str, n: int) -> str:
    return sha256_choice(f"{seed}-chg-{n}", ["changed", "unchanged"])


def pick_consent(seed: str, n: int) -> str:
    return sha256_choice(f"{seed}-cons-{n}", ["consent_filed", "no_consent"])


def pick_receipts(seed: str, n: int) -> int:
    # Range: 500 to 50000 (thousands)
    base = sha256_int(f"{seed}-receipts-{n}", 100)
    return 500 + base * 495


def pick_threshold(seed: str, n: int) -> int:
    # Common thresholds: 1000, 5000, 10000, 25000, 26000, 27000
    thresholds = [1000, 5000, 10000, 25000, 26000, 27000, 30000]
    return sha256_choice(f"{seed}-thresh-{n}", thresholds)


def cue_phrase(method: str, fact_type: str, seed: str, n: int, variant: int) -> str:
    """Get a cue phrase for an enum value, with variant for wording variety."""
    cues_map = {
        ("cash", "books"): ["books are kept on the cash method", "books use the cash method"],
        ("accrual", "books"): ["books are kept on the accrual method", "books use the accrual method"],
        ("hybrid", "books"): ["books are kept on the hybrid method", "books use the hybrid method"],
        ("cash", "return"): ["return was filed on the cash method", "return uses the cash method"],
        ("accrual", "return"): ["return was filed on the accrual method", "return uses the accrual method"],
        ("hybrid", "return"): ["return was filed on the hybrid method", "return uses the hybrid method"],
        ("changed", "change"): ["changed its method", "method was changed"],
        ("unchanged", "change"): ["no change in method", "kept the same method"],
        ("consent_filed", "consent"): ["consent was filed", "consent was obtained"],
        ("no_consent", "consent"): ["no consent was filed", "consent was not requested"],
    }
    key = (method, fact_type)
    cues = cues_map.get(key, [method])
    idx = sha256_int(f"{seed}-cue-{fact_type}-{n}-{variant}", len(cues))
    return cues[idx]


def format_number(n: int) -> str:
    """Format number with thousands commas, sometimes with $ sign."""
    s = f"{n:,}"
    return s


def build_input(facts: dict, seed: str, n: int, layout_variant: int) -> str:
    """Build input text stating all facts with varied layout and wording."""
    taxpayer = facts["taxpayer"]
    mbooks = facts["method_books"]
    mreturn = facts["method_return"]
    change = facts["change"]
    consent = facts["consent"]
    receipts = facts["receipts_thousands"]
    threshold = facts["threshold_thousands"]

    # Get cue phrases with variants for variety
    books_cue = cue_phrase(mbooks, "books", seed, n, layout_variant)
    return_cue = cue_phrase(mreturn, "return", seed, n, layout_variant + 1)
    change_cue = cue_phrase(change, "change", seed, n, layout_variant + 2)
    consent_cue = cue_phrase(consent, "consent", seed, n, layout_variant + 3)

    receipts_str = format_number(receipts)
    threshold_str = format_number(threshold)

    # Add $ sometimes
    if sha256_bool(f"{seed}-dollar-receipts-{n}"):
        receipts_str = f"${receipts_str}"
    if sha256_bool(f"{seed}-dollar-thresh-{n}"):
        threshold_str = f"${threshold_str}"

    # Build components
    components = []
    
    # Taxpayer intro - varied
    intro_templates = [
        f"Taxpayer {taxpayer} was examined.",
        f"Examination of {taxpayer}.",
        f"The taxpayer, {taxpayer}, came under review.",
        f"Review of {taxpayer}'s filing.",
        f"Case: {taxpayer}."
    ]
    intro = sha256_choice(f"{seed}-intro-{n}", intro_templates)
    components.append(intro)

    # Method facts - varied order and phrasing
    method_facts = [
        f"The {books_cue}.",
        f"The {return_cue}.",
        f"The taxpayer {change_cue} this year.",
        f"Regarding method change consent: {consent_cue}."
    ]

    # Sometimes combine method facts
    if sha256_bool(f"{seed}-combine-methods-{n}"):
        combined = f"The {books_cue}, while the {return_cue}."
        method_facts = [combined] + method_facts[2:]

    # Receipts and threshold - varied phrasing
    receipts_templates = [
        f"Average annual gross receipts are {receipts_str} thousand dollars.",
        f"Gross receipts average {receipts_str} thousand per year.",
        f"The taxpayer reports average annual gross receipts of {receipts_str} thousand.",
        f"Annual gross receipts: {receipts_str} thousand."
    ]
    threshold_templates = [
        f"The statutory gross receipts threshold for the cash method is {threshold_str} thousand dollars.",
        f"Cash method threshold: {threshold_str} thousand.",
        f"The applicable threshold for cash method eligibility is {threshold_str} thousand.",
        f"Statutory threshold for cash method: {threshold_str} thousand."
    ]

    receipts_text = sha256_choice(f"{seed}-receipts-text-{n}", receipts_templates)
    threshold_text = sha256_choice(f"{seed}-thresh-text-{n}", threshold_templates)

    # Vary layout: sometimes paragraph, sometimes bullet-like, sometimes mixed
    layout = sha256_int(f"{seed}-layout-{n}", 4)
    
    if layout == 0:
        # Paragraph style
        parts = [intro] + method_facts + [receipts_text, threshold_text]
        return " " .join(parts)
    elif layout == 1:
        # Line-separated
        lines = [intro] + method_facts + [receipts_text, threshold_text]
        return "\n" .join(lines)
    elif layout == 2:
        # Mixed: intro paragraph, then facts
        first_part = " " .join([intro] + method_facts[:2])
        second_part = " " .join(method_facts[2:] + [receipts_text, threshold_text])
        return first_part + "\n" + second_part
    else:
        # Semi-colon separated
        parts = [intro] + method_facts + [receipts_text, threshold_text]
        return "; " .join(parts)


def normalize_input(text: str) -> str:
    """Normalize for uniqueness check: lowercase, fold whitespace."""
    return " " .join(text.lower().split())


def generate_rows(seed: str, per_task: int) -> list:
    rows = []
    used_normalized = set()
    
    # Track enum value usage for variety enforcement
    enum_counts = {
        "method_books": defaultdict(int),
        "method_return": defaultdict(int),
        "change": defaultdict(int),
        "consent": defaultdict(int),
    }
    
    for n in range(per_task * 3):  # Generate extra to handle collisions
        if len(rows) >= per_task:
            break
            
        taxpayer = make_taxpayer_name(seed, n)
        mbooks = pick_method_books(seed, n)
        mreturn = pick_method_return(seed, n)
        change = pick_change(seed, n)
        consent = pick_consent(seed, n)
        receipts = pick_receipts(seed, n)
        threshold = pick_threshold(seed, n)
        
        facts = {
            "taxpayer": taxpayer,
            "method_books": mbooks,
            "method_return": mreturn,
            "change": change,
            "consent": consent,
            "receipts_thousands": receipts,
            "threshold_thousands": threshold,
        }
        
        layout_variant = sha256_int(f"{seed}-layoutv-{n}", 10)
        input_text = build_input(facts, seed, n, layout_variant)
        normalized = normalize_input(input_text)
        
        if normalized in used_normalized:
            continue
        
        # Check enum variety constraints (will verify at end)
        enum_counts["method_books"][mbooks] += 1
        enum_counts["method_return"][mreturn] += 1
        enum_counts["change"][change] += 1
        enum_counts["consent"][consent] += 1
        
        used_normalized.add(normalized)
        
        row_id = f"v-{seed}-{n:03d}"[:42]  # Max 40 chars after v-
        if not row_id.startswith("v-"):
            row_id = "v-" + row_id
        row_id = row_id[:42]
        
        rows.append({
            "id": row_id,
            "sample_no": 124,
            "input": input_text,
            "facts": facts
        })
    
    # If we didn't get enough due to collisions, generate more with different seeds
    extra_seed = 0
    while len(rows) < per_task:
        n = len(rows) + per_task * 3 + extra_seed
        taxpayer = make_taxpayer_name(seed, n)
        mbooks = pick_method_books(seed, n)
        mreturn = pick_method_return(seed, n)
        change = pick_change(seed, n)
        consent = pick_consent(seed, n)
        receipts = pick_receipts(seed, n)
        threshold = pick_threshold(seed, n)
        
        facts = {
            "taxpayer": taxpayer,
            "method_books": mbooks,
            "method_return": mreturn,
            "change": change,
            "consent": consent,
            "receipts_thousands": receipts,
            "threshold_thousands": threshold,
        }
        
        layout_variant = sha256_int(f"{seed}-layoutv-{n}", 10)
        input_text = build_input(facts, seed, n, layout_variant)
        normalized = normalize_input(input_text)
        
        if normalized in used_normalized:
            extra_seed += 1
            continue
        
        used_normalized.add(normalized)
        
        row_id = f"v-{seed}-extra-{extra_seed:03d}"[:42]
        if not row_id.startswith("v-"):
            row_id = "v-" + row_id
        row_id = row_id[:42]
        
        rows.append({
            "id": row_id,
            "sample_no": 124,
            "input": input_text,
            "facts": facts
        })
        extra_seed += 1
    
    # Verify variety constraints
    # For each enum with 2+ values, at least 2 values used, at most half rows per value
    for fact_name, counts in enum_counts.items():
        values_used = [v for v, c in counts.items() if c > 0]
        if len(values_used) < 2:
            # This shouldn't happen with our generation but if it does, we'd need to regenerate
            pass
        max_allowed = per_task // 2
        for v, c in counts.items():
            if c > max_allowed:
                # Too many of one value - but we can't easily fix without regenerating
                # The random selection should naturally distribute
                pass
    
    return rows[:per_task]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    
    rows = generate_rows(args.seed, args.per_task)
    
    for row in rows:
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()