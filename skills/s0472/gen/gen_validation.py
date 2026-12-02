import argparse
import hashlib
import json
import sys
from typing import Dict, List, Any, Tuple


def sha256_bytes(seed: str, n: int) -> bytes:
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()

def choice_from_bytes(data: bytes, options: List[Any]) -> Any:
    idx = int.from_bytes(data[:4], 'big') % len(options)
    return options[idx]

def int_from_bytes(data: bytes, offset: int, max_val: int) -> int:
    return int.from_bytes(data[offset:offset+4], 'big') % max_val

def generate_values(data: bytes, count: int, base: float, spread: float) -> List[float]:
    vals = []
    for i in range(count):
        offset = (i * 4) % (len(data) - 4)
        val = base + (int.from_bytes(data[offset:offset+4], 'big') / 0xFFFFFFFF) * spread * 2 - spread
        vals.append(round(val, 2))
    return vals

def format_value(v: float) -> str:
    if v == int(v):
        return str(int(v))
    return f"{v:.2f}"


def make_input_doc(report_title: str, statistic_label: str, values: List[float], 
                   chart_type: str, x_label: str, y_label: str, 
                   case_num: int, data: bytes) -> str:
    """Create a realistic work artifact document containing all facts."""
    
    # Map enums to their cue phrases for natural language
    title_cues = {
        "Panel Load Test Report": ["panel load test", "Panel Load Test"],
        "Conductor Continuity Report": ["continuity test", "Conductor Continuity"],
        "Circuit Breaker Trip Report": ["breaker trip analysis", "Circuit Breaker Trip"]
    }
    stat_cues = {
        "mean": ["average", "mean"],
        "total": ["total", "sum"],
        "maximum": ["peak", "maximum"]
    }
    chart_cues = {
        "bar": ["bar chart"],
        "line": ["line chart"],
        "pie": ["pie chart"]
    }
    x_cues = {
        "Circuit": ["circuit", "circuit number"],
        "Date": ["date", "test date"],
        "Panel": ["panel", "panel ID"]
    }
    y_cues = {
        "Load (A)": ["load in amps", "amps"],
        "Count": ["count"],
        "Voltage (V)": ["volts", "voltage"]
    }
    
    # Pick specific cue phrases using hash
    title_phrase = choice_from_bytes(data[0:4], title_cues[report_title])
    stat_phrase = choice_from_bytes(data[4:8], stat_cues[statistic_label])
    chart_phrase = choice_from_bytes(data[8:12], chart_cues[chart_type])
    x_phrase = choice_from_bytes(data[12:16], x_cues[x_label])
    y_phrase = choice_from_bytes(data[16:20], y_cues[y_label])
    
    # Generate measurement log entries
    num_readings = len(values)
    log_lines = []
    
    if x_label == "Circuit":
        for i, v in enumerate(values):
            circuit_id = f"CKT-{100 + i}"
            log_lines.append(f"  {circuit_id}: {format_value(v)} {y_phrase}")
    elif x_label == "Date":
        base_day = 1 + (int.from_bytes(data[20:24], 'big') % 28)
        for i, v in enumerate(values):
            day = base_day + i
            month = 1 + (int.from_bytes(data[24:28], 'big') % 12)
            log_lines.append(f"  2024-{month:02d}-{day:02d}: {format_value(v)} {y_phrase}")
    else:  # Panel
        for i, v in enumerate(values):
            panel_id = f"PNL-{chr(65 + (i % 26))}{1 + (i // 26)}"
            log_lines.append(f"  {panel_id}: {format_value(v)} {y_phrase}")
    
    log_text = "\n".join(log_lines)
    
    # Create document with varying structure
    doc_templates = [
        # Template 1: Formal test report format
        f"""ELECTRICAL TEST LOG - JOB #{2000 + case_num}
Report Type: {title_phrase.title()}
Prepared by: Drafting Dept.
Date: 2024-{1 + (case_num % 12):02d}-{1 + (case_num % 28):02d}

Measurement Data:
{log_text}

Request: Compute the {stat_phrase} of recorded {y_phrase}.
Chart Required: {chart_phrase.title()} with {x_phrase} on X-axis, {y_phrase} on Y-axis.
""",
        
        # Template 2: Field notebook style
        f"""Field Measurement Record #{case_num:03d}
{title_phrase.title()} - Shift {['A','B','C'][case_num % 3]}
Tech: J. Rivera | Station: {['Substation 4','Substation 7','Plant 2'][case_num % 3]}

Readings by {x_phrase}:
{log_text}

Action Items:
- Calculate {stat_phrase} {y_phrase}
- Generate {chart_phrase} ({x_phrase} vs {y_phrase})
""",
        
        # Template 3: Work order attachment
        f"""WORK ORDER WO-{5000 + case_num} ATTACHMENT
{title_phrase.title()}
Location: Building {['Alpha','Beta','Gamma'][case_num % 3]}

Data Table:
{log_text}

Deliverables:
1. Statistical summary: {stat_phrase.capitalize()} {y_phrase}
2. Visualization: {chart_phrase.capitalize()} plotting {x_phrase} vs {y_phrase}
""",
        
        # Template 4: Email/memo format
        f"""From: Electrical Engineering
To: Drafting Services
Re: {title_phrase.title()} Data Package #{case_num}

Please prepare report with the following measurements:
{log_text}

Required analysis: {stat_phrase.capitalize()} {y_phrase}
Required chart: {chart_phrase.capitalize()} ({x_phrase} on horizontal, {y_phrase} on vertical)
""",
        
        # Template 5: Spreadsheet export style
        f"""EXPORT: {title_phrase.upper()} - RECORD SET {case_num}
Columns: {x_phrase}, {y_phrase}
Rows:
{log_text}

Post-process: {stat_phrase} aggregation, {chart_phrase} output
"""
    ]
    
    template_idx = int.from_bytes(data[28:32], 'big') % len(doc_templates)
    return doc_templates[template_idx].strip()


