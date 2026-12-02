import argparse
import hashlib
import json
import sys
from typing import Any, Dict, List


def derive_bytes(seed: str, n: int, length: int = 32) -> bytes:
    """Derive deterministic bytes from seed and index."""
    h = hashlib.sha256(f"{seed}-{n}".encode())
    return h.digest()


def derive_int(seed: str, n: int, max_val: int) -> int:
    """Derive a deterministic integer in [0, max_val)."""
    b = derive_bytes(seed, n, 8)
    val = int.from_bytes(b[:8], 'little')
    return val % max_val


def derive_choice(seed: str, n: int, choices: List[Any]) -> Any:
    """Derive a deterministic choice from a list."""
    idx = derive_int(seed, n, len(choices))
    return choices[idx]


def derive_bool(seed: str, n: int) -> bool:
    """Derive a deterministic boolean."""
    return derive_int(seed, n, 2) == 1


def derive_string(seed: str, n: int, length: int = 8) -> str:
    """Derive a deterministic alphanumeric string."""
    b = derive_bytes(seed, n, length)
    chars = []
    for byte in b:
        c = byte % 36
        if c < 26:
            chars.append(chr(ord('a') + c))
        else:
            chars.append(str(c - 26))
    return ''.join(chars[:length])


def format_delivered(count: int) -> str:
    """Format delivered count with varied wording."""
    patterns = [
        f"{count} deliverable{'s' if count != 1 else ''} delivered",
        f"delivered: {count}",
        f"{count} of {count + derive_int('fixed', count, 5)} deliverables delivered",
        f"completed deliverables: {count}",
        f"{count} items delivered",
    ]
    return derive_choice('fixed', count, patterns)


def format_status(status: str, milestone_name: str, idx: int) -> str:
    """Format milestone status with varied wording using cues."""
    cues_map = {
        'on_time': ["completed on time", "on time", "on schedule", "met deadline"],
        'late': ["completed late", "late", "overdue", "missed deadline"],
        'pending': ["pending", "not yet started", "in progress", "awaiting start"],
    }
    base_cues = cues_map[status]
    # Add some variations
    variations = []
    for cue in base_cues:
        variations.append(f"{milestone_name}: {cue}")
        variations.append(f"{cue} - {milestone_name}")
        variations.append(f"Status: {cue} ({milestone_name})")
        variations.append(f"{milestone_name} - {cue}")
    return derive_choice('fixed', idx * 100 + hash(status) % 1000, variations)


def generate_milestone_text(milestones: List[Dict], layout_style: int) -> str:
    """Generate text describing milestones with varied layout."""
    if layout_style == 0:
        # Bulleted list
        lines = []
        for i, m in enumerate(milestones):
            lines.append(f"  - {m['text']}")
        return "Milestones:\n" + "\n".join(lines)
    elif layout_style == 1:
        # Numbered list
        lines = []
        for i, m in enumerate(milestones):
            lines.append(f"  {i+1}. {m['text']}")
        return "Milestones:\n" + "\n".join(lines)
    elif layout_style == 2:
        # Paragraph style
        parts = [m['text'] for m in milestones]
        return "Milestones: " + "; " + "; ".join(parts) + "."
    elif layout_style == 3:
        # Table-like
        lines = ["Milestone | Status | Deliverables"]
        for m in milestones:
            lines.append(f"{m['name']} | {m['status_text']} | {m['delivered_text']}")
        return "\n".join(lines)
    elif layout_style == 4:
        # Colon-separated
        parts = []
        for m in milestones:
            parts.append(f"{m['name']}: {m['status_text']}, {m['delivered_text']}")
        return "Milestones: " + "; ".join(parts)
    else:
        # Mixed format
        lines = []
        for i, m in enumerate(milestones):
            if i % 2 == 0:
                lines.append(f"* {m['text']}")
            else:
                lines.append(f"  {m['text']}")
        return "Project milestones:\n" + "\n".join(lines)


