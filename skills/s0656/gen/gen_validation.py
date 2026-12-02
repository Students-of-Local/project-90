import argparse
import hashlib
import json
import sys

SAMPLE_NO = 656
TOPICS = ['theory', 'research_methods', 'case_study', 'history', 'policy']
TOPIC_CUES = {
    'theory': ['theory', 'theoretical foundations'],
    'research_methods': ['research methods', 'methodology'],
    'case_study': ['case study', 'case studies'],
    'history': ['history', 'historical'],
    'policy': ['policy', 'policy analysis'],
}
SUBJECT_CUES = TOPIC_CUES
FORMATS = ['journal_article', 'monograph', 'conference_paper', 'textbook', 'website']
FORMAT_CUES = {
    'journal_article': ['journal article', 'peer-reviewed article'],
    'monograph': ['monograph', 'scholarly book'],
    'conference_paper': ['conference paper', 'proceedings paper'],
    'textbook': ['textbook', 'course text'],
    'website': ['website', 'web page'],
}
COURSES = [
    'Advanced Pedagogy Seminar',
    'Curriculum Design Workshop',
    'Learning Sciences Colloquium',
    'Higher Education Policy Lab',
    'Instructional Design Studio',
    'Quantitative Methods for Teachers',
    'History of Education Seminar',
    'Case-Based Teaching Workshop',
    'Educational Research Practicum',
    'Postsecondary Teaching Seminar',
]
SURNAMES = ['Alder', 'Brennan', 'Calder', 'Doyle', 'Ellery', 'Fenwick', 'Gale', 'Hollis', 'Ives', 'Jarvis', 'Kerr', 'Linden', 'Mercer', 'Norris', 'Orwin', 'Pike', 'Quill', 'Rowe', 'Sable', 'Thorne']
TITLES = [
    'Foundations of Learning Theory',
    'Designing Classroom Inquiry',
    'Methods for Educational Research',
    'Case Studies in Postsecondary Teaching',
    'A History of Curriculum Reform',
    'Policy Analysis for Higher Education',
    'Assessment and Feedback in Practice',
    'Teaching with Technology',
    'Reading Across the Disciplines',
    'Seminar in Instructional Design',
    'Evidence-Based Teaching Strategies',
    'The Postsecondary Classroom',
    'Comparative Education Policy',
    'Qualitative Inquiry in Education',
    'Learning Analytics for Teachers',
    'Curriculum and Standards',
    'History of Educational Ideas',
    'Case-Based Problem Solving',
    'Research Design for Practitioners',
    'Theory and Practice of Mentoring',
]
INSTRUCTORS = ['Dr. Arden', 'Prof. Bell', 'Dr. Corin', 'Prof. Dane', 'Dr. Emery']

def digest_int(seed, n, salt):
    return int(hashlib.sha256(f'{seed}-{n}-{salt}'.encode()).hexdigest(), 16)

def make_entries(seed, n, topic, min_year, max_pages):
    count = 4 + digest_int(seed, n, 'count') % 3
    entries = []
    for i in range(count):
        eid = f'CAT-{n + 1}{i + 1:02d}'
        author = SURNAMES[digest_int(seed, n, f'author{i}') % len(SURNAMES)]
        title = TITLES[digest_int(seed, n, f'title{i}') % len(TITLES)]
        year = min_year - 4 + digest_int(seed, n, f'year{i}') % 10
        pages = max(30, max_pages - 60 + digest_int(seed, n, f'pages{i}') % 120)
        fmt = FORMATS[digest_int(seed, n, f'fmt{i}') % len(FORMATS)]
        subj = TOPICS[digest_int(seed, n, f'subj{i}') % len(TOPICS)]
        if i == 0:
            subj = topic
            year = min_year + digest_int(seed, n, 'goodyear') % 5
            pages = max(20, max_pages - digest_int(seed, n, 'goodpages') % 25)
        elif i == 1:
            subj = TOPICS[(TOPICS.index(topic) + 1) % len(TOPICS)]
            year = min_year - 1
            pages = max_pages + 7
        elif i == 2:
            subj = TOPICS[(TOPICS.index(topic) + 2) % len(TOPICS)]
            year = min_year + 2
            pages = max_pages + 19
        entries.append({
            'id': eid,
            'author_surname': author,
            'title': title,
            'year': year,
            'format': fmt,
            'subject': subj,
            'pages': pages,
        })
    return entries

