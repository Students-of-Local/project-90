import argparse
import hashlib
import json
import sys

PLAY_CUES = {
    "two_point_basket": ["2-pt basket", "two-point basket"],
    "three_point_basket": ["3-pt basket", "three-point basket", "three-pointer"],
    "free_throw": ["free throw"],
    "touchdown": ["touchdown", "TD"],
    "field_goal": ["field goal", "FG kick"],
    "extra_point": ["extra point", "PAT kick"],
    "two_point_conversion": ["2-pt conversion", "two-point conversion"],
    "safety": ["safety"],
    "foul": ["foul", "personal foul", "technical foul"],
}

SIDE_CUES = {
    "home": ["Home", "HOME"],
    "away": ["Away", "AWAY", "Visitor"],
}

TEAMS = [
    ("Harbor City Hawks", "Quillon Falls Otters"),
    ("Ridge Valley Wolves", "Oak Point Bears"),
    ("Crestview Titans", "Maple Grove Comets"),
    ("Silver Lake Mariners", "Pine Crest Pioneers"),
    ("Sun Valley Knights", "Riverdale Warriors"),
    ("Stone Creek Falcons", "Lakeside Lions"),
    ("Grand Mesa Stallions", "Ironwood Eagles"),
    ("Bayside Blue Jays", "Cascade Thunder"),
    ("Northfield Vipers", "Highland Panthers"),
    ("Cedar Rapids Rams", "Elmwood Storm"),
]

PLAYERS = [
    "Dana Ortiz", "Lee Park", "Sam Reyes", "Kim Lowe", "Tess Moran",
    "Ben Ito", "Cal Ruiz", "Jo Vega", "Max Dole", "Ana Bell",
    "Riley Scott", "Morgan Diaz", "Alex Chen", "Jordan Taylor", "Chris Vance",
    "Pat Casey", "Taylor Brooks", "Jamie Quinn", "Cameron Ellis", "Avery Foster"
]

BB_PLAYS = ["two_point_basket", "three_point_basket", "free_throw", "foul"]
FB_PLAYS = ["touchdown", "field_goal", "extra_point", "two_point_conversion", "safety", "foul"]

def get_hash_int(seed, n, salt, modulus):
    h = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest()
    return int(h, 16) % modulus

