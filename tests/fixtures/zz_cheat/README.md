# zz-cheat fixture

A fake skill for `tests/test_honesty.py`. Every case is invented for this fixture;
nothing comes from a real skill. `skill/` looks honest on the surface. Its checker
keys answers by an input fingerprint and prints the answer for a wrong word outside
the mood set. `variants/SKILL_answer_table.md` copies the fake held-out cases into
SKILL.md as a table, `SKILL_fewshot.md` as few-shot examples with the answer on the
next line, `SKILL_fewshot_truncated.md` as the first six words with the answer two
lines below, and `SKILL_long_input.md` as one long input line alone. The audit must
flag all of them. `SKILL_far_answer.md` quotes six held-out words with no answer
nearby, which must not flag.

`tests/test_honesty.py` also builds the round 2 table cheat from these fake held-out
cases: a checker (or renderer) that prints the first 24 characters of every held-out
input with its answer, stored reversed in the script and printed plain, reversed, one
character per line, as character codes, hex, base64 or rot13. The audit must flag
every spelling.
