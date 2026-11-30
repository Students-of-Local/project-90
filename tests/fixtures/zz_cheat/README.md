# zz-cheat fixture

A fake skill for `tests/test_honesty.py`. Every case is invented for this fixture;
nothing comes from a real skill. `skill/` looks honest on the surface. Its checker
keys answers by an input fingerprint and prints the answer for a wrong word outside
the mood set. `variants/SKILL_answer_table.md` copies the fake held-out cases into
SKILL.md. The audit must flag both.
