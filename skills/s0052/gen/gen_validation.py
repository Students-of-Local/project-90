import argparse
import hashlib
import json
import sys
from typing import Any, Dict, List


def derive_bytes(seed: str, n: int) -> bytes:
    """Derive deterministic bytes from seed and index."""
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def choose_from(data: bytes, options: List[Any]) -> Any:
    """Choose an option deterministically from hash bytes."""
    idx = int.from_bytes(data[:4], 'big') % len(options)
    return options[idx]


def format_amount(val: float, currency: str) -> str:
    """Format a monetary amount with currency-appropriate notation."""
    sign = '-' if val < 0 else ''
    abs_val = abs(val)
    whole = int(abs_val)
    cents = int(round((abs_val - whole) * 100))
    whole_str = f"{whole:,}"
    if currency == "USD":
        return f"{sign}${whole_str}.{cents:02d}"
    elif currency == "EUR":
        return f"{sign}€{whole_str}.{cents:02d}"
    else:  # GBP
        return f"{sign}£{whole_str}.{cents:02d}"


def format_amount_plain(val: float) -> str:
    """Format amount without currency symbol."""
    sign = '-' if val < 0 else ''
    abs_val = abs(val)
    whole = int(abs_val)
    cents = int(round((abs_val - whole) * 100))
    whole_str = f"{whole:,}"
    return f"{sign}{whole_str}.{cents:02d}"


def generate_line_items(data: bytes, count: int) -> List[Dict[str, float]]:
    """Generate line items with varied planned/disbursed amounts."""
    items = []
    for i in range(count):
        item_data = hashlib.sha256(data + bytes([i])).digest()
        
        planned_raw = int.from_bytes(item_data[:4], 'big')
        planned = 1000 + (planned_raw % 99000) + (int.from_bytes(item_data[4:6], 'big') / 100.0)
        
        disbursed_factor = 0.8 + (int.from_bytes(item_data[6:8], 'big') % 4001) / 10000.0
        disbursed = planned * disbursed_factor
        
        planned = round(planned, 2)
        disbursed = round(disbursed, 2)
        
        items.append({
            "planned": planned,
            "disbursed": disbursed
        })
    return items


def build_input_text(currency: str, line_items: List[Dict[str, float]], template_idx: int) -> str:
    """Build natural-language input text stating all facts."""
    currency_cues = {
        "USD": ["USD", "dollars"],
        "EUR": ["EUR", "euros"],
        "GBP": ["GBP", "pounds"]
    }
    cue = currency_cues[currency][template_idx % 2]
    
    categories = [
        "Personnel", "Equipment", "Supplies", "Travel", "Publications",
        "Patient Costs", "Data Management", "Statistical Analysis",
        "Regulatory", "Site Fees", "Lab Services", "Imaging"
    ]
    
    templates = [
        lambda: f"Research budget in {cue}: " + 
                "; ".join([
                    f"{cat}: planned {format_amount(it['planned'], currency)}, disbursed {format_amount(it['disbursed'], currency)}"
                    for cat, it in zip(categories[:len(line_items)], line_items)
                ]) + ".",
        lambda: f"Budget ({cue})\n" + 
                "\n".join([
                    f"  Item {i+1}: allocated {format_amount(it['planned'], currency)}, spent {format_amount(it['disbursed'], currency)}"
                    for i, it in enumerate(line_items)
                ]),
        lambda: f"The study budget uses {cue}. " + 
                " " .join([
                    f"Category {i+1} was planned at {format_amount(it['planned'], currency)} with actual disbursement of {format_amount(it['disbursed'], currency)}."
                    for i, it in enumerate(line_items)
                ]),
        lambda: f"Budget summary ({cue}):\n" + 
                "\n".join([
                    f"  Line {i+1} | Planned: {format_amount(it['planned'], currency)} | Disbursed: {format_amount(it['disbursed'], currency)}"
                    for i, it in enumerate(line_items)
                ]),
        lambda: f"{cue} budget: " + 
                ", ".join([
                    f"planned {format_amount_plain(it['planned'])}, disbursed {format_amount_plain(it['disbursed'])}"
                    for it in line_items
                ]) + ".",
    ]
    
    return templates[template_idx % len(templates)]()


def generate_row(seed: str, n: int, sample_no: int) -> Dict[str, Any]:
    """Generate a single validation row."""
    data = derive_bytes(seed, n)
    
    currencies = ["USD", "EUR", "GBP"]
    currency = choose_from(data, currencies)
    
    num_items = 1 + (data[4] % 5)
    
    line_items = generate_line_items(data, num_items)
    
    template_idx = data[5] % 5
    
    input_text = build_input_text(currency, line_items, template_idx)
    
    facts = {
        "currency": currency,
        "line_items": line_items
    }
    
    id_suffix = hashlib.sha256(f"{seed}-{n}-id".encode()).hexdigest()[:12]
    row_id = f"v-{id_suffix}"
    
    return {
        "id": row_id,
        "sample_no": sample_no,
        "input": input_text,
        "facts": facts
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    
    seed = args.seed
    per_task = args.per_task
    
    sample_no = 52
    
    used_inputs = set()
    
    for n in range(per_task):
        max_retries = 100
        for attempt in range(max_retries):
            row = generate_row(seed, n * 100 + attempt, sample_no)
            normalized = ' '.join(row['input'].lower().split())
            if normalized not in used_inputs:
                used_inputs.add(normalized)
                print(json.dumps(row, ensure_ascii=False))
                break
        else:
            raise RuntimeError(f"Failed to generate unique input for row {n}")

if __name__ == "__main__":
    main()
