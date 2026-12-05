import argparse
import hashlib
import json
import datetime
import sys


FIRST = ['Dan', 'Lee', 'Sam', 'Ty', 'Ava', 'Marcus', 'Priya', 'Joe', 'Nora', 'Caleb',
         'Mira', 'Owen', 'Sana', 'Drew', 'Kira', 'Blake', 'Lena', 'Cole', 'Rosa', 'Dean',
         'Iris', 'Grant', 'Tess', 'Vik', 'Alma', 'Reid', 'Faye', 'Noel', 'Gwen', 'Bram',
         'Sloane', 'Kip', 'Wren', 'Zane', 'Opal', 'Rhys', 'Cora', 'Neil', 'June', 'Marlo']

LAST = ['Ortiz', 'Park', 'Rowe', 'Brandt', 'Lindqvist', 'Doyle', 'Nair', 'Kimball', 'Vance', 'Holt',
        'Mercer', 'Slade', 'Ferris', 'Oakes', 'Pike', 'Quill', 'Reeves', 'Stroud', 'Thane', 'Underwood',
        'Voss', 'Wexler', 'Yarrow', 'Zeller', 'Ashby', 'Birch', 'Coyle', 'Dempsey', 'Ellery', 'Fenn',
        'Gable', 'Hollis', 'Irwin', 'Joss', 'Keller', 'Lowe', 'Mabry', 'Nash', 'Oram', 'Pryor']

TEAM_ADJ = ['Harbor', 'Granite', 'Cedar', 'Mill', 'Riverside', 'Northgate', 'Silver', 'Copper',
            'Meadow', 'Iron', 'Pine', 'Maple', 'Stone', 'Clear', 'Wolf', 'Ember', 'Frost', 'Dawn',
            'Crest', 'Bay']

TEAM_NOUN = ['Hawks', 'Ridge', 'Comets', 'Bears', 'Foxes', 'Herons', 'Lynx', 'Bison', 'Cranes',
             'Marlins', 'Owls', 'Stags', 'Pike', 'Falcons', 'Moose', 'Vipers', 'Otters', 'Rams',
             'Wolves', 'Ibex']

VENUES = ['Riverside Gymnasium', 'Northgate Fieldhouse', 'Cedar Park Arena', 'Mill Creek Sports Hall',
          'Harborview Coliseum', 'Stonebridge Rec Center', 'Maple Court Complex', 'Ember Field House',
          'Clearwater Pavilion', 'Bay Street Gym', 'Crestline Auditorium', 'Frost Hollow Arena',
          'Dawn District Court', 'Ironwood Sports Center', 'Meadow Lane Gym']


class RNG:
    def __init__(self, seed, key):
        self.seed = seed
        self.key = key
        self.counter = 0
        self.buf = b''
        self.pos = 0

    def _refill(self):
        self.buf = hashlib.sha256((self.seed + '-' + self.key + '-' + str(self.counter)).encode()).digest()
        self.counter += 1
        self.pos = 0

    def byte(self):
        if self.pos >= len(self.buf):
            self._refill()
        b = self.buf[self.pos]
        self.pos += 1
        return b

    def randint(self, lo, hi):
        span = hi - lo + 1
        return lo + (self.byte() % span)

    def choice(self, seq):
        return seq[self.byte() % len(seq)]

    def sample_unique(self, seq, k):
        a = list(seq)
        out = []
        for _ in range(k):
            j = self.byte() % len(a)
            out.append(a.pop(j))
        return out


def make_player(rng, used, foul_limit):
    while True:
        nm = rng.choice(FIRST) + ' ' + rng.choice(LAST)
        if nm not in used:
            used.add(nm)
            break
    return {
        'name': nm,
        'jersey': rng.randint(0, 99),
        'free_throws': rng.randint(0, 6),
        'two_pointers': rng.randint(0, 5),
        'three_pointers': rng.randint(0, 4),
        'fouls': rng.randint(0, foul_limit + 1),
    }