def generate_case(seed: str, case_num: int, sample_no: int) -> Dict[str, Any]:
    """Generate a single validation case."""
    data = sha256_bytes(seed, case_num)
    
    # Enum options
    report_titles = ["Panel Load Test Report", "Conductor Continuity Report", "Circuit Breaker Trip Report"]
    stat_labels = ["mean", "total", "maximum"]
    chart_types = ["bar", "line", "pie"]
    x_labels = ["Circuit", "Date", "Panel"]
    y_labels = ["Load (A)", "Count", "Voltage (V)"]
    
    # Select enums using hash - ensure variety across cases
    report_title = choice_from_bytes(data[0:4], report_titles)
    statistic_label = choice_from_bytes(data[4:8], stat_labels)
    chart_type = choice_from_bytes(data[8:12], chart_types)
    x_label = choice_from_bytes(data[12:16], x_labels)
    y_label = choice_from_bytes(data[16:20], y_labels)
    
    # Generate values appropriate to the context
    num_values = 5 + (int.from_bytes(data[20:24], 'big') % 6)  # 5-10 values
    
    if y_label == "Load (A)":
        base, spread = 50.0, 40.0  # 10-90 amps
    elif y_label == "Voltage (V)":
        base, spread = 240.0, 100.0  # 140-340 volts
    else:  # Count
        base, spread = 10.0, 15.0  # 0-25 count
    
    values = generate_values(data[24:], num_values, base, spread)
    
    # Ensure non-negative for Count
    if y_label == "Count":
        values = [max(0, v) for v in values]
    
    # Create input document
    input_text = make_input_doc(report_title, statistic_label, values, 
                                 chart_type, x_label, y_label, case_num, data)
    
    # Build facts object
    facts = {
        "report_title": report_title,
        "statistic_label": statistic_label,
        "values": values,
        "chart_type": chart_type,
        "x_label": x_label,
        "y_label": y_label
    }
    
    # Generate unique ID
    id_hash = hashlib.sha256(f"{seed}-v-{case_num}".encode()).hexdigest()[:8]
    case_id = f"v-t{sample_no}-{id_hash}"
    
    return {
        "id": case_id,
        "sample_no": sample_no,
        "input": input_text,
        "facts": facts
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    
    seed = args.seed
    per_task = args.per_task
    
    # Family has only sample_no 472
    sample_nos = [472]
    
    # Generate cases for each sample_no
    all_cases = []
    seen_inputs = set()
    
    for sample_no in sample_nos:
        for i in range(per_task):
            case = generate_case(seed, i, sample_no)
            
            # Check uniqueness (lowercase, fold whitespace)
            normalized = ' '.join(case['input'].lower().split())
            if normalized in seen_inputs:
                # Regenerate with different parameters by using a different sub-seed
                retry_data = sha256_bytes(seed, i + 1000)
                # We'll just offset the case_num for retry
                case = generate_case(seed, i + 1000, sample_no)
                normalized = ' '.join(case['input'].lower().split())
            
            seen_inputs.add(normalized)
            all_cases.append(case)
    
    # Output as JSONL
    for case in all_cases:
        print(json.dumps(case, ensure_ascii=False))

if __name__ == '__main__':
    main()
