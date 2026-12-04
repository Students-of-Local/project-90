import argparse
import hashlib
import json

SAMPLE_NO = 285

DOC_KINDS = {
    'design': ['architecture_decision', 'interface_contract', 'data_model'],
    'install': ['prerequisite', 'install_step', 'configuration_step', 'verification_step'],
    'info': ['support_contact', 'capacity_limit', 'known_issue', 'recovery_info'],
}

PROFILES = [
    ('design', 'install', 'info'),
    ('design', 'install', 'info'),
    ('install', 'info'),
    ('design', 'install'),
    ('design', 'info'),
    ('design', 'install', 'info'),
    ('install',),
    ('design',),
    ('info',),
    ('install', 'info'),
]

CUES = {
    'architecture_decision': ['design decision', 'we decided', 'chosen because'],
    'interface_contract': ['interface contract', 'API endpoint', 'message format'],
    'data_model': ['data model', 'table schema', 'record layout'],
    'prerequisite': ['prerequisite', 'must be present before install'],
    'install_step': ['install step', 'run the installer', 'deploy the package'],
    'configuration_step': ['configuration step', 'edit the config file', 'set the parameter'],
    'verification_step': ['verification step', 'smoke test', 'confirm after install'],
    'support_contact': ['support contact', 'on-call owner', 'escalate to'],
    'capacity_limit': ['capacity limit', 'sizing', 'maximum of'],
    'known_issue': ['known issue', 'workaround'],
    'recovery_info': ['backup', 'restore procedure', 'recovery'],
}

TEMPLATES = {
    'design decision': ['Per the architects, this is a design decision about the {s}: keep it as its own service.',
                        'Logged a design decision on the {s}.'],
    'we decided': ['On the {s} we decided to keep it as its own service.',
                   'After review we decided how the {s} is split out.'],
    'chosen because': ['The {s} approach was chosen because it keeps failures local.',
                        'Kept the {s} layout, chosen because it was simplest to run.'],
    'interface contract': ['Agreed interface contract for the {s} with the partner team.',
                           'The {s} interface contract is frozen for this release.'],
    'API endpoint': ['New API endpoint for the {s} is live.',
                     'The {s} API endpoint accepts JSON only.'],
    'message format': ['The {s} message format is JSON with a version field.',
                       'Changed the message format used by the {s}.'],
    'data model': ['The {s} data model gained two new entities.',
                   'Updated data model for the {s}.'],
    'table schema': ['Table schema for the {s} is in the repo.',
                     'Adjusted the {s} table schema to add an index.'],
    'record layout': ['The {s} record layout is fixed width.',
                      'Documented the record layout for the {s}.'],
    'prerequisite': ['Each host has a prerequisite: the {s}.',
                     'Another prerequisite is the {s}.'],
    'must be present before install': ['Rule from ops: the {s} must be present before install.',
                                       'Reminder that the {s} must be present before install on every host.'],
    'install step': ['Next install step is the {s}.',
                     'Listed as an install step: the {s}.'],
    'run the installer': ['On each host run the installer for the {s}.',
                          'Then run the installer to lay down the {s}.'],
    'deploy the package': ['Then deploy the package that holds the {s}.',
                           'Use the pipeline to deploy the package for the {s}.'],
    'configuration step': ['Required configuration step: the {s}.',
                           'One more configuration step covers the {s}.'],
    'edit the config file': ['Next, edit the config file entry for the {s}.',
                             'Open the host and edit the config file to change the {s}.'],
    'set the parameter': ['Then set the parameter for the {s} to the site value.',
                          'Please set the parameter that controls the {s}.'],
    'verification step': ['Final verification step: the {s}.',
                          'Added a verification step for the {s}.'],
    'smoke test': ['Run the smoke test against the {s}.',
                   'The {s} smoke test must pass before handover.'],
    'confirm after install': ['Please confirm after install that the {s} responds.',
                              'Operators confirm after install that the {s} is healthy.'],
    'support contact': ['The support contact for the {s} is the platform desk.',
                        'Listed support contact for the {s}.'],
    'on-call owner': ['The on-call owner for the {s} changes weekly.',
                      'Name the on-call owner of the {s} in the runbook.'],
    'escalate to': ['If the {s} fails, escalate to the platform desk.',
                    'Users should escalate to the service desk about the {s}.'],
    'capacity limit': ['Capacity limit for the {s} is set by licensing.',
                       'Hit the capacity limit on the {s} in testing.'],
    'sizing': ['Sizing for the {s} follows last quarter load.',
               'Revised sizing of the {s} for the new region.'],
    'maximum of': ['The {s} allows a maximum of {n} per node.',
                   'Hard cap noted: a maximum of {n} for the {s}.'],
    'known issue': ['Open known issue with the {s} after restart.',
                    'Seen again today, a known issue around the {s}.'],
    'workaround': ['Use this workaround for the {s}: restart the worker.',
                   'Temporary workaround for the {s} is in the wiki.'],
    'backup': ['The nightly backup covers the {s}.',
               'Take a backup of the {s} before any change.'],
    'restore procedure': ['The restore procedure for the {s} is in the runbook.',
                          'Tested the restore procedure for the {s}.'],
    'recovery': ['Disaster recovery of the {s} is manual.',
                 'Full recovery for the {s} needs the vendor.'],
}

