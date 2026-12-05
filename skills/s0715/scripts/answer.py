"""Answer key for family s0715: compile a game score sheet."""
from __future__ import annotations

POINTS = {
    "two_point_basket": 2,
    "three_point_basket": 3,
    "free_throw": 1,
    "touchdown": 6,
    "field_goal": 3,
    "extra_point": 1,
    "two_point_conversion": 2,
    "safety": 2,
    "foul": 0,
}


def answer(facts):
    events = []
    home_points = 0
    away_points = 0
    home_fouls = 0
    away_fouls = 0
    for p in facts["plays"]:
        pts = POINTS.get(p["play"], 0)
        side = "home" if p["side"] == "home" else "away"
        events.append({"player": p["player"], "side": side, "play": p["play"], "points": pts})
        if side == "home":
            home_points += pts
            if p["play"] == "foul":
                home_fouls += 1
        else:
            away_points += pts
            if p["play"] == "foul":
                away_fouls += 1
    if home_points > away_points:
        winner = "home"
    elif away_points > home_points:
        winner = "away"
    else:
        winner = "tie"
    return {
        "home_team": facts["home_team"],
        "away_team": facts["away_team"],
        "events": events,
        "home_points": home_points,
        "away_points": away_points,
        "home_fouls": home_fouls,
        "away_fouls": away_fouls,
        "winner": winner,
    }
