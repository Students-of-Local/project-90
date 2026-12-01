import argparse
import hashlib
import json
import sys
from typing import Any, Dict, List


def derive_bytes(seed: str, n: int, extra: str = "") -> bytes:
    return hashlib.sha256(f"{seed}-{n}-{extra}".encode()).digest()


def pick_from(data: bytes, choices: List[Any]) -> Any:
    idx = int.from_bytes(data[:4], 'big') % len(choices)
    return choices[idx]


def pick_multiple(data: bytes, choices: List[Any], min_count: int, max_count: int) -> List[Any]:
    count = min_count + (data[4] % (max_count - min_count + 1))
    shuffled = choices[:]
    for i in range(len(shuffled) - 1, 0, -1):
        j = data[(5 + i) % len(data)] % (i + 1)
        shuffled[i], shuffled[j] = shuffled[j], shuffled[i]
    return shuffled[:count]


def fmt_num(n: int, style: int) -> str:
    """Format a number with varying styles."""
    if style == 0:
        return str(n)
    elif style == 1:
        return f"${n:,}"
    elif style == 2:
        return f"${n:,}.00"
    elif style == 3:
        return f"{n:,}"
    elif style == 4:
        return f"{n:,} dollars"
    else:
        return f"USD {n:,}"


def fmt_pct(n: int, style: int) -> str:
    if style == 0:
        return f"{n}%"
    else:
        return f"{n} percent"