DETAILS = {
    'architecture_decision': ['Keeps the services loosely coupled.', 'Trade-offs are written up in the review doc.',
                              'Agreed with the platform group.'],
    'interface_contract': ['Consumers must stay on the current version.', 'Payload fields are listed in the shared spec folder.',
                           'Partners were told in the last call.'],
    'data_model': ['Keys and indexes are in the shared diagram.', 'Migrations are numbered in the repo.',
                   'Owner is the data team.'],
    'prerequisite': ['Check this on every target host.', 'Missing items stop the rollout.',
                     'Ops signs off before the window.'],
    'install_step': ['Run it as the service account.', 'Takes about ten minutes per host.', 'Do hosts one at a time.'],
    'configuration_step': ['Values differ between test and prod.', 'Restart the service afterwards.',
                           'Keep a copy of the old file.'],
    'verification_step': ['Expect a green status.', 'Run it from the jump host.', 'Record the result in the ticket.'],
    'support_contact': ['Reachable during business hours.', 'Phone list is on the intranet.', 'Pager rota changes monthly.'],
    'capacity_limit': ['Based on last quarter load.', 'Review again before peak season.',
                       'Do not exceed it without approval.'],
    'known_issue': ['Fix is planned for the next release.', 'Users see a short delay.', 'Ticket is open with the vendor.'],
    'recovery_info': ['Tested last month.', 'Stored off site.', 'Takes about an hour.'],
}

SUBJECTS = {
    'architecture_decision': ['billing queue', 'event bus', 'session cache', 'audit trail', 'read replica', 'retry policy',
                              'tenant isolation', 'job scheduler core', 'notification fanout', 'blob storage tier'],
    'interface_contract': ['order intake', 'status feed', 'partner webhook', 'inventory lookup', 'payment callback',
                           'report export', 'user directory sync', 'shipment tracking', 'rate quote', 'login token exchange'],
    'data_model': ['customer profile', 'invoice header', 'shipment ledger', 'asset registry', 'claim history', 'price list',
                   'account hierarchy', 'stock movement', 'work order', 'patient index'],
    'prerequisite': ['java 17 runtime', 'postgres 14 client', 'service account', 'open firewall port', 'tls root certificate',
                     'shared storage mount', 'ntp time sync', 'dns alias', 'license key file', 'vault access token'],
    'install_step': ['gateway package', 'scheduler service', 'worker image', 'database migration bundle', 'agent binary',
                     'web front end', 'cache node', 'message broker', 'reporting module', 'batch loader'],
    'configuration_step': ['tls certificate path', 'log level', 'connection pool size', 'queue depth', 'session timeout',
                           'proxy address', 'retention days', 'feature flags', 'mail relay host', 'worker count'],
    'verification_step': ['health endpoint', 'job runner', 'login page', 'order round trip', 'queue drain', 'report render',
                          'certificate chain', 'replication lag', 'cron schedule', 'audit write'],
    'support_contact': ['night shift', 'platform desk', 'billing team', 'vendor liaison', 'network group', 'database team',
                        'weekend rota', 'security office', 'release manager', 'field engineers'],
    'capacity_limit': ['concurrent sessions', 'daily order volume', 'upload size', 'queue length', 'tenant count',
                       'api request rate', 'storage quota', 'report rows', 'batch window', 'node count'],
    'known_issue': ['slow first login', 'stale cache after restart', 'duplicate email alerts', 'timezone drift',
                    'export timeout', 'blank report header', 'orphan lock files', 'retry storm', 'clock skew on node b',
                    'truncated names'],
    'recovery_info': ['nightly dump', 'snapshot schedule', 'offsite tape', 'config archive', 'message journal',
                      'database replica', 'cold standby', 'log archive', 'certificate store', 'job history'],
}

