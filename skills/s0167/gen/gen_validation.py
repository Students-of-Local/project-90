import argparse
import hashlib
import json
import sys
from typing import Dict, Any, List


def derive_bytes(seed: str, n: int, extra: str = "") -> bytes:
    """Derive deterministic bytes from seed, n, and optional extra context."""
    return hashlib.sha256(f"{seed}-{n}-{extra}".encode()).digest()


def derive_int(seed: str, n: int, extra: str = "", max_val: int = 2**31 - 1) -> int:
    """Derive a deterministic integer in [0, max_val]."""
    b = derive_bytes(seed, n, extra)
    return int.from_bytes(b[:8], 'big') % (max_val + 1)


def derive_float(seed: str, n: int, extra: str = "", min_val: float = 0.0, max_val: float = 100.0) -> float:
    """Derive a deterministic float in [min_val, max_val]."""
    b = derive_bytes(seed, n, extra)
    val = int.from_bytes(b[:8], 'big') / (2**64 - 1)
    return min_val + val * (max_val - min_val)


def choose(seed: str, n: int, choices: List[Any], extra: str = "") -> Any:
    """Choose deterministically from a list."""
    idx = derive_int(seed, n, extra, len(choices) - 1)
    return choices[idx]


def format_currency(value: float) -> str:
    """Format a currency value in various styles."""
    styles = [
        lambda v: f"${v:,.2f}",
        lambda v: f"USD {v:,.2f}",
        lambda v: f"{v:,.2f} USD",
        lambda v: f"$ {v:,.2f}",
        lambda v: f"{v:.2f} dollars",
    ]
    return styles[0](value)  # We'll vary this via choice in main


def format_percent(value: float) -> str:
    """Format a percentage in various styles."""
    # Will be chosen dynamically
    pass


def generate_shipment_id(seed: str, n: int) -> str:
    """Generate a varied shipment identifier."""
    patterns = [
        lambda: f"SHIP-{derive_int(seed, n, 'sid1', 99999):05d}",
        lambda: f"SHP{derive_int(seed, n, 'sid2', 999999):06d}",
        lambda: f"CNTR-{derive_int(seed, n, 'sid3', 9999):04d}-{derive_int(seed, n, 'sid3b', 99):02d}",
        lambda: f"BILL{derive_int(seed, n, 'sid4', 99999999):08d}",
        lambda: f"REF-{derive_int(seed, n, 'sid5', 999):03d}-{derive_int(seed, n, 'sid5b', 9999):04d}",
        lambda: f"LOAD_{derive_int(seed, n, 'sid6', 999999):06d}",
        lambda: f"PKG{derive_int(seed, n, 'sid7', 99999):05d}X",
        lambda: f"FRT-{derive_int(seed, n, 'sid8', 999):03d}{derive_int(seed, n, 'sid8b', 9999):04d}",
    ]
    return choose(seed, n, patterns, 'sidpattern')()


def generate_declared_value(seed: str, n: int) -> float:
    """Generate a declared value in USD."""
    # Range from $50 to $500,000
    base = derive_float(seed, n, 'dval', 50.0, 500000.0)
    # Round to 2 decimal places
    return round(base, 2)


def generate_rate(seed: str, n: int, extra: str) -> float:
    """Generate a duty/tariff rate percentage."""
    # Rates from 0.5% to 25%
    return round(derive_float(seed, n, extra, 0.5, 25.0), 2)


