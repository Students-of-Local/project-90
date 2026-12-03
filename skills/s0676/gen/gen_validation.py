import argparse, hashlib, json, sys

NL = chr(10)

UNITS = [('ethics', ['ethics', 'moral philosophy']), ('metaphysics', ['metaphysics']), ('epistemology', ['epistemology', 'theory of knowledge']), ('philosophy_of_religion', ['philosophy of religion']), ('comparative_religion', ['comparative religion', 'world religions'])]
FORMATS = [('monograph', ['monograph', 'scholarly book']), ('journal_article', ['journal article']), ('anthology_chapter', ['chapter in edited volume', 'anthology chapter']), ('textbook', ['textbook', 'survey text']), ('encyclopedia_entry', ['encyclopedia entry', 'reference entry'])]
AVAILS = [('on_shelf', ['on the shelf', 'in stock']), ('interlibrary_loan', ['interlibrary loan', 'ILL']), ('not_available', ['out of print', 'not available'])]
AUTHORS = ['Alder', 'Brant', 'Corvo', 'Dane', 'Eber', 'Falk', 'Grove', 'Hale', 'Ives', 'Joss', 'Kerr', 'Lund', 'Moss', 'Nash', 'Orin', 'Pike', 'Quill', 'Rook', 'Sable', 'Thorne']
TITLES = ['Time and Particulars', 'Causation Revisited', 'Introduction to Moral Thought', 'Pilgrimage and Place', 'Ritual Across Borders', 'World Religions: A Survey', 'Sacred Texts in Transit', 'The Ethics of Belief', 'Knowing and Doubting', 'Metaphysical Foundations', 'Comparative Ritual', 'Moral Reasoning', 'Religious Experience', 'Theory of Knowledge', 'Sacred and Secular', 'The Problem of Evil', 'Ritual and Community', 'Mind and World', 'Belief and Practice', 'The Good Life']
UC = {u: cues for u, cues in UNITS}
FC = {f: cues for f, cues in FORMATS}
AC = {a: cues for a, cues in AVAILS}

def hb(seed, i, salt):
    return hashlib.sha256((seed + '-' + str(i) + '-' + salt).encode()).digest()

def pick(seq, h, off):
    return seq[int.from_bytes(h[off:off + 2], 'big') % len(seq)]

def render(i, f):
    u = f['unit']
    pl = f['page_limit']
    ey = f['earliest_year']
    cs = f['candidates']
    uc = UC[u][0]
    rows = []
    for c in cs:
        tc = UC[c['topic']][0]
        fc = FC[c['format']][0]
        ac = AC[c['availability']][0]
        rows.append('Author: ' + c['author'] + ' | Title: ' + c['title'] + ' | Year: ' + str(c['year']) + ' | Pages: ' + str(c['pages']) + ' | Subject: ' + tc + ' | Format: ' + fc + ' | Availability: ' + ac)
    t = i % 10
    if t == 0:
        return 'Course reserve request' + NL + 'Unit: ' + uc + NL + 'Maximum total pages: ' + str(pl) + NL + 'Earliest publication year: ' + str(ey) + NL + NL + 'Candidate readings' + NL + NL.join(rows)
    if t == 1:
        return 'Acquisitions worksheet' + NL + 'Course unit: ' + uc + NL + 'Page cap: ' + str(pl) + NL + 'Year floor: ' + str(ey) + NL + NL + 'Rows' + NL + 'Author | Title | Year | Pages | Subject | Format | Availability' + NL + NL.join(rows)
    if t == 2:
        return 'Syllabus appendix' + NL + 'This unit is ' + uc + ' for the course.' + NL + 'Outside reading may total at most ' + str(pl) + ' pages.' + NL + 'Only items published in ' + str(ey) + ' or later are eligible.' + NL + NL + 'Entries' + NL + NL.join(rows)
    if t == 3:
        return 'Reading packet cover sheet' + NL + 'Unit category: ' + uc + NL + 'Total page ceiling: ' + str(pl) + NL + 'Publication cutoff: ' + str(ey) + NL + NL + 'Packet contents' + NL + NL.join(rows)
    if t == 4:
        return 'Catalog export with codebook' + NL + 'Codebook: unit is the course category; page_limit is the total page ceiling; earliest_year is the publication cutoff.' + NL + 'Record unit: ' + uc + NL + 'Record page_limit: ' + str(pl) + NL + 'Record earliest_year: ' + str(ey) + NL + NL + 'Records' + NL + NL.join(rows)
    if t == 5:
        return 'Departmental reading list' + NL + 'For the ' + uc + ' unit, the outside reading allowance is ' + str(pl) + ' pages.' + NL + 'The department requires publication year ' + str(ey) + ' or newer.' + NL + NL + 'Proposed items' + NL + NL.join(rows)
    if t == 6:
        return 'Reserve desk work order' + NL + 'Course category: ' + uc + NL + 'Page allowance: ' + str(pl) + NL + 'Minimum publication year: ' + str(ey) + NL + NL + 'Items to review' + NL + NL.join(rows)
    if t == 7:
        return 'Bibliography planning sheet' + NL + 'Unit: ' + uc + NL + 'Page budget: ' + str(pl) + NL + 'Year floor: ' + str(ey) + NL + NL + 'Candidate list' + NL + NL.join(rows)
    if t == 8:
        return 'Course materials request' + NL + 'We need outside reading for the ' + uc + ' unit.' + NL + 'Please keep the total at or below ' + str(pl) + ' pages.' + NL + 'Use only material from ' + str(ey) + ' onward.' + NL + NL + 'Items' + NL + NL.join(rows)
    return 'Library catalog query results' + NL + 'Query unit: ' + uc + NL + 'Query page_limit: ' + str(pl) + NL + 'Query earliest_year: ' + str(ey) + NL + NL + 'Hits' + NL + NL.join(rows)

