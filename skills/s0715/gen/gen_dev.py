import argparse
import hashlib
import json
import sys

TEAM_NAMES = [
    ("Riverside Hawks", "Lake City Comets"),
    ("Harbor Supply Co", "Northgate Wolves"),
    ("Cedar Falls Ravens", "Pine Ridge Bears"),
    ("Westbrook Lynx", "Eastfield Foxes"),
    ("Summit Knights", "Valley Storm"),
    ("Bayview Pilots", "Hillcrest Rangers"),
]

FIRST = ["Dana", "Eli", "Sam", "Tia", "Ana", "Ben", "Cy", "Dee", "Owen", "Mia", "Ravi", "Lena", "Jude", "Nora"]
LAST = ["Cruz", "Park", "Ortiz", "Bell", "Lopez", "Ito", "Dunn", "Moore", "Shah", "Reyes", "Kim", "Hale"]

EVENT_CUES = {
    "two_point": ["2-pt FG", "two-point basket", "field goal"],
    "three_point": ["3-pt FG", "three-point basket", "three-pointer"],
    "free_throw": ["FT made", "free throw made", "free throw good"],
    "free_throw_missed": ["FT missed", "free throw missed", "missed free throw"],
    "foul": ["personal foul", "PF", "foul on"],
}
EVENT_POINTS = {"two_point": 2, "three_point": 3, "free_throw": 1}


def h(seed, n, salt=""):
    d = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()
    return int.from_bytes(d[:8], "big")


def fmt_num(v, n, salt):
    # thousands formatting not needed for small scores; keep plain digits
    return str(v)


def build(seed, n):
    r = lambda k, m: h(seed, n, str(k)) % m
    home_name, away_name = TEAM_NAMES[r("team", len(TEAM_NAMES))]
    game_no = f"G-{1000 + r('game', 8999)}"

    # roster: 4 players per team
    names = []
    used = set()
    i = 0
    while len(names) < 8:
        f = FIRST[h(seed, n, f"f{i}") % len(FIRST)]
        l = LAST[h(seed, n, f"l{i}") % len(LAST)]
        full = f"{f} {l}"
        i += 1
        if full in used:
            continue
        used.add(full)
        names.append(full)
    roster = [(names[k], "home") for k in range(4)] + [(names[k], "away") for k in range(4, 8)]

    # events: 14-22 lines over 4 periods
    n_ev = 14 + r("nev", 9)
    events = []
    for k in range(n_ev):
        period = 1 + h(seed, n, f"p{k}") % 4
        pl = roster[h(seed, n, f"pl{k}") % len(roster)][0]
        ev_idx = h(seed, n, f"e{k}") % 10
        if ev_idx < 2:
            ev = "two_point"
        elif ev_idx < 3:
            ev = "three_point"
        elif ev_idx < 5:
            ev = "free_throw"
        elif ev_idx < 6:
            ev = "free_throw_missed"
        else:
            ev = "foul"
        events.append({"period": period, "player": pl, "event": ev})

    # ensure both teams score something and some fouls exist
    events.append({"period": 1, "player": roster[0][0], "event": "two_point"})
    events.append({"period": 2, "player": roster[4][0], "event": "two_point"})

    team_of = {p: t for p, t in roster}
    pts = {p: 0 for p, _ in roster}
    threes = {p: 0 for p, _ in roster}
    fouls = {p: 0 for p, _ in roster}
    per_pts = {(t, q): 0 for t in ("home", "away") for q in range(1, 5)}
    for e in events:
        p = e["player"]
        t = team_of[p]
        ev = e["event"]
        if ev in EVENT_POINTS:
            pts[p] += EVENT_POINTS[ev]
            per_pts[(t, e["period"])] += EVENT_POINTS[ev]
        if ev == "three_point":
            threes[p] += 1
        if ev == "foul":
            fouls[p] += 1

    home_points = sum(pts[p] for p, t in roster if t == "home")
    away_points = sum(pts[p] for p, t in roster if t == "away")
    home_fouls = sum(fouls[p] for p, t in roster if t == "home")
    away_fouls = sum(fouls[p] for p, t in roster if t == "away")
    margin = abs(home_points - away_points)
    winner = "home" if home_points > away_points else ("away" if away_points > home_points else "tie")
    maxp = max(pts.values())

    players_out = []
    for p, t in roster:
        players_out.append({
            "name": p,
            "team": t,
            "points": pts[p],
            "threes": threes[p],
            "fouls": fouls[p],
            "fouled_out": fouls[p] >= 5,
            "top_scorer": maxp > 0 and pts[p] == maxp,
        })

    periods = [{"period": q, "home_points": per_pts[("home", q)], "away_points": per_pts[("away", q)]} for q in range(1, 5)]

    # rendering of the input document
    style = r("style", 2)
    lines = []
    lines.append(f"SCOREBOOK - Game {game_no}")
    lines.append(f"Home: {home_name}")
    lines.append(f"Away: {away_name}")
    lines.append("Rosters:")
    for team_label, team_key in (("Home", "home"), ("Away", "away")):
        lines.append(f"{team_label} players:")
        for p, t in roster:
            if t == team_key:
                lines.append(f"  - {p}")
    lines.append("Play-by-play log:")
    for e in events:
        cues = EVENT_CUES[e["event"]]
        cue = cues[h(seed, n, "c" + str(events.index(e))) % len(cues)]
        if style == 0:
            lines.append(f"Q{e['period']} | {e['player']} | {cue}")
        else:
            lines.append(f"Period {e['period']}: {e['player']} - {cue}")
    text = "\n".join(lines)

    facts = {
        "game_number": game_no,
        "home_team": home_name,
        "away_team": away_name,
        "players": [{"name": p, "team": t} for p, t in roster],
        "events": events,
    }
    expected = {
        "game_number": game_no,
        "home_points": home_points,
        "away_points": away_points,
        "margin": margin,
        "winner": winner,
        "home_fouls": home_fouls,
        "away_fouls": away_fouls,
        "periods": periods,
        "players": players_out,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    sample_no = 715
    for k in range(a.per_task):
        text, facts = build(a.seed, k)
        row = {
            "id": f"d-s{a.seed}-t{sample_no}-{k:02d}",
            "sample_no": sample_no,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