def generate_case(seed: str, case_num: int) -> Dict[str, Any]:
    base_hash = derive_bytes(seed, case_num)
    h = base_hash
    
    # Report title variations
    title_templates = [
        "{name} Report",
        "{name} Summary",
        "{name} Performance Report",
        "Report: {name}",
        "{name} - Operational Results",
        "Summary of {name}",
    ]
    title_names = [
        "Q1 Business Continuity",
        "Annual Operational Review",
        "Financial Performance",
        "Project Phoenix",
        "Resilience Program",
        "Continuity Planning",
        "Operational Excellence",
        "Risk Mitigation",
        "Recovery Strategy",
        "Business Resilience",
    ]
    title_template = pick_from(h, title_templates)
    title_name = pick_from(h[1:], title_names)
    report_title = title_template.format(name=title_name)
    
    # Period variations
    periods = [
        "Q1 2024",
        "Q2 2024",
        "Q3 2024",
        "Q4 2024",
        "FY 2024",
        "FY 2023",
        "January 2024",
        "February 2024",
        "March 2024",
        "H1 2024",
        "H2 2023",
        "Year End 2024",
        "January - March 2024",
        "October 2023 - March 2024",
    ]
    period = pick_from(h[2:], periods)
    
    # Objectives
    obj_names_pool = [
        "Reduce downtime",
        "Improve recovery time",
        "Increase test coverage",
        "Enhance vendor readiness",
        "Update documentation",
        "Train staff",
        "Validate backup systems",
        "Review risk assessments",
        "Optimize resource allocation",
        "Strengthen communication protocols",
    ]
    
    num_objectives = 1 + (h[3] % 4)  # 1-4 objectives
    obj_names = pick_multiple(h[4:], obj_names_pool, num_objectives, num_objectives)
    
    objectives = []
    for i, name in enumerate(obj_names):
        obj_hash = derive_bytes(seed, case_num, f"obj-{i}")
        target = 50 + (obj_hash[0] % 951)  # 50-1000
        actual = max(0, target - 200 + (obj_hash[1] % 401))  # target-200 to target+200
        
        # Ensure some are over, some under
        if obj_hash[2] % 3 == 0:
            actual = target + 50 + (obj_hash[3] % 150)
        elif obj_hash[2] % 3 == 1:
            actual = max(0, target - 50 - (obj_hash[3] % 150))
        
        objectives.append({
            "name": name,
            "target": float(target),
            "actual": float(actual)
        })
    
    # Budget and spend
    budget_hash = derive_bytes(seed, case_num, "budget")
    budget = 100000 + (int.from_bytes(budget_hash[:4], 'big') % 9000000)  # 100k - 9.1M
    spend_hash = derive_bytes(seed, case_num, "spend")
    spend = max(0, budget - 500000 + (int.from_bytes(spend_hash[:4], 'big') % 1000000))  # budget-500k to budget+500k
    
    # Accomplishments
    accomplishment_pool = [
        "Completed all scheduled disaster recovery tests",
        "Reduced mean time to recovery by 35 percent",
        "Achieved 99.9 percent uptime for critical systems",
        "Updated business impact analysis for all departments",
        "Trained 200 employees on emergency procedures",
        "Established alternate processing site",
        "Implemented automated failover for key applications",
        "Completed vendor continuity assessments",
        "Reduced recovery point objective to under 1 hour",
        "Published updated continuity plan to all stakeholders",
    ]
    num_accomp = 1 + (h[5] % 4)  # 1-4 accomplishments
    accomplishments = pick_multiple(h[6:], accomplishment_pool, num_accomp, num_accomp)
    
    # Build facts object
    facts = {
        "report_title": report_title,
        "period": period,
        "objectives": objectives,
        "budget": float(budget),
        "spend": float(spend),
        "accomplishments": accomplishments
    }
    
    # Now build input text with varying layouts
    layout_hash = derive_bytes(seed, case_num, "layout")
    layout_style = layout_hash[0] % 6
    
    # Number formatting styles
    num_style = layout_hash[1] % 5
    pct_style = layout_hash[2] % 2
    
    sections = []
    
    # Title section
    title_labels = ["Report Title:", "Title:", "Report:", "Subject:", "Name:"]
    title_label = pick_from(layout_hash[3:], title_labels)
    sections.append(f"{title_label} {report_title}")
    
    # Period section
    period_labels = ["Period:", "Reporting Period:", "Timeframe:", "Coverage Period:", "Date Range:"]
    period_label = pick_from(layout_hash[4:], period_labels)
    sections.append(f"{period_label} {period}")
    
    # Objectives section
    obj_labels = ["Objectives:", "Goals:", "Targets:", "Key Objectives:", "Performance Targets:"]
    obj_label = pick_from(layout_hash[5:], obj_labels)
    obj_lines = [obj_label]
    for i, obj in enumerate(objectives):
        target_str = fmt_num(int(obj['target']), num_style)
        actual_str = fmt_num(int(obj['actual']), num_style)
        obj_formats = [
            f"  {i+1}. {obj['name']} - Target: {target_str}, Actual: {actual_str}",
            f"  - {obj['name']}: target {target_str}, actual {actual_str}",
            f"  {i+1}) {obj['name']} (target: {target_str}, actual: {actual_str})",
            f"  * {obj['name']} | Target: {target_str} | Actual: {actual_str}",
        ]
        obj_lines.append(pick_from(derive_bytes(seed, case_num, f"objfmt-{i}"), obj_formats))
    sections.append("\n".join(obj_lines))
    
    # Budget section
    budget_labels = ["Budget:", "Allocated Budget:", "Approved Budget:", "Total Budget:", "Funding:"]
    budget_label = pick_from(layout_hash[6:], budget_labels)
    budget_str = fmt_num(budget, num_style)
    sections.append(f"{budget_label} {budget_str}")
    
    # Spend section
    spend_labels = ["Spend:", "Actual Spend:", "Expenditure:", "Total Spend:", "Amount Spent:"]
    spend_label = pick_from(layout_hash[7:], spend_labels)
    spend_str = fmt_num(spend, num_style)
    sections.append(f"{spend_label} {spend_str}")
    
    # Accomplishments section
    acc_labels = ["Accomplishments:", "Key Achievements:", "Results:", "Highlights:", "Notable Accomplishments:"]
    acc_label = pick_from(layout_hash[8:], acc_labels)
    acc_lines = [acc_label]
    for i, acc in enumerate(accomplishments):
        acc_formats = [
            f"  {i+1}. {acc}",
            f"  - {acc}",
            f"  * {acc}",
            f"  {i+1}) {acc}",
        ]
        acc_lines.append(pick_from(derive_bytes(seed, case_num, f"accfmt-{i}"), acc_formats))
    sections.append("\n".join(acc_lines))
    
    # Reorder sections based on layout style
    if layout_style == 0:
        # Standard order
        pass
    elif layout_style == 1:
        # Budget first
        sections = [sections[3], sections[4], sections[0], sections[1], sections[2], sections[5]]
    elif layout_style == 2:
        # Accomplishments first
        sections = [sections[5], sections[0], sections[1], sections[2], sections[3], sections[4]]
    elif layout_style == 3:
        # Objectives, accomplishments, then budget
        sections = [sections[2], sections[5], sections[0], sections[1], sections[3], sections[4]]
    elif layout_style == 4:
        # Period, title, then rest
        sections = [sections[1], sections[0], sections[2], sections[3], sections[4], sections[5]]
    elif layout_style == 5:
        # Mixed with blank lines
        new_sections = []
        for i, s in enumerate(sections):
            new_sections.append(s)
            if i in [1, 3]:
                new_sections.append("")
        sections = new_sections
    
    input_text = "\n\n".join(sections)
    
    # Generate unique ID
    id_hash = derive_bytes(seed, case_num, "id")
    id_suffix = "".join(chr(ord('a') + (b % 26)) for b in id_hash[:8])
    case_id = f"v-{id_suffix}-{case_num:02d}"
    
    return {
        "id": case_id,
        "sample_no": 170,
        "input": input_text,
        "facts": facts
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    
    if args.per_task != 10:
        print(f"Expected --per-task 10, got {args.per_task}", file=sys.stderr)
        sys.exit(1)
    
    seen_inputs = set()
    for i in range(args.per_task):
        case = generate_case(args.seed, i)
        # Normalize input for uniqueness check
        normalized = " ".join(case["input"].lower().split())
        if normalized in seen_inputs:
            # This shouldn't happen with good seeding, but guard anyway
            continue
        seen_inputs.add(normalized)
        print(json.dumps(case, ensure_ascii=False))


if __name__ == "__main__":
    main()