def render(seed, n, course, topic, min_year, max_pages, entries):
    offset = digest_int(seed, 0, 'offset') % 5
    t = (n + offset) % 5
    if t == 0:
        lines = [
            'MEMORANDUM',
            'To: Outside Reading Committee',
            f'Course: {course}',
            f'Assignment focus: {TOPIC_CUES[topic][0]}.',
            f'Eligibility window: publication year {min_year} or later.',
            f'Length cap: no assigned item may exceed {max_pages} pages.',
            '',
            'CATALOG EXPORT (pipe-delimited)',
            'ID | Lead author | Title | Year | Material type | Subject area | Pages',
        ]
        for e in entries:
            lines.append(f"{e['id']} | {e['author_surname']} | {e['title']} | {e['year']} | {FORMAT_CUES[e['format']][0]} | {SUBJECT_CUES[e['subject']][0]} | {e['pages']}")
        lines.append('Compile the bibliography from the eligible catalog rows.')
        return '\n'.join(lines)
    if t == 1:
        lines = [
            f"From: {INSTRUCTORS[digest_int(seed, n, 'inst') % len(INSTRUCTORS)]}",
            f'Subject: outside reading list for {course}',
            '',
            f'Please pull specialized materials whose focus is {TOPIC_CUES[topic][1]}.',
            f'Only include items from {min_year} onward and keep each item at or under {max_pages} pages.',
            '',
            'Catalog attachment follows in export order:',
        ]
        for i, e in enumerate(entries, 1):
            lines.append(f"{i}. {e['id']} — {e['author_surname']}, {e['title']} ({e['year']}); {FORMAT_CUES[e['format']][1]}; subject: {SUBJECT_CUES[e['subject']][1]}; {e['pages']} pages.")
        lines.append('Return the compiled bibliography as the deliverable.')
        return '\n'.join(lines)
    if t == 2:
        lines = [
            '# Library catalog export for course reading packet',
            f'# Course: {course}',
            f'# Required focus: {TOPIC_CUES[topic][0]}',
            f'# Earliest year: {min_year}',
            f'# Maximum pages: {max_pages}',
            'id,author_surname,title,year,material_type,subject_area,pages',
        ]
        for e in entries:
            lines.append(f"{e['id']},{e['author_surname']},{e['title']},{e['year']},{FORMAT_CUES[e['format']][0]},{SUBJECT_CUES[e['subject']][0]},{e['pages']}")
        lines.append('# Task: compile the outside reading bibliography from qualifying rows.')
        return '\n'.join(lines)
    if t == 3:
        lines = [
            'READING ASSIGNMENT WORKSHEET',
            f'Course\t{course}',
            f'Topic\t{TOPIC_CUES[topic][1]}',
            f'Minimum publication year\t{min_year}',
            f'Maximum pages per item\t{max_pages}',
            '',
            'Catalog\tID\tAuthor\tTitle\tYear\tFormat\tSubject\tPages',
        ]
        for e in entries:
            lines.append(f"Row\t{e['id']}\t{e['author_surname']}\t{e['title']}\t{e['year']}\t{FORMAT_CUES[e['format']][1]}\t{SUBJECT_CUES[e['subject']][1]}\t{e['pages']}")
        lines.append('Deliverable: compiled bibliography of specialized materials.')
        return '\n'.join(lines)
    lines = [
        'SPECIALIZED MATERIALS DATABASE EXPORT',
        f'Course memo reference: {course}',
        f'Reading focus: {TOPIC_CUES[topic][0]}',
        f'Publication cutoff: {min_year}',
        f'Page ceiling: {max_pages}',
    ]
    for e in entries:
        lines.append('')
        lines.append(f"RECORD {e['id']}")
        lines.append(f"Lead author surname: {e['author_surname']}")
        lines.append(f"Title: {e['title']}")
        lines.append(f"Publication year: {e['year']}")
        lines.append(f"Material type: {FORMAT_CUES[e['format']][0]}")
        lines.append(f"Subject area: {SUBJECT_CUES[e['subject']][0]}")
        lines.append(f"Page count: {e['pages']}")
    lines.append('')
    lines.append('Compile the bibliography using only records that meet the memo limits.')
    return '\n'.join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    rows = []
    for n in range(args.per_task):
        topic = TOPICS[(n + digest_int(args.seed, 0, 'topicoff')) % len(TOPICS)]
        course = COURSES[(n + digest_int(args.seed, 0, 'courseoff')) % len(COURSES)]
        min_year = 2008 + digest_int(args.seed, n, 'minyear') % 15
        max_pages = 120 + digest_int(args.seed, n, 'maxpages') % 141
        entries = make_entries(args.seed, n, topic, min_year, max_pages)
        input_text = render(args.seed, n, course, topic, min_year, max_pages, entries)
        facts = {
            'course': course,
            'topic': topic,
            'min_year': min_year,
            'max_pages': max_pages,
            'entries': entries,
        }
        rows.append({
            'id': f'v-{SAMPLE_NO}-{n:02d}',
            'sample_no': SAMPLE_NO,
            'input': input_text,
            'facts': facts,
        })
    out = '\n'.join(json.dumps(r, ensure_ascii=False) for r in rows)
    sys.stdout.write(out + '\n')

if __name__ == '__main__':
    main()