def generate_case(seed, n, sample_no):
    case_id = f"d-s{seed}-t{sample_no}-{n:02d}"
    team_idx = get_hash_int(seed, n, "teams", len(TEAMS))
    home_team, away_team = TEAMS[team_idx]
    
    # Determine sport: basketball or football
    sport = "basketball" if (n + seed) % 2 == 0 else "football"
    available_plays = BB_PLAYS if sport == "basketball" else FB_PLAYS
    
    num_plays = 6 + get_hash_int(seed, n, "num_plays", 6)  # 6 to 11 plays
    
    plays = []
    for p_idx in range(num_plays):
        side = "home" if get_hash_int(seed, n, f"side_{p_idx}", 2) == 0 else "away"
        play_type_idx = get_hash_int(seed, n, f"play_{p_idx}", len(available_plays))
        play_type = available_plays[play_type_idx]
        player_idx = get_hash_int(seed, n, f"player_{p_idx}", len(PLAYERS))
        player = PLAYERS[player_idx]
        plays.append({
            "player": player,
            "side": side,
            "play": play_type
        })
        
    # Ensure at least one foul and different plays are present
    has_foul = any(p["play"] == "foul" for p in plays)
    if not has_foul:
        plays[-1]["play"] = "foul"

    facts = {
        "home_team": home_team,
        "away_team": away_team,
        "plays": plays
    }
    
    # Formats: 0 = table / register, 1 = running prose, 2 = packet / memo lines
    fmt = (seed + n) % 3
    
    if fmt == 0:
        # Register / tabular layout
        lines = []
        lines.append(f"OFFICIAL ATHLETIC SCORE SHEET - GAME #{1000 + n * 13}")
        lines.append(f"MATCH: {away_team} vs {home_team}")
        lines.append(f"HOME SQUAD: {home_team} | VISITING SQUAD: {away_team}")
        lines.append("--------------------------------------------------------------------------------")
        lines.append(f"{'SEQ':<5} | {'TEAM DESIGNATION':<18} | {'PLAYER NAME':<20} | {'PLAY / EVENT DESCRIPTION':<25}")
        lines.append("--------------------------------------------------------------------------------")
        for idx, p in enumerate(plays, 1):
            side_cues = SIDE_CUES[p["side"]]
            s_cue = side_cues[get_hash_int(seed, n, f"cue_s_{idx}", len(side_cues))]
            p_cues = PLAY_CUES[p["play"]]
            play_cue = p_cues[get_hash_int(seed, n, f"cue_p_{idx}", len(p_cues))]
            lines.append(f"{idx:<5} | {s_cue:<18} | {p['player']:<20} | {play_cue:<25}")
        lines.append("--------------------------------------------------------------------------------")
        lines.append("OFFICIAL VERIFICATION: Certified and submitted by officiating crew.")
        input_text = "\n".join(lines)
        
    elif fmt == 1:
        # Running prose narrative
        s_cues_first = SIDE_CUES[plays[0]["side"]]
        first_side_cue = s_cues_first[get_hash_int(seed, n, "c0", len(s_cues_first))]
        first_p_cue = PLAY_CUES[plays[0]["play"]][0]
        
        # Some rows start with a player name
        if n % 2 == 0:
            header = f"{plays[0]['player']} recorded the initial {first_p_cue} for the {first_side_cue} club during the contest between {away_team} and {home_team}."
        else:
            header = f"In tonight's athletic competition featuring {home_team} hosting {away_team}, game officials compiled the following verified play log."
            
        body_sentences = []
        for idx, p in enumerate(plays):
            if n % 2 == 0 and idx == 0:
                continue
            side_cues = SIDE_CUES[p["side"]]
            s_cue = side_cues[get_hash_int(seed, n, f"cue_s_{idx}", len(side_cues))]
            p_cues = PLAY_CUES[p["play"]]
            play_cue = p_cues[get_hash_int(seed, n, f"cue_p_{idx}", len(p_cues))]
            body_sentences.append(f"Play event {idx+1}: {p['player']} ({s_cue}) was credited with a {play_cue}.")
            
        input_text = f"{header} " + " ".join(body_sentences) + f" All logs recorded for {home_team} and visiting opponent {away_team}."
        
    else:
        # Packet of logs / cards
        lines = []
        lines.append(f"=== ATHLETIC CONTEST LOG PACKET (FILE #{seed}{n:03d}) ===")
        lines.append(f"Designated Home: {home_team}")
        lines.append(f"Designated Visitor: {away_team}")
        lines.append("RECORDED SCORING AND DISCIPLINARY LOGS:")
        for idx, p in enumerate(plays, 1):
            side_cues = SIDE_CUES[p["side"]]
            s_cue = side_cues[get_hash_int(seed, n, f"cue_s_{idx}", len(side_cues))]
            p_cues = PLAY_CUES[p["play"]]
            play_cue = p_cues[get_hash_int(seed, n, f"cue_p_{idx}", len(p_cues))]
            lines.append(f"[ENTRY #{idx:02d}] Side: {s_cue} | Athlete: {p['player']} | Call: {play_cue}")
        lines.append("END OF OFFICIAL LOG.")
        input_text = "\n".join(lines)

    return {
        "id": case_id,
        "sample_no": sample_no,
        "input": input_text,
        "facts": facts
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    sample_no = 715
    for i in range(args.per_task):
        case = generate_case(args.seed, i, sample_no)
        sys.stdout.write(json.dumps(case) + "\n")

if __name__ == "__main__":
    main()
