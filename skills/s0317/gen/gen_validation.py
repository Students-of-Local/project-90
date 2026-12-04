import argparse
import hashlib
import json

FEATURES = [
    'Harbor Siege Mode',
    'Lantern Market Update',
    'Frostline Relay',
    'Copper Vale Skirmish',
    'Neon Drift Trials',
    'Mossgate Hunt',
    'Signal Ridge',
    'Glass Harbor',
    'Ember Circuit',
    'Quiet Meridian',
    'Tidal Foundry',
    'Ashen Quarry',
]

BUILDS = [
    '0.9.14-rc2',
    '2.4.0-b117',
    '1.8.3',
    '3.0.1-beta',
    '0.7.22-rc1',
    '5.2.0-b88',
    '1.0.9',
    '2.2.5-rc4',
    '4.1.0-b12',
    '0.6.8',
]

PLATFORM_SETS = [
    ['PC', 'Console A', 'Console B'],
    ['PC', 'Handheld'],
    ['Console A', 'Console B'],
    ['PC', 'Console A'],
    ['Handheld', 'Console B'],
    ['PC', 'Console A', 'Handheld'],
]

AREAS = [
    ('performance', ['Performance', 'load time', 'frame rate'], ['ms', 'fps']),
    ('networking', ['Networking', 'online', 'matchmaking'], ['ms', 'players']),
    ('save_data', ['Save data', 'save file', 'progress save'], ['slots', 'bytes']),
    ('localization', ['Localization', 'translation', 'text fit'], ['characters', 'lines']),
    ('ui_flow', ['UI flow', 'menu', 'HUD'], ['elements', 'px']),
    ('gameplay_rules', ['Gameplay rules', 'combat', 'economy'], ['players', 'units']),
    ('controls', ['Controls', 'input', 'controller mapping'], ['buttons', 'ms']),
]

COMPARATORS = [
    ('at_most', ['no more than', 'at most', 'must not exceed', 'maximum']),
    ('at_least', ['at least', 'no less than', 'minimum']),
    ('exactly', ['exactly', 'must equal']),
]

IMPACTS = [
    ('crash_or_data_loss', ['crash', 'data loss', 'corrupt']),
    ('blocks_progress', ['cannot progress', 'blocks progress', 'soft lock']),
    ('gameplay_degraded', ['gameplay is degraded', 'degraded', 'unfair play']),
    ('cosmetic', ['cosmetic', 'visual only', 'minor polish']),
]

CERTS = [
    ('required', ['certification requirement', 'cert required']),
    ('not_required', ['no certification impact', 'Cert: none']),
]

STATUSES = [
    ('approved', ['Approved', 'signed off']),
    ('draft', ['Draft', 'design TBD']),
]

PREFIXES = ['REQ', 'MKT', 'SYS', 'NET', 'UI', 'GME', 'CTL']


def digest(seed, n):
    return hashlib.sha256(f'{seed}-{n}'.encode()).digest()


def make_row(seed, n):
    h = digest(seed, n)
    feature = FEATURES[(h[0] + n) % len(FEATURES)]
    build = BUILDS[(h[1] + n) % len(BUILDS)]
    platforms = PLATFORM_SETS[(h[2] + n) % len(PLATFORM_SETS)]
    reqs = []
    for j in range(3):
        area_idx = (n * 3 + j * 2 + 1) % len(AREAS)
        comp_idx = (n + j) % len(COMPARATORS)
        imp_idx = (n * 2 + j + 1) % len(IMPACTS)
        cert_idx = (n + j) % len(CERTS)
        stat_idx = (n + j + 1) % len(STATUSES)
        area_val, area_cues, units = AREAS[area_idx]
        comp_val, comp_cues = COMPARATORS[comp_idx]
        imp_val, imp_cues = IMPACTS[imp_idx]
        cert_val, cert_cues = CERTS[cert_idx]
        stat_val, stat_cues = STATUSES[stat_idx]
        req = {
            'req_id': f'{PREFIXES[area_idx]}-{100 + n * 10 + j}',
            'area': area_val,
            'comparator': comp_val,
            'threshold': 2 + (h[6 + j] % 900),
            'unit': units[(h[7 + j]) % len(units)],
            'impact': imp_val,
            'certification': cert_val,
            'status': stat_val,
            'area_cue': area_cues[(h[8 + j]) % len(area_cues)],
            'comp_cue': comp_cues[(h[9 + j]) % len(comp_cues)],
            'impact_cue': imp_cues[(h[10 + j]) % len(imp_cues)],
            'cert_cue': cert_cues[(h[11 + j]) % len(cert_cues)],
            'status_cue': stat_cues[(h[12 + j]) % len(stat_cues)],
        }
        reqs.append(req)
    return feature, build, platforms, reqs


