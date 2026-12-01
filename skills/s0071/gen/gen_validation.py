import argparse
import hashlib
import json
import sys
from typing import List, Dict, Any


def derive_bytes(seed: str, n: int, salt: str) -> bytes:
    """Derive deterministic bytes from seed, n, and salt."""
    h = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()
    return h

def derive_int(seed: str, n: int, salt: str, max_val: int) -> int:
    """Derive a deterministic integer in [0, max_val)."""
    b = derive_bytes(seed, n, salt)
    return int.from_bytes(b[:8], 'little') % max_val

def derive_choice(seed: str, n: int, salt: str, choices: List[str]) -> str:
    """Derive a deterministic choice from a list."""
    idx = derive_int(seed, n, salt, len(choices))
    return choices[idx]

def derive_bool(seed: str, n: int, salt: str) -> bool:
    """Derive a deterministic boolean."""
    return derive_int(seed, n, salt, 2) == 1


SITE_ADJECTIVES = [
    "North", "South", "East", "West", "Central", "Highland", "Lowland",
    "Coastal", "Valley", "Ridge", "Peak", "Mesa", "Plain", "Canyon"
]
SITE_NOUNS = [
    "Wind Farm", "Energy Park", "Power Station", "Generating Site",
    "Turbine Array", "Renewable Hub", "Green Energy Center"
]
SITE_SUFFIXES = [
    "Alpha", "Beta", "Gamma", "Delta", "Epsilon", "Zeta", "Eta",
    "Theta", "Iota", "Kappa", "Lambda", "Mu", "Nu", "Xi"
]

REPAIR_CUES = ["repair", "corrective"]
PREVENTIVE_CUES = ["preventive", "scheduled maintenance"]

TEMPLATES = [
    # Template 0: Simple list format
    lambda site, items: (
        f"{site} - Cost Estimate\n" +
        "\n".join([f"  {cue}: ${cost:,.0f}" for cue, cost in items]) +
        "\n"
    ),
    # Template 1: Narrative format
    lambda site, items: (
        f"At {site}, the estimated operational costs include " +
        ", ".join([f"{cue} at ${cost:,.0f}" for cue, cost in items[:-1]]) +
        (f", and {items[-1][0]} at ${items[-1][1]:,.0f}." if len(items) > 1 else f"{items[0][0]} at ${items[0][1]:,.0f}.")
    ),
    # Template 2: Table-like format
    lambda site, items: (
        f"Site: {site}\n" +
        "Category,Cost (USD)\n" +
        "\n".join([f"{cue},${cost:,.0f}" for cue, cost in items]) +
        "\n"
    ),
    # Template 3: Bullet points with labels
    lambda site, items: (
        f"Cost breakdown for {site}:\n" +
        "\n".join([f"- {cue.title()} work: ${cost:,.0f}" for cue, cost in items]) +
        "\n"
    ),
    # Template 4: Mixed categories in paragraph
    lambda site, items: (
        f"{site} operations budget:\n" +
        "Repair and maintenance estimates: " +
        "; ".join([f"{cue} (${cost:,.0f})" for cue, cost in items]) +
        "."
    ),
    # Template 5: Reverse order
    lambda site, items: (
        "\n".join([f"${cost:,.0f} allocated for {cue}" for cue, cost in reversed(items)]) +
        f" - {site}"
    ),
    # Template 6: With headers and footers
    lambda site, items: (
        f"=== {site} Operations Cost Estimate ===\n" +
        "\n".join([f"{i+1}. {cue.capitalize()}: ${cost:,.0f}" for i, (cue, cost) in enumerate(items)]) +
        f"\n=== End of Estimate ==="
    ),
    # Template 7: Compact single line
    lambda site, items: (
        f"{site} | " + " | ".join([f"{cue}: ${cost:,.0f}" for cue, cost in items])
    ),
]


def generate_site_name(seed: str, n: int) -> str:
    """Generate a deterministic site name."""
    adj = derive_choice(seed, n, "site-adj", SITE_ADJECTIVES)
    noun = derive_choice(seed, n, "site-noun", SITE_NOUNS)
    suffix = derive_choice(seed, n, "site-suffix", SITE_SUFFIXES)
    return f"{adj} {noun} {suffix}"


def generate_items(seed: str, n: int) -> List[Dict[str, Any]]:
    """Generate cost items with categories and costs."""
    num_items = derive_int(seed, n, "num-items", 3) + 1  # 1-3 items
    items = []
    for i in range(num_items):
        # Choose category
        cat_idx = derive_int(seed, n * 10 + i, "category", 2)
        category = "repair" if cat_idx == 0 else "preventive_maintenance"
        
        # Choose cue based on category
        if category == "repair":
            cue = derive_choice(seed, n * 100 + i, "repair-cue", REPAIR_CUES)
        else:
            cue = derive_choice(seed, n * 100 + i, "preventive-cue", PREVENTIVE_CUES)
        
        # Generate cost: $1,000 to $500,000
        cost_base = derive_int(seed, n * 1000 + i, "cost-base", 499) + 1  # 1-499
        cost = cost_base * 1000  # In thousands
        
        items.append({
            "category": category,
            "cue": cue,
            "cost": cost
        })
    return items


def build_input(site: str, items: List[Dict[str, Any]], template_idx: int) -> str:
    """Build input text using a template."""
    # Prepare (cue, cost) pairs for template
    item_pairs = [(item["cue"], item["cost"]) for item in items]
    return TEMPLATES[template_idx](site, item_pairs)


def build_facts(site: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Build facts object matching schema."""
    return {
        "site": site,
        "items": [
            {"category": item["category"], "cost": item["cost"]}
            for item in items
        ]
    }


def normalize_for_uniqueness(text: str) -> str:
    """Normalize text for uniqueness check: lowercase, fold whitespace."""
    import re
    text = text.lower()
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'\d+', '0', text)
    return text.strip()


def generate_validation_cases(seed: str, per_task: int) -> List[Dict[str, Any]]:
    """Generate validation cases for the single task (sample_no=71)."""
    cases = []
    seen_normalized = set()
    
    for n in range(per_task):
        # Generate unique case
        max_attempts = 100
        for attempt in range(max_attempts):
            case_seed = f"{seed}-{n}-{attempt}"
            
            site = generate_site_name(case_seed, 0)
            items = generate_items(case_seed, 0)
            template_idx = derive_int(case_seed, 0, "template", len(TEMPLATES))
            
            input_text = build_input(site, items, template_idx)
            facts = build_facts(site, items)
            
            normalized = normalize_for_uniqueness(input_text)
            if normalized not in seen_normalized:
                seen_normalized.add(normalized)
                
                case_id = f"v-s0071-{n:02d}"
                cases.append({
                    "id": case_id,
                    "sample_no": 71,
                    "input": input_text,
                    "facts": facts
                })
                break
        else:
            raise RuntimeError(f"Failed to generate unique case for n={n}")
    
    return cases


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    
    if args.per_task != 10:
        print(f"Warning: per-task is {args.per_task}, expected 10", file=sys.stderr)
    
    cases = generate_validation_cases(args.seed, args.per_task)
    
    for case in cases:
        print(json.dumps(case, separators=(',', ':')))


if __name__ == '__main__':
    main()