P1 = ['Harbor', 'Quillon', 'Brindle', 'Maple Ridge', 'Tessel', 'Corvane', 'Northfield', 'Ostrava', 'Pellam']
P2 = ['Supply Co', 'Depot', 'Freight', 'Clinic Group', 'Mutual', 'Textiles', 'Energy', 'Foods']
P3 = ['Order Gateway', 'Scheduler', 'Billing Hub', 'Ledger Sync', 'Claims Portal', 'Dispatch Console',
      'Inventory Service']
FIRST = ['Dana', 'Mikel', 'Soraya', 'Tomas', 'Ilse', 'Ravi', 'Neve', 'Orrin']
LAST = ['Okafor', 'Lindqvist', 'Marchetti', 'Haldane', 'Presto', 'Venkat', 'Aldous', 'Quarrie']
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
TEAMS = ['Platform team', 'Operations desk', 'Release office', 'Application team']
PREFIX = ['E', 'A', 'H', 'N', 'T', 'R']
CAPS = ['40', '250', '1,200', '5000', '12000', '800']


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(lst, seed, n, tag):
    return lst[H(seed, n, tag) % len(lst)]


def build_row(seed, n):
    name = f"{pick(P1, seed, n, 'p1')} {pick(P2, seed, n, 'p2')} {pick(P3, seed, n, 'p3')}"
    if H(seed, n, 'rl') % 3 == 0:
        rel = f"v{1 + H(seed, n, 'ra') % 5}.{H(seed, n, 'rb') % 10}"
    else:
        rel = f"v{1 + H(seed, n, 'ra') % 5}.{H(seed, n, 'rb') % 10}.{H(seed, n, 'rc') % 12}"
    author = f"{pick(FIRST, seed, n, 'af')} {pick(LAST, seed, n, 'al')}"

    docs = PROFILES[(n + seed * 3) % len(PROFILES)]
    total = max(3 + H(seed, n, 'tot') % 5, len(docs))
    kinds = []
    for d in docs:
        ks = DOC_KINDS[d]
        kinds.append(ks[H(seed, n, 'mk' + d) % len(ks)])
    i = 0
    while len(kinds) < total:
        d = docs[H(seed, n, f'xd{i}') % len(docs)]
        ks = DOC_KINDS[d]
        kinds.append(ks[H(seed, n, f'xk{i}') % len(ks)])
        i += 1
    order = sorted(range(len(kinds)), key=lambda j: H(seed, n, f'o{j}'))
    kinds = [kinds[j] for j in order]

    pre = pick(PREFIX, seed, n, 'pre')
    start = 1 + H(seed, n, 'st') % 20
    wide = H(seed, n, 'wd') % 2 == 0
    used = set()
    entries = []
    texts = []
    for j, k in enumerate(kinds):
        pool = SUBJECTS[k]
        off = H(seed, n, f's{j}') % len(pool)
        subj = None
        for t in range(len(pool)):
            cand = pool[(off + t) % len(pool)]
            if cand not in used:
                subj = cand
                break
        if subj is None:
            subj = pool[off] + ' two'
        used.add(subj)
        num = start + j
        eid = f"{pre}{num:02d}" if wide else f"{pre}{num}"
        cue = CUES[k][H(seed, n, f'c{j}') % len(CUES[k])]
        tpl = TEMPLATES[cue][H(seed, n, f't{j}') % 2]
        text = tpl.format(s=subj, n=pick(CAPS, seed, n, f'cap{j}'))
        if H(seed, n, f'dt{j}') % 4 != 0:
            text += ' ' + DETAILS[k][H(seed, n, f'd{j}') % 3]
        entries.append({'entry_id': eid, 'subject': subj, 'kind': k})
        texts.append((eid, text))

    layout = (n + seed) % 4
    v = H(seed, n, 'hv') % 2
    if layout == 0:
        if v == 0:
            head = f"{name} {rel} handoff notes\nFrom {author} to the docs team\n\n"
        else:
            head = f"Handoff log for {name}, release {rel}\nEngineer: {author}\n\n"
        body = '\n'.join(f"[{e}] {t}" for e, t in texts)
        tail = '\n\nEnd of notes.' if H(seed, n, 'tl') % 2 else ''
        text_in = head + body + tail
    elif layout == 1:
        if v == 0:
            head = f"System: {name} | Release: {rel}\n"
        else:
            head = f"{name} handoff register, release {rel}\n"
        cols = [['tag', 'logged', 'note'], ['logged', 'tag', 'note'], ['tag', 'note', 'by']][H(seed, n, 'co') % 3]
        lines = ['| ' + ' | '.join(cols) + ' |']
        for j, (e, t) in enumerate(texts):
            day = 1 + H(seed, n, f'dy{j}') % 28
            mon = pick(MONTHS, seed, n, f'mo{j}')
            ini = pick(FIRST, seed, n, f'in{j}')[0] + pick(LAST, seed, n, f'il{j}')[0]
            cell = {'tag': e, 'logged': f"{day:02d} {mon}", 'note': t, 'by': ini}
            lines.append('| ' + ' | '.join(cell[c] for c in cols) + ' |')
        text_in = head + '\n'.join(lines)
    elif layout == 2:
        if v == 0:
            intro = (f"{name} is going out as release {rel} and I am handing it over. "
                     f"These are my notes, in the order I wrote them.")
        else:
            intro = (f"Handing over the {name} system, release {rel}, to the documentation group. "
                     f"Notes follow, written by {author}.")
        style = H(seed, n, 'ps') % 2
        parts = []
        for e, t in texts:
            parts.append(f"{e}: {t}" if style == 0 else f"Note {e} - {t}")
        paras = []
        i = 0
        size = 2 + H(seed, n, 'pz') % 2
        while i < len(parts):
            paras.append(' '.join(parts[i:i + size]))
            i += size
        text_in = intro + '\n\n' + '\n\n'.join(paras)
    else:
        k = 2 if len(texts) < 5 else 2 + H(seed, n, 'mm') % 2
        size = -(-len(texts) // k)
        chunks = [texts[i:i + size] for i in range(0, len(texts), size)]
        t0 = H(seed, n, 'tm') % len(TEAMS)
        out = []
        if v == 0:
            out.append(f"{name} {rel} - handoff packet\n")
        else:
            out.append(f"Handoff packet for {name} ({rel}), prepared by {author}\n")
        for ci, ch in enumerate(chunks):
            team = TEAMS[(t0 + ci) % len(TEAMS)]
            out.append(f"=== Memo {ci + 1} - {team} ===")
            for e, t in ch:
                out.append(f"[{e}] {t}")
            out.append('')
        text_in = '\n'.join(out).rstrip()

    facts = {'system_name': name, 'release_label': rel, 'entries': entries}
    return {'id': f"d-s{seed}-t285-{n:02d}", 'sample_no': SAMPLE_NO, 'input': text_in, 'facts': facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build_row(a.seed, n)))


if __name__ == '__main__':
    main()