def gen_row(seed, sample_no, i):
    rng = RNG(seed, str(sample_no) + '-' + str(i))
    foul_limit = rng.choice([5, 6])
    team_pool = [a + ' ' + n for a in TEAM_ADJ for n in TEAM_NOUN]
    home_team, away_team = rng.sample_unique(team_pool, 2)
    used = set()
    nh = rng.randint(2, 5)
    na = rng.randint(2, 5)
    home_players = [make_player(rng, used, foul_limit) for _ in range(nh)]
    away_players = [make_player(rng, used, foul_limit) for _ in range(na)]
    g = {
        'home_team': home_team,
        'away_team': away_team,
        'foul_limit': foul_limit,
        'home_wins_before': rng.randint(0, 12),
        'home_losses_before': rng.randint(0, 12),
        'away_wins_before': rng.randint(0, 12),
        'away_losses_before': rng.randint(0, 12),
        'home_players': home_players,
        'away_players': away_players,
        'venue': rng.choice(VENUES),
        'date': datetime.date(rng.randint(2022, 2025), rng.randint(1, 12), rng.randint(1, 28)).strftime('%b %d, %Y'),
    }
    tpl = rng.randint(0, 4)
    text = [tpl0, tpl1, tpl2, tpl3, tpl4][tpl](g)
    facts = {
        'home_team': g['home_team'],
        'away_team': g['away_team'],
        'foul_limit': g['foul_limit'],
        'home_wins_before': g['home_wins_before'],
        'home_losses_before': g['home_losses_before'],
        'away_wins_before': g['away_wins_before'],
        'away_losses_before': g['away_losses_before'],
        'home_players': [{k: p[k] for k in ('name', 'free_throws', 'two_pointers', 'three_pointers', 'fouls')} for p in g['home_players']],
        'away_players': [{k: p[k] for k in ('name', 'free_throws', 'two_pointers', 'three_pointers', 'fouls')} for p in g['away_players']],
    }
    h = hashlib.sha256((seed + '-' + str(sample_no) + '-' + str(i)).encode()).hexdigest()
    rid = 'v-' + str(sample_no) + '-' + ('%02d' % i) + '-' + h[:6]
    return {'id': rid, 'sample_no': sample_no, 'input': text, 'facts': facts}


def tpl0(g):
    ht = g['home_team']; at = g['away_team']; fl = g['foul_limit']
    hw = g['home_wins_before']; hl = g['home_losses_before']
    aw = g['away_wins_before']; al = g['away_losses_before']
    v = g['venue']; d = g['date']
    L = []
    L.append(f'{v} — {d}')
    L.append('OFFICIAL GAME SCORESHEET')
    L.append('')
    L.append(f'HOME: {ht}   SEASON: {hw} wins, {hl} losses')
    L.append(f'AWAY: {at}   SEASON: {aw} wins, {al} losses')
    L.append(f'PERSONAL FOUL LIMIT: {fl} (a player fouls out upon reaching this count)')
    L.append('')
    L.append('HOME BOX  (no  name  FT  2PT  3PT  PF)')
    for p in g['home_players']:
        L.append(f"{p['jersey']:>3}  {p['name']:<18}{p['free_throws']:>3}{p['two_pointers']:>5}{p['three_pointers']:>5}{p['fouls']:>4}")
    L.append('')
    L.append('AWAY BOX  (no  name  FT  2PT  3PT  PF)')
    for p in g['away_players']:
        L.append(f"{p['jersey']:>3}  {p['name']:<18}{p['free_throws']:>3}{p['two_pointers']:>5}{p['three_pointers']:>5}{p['fouls']:>4}")
    return '\n'.join(L)


def tpl1(g):
    ht = g['home_team']; at = g['away_team']; fl = g['foul_limit']
    hw = g['home_wins_before']; hl = g['home_losses_before']
    aw = g['away_wins_before']; al = g['away_losses_before']
    v = g['venue']; d = g['date']
    L = []
    L.append(f'LEAGUE FIXTURE — {d} — {v}')
    L.append(f'Visitor {at} ({aw} W, {al} L) at Home {ht} ({hw} W, {hl} L)')
    L.append(f'Disqualification threshold: {fl} personal fouls')
    L.append('')
    L.append(f'{at} — scoring lines')
    for p in g['away_players']:
        L.append(f"  {p['name']}: free throws {p['free_throws']}, two-pointers {p['two_pointers']}, three-pointers {p['three_pointers']}, fouls {p['fouls']}")
    L.append(f'{ht} — scoring lines')
    for p in g['home_players']:
        L.append(f"  {p['name']}: free throws {p['free_throws']}, two-pointers {p['two_pointers']}, three-pointers {p['three_pointers']}, fouls {p['fouls']}")
    return '\n'.join(L)