def format_input(seed: str, n: int, shipment_id: str, declared_value: float,
                 duty_rate: float, tariff_rate: float) -> str:
    """Generate varied input text stating all facts."""
    
    # Currency format variations
    currency_formats = [
        lambda v: f"${v:,.2f}",
        lambda v: f"USD {v:,.2f}",
        lambda v: f"{v:,.2f} USD",
        lambda v: f"$ {v:,.2f}",
        lambda v: f"{v:,.2f} dollars",
    ]
    
    # Duty rate phrasing variations
    duty_phrasings = [
        lambda r: f"duty rate of {r}%",
        lambda r: f"{r} percent duty",
        lambda r: f"ad valorem duty: {r}%",
        lambda r: f"duty at {r}%",
        lambda r: f"{r}% customs duty",
    ]
    
    # Tariff rate phrasing variations
    tariff_phrasings = [
        lambda r: f"tariff rate of {r}%",
        lambda r: f"additional tariff: {r} percent",
        lambda r: f"tariff at {r}%",
        lambda r: f"{r}% import tariff",
        lambda r: f"supplementary tariff of {r}%",
    ]
    
    # Shipment ID label variations
    id_labels = [
        "Shipment ID",
        "Shipment reference",
        "Consignment number",
        "Bill of lading",
        "Reference",
        "Tracking number",
    ]
    
    # Declared value label variations
    value_labels = [
        "Declared value",
        "Customs value",
        "Declared customs value",
        "Value for duty",
        "Invoice value",
        "CIF value",
    ]
    
    # Layout variations: order of fields
    layouts = [
        # Layout 0: ID, Value, Duty, Tariff
        lambda: f"{id_label}: {shipment_id}\n{value_label}: {currency_fmt}\n{duty_phrase}\n{tariff_phrase}",
        # Layout 1: Value, ID, Tariff, Duty
        lambda: f"{value_label}: {currency_fmt}\n{id_label}: {shipment_id}\n{tariff_phrase}\n{duty_phrase}",
        # Layout 2: All on one line with semicolons
        lambda: f"{id_label}: {shipment_id}; {value_label}: {currency_fmt}; {duty_phrase}; {tariff_phrase}",
        # Layout 3: All on one line with commas
        lambda: f"{id_label} {shipment_id}, {value_label} {currency_fmt}, {duty_phrase}, {tariff_phrase}",
        # Layout 4: Duty, Tariff, ID, Value
        lambda: f"{duty_phrase}\n{tariff_phrase}\n{id_label}: {shipment_id}\n{value_label}: {currency_fmt}",
        # Layout 5: Narrative style
        lambda: f"For {id_label.lower()} {shipment_id}, the {value_label.lower()} is {currency_fmt} with a {duty_phrase.lower()} and {tariff_phrase.lower()}.",
        # Layout 6: Table-like
        lambda: f"{id_label}: {shipment_id}\t{value_label}: {currency_fmt}\tDuty: {duty_rate}%\tTariff: {tariff_rate}%",
        # Layout 7: Mixed case and abbreviations
        lambda: f"Shpmt {shipment_id} | Val: {currency_fmt} | Duty {duty_rate}% | Tariff {tariff_rate}%",
    ]
    
    currency_fmt = choose(seed, n, currency_formats, 'currency') (declared_value)
    duty_phrase = choose(seed, n, duty_phrasings, 'dutyphrase') (duty_rate)
    tariff_phrase = choose(seed, n, tariff_phrasings, 'tariffphrase') (tariff_rate)
    id_label = choose(seed, n, id_labels, 'idlabel')
    value_label = choose(seed, n, value_labels, 'valuelabel')
    layout = choose(seed, n, layouts, 'layout')
    
    return layout()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    
    seed = args.seed
    per_task = args.per_task
    
    if per_task != 10:
        print(f"Expected --per-task 10, got {per_task}", file=sys.stderr)
        sys.exit(1)
    
    sample_no = 167
    
    for i in range(per_task):
        row_n = i + 1
        
        shipment_id = generate_shipment_id(seed, row_n)
        declared_value = generate_declared_value(seed, row_n)
        duty_rate = generate_rate(seed, row_n, 'duty')
        tariff_rate = generate_rate(seed, row_n, 'tariff')
        
        input_text = format_input(seed, row_n, shipment_id, declared_value, duty_rate, tariff_rate)
        
        # Verify all facts are stated in input
        # Check shipment_id appears
        if shipment_id not in input_text:
            raise ValueError(f"shipment_id {shipment_id} not in input")
        
        # Check declared_value appears in some form
        val_str = f"{declared_value:,.2f}"
        val_str_nocomma = f"{declared_value:.2f}"
        if val_str not in input_text and val_str_nocomma not in input_text and f"{declared_value:.2f}" not in input_text:
            # Check dollar format
            if f"${declared_value:,.2f}" not in input_text and f"USD {declared_value:,.2f}" not in input_text:
                raise ValueError(f"declared_value {declared_value} not in input: {input_text}")
        
        # Check duty rate appears
        duty_str_pct = f"{duty_rate}%"
        duty_str_pct_spaced = f"{duty_rate} %"
        duty_str_word = f"{duty_rate} percent"
        if duty_str_pct not in input_text and duty_str_pct_spaced not in input_text and duty_str_word not in input_text:
            raise ValueError(f"duty_rate {duty_rate} not in input: {input_text}")
        
        # Check tariff rate appears
        tariff_str_pct = f"{tariff_rate}%"
        tariff_str_pct_spaced = f"{tariff_rate} %"
        tariff_str_word = f"{tariff_rate} percent"
        if tariff_str_pct not in input_text and tariff_str_pct_spaced not in input_text and tariff_str_word not in input_text:
            raise ValueError(f"tariff_rate {tariff_rate} not in input: {input_text}")
        
        facts = {
            "shipment_id": shipment_id,
            "declared_value": declared_value,
            "duty_rate_percent": duty_rate,
            "tariff_rate_percent": tariff_rate
        }
        
        # Generate unique ID
        id_suffix = f"t{sample_no}-{row_n:02d}"
        if len(id_suffix) > 40:
            id_suffix = id_suffix[:40]
        row_id = f"v-{id_suffix}"
        
        output = {
            "id": row_id,
            "sample_no": sample_no,
            "input": input_text,
            "facts": facts
        }
        
        print(json.dumps(output, ensure_ascii=False))

if __name__ == "__main__":
    main()
