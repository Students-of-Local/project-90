import argparse
import hashlib
import json
import sys

TEAMS = [
    "Riverside Herons", "Northgate Foxes", "Lakeshore Otters", "Hillcrest Bison",
    "Meadowbrook Larks", "Stonebridge Rams", "Fairview Comets", "Oakridge Wolves",
    "Cedar Park Hawks", "Maple Grove Bears", "Brookfield Eagles", "Sunset Valley Owls",
    "Ironwood Stags", "Clearwater Gulls", "Pinecrest Lynx", "Westfield Panthers",
    "Greenfield Badgers", "Harborview Seals", "Redstone Falcons", "Silver Lake Ducks"
]

INITIALS = list("ABCDEFGHJKLMNPRSTVW")
LASTS = [
    "Alvarez", "Mercer", "Okafor", "Lindqvist", "Ramos", "Chen", "Dubois",
    "Kowalski", "Haddad", "Novak", "Silva", "Tanaka", "Weber", "Yilmaz",
    "Zielinski", "Bianchi", "Costa", "Fischer", "Garcia", "Hansen", "Ibrahim",
    "Jensen", "Klein", "Lopez", "Moreau", "Nakamura", "Ortiz", "Petrov",
    "Quinn", "Rossi", "Santos", "Thompson", "Ueda", "Vargas", "Wagner",
    "Xu", "Young", "Zhang", "Andersson", "Bauer"
]

EVENTS = ["two_point", "three_point", "free_throw", "free_throw_missed", "foul"]
CUES = {
    "two_point": ["2-pt FG", "two-point basket", "field goal"],
    "three_point": ["3-pt FG", "three-point basket", "three-pointer"],
    "free_throw": ["FT made", "free throw made", "free throw good"],
    "free_throw_missed": ["FT missed", "free throw missed", "missed free throw"],
    "foul": ["personal foul", "PF", "foul on"]
}

def h(seed, n, salt=""):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()[:8], "big")

def name_for(i, salt):
    first = INITIALS[(i + salt) % len(INITIALS)]
    last = LASTS[(i * 7 + salt * 3) % len(LASTS)]
    return f"{first}. {last}"

def t0(game, home, away, hp, ap, evs):
    lines = ["NORTHSIDE ATHLETIC COMMISSION", "OFFICIAL SCOREBOOK", f"Game {game}",
             f"Home: {home}", f"Away: {away}", "", "ROSTER", "HOME"]
    lines += ["  " + p for p in hp]
    lines += ["AWAY"]
    lines += ["  " + p for p in ap]
    lines += ["", "PLAY-BY-PLAY"]
    for e in evs:
        lines.append(f"Q{e['period']} {e['player']} {e['cue']}")
    return "\n".join(lines)

def t1(game, home, away, hp, ap, evs):
    lines = ["CITY LEAGUE GAME SHEET", f"Game No. {game}",
             f"Visitors: {away}", f"Home: {home}", "", "VISITORS ROSTER"]
    lines += ["  " + p for p in ap]
    lines += ["HOME ROSTER"]
    lines += ["  " + p for p in hp]
    lines += ["", "LOG"]
    for e in evs:
        lines.append(f"P{e['period']} | {e['player']} | {e['cue']}")
    return "\n".join(lines)

def t2(game, home, away, hp, ap, evs):
    lines = ["SCOREBOOK PAGE 1", f"{game}  {home} (HOME) vs {away} (AWAY)",
             "HOME ROSTER"]
    lines += ["  " + p for p in hp]
    lines += ["AWAY ROSTER"]
    lines += ["  " + p for p in ap]
    lines += ["EVENTS"]
    for e in evs:
        lines.append(f"{e['period']}. {e['player']} - {e['cue']}")
    return "\n".join(lines)

def t3(game, home, away, hp, ap, evs):
    lines = ["MATCH REPORT WORKSHEET", f"game_id: {game}",
             f"home side: {home}", f"away side: {away}", "[HOME]"]
    lines += ["  " + p for p in hp]
    lines += ["[AWAY]"]
    lines += ["  " + p for p in ap]
    lines += ["timeline"]
    for e in evs:
        lines.append(f"Q{e['period']} {e['cue']} by {e['player']}")
    return "\n".join(lines)

def t4(game, home, away, hp, ap, evs):
    lines = ["OFFICIAL TABLET ENTRY", f"Game {game}",
             f"HOME TEAM: {home}", f"AWAY TEAM: {away}", "HOME PLAYERS"]
    lines += ["  " + p for p in hp]
    lines += ["AWAY PLAYERS"]
    lines += ["  " + p for p in ap]
    lines += ["PLAY LOG"]
    for e in evs:
        lines.append(f"{e['period']}:{e['player']}:{e['cue']}")
    return "\n".join(lines)

