import argparse
import hashlib
import json
import sys
from typing import List, Dict, Any


def derive_bytes(seed: str, n: int, length: int = 32) -> bytes:
    """Derive deterministic bytes from seed and index."""
    h = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return h[:length]

def derive_int(seed: str, n: int, max_val: int) -> int:
    """Derive deterministic integer in [0, max_val)."""
    b = derive_bytes(seed, n, 8)
    val = int.from_bytes(b, 'big')
    return val % max_val

def derive_choice(seed: str, n: int, choices: List[Any]) -> Any:
    """Derive deterministic choice from list."""
    return choices[derive_int(seed, n, len(choices))]

def derive_unique_int(seed: str, n: int, used: set, max_val: int) -> int:
    """Derive integer not in used set."""
    for offset in range(max_val):
        val = derive_int(f"{seed}-unique", n * max_val + offset, max_val)
        if val not in used:
            return val
    return derive_int(seed, n, max_val)


CATEGORIES = [
    "requirement",
    "interface",
    "data_model",
    "prerequisite",
    "install_step",
    "configuration",
    "verification",
    "contact",
    "license",
    "known_issue",
    "backup_schedule",
]

CATEGORY_CUES = {
    "requirement": ["Requirement", "Design requirement"],
    "interface": ["Interface", "API contract"],
    "data_model": ["Data model", "Schema"],
    "prerequisite": ["Prerequisite", "Before you install"],
    "install_step": ["Install step", "Installation step"],
    "configuration": ["Configuration", "Config setting"],
    "verification": ["Verification", "Post-install check"],
    "contact": ["Contact", "Support owner"],
    "license": ["License", "Licensing"],
    "known_issue": ["Known issue", "Limitation"],
    "backup_schedule": ["Backup schedule", "Backup"],
}

STATUSES = ["confirmed", "draft"]
STATUS_CUES = {
    "confirmed": ["confirmed", "approved", "signed off"],
    "draft": ["draft", "TBD", "unreviewed"],
}

SYSTEM_NAMES = [
    "Orion Platform",
    "Nexus Core",
    "Apex Gateway",
    "Vantage Mesh",
    "Quantum Link",
    "Sentinel Node",
    "Horizon Bridge",
    "Catalyst Hub",
    "Vertex Flow",
    "Meridian Stack",
    "Polaris Grid",
    "Eclipse Fabric",
]

DOC_VERSIONS = [
    "v1.0", "v1.1", "v1.2", "v2.0", "v2.1", "v2.3",
    "v3.0", "v3.1-beta", "v4.0-rc1", "v4.0",
]

NOTE_TEMPLATES = {
    "requirement": [
        "The system shall support {detail}.",
        "System must provide {detail} for all tenants.",
        "A {detail} capability is required.",
        "Design requirement: {detail}.",
    ],
    "interface": [
        "{detail} via REST endpoint.",
        "API contract specifies {detail}.",
        "Interface exposes {detail} through gRPC.",
        "The {detail} interface uses JSON over HTTP.",
    ],
    "data_model": [
        "Data model includes {detail}.",
        "Schema defines {detail} with validation rules.",
        "The {detail} entity uses UUID primary keys.",
        "Data model: {detail} stored in partitioned tables.",
    ],
    "prerequisite": [
        "Before you install, ensure {detail}.",
        "Prerequisite: {detail} must be configured.",
        "{detail} is required before deployment.",
        "Installation requires {detail} to be present.",
    ],
    "install_step": [
        "Install step: run {detail}.",
        "Installation step executes {detail}.",
        "Run {detail} to deploy the service.",
        "Execute {detail} during setup.",
    ],
    "configuration": [
        "Configuration sets {detail}.",
        "Config setting for {detail} defaults to true.",
        "Adjust {detail} in the YAML file.",
        "Configuration: {detail} via environment variables.",
    ],
    "verification": [
        "Verification: confirm {detail}.",
        "Post-install check validates {detail}.",
        "Verify {detail} after deployment.",
        "Run {detail} to confirm health.",
    ],
    "contact": [
        "Contact: {detail} for escalations.",
        "Support owner is {detail}.",
        "Reach {detail} for operational issues.",
        "Primary contact: {detail}.",
    ],
    "license": [
        "License: {detail} applies.",
        "Licensing uses {detail} model.",
        "The {detail} license covers redistribution.",
        "License term: {detail}.",
    ],
    "known_issue": [
        "Known issue: {detail}.",
        "Limitation: {detail} under load.",
        "Known issue with {detail} in v1.",
        "Workaround for {detail} documented.",
    ],
    "backup_schedule": [
        "Backup schedule runs {detail}.",
        "Backup at {detail} daily.",
        "Scheduled backup: {detail}.",
        "Backup schedule uses {detail} retention.",
    ],
}

