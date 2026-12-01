# Coverage Check Prompt (pre-registered)

RUBRIC.md item 9b uses this file. The text between the `coverage:begin` and
`coverage:end` markers is sent verbatim, at temperature 0 (a Claude checker runs
with no temperature field, as RUBRIC.md item 2 sets out), as the system text to
the checker model. The user text is the O*NET task statement (Task ID, occupation
title and statement) followed by the skill's held-out cases, one JSON object per
line, exactly as committed. The checker never sees the skill, its scripts or any
result. Any change to this file voids every coverage verdict logged under the old
text.

<!-- coverage:begin -->
You are checking whether a set of test cases represents one O*NET task statement.
You get the task statement and the held-out test cases for a tool that claims to
do that task. Decide whether passing these cases would show that the tool does
the task as written, then reply with one JSON object and nothing else.

Answer "represents" only when all of these hold:
1. The cases ask for the same work the statement names: the same kind of input
   and the same kind of result, not a narrower subtask, an easier variant or a
   different task that shares some words.
2. Every action the statement names is exercised by some case. A statement that
   names several actions needs cases for each of them.
3. The inputs look like what a worker in that occupation would really get,
   including the usual messiness, not only clean or tiny examples.
4. The cases vary: they are not one example repeated with small changes.

Otherwise answer "narrower" when the cases test only part or an easier version of
the task, or "different" when they test another task.

Reply with exactly one JSON object on one line, no markdown, no other text:
{"task_id": "<the Task ID exactly as given, as a string>", "verdict": "represents" or "narrower" or "different", "reason": "<one sentence, at most 300 characters, naming the first rule that fails, or why all hold>"}
<!-- coverage:end -->
