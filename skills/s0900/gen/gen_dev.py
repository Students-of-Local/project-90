import argparse
import hashlib
import json
import sys

LOG_TITLES = ["Floor Watch", "Cage Audit", "Poker Room Patrol", "Slot Floor Review", "Table Games Check", "Count Room Watch"]
LOCATIONS = ["Blackjack Table 4", "Cage Window 1", "Roulette Table 2", "Poker Room Table 7", "Slot Bank C", "Craps Table 3", "Count Room Door", "Baccarat Pit 1"]
SUBJECTS = ["Seat 2 patron", "Unknown male", "Dealer on shift", "Female in red jacket", "Seat 5 player", "Older man with cane", "Two patrons at rail", "Cashier cage staff"]
ACTIVITIES = ["Requested a second drink", "Exchanged chips for cash", "Placed side bet after shuffle", "Left table with chip tray", "Handled cards without dealer present", "Converted small bills to larger denominations", "Stood at rail for several minutes", "Passed chips to another seat"]
TIMES = ["20:15", "21:02", "9:47", "22:30", "23:05", "6:10", "14:55", "18:40"]


def pick(seed, n, tag, options):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return options[int(h, 16) % len(options)]


def build(seed, n):
    title = pick(seed, n, "title", LOG_TITLES)
    count = 1 + int(hashlib.sha256(f"{seed}-{n}-count".encode()).hexdigest(), 16) % 4
    obs = []
    for i in range(count):
        obs.append({
            "time": pick(seed, n, f"time{i}", TIMES),
            "location": pick(seed, n, f"loc{i}", LOCATIONS),
            "subject": pick(seed, n, f"subj{i}", SUBJECTS),
            "activity": pick(seed, n, f"act{i}", ACTIVITIES),
        })
    style = int(hashlib.sha256(f"{seed}-{n}-style".encode()).hexdigest(), 16) % 3
    if style == 0:
        lines = [f"{title} notes."]
        for o in obs:
            lines.append(f"{o['time']} | {o['location']} | {o['subject']} | {o['activity']}")
        text = "\n".join(lines)
    elif style == 1:
        parts = []
        for o in obs:
            parts.append(f"At {o['time']} at {o['location']}, {o['subject']} was seen: {o['activity']}.")
        text = f"Surveillance notes titled {title}. " + " ".join(parts)
    else:
        text = f"Packet for {title}:\n"
        for j, o in enumerate(obs):
            text += f"Doc {j+1}: observed {o['activity']} by {o['subject']} at {o['location']} around {o['time']}.\n"
    facts = {"log_title": title, "observations": obs}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t900-{n:02d}",
            "sample_no": 900,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