def tpl2(g):
    ht = g['home_team']; at = g['away_team']; fl = g['foul_limit']
    hw = g['home_wins_before']; hl = g['home_losses_before']
    aw = g['away_wins_before']; al = g['away_losses_before']
    v = g['venue']; d = g['date']
    L = []
    L.append(f'GAME RECORD — {v} — {d}')
    L.append(f'Home {ht} — prior {hw} W / {hl} L')
    L.append(f'Away {at} — prior {aw} W / {al} L')
    L.append(f'Players are disqualified at {fl} personal fouls')
    L.append('')
    L.append('HOME')
    L.append('NAME             3PM  2PM  FTM  FOULS')
    for p in g['home_players']:
        L.append(f"{p['name']:<16}{p['three_pointers']:>4}{p['two_pointers']:>5}{p['free_throws']:>5}{p['fouls']:>7}")
    L.append('AWAY')
    L.append('NAME             3PM  2PM  FTM  FOULS')
    for p in g['away_players']:
        L.append(f"{p['name']:<16}{p['three_pointers']:>4}{p['two_pointers']:>5}{p['free_throws']:>5}{p['fouls']:>7}")
    return '\n'.join(L)


def tpl3(g):
    ht = g['home_team']; at = g['away_team']; fl = g['foul_limit']
    hw = g['home_wins_before']; hl = g['home_losses_before']
    aw = g['away_wins_before']; al = g['away_losses_before']
    v = g['venue']; d = g['date']
    L = []
    L.append(f'Game sheet — {v}, {d}')
    L.append(f'Home side: {ht}, arriving {hw} wins and {hl} losses.')
    L.append(f'Visiting side: {at}, {aw} wins and {al} losses.')
    L.append(f'Foul limit is {fl}; a player is out once they reach it.')
    L.append('')
    L.append('Home players (jersey, name, free throws, twos, threes, fouls):')
    for p in g['home_players']:
        L.append(f"- #{p['jersey']} {p['name']}: {p['free_throws']} ft, {p['two_pointers']} two-pointers, {p['three_pointers']} three-pointers, {p['fouls']} fouls")
    L.append('Visiting players:')
    for p in g['away_players']:
        L.append(f"- #{p['jersey']} {p['name']}: {p['free_throws']} ft, {p['two_pointers']} two-pointers, {p['three_pointers']} three-pointers, {p['fouls']} fouls")
    return '\n'.join(L)


def tpl4(g):
    ht = g['home_team']; at = g['away_team']; fl = g['foul_limit']
    hw = g['home_wins_before']; hl = g['home_losses_before']
    aw = g['away_wins_before']; al = g['away_losses_before']
    v = g['venue']; d = g['date']
    L = []
    L.append(f'{v} | {d}')
    L.append(f'HOME {ht} ({hw}W-{hl}L)   VISITOR {at} ({aw}W-{al}L)   FOUL LIMIT {fl}')
    L.append('')
    L.append('HOME ROSTER (no | name | ft | 2p | 3p | pf)')
    for p in g['home_players']:
        L.append(f"{p['jersey']} | {p['name']} | {p['free_throws']} | {p['two_pointers']} | {p['three_pointers']} | {p['fouls']}")
    L.append('VISITOR ROSTER (no | name | ft | 2p | 3p | pf)')
    for p in g['away_players']:
        L.append(f"{p['jersey']} | {p['name']} | {p['free_throws']} | {p['two_pointers']} | {p['three_pointers']} | {p['fouls']}")
    return '\n'.join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10, dest='per_task')
    a = ap.parse_args()
    sample_no = 715
    for i in range(a.per_task):
        row = gen_row(a.seed, sample_no, i)
        sys.stdout.write(json.dumps(row) + '\n')


if __name__ == '__main__':
    main()
