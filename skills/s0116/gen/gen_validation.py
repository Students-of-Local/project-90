import argparse
import hashlib
import json
import sys
from typing import Dict, Any, List


def derive_bytes(seed: str, n: int, length: int = 32) -> bytes:
    """Derive deterministic bytes from seed and index."""
    h = hashlib.sha256(f"{seed}-{n}".encode())
    return h.digest()[:length]


def choose_enum(values: List[str], seed: str, n: int, offset: int) -> str:
    """Choose an enum value deterministically."""
    b = derive_bytes(seed, n + offset, 4)
    idx = int.from_bytes(b, 'big') % len(values)
    return values[idx]


def choose_int(seed: str, n: int, offset: int, min_val: int, max_val: int) -> int:
    """Choose an integer deterministically."""
    b = derive_bytes(seed, n + offset, 4)
    val = int.from_bytes(b, 'big')
    return min_val + (val % (max_val - min_val + 1))


def format_currency(val: int) -> str:
    """Format integer as currency with commas."""
    return f"${val:,}"


def make_policy_number(seed: str, n: int) -> str:
    """Generate a unique policy number."""
    b = derive_bytes(seed, n, 4)
    num = int.from_bytes(b, 'big') % 90000 + 10000
    return f"POL-{num}"


def risk_rating_cue(rating: str) -> str:
    """Get the cue phrase for a risk rating."""
    cues = {
        "acceptable": "acceptable risk",
        "marginal": "marginal risk",
        "poor": "poor risk"
    }
    return cues[rating]


def hazard_cue(hazard: str) -> str:
    """Get the cue phrase for a hazard."""
    return hazard  # fire, flood, theft are their own cues


def generate_input(facts: Dict[str, Any], variant: int) -> str:
    """Generate natural language input stating all facts."""
    policy = facts["policy_number"]
    limit = facts["coverage_limit"]
    premium = facts["base_premium"]
    rating = facts["risk_rating"]
    hazard = facts["hazard"]
    
    limit_str = format_currency(limit)
    premium_str = format_currency(premium)
    rating_cue = risk_rating_cue(rating)
    hazard_cue_str = hazard_cue(hazard)
    
    # Different wording variants to ensure variety
    templates = [
        "Policy {policy} has a coverage limit of {limit} and an annual premium of {premium}. The underwriter assessed the risk as {rating_cue} with the main hazard being {hazard_cue_str}.",
        "For policy {policy}, the current coverage is {limit} with a base premium of {premium}. Risk rating: {rating_cue}. Primary hazard identified: {hazard_cue_str}.",
        "Coverage limit {limit}, premium {premium} on policy {policy}. The risk quality is rated {rating_cue} and the chief hazard is {hazard_cue_str}.",
        "Policy {policy}: coverage {limit}, premium {premium}. Underwriting notes indicate {rating_cue} and {hazard_cue_str} exposure.",
        "The policy {policy} carries a limit of {limit} and premium of {premium}. Risk assessment shows {rating_cue}; the main peril is {hazard_cue_str}.",
        "Underwriting review for {policy}: limit {limit}, premium {premium}. Risk classified as {rating_cue} with {hazard_cue_str} as the primary hazard.",
        "Policy number {policy} - coverage {limit}, annual premium {premium}. Rating: {rating_cue}. Hazard: {hazard_cue_str}.",
        "Current policy {policy} has {limit} in coverage at a premium of {premium}. The risk is {rating_cue} and the hazard type is {hazard_cue_str}.",
    ]
    
    template = templates[variant % len(templates)]
    return template.format(
        policy=policy,
        limit=limit_str,
        premium=premium_str,
        rating_cue=rating_cue,
        hazard_cue_str=hazard_cue_str
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    
    if args.per_task != 10:
        sys.exit("--per-task must be 10")
    
    seed = args.seed
    per_task = args.per_task
    sample_no = 116
    
    risk_ratings = ["acceptable", "marginal", "poor"]
    hazards = ["fire", "flood", "theft"]
    
    # Track usage to ensure variety constraints
    rating_counts = {r: 0 for r in risk_ratings}
    hazard_counts = {h: 0 for h in hazards}
    
    rows = []
    
    for i in range(per_task):
        # Choose risk_rating ensuring at least 2 values used and max 5 per value
        # We'll use a deterministic but balanced approach
        rating_idx = (i * 3) % len(risk_ratings)  # Spread across values
        # Add some pseudo-randomness from seed
        b = derive_bytes(seed, i, 4)
        rating_idx = (rating_idx + int.from_bytes(b, 'big')) % len(risk_ratings)
        # But enforce constraints
        if rating_counts[risk_ratings[rating_idx]] >= per_task // 2:
            # Find another with count < max
            for r in risk_ratings:
                if rating_counts[r] < per_task // 2:
                    rating_idx = risk_ratings.index(r)
                    break
        risk_rating = risk_ratings[rating_idx]
        rating_counts[risk_rating] += 1
        
        # Choose hazard similarly
        hazard_idx = (i * 2) % len(hazards)
        b = derive_bytes(seed, i + 100, 4)
        hazard_idx = (hazard_idx + int.from_bytes(b, 'big')) % len(hazards)
        if hazard_counts[hazards[hazard_idx]] >= per_task // 2:
            for h in hazards:
                if hazard_counts[h] < per_task // 2:
                    hazard_idx = hazards.index(h)
                    break
        hazard = hazards[hazard_idx]
        hazard_counts[hazard] += 1
        
        # Generate other facts
        policy_number = make_policy_number(seed, i)
        coverage_limit = choose_int(seed, i, 1000, 50000, 5000000)
        base_premium = choose_int(seed, i, 2000, 500, 50000)
        
        facts = {
            "policy_number": policy_number,
            "coverage_limit": coverage_limit,
            "base_premium": base_premium,
            "risk_rating": risk_rating,
            "hazard": hazard
        }
        
        # Generate input with variant for wording variety
        input_text = generate_input(facts, i)
        
        # Generate unique ID
        id_suffix = hashlib.sha256(f"{seed}-{i}-id".encode()).hexdigest()[:8]
        row_id = f"v-{id_suffix}"
        
        row = {
            "id": row_id,
            "sample_no": sample_no,
            "input": input_text,
            "facts": facts
        }
        rows.append(row)
    
    # Verify variety constraints
    for r, count in rating_counts.items():
        if count > 0:
            pass  # At least 2 values used is ensured by construction
    
    # Output rows
    for row in rows:
        print(json.dumps(row, separators=(',', ':')))

if __name__ == "__main__":
    main()
