#!/usr/bin/env python3
'''Answer key for s0715: compile a game scoresheet into scores and records.'''
from __future__ import annotations


def _points(p):
    return p['free_throws'] + 2 * p['two_pointers'] + 3 * p['three_pointers']


def answer(facts):
    home = facts['home_players']
    away = facts['away_players']
    hp = [_points(p) for p in home]
    ap = [_points(p) for p in away]
    ht = sum(hp)
    at = sum(ap)
    hw = facts['home_wins_before']
    hl = facts['home_losses_before']
    aw = facts['away_wins_before']
    al = facts['away_losses_before']
    if ht > at:
        result = 'home_win'
        hw += 1
        al += 1
    elif at > ht:
        result = 'away_win'
        aw += 1
        hl += 1
    else:
        result = 'tie'
    top = max(hp + ap) if (hp + ap) else 0
    limit = facts['foul_limit']

    def rows(players, pts):
        out = []
        for p, pt in zip(players, pts):
            out.append({
                'name': p['name'],
                'points': pt,
                'fouled_out': 'yes' if p['fouls'] >= limit else 'no',
                'top_scorer': 'yes' if (top > 0 and pt == top) else 'no',
            })
        return out

    return {
        'home_total': ht,
        'away_total': at,
        'margin': abs(ht - at),
        'result': result,
        'home_record': {'wins': hw, 'losses': hl},
        'away_record': {'wins': aw, 'losses': al},
        'home_players': rows(home, hp),
        'away_players': rows(away, ap),
    }
