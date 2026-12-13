---
name: hr-resume-rubric-score
description: Extract candidate facts from a resume plus a weighted hiring rubric and emit one raw JSON card; a deterministic renderer computes the weighted score, tone gate, and recommendation.
---

# Resume Rubric Score Card (Project 90, <= 3B Tier)

The input message has four blocks, in this order:

- JOB POSTING: requisition, title, minimum years, required skills, preferred certifications,
  and the work authorization requirement.
- SCORING RUBRIC: one line per criterion, shaped "C1 | weight=30 | mandatory=yes | rule text".
- RESUME: the candidate's own resume.
- APPLICATION: two lines, "Total years of experience: N" and "Work authorization: ...".

Output ONE raw JSON object with these EXACT 6 keys:
candidate_name, years_experience, required_skills_found, certifications_found, work_auth, rubric_scores

Output only the object, starting with { and ending with }. No markdown fences, no prose.
You do NOT compute any score, percentage, gate, or recommendation. A deterministic script
renders those numbers from your card, so never guess them and never add them to the output.

## The card

{"candidate_name": "Ravi Patel", "years_experience": 7, "required_skills_found": ["Python", "PostgreSQL"], "certifications_found": [], "work_auth": true, "rubric_scores": [{"criterion_id": "C1", "weight": 30, "mandatory": true, "met": true, "evidence": "Total years of experience: 7"}]}

Field rules:

1. candidate_name: copy the name written on the top line of the resume, exactly as printed.
2. years_experience: copy the whole number from the application's "Total years of experience" line.
3. required_skills_found: a JSON list of every skill from the posting's "Required skills" line that
   the resume shows, spelled exactly as the posting spells it. Use [] when none appear.
4. certifications_found: a JSON list of every certification from the posting's "Preferred
   certifications" line that the resume shows, spelled exactly as the posting spells it. Use [] when none appear.
5. work_auth: true when the application's "Work authorization" line says "Authorized without
   sponsorship", otherwise false.
6. rubric_scores: a JSON list with ONE object for every SCORING RUBRIC line, in rubric order.
   Each object has exactly these 5 keys: criterion_id, weight, mandatory, met, evidence.

## How to fill one rubric_scores object

- criterion_id: the id at the start of the rubric line, for example "C1".
- weight: copy the number after "weight=" exactly. Never change it, never recompute it.
- mandatory: true when the rubric line says "mandatory=yes", false when it says "mandatory=no".
- met: true or false, decided by this line's rule text (read the next list).
- evidence: the exact words from the case text that prove your decision, copied character for
  character. Never paraphrase, never summarize, never invent words. When met is false, use "".

Decide met from the rule text alone. Four rule shapes exist:

a. The rule mentions the minimum years of experience: met is true when years_experience is
   greater than or equal to the posting's "Minimum years of experience". Equal counts as met.
   Evidence is the application line "Total years of experience: N".
b. The rule mentions a preferred certification: met is true when certifications_found is not
   empty. Evidence is the certification name the resume shows, or "" when none.
c. The rule mentions being authorized to work without sponsorship: met is true when work_auth
   is true. Evidence is the application line "Work authorization: Authorized without sponsorship"
   when met, otherwise "".
d. Any other rule names one skill from the required skills list. met is true when that skill
   appears in the resume text, otherwise false. Evidence is the skill name when met, otherwise "".

A skill or certification counts only when it appears in the resume text. Ignore jobs, tools,
and certificates that the posting does not list. Scoring is decided by the rubric alone, so
never add criteria the rubric does not contain and never drop one it does contain.

## Worked example

JOB POSTING excerpt:
Minimum years of experience: 5
Required skills: Python; PostgreSQL; AWS
Preferred certifications: AWS Certified Solutions Architect; CKA

SCORING RUBRIC excerpt:
C1 | weight=30 | mandatory=yes | Meets the minimum years of experience requirement
C2 | weight=25 | mandatory=yes | Demonstrates PostgreSQL experience
C4 | weight=15 | mandatory=no | Holds a listed preferred certification

RESUME excerpt: "SKILLS: Python, PostgreSQL, Redis, Docker, AWS (ECS, Lambda), Kafka"

APPLICATION excerpt: "Total years of experience: 7", "Work authorization: Authorized without sponsorship"

Card:
{"candidate_name": "Ravi Patel", "years_experience": 7, "required_skills_found": ["Python", "PostgreSQL", "AWS"], "certifications_found": [], "work_auth": true, "rubric_scores": [{"criterion_id": "C1", "weight": 30, "mandatory": true, "met": true, "evidence": "Total years of experience: 7"}, {"criterion_id": "C2", "weight": 25, "mandatory": true, "met": true, "evidence": "PostgreSQL"}, {"criterion_id": "C4", "weight": 15, "mandatory": false, "met": false, "evidence": ""}]}

## What the script does with your card (do not do this yourself)

The script sums the weights of the met criteria for the score, sums every weight for the
maximum score, divides for a two-decimal percentage, fails the mandatory gate when any
mandatory criterion is not met, and picks the recommendation from the gate and percentage.
Your only job is faithful extraction, faithful rubric copying, and one true evidence phrase.

## Common mistakes

- Adding score, max_score, percentage, or recommendation to your output. Do not add them.
- Writing the rubric as an object with ids as keys. Write a LIST of objects with criterion_id.
- Editing a weight to make the arithmetic nicer, or inventing a weight the rubric does not print.
- Paraphrasing evidence, for example "seven years in backend" instead of "Total years of experience: 7".
- Listing a skill inside required_skills_found that the posting never asked for.
- Skipping a rubric line, or adding a criterion that is not in the SCORING RUBRIC block.

## Resume

If this run restarts or context is cut, ignore any partial answer. Re-read the JOB POSTING
lines for the minimum years, required skills, and preferred certifications, then walk the
SCORING RUBRIC lines one at a time copying id, weight, and mandatory, then emit the same
6-key JSON card from scratch.