def t5(game, home, away, hp, ap, evs):
    lines = ["LEAGUE UMPIRE FORM 12-B", f"Contest {game}",
             f"Home club: {home}", f"Visiting club: {away}", "HOME LIST"]
    lines += ["  " + p for p in hp]
    lines += ["VISITORS LIST"]
    lines += ["  " + p for p in ap]
    lines += ["RECORD"]
    for e in evs:
        lines.append(f"period {e['period']} - {e['player']} - {e['cue']}")
    return "\n".join(lines)

def t6(game, home, away, hp, ap, evs):
    lines = ["SCOREKEEPER WORKSHEET", game, f"{home} [HOME]", f"{away} [AWAY]",
             "Home roster:"]
    lines += ["  " + p for p in hp]
    lines += ["Away roster:"]
    lines += ["  " + p for p in ap]
    lines += ["Sequence"]
    for e in evs:
        lines.append(f"Q{e['period']} {e['player']} {e['cue']}")
    return "\n".join(lines)

def t7(game, home, away, hp, ap, evs):
    lines = ["BASKETBALL SCOREBOOK", f"Game: {game}",
             f"Home: {home}", f"Visitor: {away}", "HOME"]
    lines += ["  " + p for p in hp]
    lines += ["VISITOR"]
    lines += ["  " + p for p in ap]
    lines += ["PLAY-BY-PLAY"]
    for e in evs:
        lines.append(f"{e['period']} {e['cue']} {e['player']}")
    return "\n".join(lines)

def t8(game, home, away, hp, ap, evs):
    lines = ["TOURNAMENT DESK COPY", f"match {game}",
             f"home = {home}", f"away = {away}", "HOME ROSTER"]
    lines += ["  " + p for p in hp]
    lines += ["AWAY ROSTER"]
    lines += ["  " + p for p in ap]
    lines += ["LOG ENTRIES"]
    for e in evs:
        lines.append(f"{e['period']} | {e['cue']} | {e['player']}")
    return "\n".join(lines)

def t9(game, home, away, hp, ap, evs):
    lines = ["FIELD HOUSE SCORE SHEET", f"{game} — {home} vs {away}",
             "HOME SIDE"]
    lines += ["  " + p for p in hp]
    lines += ["AWAY SIDE"]
    lines += ["  " + p for p in ap]
    lines += ["RUNNING PLAY LOG"]
    for e in evs:
        lines.append(f"Q{e['period']} {e['player']}: {e['cue']}")
    return "\n".join(lines)

TEMPLATES = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]

def make_case(seed, n):
    r = h(seed, n)
    ti = (r // 11) % len(TEAMS)
    ai = (ti + 1 + (r // 13) % (len(TEAMS) - 1)) % len(TEAMS)
    if ai == ti:
        ai = (ai + 1) % len(TEAMS)
    home = TEAMS[ti]
    away = TEAMS[ai]
    game = f"G-{2100 + n * 53 + (r % 40)}"
    salt = n + (r % 5)
    hp = [name_for(i, salt) for i in range(4)]
    ap = [name_for(i + 4, salt) for i in range(4)]
    players = [{"name": p, "team": "home"} for p in hp] + [{"name": p, "team": "away"} for p in ap]
    all_players = hp + ap
    evs = []
    for j in range(8):
        et = EVENTS[(n + j) % 5]
        cue = CUES[et][(r + j) % 3]
        pl = all_players[(r + j * 3) % len(all_players)]
        period = 1 + ((r + j * 5) % 4)
        evs.append({"period": period, "player": pl, "event": et, "cue": cue})
    evs.sort(key=lambda e: h(seed, n, f"e{e['player']}{e['period']}{e['cue']}"))
    facts = {
        "game_number": game,
        "home_team": home,
        "away_team": away,
        "players": players,
        "events": [{"period": e["period"], "player": e["player"], "event": e["event"]} for e in evs]
    }
    text = TEMPLATES[n % len(TEMPLATES)](game, home, away, hp, ap, evs)
    return {"id": f"v-t715-{n:02d}", "sample_no": 715, "input": text, "facts": facts}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    for n in range(args.per_task):
        print(json.dumps(make_case(args.seed, n), ensure_ascii=False))

if __name__ == "__main__":
    main()