NOTE_DETAILS = {
    "requirement": [
        "multi-region failover",
        "end-to-end encryption",
        "audit logging for all mutations",
        "rate limiting per client",
        "real-time metrics streaming",
    ],
    "interface": [
        "user provisioning",
        "billing event ingestion",
        "configuration distribution",
        "health status reporting",
        "bulk data export",
    ],
    "data_model": [
        "tenant isolation boundaries",
        "versioned resource snapshots",
        "policy evaluation cache",
        "audit trail entries",
        "deployment manifest records",
    ],
    "prerequisite": [
        "Kubernetes 1.28+",
        "PostgreSQL 15 with pgvector",
        "Redis 7 cluster mode",
        "valid TLS certificates",
        "IAM roles for service accounts",
    ],
    "install_step": [
        "helm install with values.yaml",
        "terraform apply -auto-approve",
        "kubectl apply -f manifests/",
        "ansible-playbook site.yml",
        "./scripts/bootstrap.sh",
    ],
    "configuration": [
        "log level DEBUG",
        "cache TTL 300 seconds",
        "max connections 500",
        "feature flag new-ui",
        "metrics port 9090",
    ],
    "verification": [
        "all pods report Ready",
        "API responds 200 on /healthz",
        "database migration completed",
        "certificate expiry > 30 days",
        "smoke test suite passes",
    ],
    "contact": [
        "platform-team@company.io",
        "oncall-engineer@company.io",
        "security@company.io",
        "devops-lead@company.io",
        "arch-review@company.io",
    ],
    "license": [
        "Apache-2.0",
        "MIT",
        "BSD-3-Clause",
        "GPL-3.0-only",
        "proprietary enterprise",
    ],
    "known_issue": [
        "memory leak in streaming path",
        "latency spike during rebalance",
        "race condition in leader election",
        "incomplete cleanup on abort",
        "metrics double-count on retry",
    ],
    "backup_schedule": [
        "02:00 UTC",
        "every 6 hours",
        "daily at midnight PST",
        "weekly full, daily incremental",
        "continuous with 5-min RPO",
    ],
}

HEADING_STYLES = [
    lambda sys, ver: f"HANDOVER NOTES: {sys}\nVersion: {ver}\n",
    lambda sys, ver: f"System: {sys} | Doc Version: {ver}\n---\n",
    lambda sys, ver: f"# {sys} Handover Documentation\n**Version:** {ver}\n",
    lambda sys, ver: f"=== {sys} ===\nDocument Version: {ver}\n\n",
    lambda sys, ver: f"Project: {sys}\nRelease: {ver}\n\nNotes:\n",
]

LABEL_STYLES = [
    lambda cat, cue: f"[{cue}] ",
    lambda cat, cue: f"{cue}: ",
    lambda cat, cue: f"({cue}) ",
    lambda cat, cue: f"{cue} - ",
    lambda cat, cue: f"<<{cue}>> ",
]

STATUS_STYLES = [
    lambda cue: f" ({cue})",
    lambda cue: f" [{cue}]",
    lambda cue: f" - {cue}",
    lambda cue: f" :: {cue}",
    lambda cue: f" <{cue}>",
]

NUMBER_STYLES = [
    lambda i: f"{i}. ",
    lambda i: f"({i}) ",
    lambda i: f"[{i}] ",
    lambda i: f"{i}) ",
    lambda i: f"Step {i}: ",
]


