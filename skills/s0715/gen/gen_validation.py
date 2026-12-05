import argparse
import hashlib
import json

SAMPLE_NO = 715
NL = chr(10)

FIRST = ['Ari', 'Blair', 'Cade', 'Dara', 'Eli', 'Faye', 'Gale', 'Hale', 'Iris', 'Jude', 'Kai', 'Lena', 'Mira', 'Nico', 'Omar', 'Pia', 'Quin', 'Rhea', 'Sage', 'Tavi', 'Uma', 'Vera', 'Wren', 'Xan', 'Yara', 'Zane']
LAST = ['Alder', 'Birch', 'Cedar', 'Dune', 'Elm', 'Fern', 'Glen', 'Heath', 'Ivy', 'Jade', 'Kestrel', 'Lark', 'Maple', 'Nash', 'Oak', 'Pine', 'Quarry', 'Reed', 'Stone', 'Thorn', 'Vale', 'Willow', 'Yarrow', 'Zephyr']
PLACES = ['Harbor', 'Quillon', 'Ridge', 'Oak', 'Cedar', 'Maple', 'Stone', 'River', 'North', 'South', 'East', 'West', 'Summit', 'Valley', 'Bay', 'Point', 'Lake', 'Hill', 'Park', 'City']
MASCOTS = ['Hawks', 'Otters', 'Wolves', 'Bears', 'Falcons', 'Lions', 'Tigers', 'Panthers', 'Sharks', 'Eagles', 'Foxes', 'Hornets', 'Knights', 'Marauders', 'Pilots', 'Rangers', 'Storm', 'Comets', 'Meteors', 'Vipers']
VENUES = ['Field House', 'Civic Arena', 'North Gym', 'Riverside Court', 'Summit Field', 'Bay Pavilion', 'Old Mill Grounds', 'Eastside Complex', 'Lakeview Stadium', 'Parkside Hall']

PLAY_TYPES = ['two_point_basket', 'three_point_basket', 'free_throw', 'touchdown', 'field_goal', 'extra_point', 'two_point_conversion', 'safety', 'foul']
PLAY_CUES = {
    'two_point_basket': ['2-pt basket', 'two-point basket'],
    'three_point_basket': ['3-pt basket', 'three-point basket', 'three-pointer'],
    'free_throw': ['free throw'],
    'touchdown': ['touchdown', 'TD'],
    'field_goal': ['field goal', 'FG kick'],
    'extra_point': ['extra point', 'PAT kick'],
    'two_point_conversion': ['2-pt conversion', 'two-point conversion'],
    'safety': ['safety'],
    'foul': ['foul', 'personal foul', 'technical foul']
}
SIDE_CUES = {'home': ['Home', 'HOME'], 'away': ['Away', 'AWAY', 'Visitor']}

def digest(seed, n, label):
    return hashlib.sha256(f'{seed}-{n}-{label}'.encode()).hexdigest()

def pick(seed, n, label, seq):
    return seq[int(digest(seed, n, label), 16) % len(seq)]

def make_name(seed, n, label):
    return pick(seed, n, label + '-f', FIRST) + ' ' + pick(seed, n, label + '-l', LAST)

def make_team(seed, n, label):
    return pick(seed, n, label + '-p', PLACES) + ' ' + pick(seed, n, label + '-m', MASCOTS)

def make_plays(seed, n, row):
    count = 6 + int(digest(seed, n, 'count'), 16) % 15
    plays = []
    for i in range(count):
        side = 'home' if (i + row) % 2 == 0 else 'away'
        if i == 0:
            ptype = PLAY_TYPES[row % len(PLAY_TYPES)]
        elif i == 1:
            ptype = PLAY_TYPES[(row + 1) % len(PLAY_TYPES)]
        else:
            ptype = pick(seed, n, f'play-{i}', PLAY_TYPES)
        player = make_name(seed, n, f'p-{i}')
        side_cue = pick(seed, n, f'side-{i}', SIDE_CUES[side])
        play_cue = pick(seed, n, f'cue-{i}', PLAY_CUES[ptype])
        plays.append({'player': player, 'side': side, 'play': ptype, 'side_cue': side_cue, 'play_cue': play_cue})
    return plays

def line_text(p, idx):
    sc = p['side_cue']
    pl = p['player']
    pc = p['play_cue']
    return f'{sc} #{10 + idx} {pl} {pc}'

