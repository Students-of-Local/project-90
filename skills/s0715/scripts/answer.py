"""Reference answer for s0715: compile a game score from a scoring log."""

POINTS = {"free_throw": 1, "field_goal": 2, "three_pointer": 3}


def answer(facts):
    home = 0
    away = 0
    for play in facts["plays"]:
        if play["status"] != "counted":
            continue
        pts = POINTS[play["score_type"]]
        if play["side"] == "home":
            home += pts
        else:
            away += pts
    if home > away:
        result = "home_win"
    elif away > home:
        result = "away_win"
    else:
        result = "tie"
    return {
        "game_id": facts["game_id"],
        "home_team": facts["home_team"],
        "away_team": facts["away_team"],
        "home_points": home,
        "away_points": away,
        "margin": abs(home - away),
        "result": result,
    }
