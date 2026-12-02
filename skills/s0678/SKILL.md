---
name: s0678
description: Compile a bibliography of specialized outside reading materials from a brief and catalog extract.
---

# Compile Bibliographies of Specialized Materials (Project 90, <= 3B Tier)

## Output Format

Return only a JSON object with one key, "entries", whose value is an array of objects. Each object has keys "author" (string), "year" (integer), "title" (string), "level" (one of "introductory", "intermediate", "advanced"). No markdown fences, no extra prose.

## Steps

1. Read the topic, level, and count in the brief.
2. Map the brief level to the level value: intro/introductory/first-year -> introductory; intermediate/second-year -> intermediate; advanced/graduate/seminar -> advanced.
3. From the catalog extract, keep only sources whose level matches the brief level.
4. Keep exactly the number of sources given by count, in catalog order.
5. Copy author, year, title, and level exactly as listed.
6. Output the JSON object.

## Traps (Do Not Do These)

- Do not wrap output in ``` fences.
- Do not invent authors, years, or titles that are not in the catalog extract.
- Do not change the level value from the catalog entry.
- Do not return more or fewer entries than count.

## Examples

### Example 1
Input:
Topic: Nutrition and Family Health. Level: introductory. Count: 2.
Catalog: Smith, J. (2019) Family Meals [introductory]; Doe, A. (2015) Advanced Diets [advanced]; Lee, K. (2021) Child Nutrition Basics [introductory].
Output:
{"entries": [{"author": "Smith, J.", "year": 2019, "title": "Family Meals", "level": "introductory"}, {"author": "Lee, K.", "year": 2021, "title": "Child Nutrition Basics", "level": "introductory"}]}
