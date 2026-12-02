"""Reference answer for family s0715: compile a basketball scorebook."""
from __future__ import annotations

POINTS = {
    'two_point': 2,
    'three_point': 3,
    'free_throw': 1,
    'free_throw_missed': 0,
    'foul': 0,
}


def answer(facts):
    roster = facts['players']
    team_of = {}
    for p in roster:
        team_of[p['name']] = p['team']
    pts = {p['name']: 0 for p in roster}
    threes = {p['name']: 0 for p in roster}
    fouls = {p['name']: 0 for p in roster}
    team_pts = {'home': 0, 'away': 0}
    team_fouls = {'home': 0, 'away': 0}
    per = {n: {'home': 0, 'away': 0} for n in range(1, 5)}

    for e in facts['events']:
        name = e['player']
        if name not in team_of:
            continue
        team = team_of[name]
        kind = e['event']
        if kind == 'foul':
            fouls[name] += 1
            team_fouls[team] += 1
            continue
        v = POINTS.get(kind, 0)
        pts[name] += v
        team_pts[team] += v
        if kind == 'three_point':
            threes[name] += 1
        if e['period'] in per:
            per[e['period']][team] += v

    best = max(pts.values()) if pts else 0
    hp = team_pts['home']
    ap = team_pts['away']
    if hp > ap:
        winner = 'home'
    elif ap > hp:
        winner = 'away'
    else:
        winner = 'tie'

    players = []
    for p in roster:
        n = p['name']
        players.append({
            'name': n,
            'team': p['team'],
            'points': pts[n],
            'threes': threes[n],
            'fouls': fouls[n],
            'fouled_out': fouls[n] >= 5,
            'top_scorer': best > 0 and pts[n] == best,
        })

    return {
        'game_number': facts['game_number'],
        'home_points': hp,
        'away_points': ap,
        'margin': abs(hp - ap),
        'winner': winner,
        'home_fouls': team_fouls['home'],
        'away_fouls': team_fouls['away'],
        'periods': [
            {'period': n, 'home_points': per[n]['home'], 'away_points': per[n]['away']}
            for n in range(1, 5)
        ],
        'players': players,
    }
