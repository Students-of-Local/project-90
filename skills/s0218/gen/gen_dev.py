import argparse
import hashlib
import json
import sys

def get_hash(seed, n, salt):
    return hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest()

def get_val(seed, n, salt, options):
    idx = int(get_hash(seed, n, salt), 16) % len(options)
    return options[idx]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    project_names = ["Alpha Stream", "Blue Horizon", "Cloud Nexus", "Delta Core", "Echo Phase"]
    milestone_names = ["Initial Planning", "Prototype Build", "Beta Testing", "Final Launch", "Documentation Review"]
    status_map = {
        "on_time": ["completed on time", "on time", "on schedule"],
        "late": ["completed late", "late", "overdue"],
        "pending": ["pending", "not yet started", "in progress"]
    }

    for n in range(args.per_task):
        proj = project_names[n % len(project_names)]
        seed_str = f"{args.seed}-{n}"
        
        m1_n = milestone_names[0]
        m1_s_key = get_val(args.seed, n, "s1", ["on_time", "late", "pending"])
        m1_s_cue = get_val(args.seed, n, "c1", status_map[m1_s_key])
        m1_d = (n + 1) * 2

        m2_n = milestone_names[1]
        m2_s_key = get_val(args.seed, n, "s2", ["on_time", "late", "pending"])
        m2_s_cue = get_val(args.seed, n, "c2", status_map[m2_s_key])
        m2_d = (n + 3) * 5

        input_text = (f"Project {proj} status update. "
                      f"{m1_n} was {m1_s_cue} with {m1_d} items delivered. "
                      f"{m2_n} is currently {m2_s_cue} and has {m2_d} deliverables completed.")

        data = {
            "id": f"d-s0218-{args.seed}-{n:02d}",
            "sample_no": 218,
            "input": input_text,
            "facts": {
                "project_name": proj,
                "milestones": [
                    {"name": m1_n, "status": m1_s_key, "delivered_count": m1_d},
                    {"name": m2_n, "status": m2_s_key, "delivered_count": m2_d}
                ]
            }
        }
        print(json.dumps(data))

if __name__ == "__main__":
    main()