def template_0(ctx):
    return 'METRO LEAGUE OFFICIAL SCORE SHEET' + NL + ctx['game'] + NL + 'HOME: ' + ctx['home'] + NL + 'AWAY: ' + ctx['away'] + NL + 'VENUE: ' + ctx['venue'] + NL + 'PLAY-BY-PLAY' + NL + ctx['lines']

def template_1(ctx):
    return 'WEEKLY ATHLETIC RECORD' + NL + 'Contest: ' + ctx['home'] + ' vs ' + ctx['away'] + NL + 'Date: ' + ctx['date'] + NL + 'Site: ' + ctx['venue'] + NL + 'Visitor log first' + NL + ctx['lines']

def template_2(ctx):
    return 'SCOREKEEPER WORKSHEET' + NL + 'Home side: ' + ctx['home'] + NL + 'Visiting side: ' + ctx['away'] + NL + 'Game ' + ctx['game'] + NL + 'Entries' + NL + ctx['lines']

def template_3(ctx):
    return 'OFFICIAL GAME REPORT' + NL + 'Away: ' + ctx['away'] + NL + 'Home: ' + ctx['home'] + NL + 'Referee crew file ' + ctx['game'] + NL + 'Sequence' + NL + ctx['lines']

def template_4(ctx):
    return 'PLAY-BY-PLAY TRANSCRIPT' + NL + 'Match ' + ctx['game'] + NL + ctx['home'] + ' hosting ' + ctx['away'] + NL + ctx['venue'] + NL + ctx['lines']

def template_5(ctx):
    return 'BOX SCORE WORKSHEET' + NL + 'Home team ' + ctx['home'] + NL + 'Away team ' + ctx['away'] + NL + 'Sheet ' + ctx['game'] + NL + 'Plays' + NL + ctx['lines']

def template_6(ctx):
    return 'ATHLETIC DEPARTMENT GAME FILE' + NL + 'File ' + ctx['game'] + NL + 'Home institution: ' + ctx['home'] + NL + 'Away institution: ' + ctx['away'] + NL + 'Location: ' + ctx['venue'] + NL + 'Recorded plays' + NL + ctx['lines']

def template_7(ctx):
    return 'REFEREE RUNNING LOG' + NL + 'Game ' + ctx['game'] + NL + 'Home ' + ctx['home'] + NL + 'Visitor ' + ctx['away'] + NL + 'Court/field ' + ctx['venue'] + NL + ctx['lines']

def template_8(ctx):
    return 'SCORE TABLE EXTRACT' + NL + 'Fixture ' + ctx['game'] + NL + 'Home entry ' + ctx['home'] + NL + 'Away entry ' + ctx['away'] + NL + 'Venue ' + ctx['venue'] + NL + 'Rows' + NL + ctx['lines']

def template_9(ctx):
    return 'MATCH RECORD CARD' + NL + 'Card ' + ctx['game'] + NL + 'Home club ' + ctx['home'] + NL + 'Away club ' + ctx['away'] + NL + 'Ground ' + ctx['venue'] + NL + 'Play record' + NL + ctx['lines']

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    n = args.per_task
    templates = [template_0, template_1, template_2, template_3, template_4, template_5, template_6, template_7, template_8, template_9]
    rows = []
    for row in range(n):
        home = make_team(args.seed, row, 'home')
        away = make_team(args.seed, row, 'away')
        if home == away:
            away = make_team(args.seed, row, 'away2')
        plays = make_plays(args.seed, row, row)
        facts_plays = [{'player': p['player'], 'side': p['side'], 'play': p['play']} for p in plays]
        facts = {'home_team': home, 'away_team': away, 'plays': facts_plays}
        lines = NL.join(line_text(p, j) for j, p in enumerate(plays))
        game = 'G' + digest(args.seed, row, 'game')[:10].upper()
        year = 2024 + int(digest(args.seed, row, 'year'), 16) % 3
        month = 1 + int(digest(args.seed, row, 'month'), 16) % 12
        day = 1 + int(digest(args.seed, row, 'day'), 16) % 28
        date = f'{year}-{month:02d}-{day:02d}'
        venue = pick(args.seed, row, 'venue', VENUES)
        ctx = {'game': game, 'date': date, 'venue': venue, 'home': home, 'away': away, 'lines': lines}
        input_text = templates[row % len(templates)](ctx)
        rid = 'v-' + digest(args.seed, row, 'id')[:10] + '-' + str(row)
        rows.append({'id': rid, 'sample_no': SAMPLE_NO, 'input': input_text, 'facts': facts})
    for r in rows:
        print(json.dumps(r, ensure_ascii=False, separators=(',', ':')))

if __name__ == '__main__':
    main()