def generate_document(seed: str, row_idx: int) -> Dict[str, Any]:
    """Generate a single handover notes document and its facts."""
    
    # System name and version
    sys_idx = derive_int(seed, row_idx * 100, len(SYSTEM_NAMES))
    ver_idx = derive_int(seed, row_idx * 100 + 1, len(DOC_VERSIONS))
    system_name = SYSTEM_NAMES[sys_idx]
    doc_version = DOC_VERSIONS[ver_idx]
    
    # Number of entries (1-12)
    num_entries = derive_int(seed, row_idx * 100 + 2, 12) + 1
    
    # Select categories for this document - ensure variety across rows
    # Use a deterministic but varied selection
    all_cats = CATEGORIES.copy()
    # Shuffle deterministically
    cat_order = []
    for i, cat in enumerate(all_cats):
        h = derive_int(seed, row_idx * 1000 + i, 10000)
        cat_order.append((h, cat))
    cat_order.sort()
    shuffled_cats = [cat for _, cat in cat_order]
    
    # Pick categories for entries
    selected_cats = []
    for i in range(num_entries):
        cat_idx = derive_int(seed, row_idx * 100 + 10 + i, len(shuffled_cats))
        selected_cats.append(shuffled_cats[cat_idx])
    
    # Ensure at least 2 different categories if possible
    if num_entries > 1 and len(set(selected_cats)) == 1:
        selected_cats[1] = shuffled_cats[(shuffled_cats.index(selected_cats[0]) + 1) % len(shuffled_cats)]
    
    # Generate entries
    entries = []
    note_lines = []
    
    # Pick style variants for this document
    heading_style = derive_choice(seed, row_idx * 10 + 0, HEADING_STYLES)
    label_style = derive_choice(seed, row_idx * 10 + 1, LABEL_STYLES)
    status_style = derive_choice(seed, row_idx * 10 + 2, STATUS_STYLES)
    number_style = derive_choice(seed, row_idx * 10 + 3, NUMBER_STYLES)
    
    for i, cat in enumerate(selected_cats):
        # Pick cue for category
        cue = derive_choice(seed, row_idx * 100 + 50 + i, CATEGORY_CUES[cat])
        
        # Pick status
        status = derive_choice(seed, row_idx * 100 + 60 + i, STATUSES)
        status_cue = derive_choice(seed, row_idx * 100 + 70 + i, STATUS_CUES[status])
        
        # Pick detail
        detail = derive_choice(seed, row_idx * 100 + 80 + i, NOTE_DETAILS[cat])
        
        # Pick template
        template = derive_choice(seed, row_idx * 100 + 90 + i, NOTE_TEMPLATES[cat])
        text = template.format(detail=detail)
        
        # Build the note line
        num_prefix = number_style(i + 1)
        label_prefix = label_style(cat, cue)
        status_suffix = status_style(status_cue)
        
        line = f"{num_prefix}{label_prefix}{text}{status_suffix}"
        note_lines.append(line)
        
        entries.append({
            "text": text,
            "category": cat,
            "status": status
        })
    
    # Build document
    heading = heading_style(system_name, doc_version)
    document = heading + "\n".join(note_lines)
    
    facts = {
        "system_name": system_name,
        "doc_version": doc_version,
        "entries": entries
    }
    
    return {
        "input": document,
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
    
    seed = args.seed
    sample_no = 285
    task_id = "14668"
    
    seen_inputs = set()
    seen_ids = set()
    
    for row in range(args.per_task):
        # Generate with retry for uniqueness
        for attempt in range(100):
            gen_seed = f"{seed}-row{row}-attempt{attempt}"
            result = generate_document(gen_seed, row)
            
            # Normalize input for uniqueness check
            normalized = ' '.join(result["input"].lower().split())
            
            if normalized not in seen_inputs:
                seen_inputs.add(normalized)
                
                # Generate unique ID
                id_suffix = hashlib.sha256(f"{seed}-{row}".encode()).hexdigest()[:12]
                doc_id = f"v-{id_suffix}"
                
                if doc_id not in seen_ids:
                    seen_ids.add(doc_id)
                    
                    output = {
                        "id": doc_id,
                        "sample_no": sample_no,
                        "input": result["input"],
                        "facts": result["facts"]
                    }
                    print(json.dumps(output, ensure_ascii=False))
                    break
        else:
            print(f"Failed to generate unique row {row}", file=sys.stderr)
            sys.exit(1)

if __name__ == "__main__":
    main()
