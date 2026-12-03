---
name: s0676
description: Compile an outside-reading bibliography from a messy list of candidate books, articles and reference works, using fixed include/exclude rules and a fixed order.
---

# Outside-Reading Bibliography (Project 90, <= 3B Tier)

You get unit requirements (topic, course level, page limit, earliest year) and a list of candidate sources (catalog export, spreadsheet rows, e-mail notes). Decide each source and number the ones that go in the bibliography.

## Output Format

Reply with ONE JSON object. No ``` fences, no extra words. One entry per source, in the SAME order as the input list. Do not drop or reorder sources.

{"included_count": 3, "entries": [
{"author": "Surname", "title": "Title", "kind": "primary_source", "decision": "include", "reason": "ok", "order": 1},
{"author": "Surname", "title": "Title", "kind": "secondary_source", "decision": "exclude", "reason": "too_long", "order": 0}
]}

## Reading the input

Fields may come in any order, in a table with | or tabs, or in sentences. Find for each source: author, title, year, pages, kind, topic, level, availability.
- author = SURNAME ONLY, copied exactly. "Arendt, Hannah" and "Hannah Arendt" both give Arendt. Keep capitals (de Beauvoir stays as printed).
- title = copied character for character, with subtitle, colons and capitals. Remove only surrounding quote marks and a final period.
- year = the four-digit year of the listed edition. pages = digits only ("212 pp." gives 212).
- Wording to value (use the phrase that appears):
  - kind: primary text / primary source / original text = primary_source. monograph / scholarly study / journal article = secondary_source. encyclopedia / dictionary / handbook = reference_work.
  - topic and unit topic: Ethics or moral philosophy = ethics. Metaphysics = metaphysics. Epistemology or theory of knowledge = epistemology. Philosophy of Religion = philosophy_of_religion. World Religions or comparative religion = world_religions. Biblical Studies or scripture studies = biblical_studies.
  - level: introductory / intro level / undergraduate survey = introductory. advanced / graduate-level / upper-division = advanced. all levels / general audience = all_levels.
  - availability: in library / online access / on reserve = available. not held / out of print / no access = unavailable.

## Steps

1. Write down the unit topic, course level, max pages, earliest year.
2. For EACH source, test these rules IN THIS ORDER. The first rule that fails gives the reason. Stop there.
   1. wrong_topic: source topic is not the unit topic.
   2. wrong_level: source level is not all_levels AND is not the course level.
   3. too_long: pages is MORE than max pages. (Equal is fine.)
   4. too_old: kind is secondary_source AND year is EARLIER than earliest year. (Equal is fine. Primary sources and reference works are never too_old.)
   5. unavailable: availability is unavailable.
   If no rule fails: decision include, reason ok.
3. Excluded: decision exclude, reason = the failed rule, order 0.
4. kind in the output is always the source's own kind (even when excluded).
5. Number the included sources 1, 2, 3, ... with NO gaps:
   - first all primary_source, then all secondary_source, then all reference_work;
   - inside one kind, by author surname A to Z (ignore capitals); if the same surname, older year first.
   Write that number in each included entry's order.
6. included_count = how many entries are include.
7. Check: entries count equals sources count; order numbers are 1..included_count once each.

## Traps (Do Not Do These)

- Do not use the first name or initials in author.
- Do not add quotes, "pp." or a trailing period to title.
- Do not reorder entries to match the bibliography; only the order number shows the bibliography position.
- Do not apply the year rule to primary sources or reference works.
- Do not exclude a source whose pages equal max pages or whose year equals earliest year.
- Do not give an excluded source an order other than 0.
- Do not use any reason other than ok, wrong_topic, wrong_level, too_long, too_old, unavailable.
- A source that fails two rules gets only the FIRST failed rule in the list above.

## Example

Input:
Unit: Ethics (introductory course). Reading limit 120 pages per assignment. Secondary sources must be from 2000 or later.
Candidates from the catalog:
1. Aristotle | Nicomachean Ethics, Book II | 1998 | 40 pp. | primary text | Ethics | all levels | in library
2. Singer, Peter | Practical Ethics | 2011 | 150 pp. | monograph | moral philosophy | introductory | on reserve
3. Foot, Philippa | Natural Goodness | 2001 | 60 pp. | monograph | Ethics | graduate-level | in library
4. Blackburn, Simon | Being Good | 2001 | 110 pp. | monograph | Ethics | introductory | in library
5. Lowe, E. J. | The Possibility of Metaphysics | 1998 | 80 pp. | monograph | Metaphysics | advanced | in library
6. MacIntyre, Alasdair | A Short History of Ethics | 1966 | 90 pp. | monograph | Ethics | introductory | in library
7. Becker | Encyclopedia of Ethics | 1992 | 30 pp. | encyclopedia | Ethics | all levels | in library
8. Mill | Utilitarianism | 1863 | 64 pp. | primary text | Ethics | introductory | not held

Work:
1 topic ok, level all, 40<=120, primary so no year rule, available: include.
2 150 > 120: too_long. 3 level advanced is not introductory: wrong_level.
4 all rules pass: include. 5 Metaphysics is not ethics: wrong_topic.
6 secondary, 1966 < 2000: too_old. 7 reference work, year ignored: include.
8 all pass but not held: unavailable.
Order: primary Aristotle = 1; secondary Blackburn = 2; reference Becker = 3.

Output:
{"included_count": 3, "entries": [
{"author": "Aristotle", "title": "Nicomachean Ethics, Book II", "kind": "primary_source", "decision": "include", "reason": "ok", "order": 1},
{"author": "Singer", "title": "Practical Ethics", "kind": "secondary_source", "decision": "exclude", "reason": "too_long", "order": 0},
{"author": "Foot", "title": "Natural Goodness", "kind": "secondary_source", "decision": "exclude", "reason": "wrong_level", "order": 0},
{"author": "Blackburn", "title": "Being Good", "kind": "secondary_source", "decision": "include", "reason": "ok", "order": 2},
{"author": "Lowe", "title": "The Possibility of Metaphysics", "kind": "secondary_source", "decision": "exclude", "reason": "wrong_topic", "order": 0},
{"author": "MacIntyre", "title": "A Short History of Ethics", "kind": "secondary_source", "decision": "exclude", "reason": "too_old", "order": 0},
{"author": "Becker", "title": "Encyclopedia of Ethics", "kind": "reference_work", "decision": "include", "reason": "ok", "order": 3},
{"author": "Mill", "title": "Utilitarianism", "kind": "primary_source", "decision": "exclude", "reason": "unavailable", "order": 0}
]}
