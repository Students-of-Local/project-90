#!/usr/bin/env python3
# Development case generator for family s0715 (basketball scoresheet records).
import argparse
import hashlib
import json
import sys

TEAM_NAMES = [
    "Harbor Hawks", "Granite Ridge", "Cedar Falls Comets", "Mill Creek Bears",
    "River Bend Owls", "Pine Hollow Wolves", "Lakeview Lynx", "Stone Harbor Sharks",
]
FIRST = ["Dan", "Lee", "Sam", "Ty", "Ava", "Marcus", "Priya", "Joe", "Noor", "Eli", "Rosa", "Kofi"]
LAST = ["Ortiz", "Park", "Rowe", "Brandt", "Lindqvist", "Doyle", "Nair", "Kimball", "Haddad", "Moss", "Quinn", "Varga"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def rng_int(seed, n, salt, lo, hi):
    return lo + h(seed, n, salt) % (hi - lo + 1)


def make_players(seed, n, side, count):
    players = []
    used = set()
    for i in range(count):
        for k in range(50):
            name = f"{pick(FIRST, seed, n, side+str(i)+str(k))} {pick(LAST, seed, n, side+'L'+str(i)+str(k))}"
            if name not in used:
                break
        used.add(name)
        players.append({
            "name": name,
            "free_throws": rng_int(seed, n, side + "ft" + str(i), 0, 6),
            "two_pointers": rng_int(seed, n, side + "two" + str(i), 0, 7),
            "three_pointers": rng_int(seed, n, side + "three" + str(i), 0, 4),
            "fouls": rng_int(seed, n, side + "foul" + str(i), 0, 7),
        })
    return players


def build_facts(seed, n):
    home, away = pick(TEAM_NAMES, seed, n, "home"), pick(TEAM_NAMES, seed, n, "away")
    if away == home:
        away = TEAM_NAMES[(TEAM_NAMES.index(home) + 1) % len(TEAM_NAMES)]
    hp = make_players(seed, n, "h", rng_int(seed, n, "hc", 2, 4))
    ap = make_players(seed, n, "a", rng_int(seed, n, "ac", 2, 4))
    return {
        "home_team": home,
        "away_team": away,
        "foul_limit": rng_int(seed, n, "fl", 4, 6),
        "home_wins_before": rng_int(seed, n, "hw", 0, 12),
        "home_losses_before": rng_int(seed, n, "hl", 0, 12),
        "away_wins_before": rng_int(seed, n, "aw", 0, 12),
        "away_losses_before": rng_int(seed, n, "al", 0, 12),
        "home_players": hp,
        "away_players": ap,
    }


def player_points(p):
    return p["free_throws"] + 2 * p["two_pointers"] + 3 * p["three_pointers"]


def render_player_line(p, style):
    pts = player_points(p)
    if style == 0:
        return f"{p['name']}: FT {p['free_throws']}, 2PT {p['two_pointers']}, 3PT {p['three_pointers']}, fouls {p['fouls']}"
    if style == 1:
        return f"{p['name']} | ft={p['free_throws']} | two={p['two_pointers']} | three={p['three_pointers']} | PF {p['fouls']}"
    return f"{p['name']} made {p['free_throws']} free throws, {p['two_pointers']} two-pointers and {p['three_pointers']} threes, with {p['fouls']} personal fouls"


def render_input(f, n):
    style = n % 3
    lines = []
    if style == 0:
        lines.append(f"SCORESHEET - {f['home_team']} (home) vs {f['away_team']} (away)")
        lines.append(f"Foul-out limit: {f['foul_limit']} personal fouls")
        lines.append(f"Season before this game: {f['home_team']} {f['home_wins_before']}-{f['home_losses_before']}; {f['away_team']} {f['away_wins_before']}-{f['away_losses_before']}")
        lines.append("Home players:")
        lines += ["  " + render_player_line(p, n % 3) for p in f["home_players"]]
        lines.append("Away players:")
        lines += ["  " + render_player_line(p, (n + 1) % 3) for p in f["away_players"]]
    elif style == 1:
        lines.append(f"Game report. Hosts {f['home_team']} played visitors {f['away_team']}. The game is played to a foul limit of {f['foul_limit']} fouls per player.")
        lines.append(f"Records going in: {f['home_team']} had {f['home_wins_before']} wins and {f['home_losses_before']} losses; {f['away_team']} had {f['away_wins_before']} wins and {f['away_losses_before']} losses.")
        for p in f["home_players"]:
            lines.append(render_player_line(p, 2) + ".")
        for p in f["away_players"]:
            lines.append(render_player_line(p, 0) + ".")
    else:
        lines.append(f"Packet page 1: {f['home_team']} vs {f['away_team']}, PF limit {f['foul_limit']}.")
        lines.append(f"Standings snapshot - {f['home_team']} W{f['home_wins_before']} L{f['home_losses_before']}; {f['away_team']} W{f['away_wins_before']} L{f['away_losses_before']}.")
        lines.append("Box rows:")
        for p in f["home_players"] + f["away_players"]:
            lines.append(render_player_line(p, 1))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        facts = build_facts(args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t715-{n:02d}",
            "sample_no": 715,
            "input": render_input(facts, n),
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