def make_case(seed, i):
    h = hb(seed, i, 'main')
    off = int.from_bytes(h[0:2], 'big') % len(UNITS)
    unit_idx = (i + off) % len(UNITS)
    unit, ucues = UNITS[unit_idx]
    page_limit = pick([120, 150, 180, 200, 240, 300, 360], h, 2)
    earliest_year = pick([1975, 1980, 1985, 1990, 1995, 2000], h, 4)
    n = 3 + int.from_bytes(h[6:8], 'big') % 3
    candidates = []
    for j in range(n):
        hh = hb(seed, i, 'c' + str(j))
        if j == 0:
            topic = unit
        else:
            topic = UNITS[int.from_bytes(hh[0:2], 'big') % len(UNITS)][0]
        author = pick(AUTHORS, hh, 2)
        title = pick(TITLES, hh, 4)
        year = earliest_year - 10 + int.from_bytes(hh[6:8], 'big') % 30
        pages = 20 + int.from_bytes(hh[8:10], 'big') % 180
        fmt = pick(FORMATS, hh, 10)[0]
        avail = pick(AVAILS, hh, 12)[0]
        candidates.append({'author': author, 'title': title, 'year': year, 'pages': pages, 'topic': topic, 'format': fmt, 'availability': avail})
    c0 = candidates[0]
    c0['topic'] = unit
    c0['year'] = earliest_year + 5
    c0['pages'] = min(c0['pages'], page_limit)
    c0['availability'] = 'on_shelf'
    if n >= 2:
        c1 = candidates[1]
        c1['topic'] = UNITS[(unit_idx + 1) % len(UNITS)][0]
        c1['year'] = earliest_year - 5
        c1['pages'] = page_limit + 20
    if n >= 3:
        c2 = candidates[2]
        c2['topic'] = unit
        c2['year'] = earliest_year + 2
        c2['availability'] = 'not_available'
    facts = {'unit': unit, 'page_limit': page_limit, 'earliest_year': earliest_year, 'candidates': candidates}
    text = render(i, facts)
    return {'id': 'v-s0676-' + str(i).zfill(2), 'sample_no': 676, 'input': text, 'facts': facts}

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--seed', required=True)
    p.add_argument('--per-task', type=int, default=10)
    a = p.parse_args()
    for i in range(a.per_task):
        row = make_case(a.seed, i)
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + NL)

if __name__ == '__main__':
    main()