def render(t, feature, build, platforms, reqs):
    p = ', '.join(platforms)
    if t == 0:
        lines = [
            f'# Design Spec: {feature}',
            f'Build {build}',
            '',
            f'Target platforms: {p}',
            '',
            '| Req ID | Area | Limit | Impact | Certification | Sign-off |',
            '|---|---|---|---|---|---|',
        ]
        for r in reqs:
            lines.append(
                f"| {r['req_id']} | {r['area_cue']} | {r['comp_cue']} {r['threshold']} {r['unit']} | {r['impact_cue']} | {r['cert_cue']} | {r['status_cue']} |"
            )
        return '\n'.join(lines)
    if t == 1:
        lines = [
            f'Design specification — {feature}',
            f'Build identifier: {build}',
            f'Platforms in scope: {"; ".join(platforms)}',
            '',
        ]
        for r in reqs:
            lines.append(
                f"- {r['req_id']}: {r['area_cue']} requirement. The design must be {r['comp_cue']} {r['threshold']} {r['unit']}. If it fails, {r['impact_cue']}. {r['cert_cue']}. Status: {r['status_cue']}."
            )
        return '\n'.join(lines)
    if t == 2:
        lines = [
            f'SPEC SHEET // {feature}',
            f'build={build}',
            f'platforms={p}',
            '',
        ]
        for i, r in enumerate(reqs, 1):
            lines.append(
                f"{i}. {r['req_id']} [{r['area_cue']}] {r['comp_cue']} {r['threshold']} {r['unit']} — {r['impact_cue']}; {r['cert_cue']}; {r['status_cue']}."
            )
        return '\n'.join(lines)
    if t == 3:
        lines = [
            'feature,build,platforms',
            f"{feature},{build},{'|'.join(platforms)}",
            'req_id,area,comparator,threshold,unit,impact,certification,status',
        ]
        for r in reqs:
            lines.append(
                f"{r['req_id']},{r['area_cue']},{r['comp_cue']},{r['threshold']},{r['unit']},{r['impact_cue']},{r['cert_cue']},{r['status_cue']}"
            )
        return '\n'.join(lines)
    if t == 4:
        lines = [
            f'## {feature}',
            f'Build: {build}',
            f'Platforms: {p}',
            '',
        ]
        for r in reqs:
            lines.extend(
                [
                    f"### {r['req_id']}",
                    '| Field | Value |',
                    '|---|---|',
                    f"| Area | {r['area_cue']} |",
                    f"| Limit | {r['comp_cue']} {r['threshold']} {r['unit']} |",
                    f"| Impact | {r['impact_cue']} |",
                    f"| Certification | {r['cert_cue']} |",
                    f"| Sign-off | {r['status_cue']} |",
                    '',
                ]
            )
        return '\n'.join(lines).rstrip()
    if t == 5:
        lines = [
            f'{feature} — design spec, {build}.',
            f'Platforms: {p}.',
            '',
        ]
        for r in reqs:
            lines.append(
                f"{r['req_id']} covers {r['area_cue']}. The limit is {r['comp_cue']} {r['threshold']} {r['unit']}. Failure results in {r['impact_cue']}. {r['cert_cue']}. {r['status_cue']}."
            )
        return '\n'.join(lines)
    if t == 6:
        lines = [
            f'Design record: {feature}',
            f'Build {build}',
            f'Platforms {p}',
            '',
            '| Impact | Req | Sign-off | Area | Certification | Limit |',
            '|---|---|---|---|---|---|',
        ]
        for r in reqs:
            lines.append(
                f"| {r['impact_cue']} | {r['req_id']} | {r['status_cue']} | {r['area_cue']} | {r['cert_cue']} | {r['comp_cue']} {r['threshold']} {r['unit']} |"
            )
        return '\n'.join(lines)
    if t == 7:
        lines = [
            f'**{feature}**',
            f'Build `{build}`',
            f'Platforms: {p}',
            '',
        ]
        for r in reqs:
            lines.append(
                f"- **{r['req_id']}** — {r['area_cue']}: {r['comp_cue']} {r['threshold']} {r['unit']}; {r['impact_cue']}; {r['cert_cue']}; {r['status_cue']}."
            )
        return '\n'.join(lines)
    if t == 8:
        lines = [
            f'{feature} / {build}',
            f'Platforms: {p}',
            '',
        ]
        for r in reqs:
            lines.extend(
                [
                    f"### {r['area_cue']}",
                    f"{r['req_id']}: {r['comp_cue']} {r['threshold']} {r['unit']}. {r['impact_cue']}. {r['cert_cue']}. {r['status_cue']}.",
                    '',
                ]
            )
        return '\n'.join(lines).rstrip()
    lines = [
        f'FEATURE: {feature}',
        f'BUILD: {build}',
        f'PLATFORMS: {p}',
        '',
    ]
    for r in reqs:
        lines.append(
            f"{r['req_id']} | {r['area_cue']} | {r['comp_cue']} {r['threshold']} {r['unit']} | {r['impact_cue']} | {r['cert_cue']} | {r['status_cue']}"
        )
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    n = args.per_task
    for i in range(n):
        feature, build, platforms, reqs = make_row(args.seed, i)
        text = render(i % 10, feature, build, platforms, reqs)
        facts = {
            'feature_name': feature,
            'build_version': build,
            'platforms': platforms,
            'requirements': [
                {
                    'req_id': r['req_id'],
                    'area': r['area'],
                    'comparator': r['comparator'],
                    'threshold': r['threshold'],
                    'unit': r['unit'],
                    'impact': r['impact'],
                    'certification': r['certification'],
                    'status': r['status'],
                }
                for r in reqs
            ],
        }
        row = {
            'id': f'v-t317-{i:02d}',
            'sample_no': 317,
            'input': text,
            'facts': facts,
        }
        print(json.dumps(row, ensure_ascii=False))


if __name__ == '__main__':
    main()