def generate_case(seed: str, case_num: int, sample_no: int) -> Dict:
    """Generate a single validation case."""
    # Determine number of milestones (1-6)
    num_milestones = derive_int(seed, case_num * 10, 6) + 1
    
    # Project name variations
    project_types = [
        "Project", "Initiative", "Program", "Engagement", "Deployment",
        "Rollout", "Migration", "Upgrade", "Implementation", "Development"
    ]
    project_adjectives = [
        "Alpha", "Beta", "Gamma", "Delta", "Core", "Strategic",
        "Critical", "Phase", "NextGen", "Legacy", "Cloud", "Data"
    ]
    project_nouns = [
        "Phoenix", "Atlas", "Horizon", "Nexus", "Vertex", "Apex",
        "Summit", "Beacon", "Catalyst", "Momentum", "Velocity", "Quantum"
    ]
    
    ptype = derive_choice(seed, case_num * 100, project_types)
    padj = derive_choice(seed, case_num * 100 + 1, project_adjectives)
    pnoun = derive_choice(seed, case_num * 100 + 2, project_nouns)
    project_name = f"{ptype} {padj} {pnoun}"
    
    # Generate milestones
    milestone_facts = []
    milestone_texts = []
    
    status_values = ['on_time', 'late', 'pending']
    status_cues = {
        'on_time': ["completed on time", "on time", "on schedule"],
        'late': ["completed late", "late", "overdue"],
        'pending': ["pending", "not yet started", "in progress"],
    }
    
    for i in range(num_milestones):
        # Milestone name
        m_types = ["Phase", "Stage", "Gate", "Checkpoint", "Milestone", "Deliverable"]
        m_type = derive_choice(seed, case_num * 1000 + i * 10, m_types)
        m_num = i + 1
        m_name = f"{m_type} {m_num}"
        
        # Status - ensure variety across cases
        status_idx = derive_int(seed, case_num * 1000 + i * 10 + 1, len(status_values))
        status = status_values[status_idx]
        
        # Delivered count (0-10)
        delivered = derive_int(seed, case_num * 1000 + i * 10 + 2, 11)
        
        # Format status text using cues
        cue = derive_choice(seed, case_num * 1000 + i * 10 + 3, status_cues[status])
        status_text = f"{m_name}: {cue}"
        
        # Format delivered text
        delivered_text = format_delivered(delivered)
        
        # Combined text for this milestone
        milestone_text = f"{status_text}, {delivered_text}"
        
        milestone_facts.append({
            "name": m_name,
            "status": status,
            "delivered_count": delivered
        })
        
        milestone_texts.append({
            "name": m_name,
            "text": milestone_text,
            "status_text": status_text,
            "delivered_text": delivered_text
        })
    
    # Choose layout style
    layout_style = derive_int(seed, case_num * 10000, 6)
    milestones_text = generate_milestone_text(milestone_texts, layout_style)
    
    # Build input text with varied structure
    intro_patterns = [
        f"Project: {project_name}",
        f"Project name: {project_name}",
        f"Tracking {project_name}",
        f"Status report for {project_name}",
        f"{project_name} - Milestone Tracking",
    ]
    intro = derive_choice(seed, case_num * 100000, intro_patterns)
    
    # Add some extra context sometimes
    extra_contexts = [
        "",
        "\nWeekly status update.",
        "\nPrepared for steering committee.",
        "\nAs of current reporting period.",
        "\nReview date: " + f"2024-{derive_int(seed, case_num+500, 12)+1:02d}-{derive_int(seed, case_num+501, 28)+1:02d}",
    ]
    extra = derive_choice(seed, case_num * 100000 + 1, extra_contexts)
    
    # Combine
    if layout_style in [3, 4]:
        input_text = f"{intro}{extra}\n\n{milestones_text}"
    else:
        input_text = f"{intro}{extra}\n\n{milestones_text}"
    
    # Build facts
    facts = {
        "project_name": project_name,
        "milestones": milestone_facts
    }
    
    # Generate unique ID
    id_suffix = derive_string(seed, case_num * 1000000, 8)
    case_id = f"v-{sample_no}-{id_suffix}"
    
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
    
    # Family has only sample_no 218
    sample_no = 218
    
    for case_num in range(per_task):
        case = generate_case(seed, case_num, sample_no)
        print(json.dumps(case, ensure_ascii=False))


if __name__ == '__main__':
    main()