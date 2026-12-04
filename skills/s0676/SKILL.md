---
name: s0676
description: Compile an outside-reading bibliography from a packet of candidate sources, as one JSON object.
---

# Outside-Reading Bibliography (Project 90, <= 3B Tier)

The packet gives an assignment topic, an earliest-year rule, and candidate entries. For EVERY entry, in the order given, decide include or exclude, say why, give the section, and give the alphabetical position.

## Output Format

One JSON object. No ``` fences. No other text.

{"items": [{"title": "...", "decision": "include", "reason": "ok", "section": "primary", "position": 2}], "included_count": 2}

- One object in "items" per entry, SAME order as the packet. Never drop or reorder entries.
- "title": copy character for character, original capitalization, no quotation marks, no year (e.g. On Virtue Ethics, Critique of Pure Reason).
- "decision": include or exclude.
- "reason", "section", "position": see below.
- "included_count": how many entries have decision include (a number, not text).

## Steps

For each entry, read these facts: author surname, title, year, topic, kind (primary source or scholarly study), medium (book, journal article, web page), availability.

Test the rules IN THIS ORDER. The first rule that fails gives the reason; stop there.

1. Entry topic is not the assignment topic -> exclude, reason wrong_topic.
2. Medium is web page -> exclude, reason web_source.
3. Kind is scholarly study AND year is less than the earliest year -> exclude, reason too_old. (A primary source is NEVER too_old, however old. A year equal to the earliest year is fine.)
4. Availability is "not available" / "out of print, no copy" -> exclude, reason unavailable.
5. Nothing failed -> include, reason ok.

Section:
- included primary source -> "primary"
- included scholarly study -> "secondary"
- excluded -> "none"

Position:
- Excluded entries get 0.
- Included entries: sort ONLY the included ones by author surname A to Z (ignore capitals). If two surnames are equal, the earlier year goes first. Number them 1, 2, 3 ... with no gaps. Primary and secondary are numbered together in one list.

Then write included_count and the JSON.

## Traps (Do Not Do These)

- Do not put reasons in sentences; use only: ok, wrong_topic, web_source, too_old, unavailable.
- Do not apply the year rule to primary sources.
- Do not give excluded entries a position other than 0.
- Do not change titles or fix their spelling.
- Do not remove entries from the list.

## Example

Input:
Outside reading, unit 3. Assignment topic: ethics. Scholarly studies must be published in 1990 or later.
Entry 1: Mill, Utilitarianism (1863). Primary source; ethics; bound book; open access.
Entry 2: Hursthouse, On Virtue Ethics (1999). Scholarly study; ethics; monograph; held by the library.
Entry 3: Ayer, Language, Truth and Logic (1936). Primary source; metaphysics; bound book; held by the library.
Entry 4: Foot, Moral Beliefs (1958). Scholarly study; ethics; journal article; held by the library.
Entry 5: Quill, Ethics Blog Digest (2015). Scholarly study; ethics; website; open access.
Entry 6: Kant, Groundwork of the Metaphysics of Morals (1785). Primary source; ethics; bound book; not available.

Reasoning: 1 ok, primary. 2 ok, secondary. 3 wrong topic. 4 scholarly 1958 < 1990, too_old. 5 web page. 6 unavailable. Included: Hursthouse, Mill -> Hursthouse 1, Mill 2.

Output:
{"items": [{"title": "Utilitarianism", "decision": "include", "reason": "ok", "section": "primary", "position": 2}, {"title": "On Virtue Ethics", "decision": "include", "reason": "ok", "section": "secondary", "position": 1}, {"title": "Language, Truth and Logic", "decision": "exclude", "reason": "wrong_topic", "section": "none", "position": 0}, {"title": "Moral Beliefs", "decision": "exclude", "reason": "too_old", "section": "none", "position": 0}, {"title": "Ethics Blog Digest", "decision": "exclude", "reason": "web_source", "section": "none", "position": 0}, {"title": "Groundwork of the Metaphysics of Morals", "decision": "exclude", "reason": "unavailable", "section": "none", "position": 0}], "included_count": 2}
