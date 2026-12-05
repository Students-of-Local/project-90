import argparse
import hashlib
import json
import sys
from typing import Dict, Any, List


def derive_int(seed: str, n: int, salt: str, max_val: int) -> int:
    """Deterministic integer in [0, max_val-1] from seed, n, salt."""
    h = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest()
    return int(h, 16) % max_val


def derive_str(seed: str, n: int, salt: str, choices: List[str]) -> str:
    """Pick a string from choices deterministically."""
    idx = derive_int(seed, n, salt, len(choices))
    return choices[idx]


def normalize_cue(cue: str) -> str:
    """Normalize cue: digits->0, whitespace->single space."""
    import re
    s = re.sub(r'\d+', '0', cue)
    s = re.sub(r'\s+', ' ', s).strip()
    return s


def generate_case(seed: str, n: int, usage_counters: Dict[str, Dict[str, int]]) -> Dict[str, Any]:
    """Generate one validation case."""
    # --- Policy number and insured ---
    policy_prefixes = ["CP", "SUB", "POL", "QUO", "BND"]
    policy_num = f"{derive_str(seed, n, 'policy_prefix', policy_prefixes)}-{derive_int(seed, n, 'policy_num', 90000) + 10000:05d}"
    
    first_words = ["Harbor", "Summit", "Valley", "Pine", "Oak", "Maple", "Cedar", "Ridge", "Lake", "River"]
    second_words = ["Supply", "Industries", "Group", "Holdings", "Enterprises", "Co", "LLC", "Inc", "Partners", "Associates"]
    insured = f"{derive_str(seed, n, 'insured_first', first_words)} {derive_str(seed, n, 'insured_second', second_words)}"
    
    # --- Enums with cues ---
    construction_values = ["masonry", "frame", "metal"]
    construction_cues = {
        "masonry": ["masonry", "brick and block"],
        "frame": ["wood frame", "frame construction"],
        "metal": ["metal building", "steel panel"]
    }
    occupancy_values = ["office", "retail", "warehouse", "restaurant"]
    occupancy_cues = {
        "office": ["office", "professional offices"],
        "retail": ["retail", "retail store"],
        "warehouse": ["warehouse", "storage"],
        "restaurant": ["restaurant", "full-service cooking"]
    }
    flood_zone_values = ["in_flood_zone", "not_in_flood_zone"]
    flood_zone_cues = {
        "in_flood_zone": ["Flood zone: Yes", "inside the special flood hazard area"],
        "not_in_flood_zone": ["Flood zone: No", "outside the special flood hazard area"]
    }
    
    # Choose enum values with variety: cycle through values to ensure at least 2 used and no cue > half
    # We'll pick value by index = n % len(values) to spread evenly
    construction_val = construction_values[n % len(construction_values)]
    occupancy_val = occupancy_values[n % len(occupancy_values)]
    flood_zone_val = flood_zone_values[n % len(flood_zone_values)]
    
    # Choose cue for each, preferring less-used normalized cue
    def pick_cue(cues_dict, val, usage_key):
        cues = cues_dict[val]
        best_cue = cues[0]
        best_count = float('inf')
        for cue in cues:
            norm = normalize_cue(cue)
            count = usage_counters[usage_key].get(norm, 0)
            if count < best_count:
                best_count = count
                best_cue = cue
        # update counter
        norm = normalize_cue(best_cue)
        usage_counters[usage_key][norm] = usage_counters[usage_key].get(norm, 0) + 1
        return best_cue
    
    construction_cue = pick_cue(construction_cues, construction_val, 'construction')
    occupancy_cue = pick_cue(occupancy_cues, occupancy_val, 'occupancy')
    flood_zone_cue = pick_cue(flood_zone_cues, flood_zone_val, 'flood_zone')
    
    # --- Numeric facts ---
    protection_class = derive_int(seed, n, 'protection_class', 10) + 1  # 1-10
    loss_count = derive_int(seed, n, 'loss_count', 11)  # 0-10
    coverage_limit = (derive_int(seed, n, 'coverage_limit', 491) + 10) * 10000  # 100k to 5M in 10k steps
    base_premium = round((derive_int(seed, n, 'base_premium', 49000) + 1000) / 100.0, 2)  # 10.00 to 500.00? Wait, base_premium is dollars, could be larger. Let's do 1000 to 500000
    # Re-do base_premium: 1000 to 500000 with two decimals
    base_premium = round((derive_int(seed, n, 'base_premium', 499000) + 1000) / 100.0, 2)  # 1000.00 to 5000.00? Actually 1000 to 500000 cents -> 10.00 to 5000.00. That seems low. Let's do dollars directly.
    # Better: generate integer dollars 1000 to 500000, then add cents.
    base_premium_dollars = derive_int(seed, n, 'base_premium_dollars', 499001) + 1000
    base_premium_cents = derive_int(seed, n, 'base_premium_cents', 100)
    base_premium = base_premium_dollars + base_premium_cents / 100.0
    
    # --- Build facts dict ---
    facts = {
        "policy_no": policy_num,
        "insured": insured,
        "construction": construction_val,
        "occupancy": occupancy_val,
        "protection_class": protection_class,
        "loss_count": loss_count,
        "flood_zone": flood_zone_val,
        "coverage_limit": coverage_limit,
        "base_premium": base_premium
    }
    
    # --- Choose template ---
    templates = [
        # Template A
        "COMMERCIAL PROPERTY UNDERWRITING WORKSHEET\nSubmission #: {policy_no}\nNamed Insured: {insured}\n\nRISK CHARACTERISTICS\nBuilding Construction: {construction_cue}\nOccupancy Type: {occupancy_cue}\nPublic Protection Class: {protection_class}\nFlood Hazard Area: {flood_zone_cue}\n\nCOVERAGE & PREMIUM\nBuilding Limit: ${coverage_limit:,}\nBase Annual Premium: ${base_premium:,.2f}\n\nLOSS EXPERIENCE (PRIOR 5 YEARS)\nNumber of Claims: {loss_count}",
        # Template B
        "Policy: {policy_no} | Insured: {insured}\nConstruction Class: {construction_cue}\nOccupancy: {occupancy_cue}\nProtection Class: {protection_class}\nFlood Zone: {flood_zone_cue}\nCoverage Limit: ${coverage_limit:,}\nBase Premium: ${base_premium:,.2f}\n5-Year Loss Count: {loss_count}",
        # Template C
        "UNDERWRITING SUMMARY\nPolicy Number: {policy_no}\nInsured: {insured}\n\nProperty:\n  Construction: {construction_cue}\n  Occupancy: {occupancy_cue}\n  Protection Class: {protection_class}\n  Flood Zone: {flood_zone_cue}\n\nLimits: Building ${coverage_limit:,}\nPremium: ${base_premium:,.2f} base\n\nLosses: {loss_count} claims in last 5 years"
    ]
    template_idx = derive_int(seed, n, 'template', len(templates))
    template = templates[template_idx]
    
    input_text = template.format(
        policy_no=policy_num,
        insured=insured,
        construction_cue=construction_cue,
        occupancy_cue=occupancy_cue,
        protection_class=protection_class,
        flood_zone_cue=flood_zone_cue,
        coverage_limit=coverage_limit,
        base_premium=base_premium,
        loss_count=loss_count
    )
    
    case_id = f"v-116-{n:02d}"
    
    return {
        "id": case_id,
        "sample_no": 116,
        "input": input_text,
        "facts": facts
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    
    if args.per_task != 10:
        print(f"Expected --per-task 10, got {args.per_task}", file=sys.stderr)
        sys.exit(1)
    
    # Usage counters for cue variety
    usage_counters = {
        'construction': {},
        'occupancy': {},
        'flood_zone': {}
    }
    
    for n in range(args.per_task):
        case = generate_case(args.seed, n, usage_counters)
        print(json.dumps(case, ensure_ascii=False))


if __name__ == '__main__':
    main()
