import argparse
import hashlib
import json


class R:
    def __init__(self, key):
        self.key = key
        self.i = 0

    def n(self, k):
        h = hashlib.sha256(f"{self.key}-{self.i}".encode()).digest()
        self.i += 1
        return int.from_bytes(h[:8], 'big') % k

    def pick(self, lst):
        return lst[self.n(len(lst))]

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.n(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


TYPE_CUES = {
    'offering_document': ['private placement memorandum', 'offering memorandum', 'prospectus', 'term sheet', 'subscription document'],
    'marketing_material': ['fact sheet', 'pitch deck', 'brochure', 'advertisement', 'web page', 'social media post', 'investor email'],
}
AUD_CUES = {
    'retail': ['general public', 'retail investors', 'individual investors'],
    'qualified_investors': ['accredited investors', 'qualified purchasers', 'institutional investors'],
}
STYLES = {
    'pitch deck': ['Slide {n}'],
    'fact sheet': ['Panel {n}', 'Section {n} {T}'],
    'brochure': ['Panel {n}', 'Page {n}'],
    'advertisement': ['Paragraph {n}', 'Line {n}'],
    'web page': ['Paragraph {n}', 'Section {n} {T}'],
    'social media post': ['Post {n}', 'Paragraph {n}'],
    'investor email': ['Paragraph {n}'],
    'private placement memorandum': ['Section {n} {T}', 'Section {n}.{m} {T}'],
    'offering memorandum': ['Section {n} {T}', 'Section {n}.{m} {T}'],
    'prospectus': ['Section {n} {T}', 'Part {n} {T}'],
    'term sheet': ['Term {n} {T}', 'Section {n} {T}'],
    'subscription document': ['Section {n} {T}', 'Part {n} {T}'],
}
TOPICS = {
    'net_performance_with_periods': ['Performance', 'Track Record', 'Historical Returns'],
    'gross_performance_only': ['Performance', 'Track Record', 'Historical Returns'],
    'single_period_performance': ['Performance', 'Track Record', 'Historical Returns'],
    'hypothetical_projection': ['Target Returns', 'Projected Outcomes', 'Illustrations'],
    'guarantee_language': ['Overview', 'Investment Objective', 'Income Strategy'],
    'sourced_claim': ['Awards and Rankings', 'Market Position', 'Why Choose Us'],
    'unsourced_claim': ['Awards and Rankings', 'Market Position', 'Why Choose Us'],
    'testimonial_disclosed': ['Investor Voices', 'Testimonials'],
    'testimonial_undisclosed': ['Investor Voices', 'Testimonials'],
    'risk_balanced': ['Risk Factors', 'Risk Considerations', 'Important Risks'],
    'risk_downplayed': ['Risk Factors', 'Risk Considerations', 'Important Risks'],
    'fees_complete': ['Fees', 'Fees and Expenses', 'Fee Summary'],
    'fees_incomplete': ['Fees', 'Fees and Expenses', 'Fee Summary'],
    'legend_present': ['Legends', 'Eligibility', 'Notice to Investors'],
    'legend_missing': ['Legends', 'Eligibility', 'Notice to Investors'],
}
SEC_TOPICS = ['Conflicts of Interest', 'Valuation Policy', 'Redemption Terms', 'Custody Arrangements',
              'Use of Leverage', 'Liquidity Terms', 'Side Letters', 'Tax Considerations', 'Standard Disclosures']

TPL = {
    'net_performance_with_periods': [
        '{f} returned {a}% over one year, {b}% annualized over five years and {c}% annualized over ten years, all shown net of fees. Past results are no indication of future results.',
        'Annualized 1-, 5- and 10-year returns for the Class A shares: {a}%, {b}% and {c}%, calculated through {mon} {y}.',
        'Standardized performance through {mon} {y} (after fees and expenses): 1 year {a}%, 5 years {b}%, 10 years {c}%.',
    ],
    'gross_performance_only': [
        '{f} produced {a}% annualized since inception, gross of fees, against {b}% for the benchmark.',
        'Returns shown before fees and expenses: {a}% year to date and {b}% over the last twelve months.',
        "The composite has compounded at {a}% a year over the strategy's life (gross returns only, with no deduction for the advisory fee).",
    ],
    'single_period_performance': [
        'Our best year only is on display here: {a}% in {y}. Investors in {f} have been rewarded ever since.',
        'Headline number, one-year return only: {a}% for the twelve months ended {mon} {y}.',
        '{f} gained {a}% in Q{q} {y} (single quarter shown), the strongest stretch in its history.',
    ],
    'guarantee_language': [
        '{f} pays guaranteed income of {a}% a year, distributed monthly.',
        'A risk-free way to earn {a}% on cash you do not need today.',
        'With our hedged overlay you cannot lose. Capital is always preserved.',
    ],
    'sourced_claim': [
        '{f} was named a leading fund in its category for {y}. Source: Meridian Fund Ratings, data as of December 31, {y}.',
        'Assets under management reached ${x} million as of {mon} {y}. Source: Calloway Fund Services administrator statement dated {mon} 28, {y}.',
        'The strategy ranked 12th of 214 peers over five years (source and date cited in footnote 3: Pinegrove Peer Survey, {mon} {y}).',
    ],
    'unsourced_claim': [
        '{f}: the #1 fund in its category.',
        'The top-ranked manager of infrastructure debt in the region.',
        'Join the best-performing credit strategy of the last decade.',
    ],
    'hypothetical_projection': [
        'Hypothetical growth of $10,000 invested in {f}: ${v} after ten years at a steady {a}% a year.',
        'We target a projected return of {a}% to {b}% a year over a seven-year hold.',
        'These back-tested results show the model portfolio would have gained {a}% annually since {y}.',
    ],
    'testimonial_disclosed': [
        '"{f} helped me retire two years early," says Dana R., an investor since {y} (testimonial with disclosure: Dana is a current client and was not paid for this statement).',
        '"The team answers every question quickly." - M. Okafor, limited partner since {y}; compensation and client status disclosed in the footer (unpaid, current investor).',
    ],
    'testimonial_undisclosed': [
        '"Best decision I ever made," - Priya S. (testimonial with no disclosure of her relationship to the firm).',
        '"Thanks to {f} my portfolio has never looked better." - Priya S. (client quote, compensation not disclosed in the draft).',
    ],
    'risk_balanced': [
        'Investors may lose money, including the entire amount invested. Leverage and illiquid positions can magnify losses.',
        'An investment in {f} involves a loss of principal. Results are not assured and shares are not bank deposits.',
        'Principal risks include credit risk, interest-rate risk, liquidity risk and manager risk. Read the full risk section before investing.',
    ],
    'risk_downplayed': [
        '{f} is a low risk way to grow your savings.',
        'A safe home for your money, whatever the market does.',
        'Enjoy equity-like growth with no downside.',
    ],
    'fees_complete': [
        'The management fee, performance fee and expenses are set out below: 1.25% a year, 15% over a 6% hurdle, and operating expenses capped at 0.40%.',
        'Fee summary: {a}% annual management fee, 15% performance fee above the hurdle and fund expenses of about 0.35%; all fees listed here are charged to the fund.',
        'Cost table with all fees listed: management {a}%, incentive 20% over the high-water mark, administration and audit expenses 0.30%.',
    ],
    'fees_incomplete': [
        'Pricing is simple: a management fee only, {a}% a year.',
        'Investors pay {a}% a year, with the performance fee not mentioned anywhere on the page.',
        'The fee schedule shows the {a}% advisory fee; expenses omitted from the table.',
    ],
    'legend_present': [
        'Interests are offered to accredited investors only and have not been approved or disapproved by any regulator.',
        'The interests are not registered under the Securities Act of 1933 and may not be resold without an exemption.',
        'Page footer: eligibility legend shown in bold on every page, with the resale restrictions.',
    ],
    'legend_missing': [
        'Opening summary for prospective investors in {f}; there is no eligibility legend on this page.',
        'Cover text only, with the standard legend omitted in the last round of edits.',
        'Summary of terms for {f} follows. There is no accredited investor legend on the cover or in the footer.',
    ],
    'section_present': [
        '{t}: section included, running {p} pages.',
        '{t} language is present in document at the position the checklist requires.',
    ],
    'section_absent': [
        '{t}: section not included in the draft sent for review.',
        '{t} disclosure missing from the draft.',
        'Nothing on {t} appears; the topic is not in document.',
    ],
}

NAMES = ['Harbor', 'Northfield', 'Evergreen', 'Cedar Hill', 'Granite Peak', 'Larkspur', 'Quarry Lane', 'Alder', 'Bluewater',
         'Summit Row', 'Foxglove', 'Ironbridge', 'Tamarack', 'Westmere', 'Kestrel', 'Brightwell', 'Oakhaven', 'Silverleaf']
KINDS = ['Growth Fund', 'Income Fund', 'Credit Partners LP', 'Opportunities Fund', 'Real Assets Fund', 'Equity Fund',
         'Infrastructure Trust', 'Multi-Strategy Fund', 'Municipal Bond Fund', 'Direct Lending Fund']
PERIODS = ['Q1', 'Q2', 'Q3', 'Q4', '2024 Annual', 'March 2025', 'Spring 2025', '', '', '']
PEOPLE = ['Maren Holt', 'Teo Vasquez', 'Imani Brooks', 'Pavel Novak', 'Lucia Ferrante', 'Owen Takahashi', 'Ruth Adeyemi', 'Callum Reid']
FIRMS = ['Calder Ridge Capital', 'Stonegate Asset Management', 'Pellam Partners', 'Marlowe & Finch Advisers']
TEAMS = ['Marketing', 'Investor Relations', 'Product Strategy', 'Fund Distribution']
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
CHANNELS = ['posted to the firm website', 'sent through the distribution platform', 'mailed with the quarterly investor pack',
            "uploaded to the placement agent's data room", 'presented at two regional investor events']


def num(x, r):
    return f"{x:,}" if r.n(2) else str(x)


def date_str(r):
    return f"{r.pick(MONTHS)} {1 + r.n(28)}, {2024 + r.n(2)}"


def build(seed, n):
    r = R(f"{seed}-{n}")
    layout = n % 3
    dtype = 'marketing_material' if (n // 3 + seed) % 2 == 0 else 'offering_document'
    tphrase = r.pick(TYPE_CUES[dtype])
    aud = 'retail' if r.n(100) < (50 if dtype == 'marketing_material' else 30) else 'qualified_investors'
    aphrase = r.pick(AUD_CUES[aud])
    q = aud == 'qualified_investors'
    fund = f"{r.pick(NAMES)} {r.pick(KINDS)}"
    period = r.pick(PERIODS)
    suffix = tphrase.title()
    if tphrase in ('private placement memorandum', 'offering memorandum') and r.n(2):
        suffix = 'Confidential ' + suffix
    title = ' '.join(x for x in [fund, period, suffix] if x)

    mode = r.n(10)
    clean = mode < 2
    bad = 2 <= mode < 5

    def choose(good, badf):
        if clean:
            return good
        if bad:
            return badf if r.n(10) < 8 else good
        return badf if r.n(2) else good

    cand = ['perf', 'claim', 'testi', 'risk', 'fees', 'sec1', 'sec2']
    if q:
        cand.append('legend')
    if not clean:
        cand.append('guar')
    cand = r.shuffle(cand)[:min(len(cand), 4 + r.n(5))]
    cand.sort(key=lambda g: 1 if g.startswith('sec') else 0)
    sec_topics = r.shuffle(SEC_TOPICS)
    style = r.pick(STYLES[tphrase])
    items = []
    counter = 0
    for g in cand:
        if g == 'perf':
            feat = 'net_performance_with_periods' if clean else r.pick(
                ['net_performance_with_periods', 'gross_performance_only', 'single_period_performance', 'hypothetical_projection'])
        elif g == 'claim':
            feat = choose('sourced_claim', 'unsourced_claim')
        elif g == 'testi':
            feat = choose('testimonial_disclosed', 'testimonial_undisclosed')
        elif g == 'risk':
            feat = choose('risk_balanced', 'risk_downplayed')
        elif g == 'fees':
            feat = choose('fees_complete', 'fees_incomplete')
        elif g == 'legend':
            feat = choose('legend_present', 'legend_missing')
        elif g == 'guar':
            feat = 'guarantee_language'
        else:
            feat = choose('section_present', 'section_absent')
        if g.startswith('sec'):
            topic = sec_topics.pop()
            ref = f"Checklist: {topic}"
        else:
            counter += 1
            topic = r.pick(TOPICS[feat])
            ref = style.format(n=counter, m=1 + r.n(3), T=topic).strip()
        a = f"{3 + r.n(12)}.{r.n(10)}"
        b = f"{2 + r.n(10)}.{r.n(10)}"
        c = f"{2 + r.n(9)}.{r.n(10)}"
        vals = dict(f=fund, a=a, b=b, c=c, y=2020 + r.n(5), mon=r.pick(MONTHS), q=1 + r.n(4),
                    x=num(120 + r.n(9000), r), v=num(14000 + r.n(30000), r), t=topic, p=2 + r.n(9))
        text = r.pick(TPL[feat]).format(**vals)
        items.append((ref, feat, text))

    req = f"CR-{seed}{n:02d}-{100 + r.n(900)}"
    sender = r.pick(PEOPLE)
    reviewer = r.pick([p for p in PEOPLE if p != sender])
    team = r.pick(TEAMS)
    firm = r.pick(FIRMS)
    date = date_str(r)
    date2 = date_str(r)
    ver = 2 + r.n(6)
    x = 120 + r.n(9000)
    aum = r.pick([f"AUM of ${num(x, r)} million", f"assets under management of ${num(x, r)} million",
                  f"${num(x, r)} million in AUM"])
    aud_sent = r.pick([f"Intended audience: {aphrase}.", f"It is meant for {aphrase}.", f"The piece will be shown to {aphrase}."])
    ask = r.pick([
        'Please review each labeled part of the draft against our marketing and offering rules and tell us what can stay, what has to be revised, what has to be removed and whether the whole piece can be released.',
        'Can you go through every labeled part, flag what needs to change or come out, note anything the draft still has to add, and give us a release call?',
        'We need a part-by-part compliance read of the draft, with a decision on each part and an overall view on release.',
    ])
    recipients = num(1000 + r.n(40000), r)
    delim = r.pick([': ', ' - '])

    def line(ref, text):
        d = ' - ' if ':' in ref else delim
        return f"{ref}{d}{text}"

    if layout == 0:
        cover = (f"Cover note: the draft {tphrase} for {fund}, prepared by {team}. {aud_sent} Current {aum}. "
                 f"Planned release {date2}. Version {ver} replaces v{ver - 1}, which carried layout comments only.")
        dist = (f"Distribution plan: {r.pick(CHANNELS)}. Expected recipients about {recipients}. Owner: {sender}. "
                f"Release is held until Compliance confirms in writing.")
        lines = [f"Compliance review request {req}", f"From: {sender}, {team}", f"To: {reviewer}, Fund Compliance",
                 f"Date: {date}", f"Subject: {title} - pre-release review", '', ask, '',
                 '=== Document 1: Cover note ===', cover, '', '=== Document 2: Draft text ===', title, '']
        lines.append('\n\n'.join(line(a, t) for a, _, t in items))
        lines += ['', '=== Document 3: Distribution plan ===', dist]
    elif layout == 1:
        cols = r.pick([['Draft text', 'Page', 'Last edited by'], ['Page', 'Last edited by', 'Draft text'],
                       ['Last edited by', 'Draft text', 'Page']])
        lines = [f"{firm} compliance review log, request {req}", f"Document: {title}",
                 f"Document type: {tphrase} | Audience: {aphrase} | Version: v{ver} | Logged {date}",
                 f"Fund snapshot: {aum}; owner {team}", '', ' | '.join(['Ref'] + cols)]
        for a, _, t in items:
            cell = {'Draft text': t, 'Page': str(1 + r.n(14)), 'Last edited by': r.pick(PEOPLE)}
            lines.append(' | '.join([a] + [cell[c] for c in cols]))
        lines += ['', 'Reviewer notes: none yet. Please give a decision for every row and an overall call.', ask]
    else:
        lines = [f"Hi {reviewer},", '',
                 f"I'm sending over the draft {tphrase} for {fund}. {aud_sent} We are at v{ver} and want to publish around {date2}; "
                 f"the fund currently has {aum}. Compliance sign-off is needed first. The text is pasted below with each part labeled as it appears in the draft.",
                 '', title, '']
        lines.append('\n\n'.join(line(a, t) for a, _, t in items))
        lines += ['', ask, '', 'Thanks,', sender, team]
    text = '\n'.join(lines)
    facts = {
        'document_title': title,
        'document_type': dtype,
        'audience': aud,
        'items': [{'ref': a, 'feature': f} for a, f, _ in items],
    }
    return {'id': f"d-s{seed}-t66-{n:02d}", 'sample_no': 66, 'input': text, 'facts': facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    for n in range(args.per_task):
        print(json.dumps(build(args.seed, n)))


if __name__ == '__main__':
    main()
