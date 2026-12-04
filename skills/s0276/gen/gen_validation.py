import argparse
import hashlib
import json


RESULT_CUES = {
    "passed": ["PASS", "passed", "OK"],
    "failed": ["FAIL", "failed"],
    "blocked": ["BLOCKED", "blocked"],
    "not_run": ["NOT RUN", "not executed", "skipped"],
}

SEVERITY_CUES = {
    "none": ["none", "n/a"],
    "minor": ["Minor", "low"],
    "major": ["Major", "high"],
    "critical": ["Critical", "blocker"],
}

PAIRS = [
    (
        "Red Lantern Wholesale Order Desk",
        "order-status modification",
        "Screens for order status and the customer confirmation notice are in scope.",
    ),
    (
        "Fennel Street Payroll Export",
        "earnings-file modification",
        "The nightly earnings file layout is in scope.",
    ),
    (
        "Northline Clinic Intake Desk",
        "intake-screen modification",
        "The patient intake screen and its required fields are in scope.",
    ),
    (
        "Bramble County Fare Collection",
        "fare-table modification",
        "Fare table rows and the rider receipt text are in scope.",
    ),
    (
        "Plover Warehouse Slotting",
        "slotting-rule modification",
        "Slotting rules for the reserve aisle are in scope.",
    ),
    (
        "Ives Mutual Claims Intake",
        "claims-routing modification",
        "Routing of new claim files is in scope.",
    ),
    (
        "Sable Ridge Timekeeping",
        "timesheet-rule modification",
        "Timesheet approval rules are in scope.",
    ),
    (
        "Copper Kettle Menu Board",
        "menu-board modification",
        "Menu board item names shown at the counter are in scope.",
    ),
    (
        "Westford Library Holds",
        "hold-queue modification",
        "The hold queue for reserved titles is in scope.",
    ),
    (
        "Kestrel Field Service Dispatch",
        "dispatch-board modification",
        "Dispatch board assignment rules are in scope.",
    ),
]

CHANGE_PFX = ["CR", "CHG", "RFC", "MOD", "REQ", "SCN", "REL", "WRK", "INC", "DEF"]
TEST_PFX = ["TC", "PAY", "REG", "UI", "API", "INT", "UAT", "SYS", "JOB", "ALM"]

SCENARIOS = [
    "all_pass",
    "mixed",
    "majors_over",
    "critical",
    "thin",
    "single",
    "minors",
    "blocked_sev",
    "fail_blank",
    "pass_note",
]

PLANS = {
    "all_pass": [
        ("passed", "none"),
        ("passed", "none"),
        ("passed", "none"),
        ("passed", "none"),
    ],
    "mixed": [
        ("passed", "none"),
        ("failed", "major"),
        ("failed", "minor"),
        ("blocked", "none"),
        ("passed", "none"),
        ("not_run", "none"),
    ],
    "majors_over": [
        ("failed", "major"),
        ("passed", "none"),
        ("failed", "major"),
        ("failed", "major"),
        ("passed", "none"),
    ],
    "critical": [
        ("passed", "none"),
        ("failed", "critical"),
        ("passed", "none"),
        ("failed", "major"),
    ],
    "thin": [
        ("not_run", "none"),
        ("not_run", "none"),
        ("blocked", "none"),
        ("passed", "none"),
        ("not_run", "none"),
    ],
    "single": [("failed", "major")],
    "minors": [
        ("passed", "none"),
        ("failed", "minor"),
        ("passed", "none"),
        ("failed", "minor"),
        ("passed", "none"),
    ],
    "blocked_sev": [
        ("blocked", "critical"),
        ("passed", "none"),
        ("blocked", "minor"),
    ],
    "fail_blank": [
        ("failed", "none"),
        ("passed", "none"),
        ("passed", "none"),
        ("failed", "none"),
    ],
    "pass_note": [
        ("passed", "minor"),
        ("passed", "none"),
        ("not_run", "none"),
        ("failed", "critical"),
    ],
}

ARCHIVES = [
    "Stored in the cedar cabinet.",
    "Stored in the poplar cabinet.",
    "Stored in the willow cabinet.",
    "Stored in the maple cabinet.",
    "Stored in the birch cabinet.",
    "Stored in the alder cabinet.",
    "Stored in the spruce cabinet.",
    "Stored in the aspen cabinet.",
    "Stored in the rowan cabinet.",
    "Stored in the holly cabinet.",
    "Stored in the yarrow cabinet.",
    "Stored in the thistle cabinet.",
]

FACT_KEYS = [
    "change_id",
    "system_name",
    "min_pass_percent",
    "max_major_allowed",
    "tests",
]
TEST_KEYS = ["test_id", "result", "severity"]


def draw_bytes(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Seq:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def uint(self):
        raw = draw_bytes(self.seed, self.n)
        self.n += 1
        return int.from_bytes(raw[:8], "big")

    def pick(self, items):
        return items[self.uint() % len(items)]

    def rint(self, lo, hi):
        return lo + self.uint() % (hi - lo + 1)


def shuffled(seq, items):
    out = list(items)
    i = len(out) - 1
    while i > 0:
        j = seq.uint() % (i + 1)
        out[i], out[j] = out[j], out[i]
        i -= 1
    return out


def num_token(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RuntimeError("bad number")
    if isinstance(value, int):
        return str(value)
    token = f"{value:.10f}".rstrip("0").rstrip(".")
    if token == "" or token == "-":
        raise RuntimeError("empty token")
    return token


def percent_phrase(value, use_word):
    token = num_token(value)
    if use_word:
        return token + " percent"
    return token + "%"


def bans_for(value):
    token = num_token(value)
    bits = []
    if "." in token:
        bits.append(token.split(".")[0])
        bits.append(token.replace(".", ""))
    else:
        bits.append(token)
    return [bit for bit in bits if len(bit) >= 2]


def four_digit(seq, banned):
    guard = 0
    while guard < 10000:
        guard += 1
        text = str(seq.rint(1000, 9999))
        blocked = False
        for bit in banned:
            if bit in text:
                blocked = True
                break
        if not blocked:
            return text
    raise RuntimeError("no id")


def ends_ok(text, start, stop):
    before = text[start - 1] if start else " "
    after = text[stop] if stop < len(text) else " "
    return (not before.isalnum()) and (not after.isalnum())


def count_bounded(text, phrase):
    found = 0
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return found
        stop = i + len(phrase)
        if ends_ok(text, i, stop):
            found += 1
        start = i + 1


def bounded(text, phrase):
    return count_bounded(text, phrase) > 0


def fresh_id(seq, prefix, banned, used):
    guard = 0
    while guard < 10000:
        guard += 1
        ident = prefix + "-" + four_digit(seq, banned)
        clash = False
        for old in used:
            if ident == old or ident in old or old in ident:
                clash = True
                break
        if not clash:
            used.add(ident)
            return ident
    raise RuntimeError("no fresh id")


def log_lines(style, tests, cues):
    lines = []
    for test, cue in zip(tests, cues):
        tid = test["test_id"]
        rc, sc = cue
        if style == 0:
            lines.append("Case " + tid + " outcome " + rc + " class " + sc)
        elif style == 1:
            lines.append(tid + ": " + rc + " / " + sc)
        elif style == 2:
            lines.append(tid + " | " + rc + " | " + sc)
        elif style == 3:
            lines.append("Observed " + tid + " as " + rc + " with class " + sc)
        elif style == 4:
            lines.append("[" + sc + "] " + tid + " = " + rc)
        elif style == 5:
            lines.append("Id " + tid + "; outcome " + rc + "; defect " + sc)
        elif style == 6:
            lines.append("The row " + tid + " shows " + rc + " and lists " + sc + ".")
        elif style == 7:
            lines.append(rc + " on " + tid + " (" + sc + ")")
        elif style == 8:
            lines.append("#" + tid + " defect " + sc + " outcome " + rc)
        else:
            lines.append(tid + " recorded " + rc + ", defect entry " + sc)
    return "\n".join(lines)


def render(style, sys_name, kind, scope, cid, pct_phrase, maj, log):
    m = str(maj)
    if style == 0:
        return (
            "To the implementation gate.\n"
            + "System test log for the "
            + kind
            + ". The modified build was on the QA bench for this run. "
            + scope
            + "\n"
            + "Application under change: "
            + sys_name
            + ". Request "
            + cid
            + ".\n"
            + "Execution entries, kept in run order:\n"
            + log
            + "\n"
            + "Exit pass rate floor is "
            + pct_phrase
            + ". Open major-severity defects allowed: "
            + m
            + ".\n"
            + "The record was prepared for the implementation gate by the QA desk."
        )
    if style == 1:
        return (
            "Release bar for implementation scheduling.\n"
            + "Acceptable pass rate starts at "
            + pct_phrase
            + ". The plan tolerates "
            + m
            + " open major-severity defects.\n"
            + "Change "
            + cid
            + " covers the "
            + kind
            + ". "
            + scope
            + "\n"
            + "Regression cases were executed against the modified build. "
            + "The build exercised in the system test lab is "
            + sys_name
            + ".\n"
            + "Run lines:\n"
            + log
            + "\n"
            + "The file is prepared for the implementation queue."
        )
    if style == 2:
        return (
            "Implementation review packet.\n"
            + "Request "
            + cid
            + ". System "
            + sys_name
            + ". System test register for the "
            + kind
            + ".\n"
            + "Results on this packet come from the modified build. "
            + scope
            + "\n"
            + "Plan floor for the pass rate: "
            + pct_phrase
            + ". Cap on open major-severity defects is "
            + m
            + ".\n"
            + "Register, outcome then defect class:\n"
            + log
            + "\n"
            + "The packet was prepared before implementation scheduling."
        )
    if style == 3:
        return (
            "System test trial notes, in the order the cases ran.\n"
            + "The cases listed were run against the modified build.\n"
            + log
            + "\n"
            + "Application "
            + sys_name
            + ". This trial covers the "
            + kind
            + ". "
            + scope
            + "\n"
            + "Plan note: pass rate "
            + pct_phrase
            + ". Defects of major-severity still open may number "
            + m
            + ".\n"
            + "Change marker "
            + cid
            + ".\n"
            + "The notes were prepared for the implementation review."
        )
    if style == 4:
        return (
            "System test sheet.\n"
            + "System "
            + sys_name
            + ".\n"
            + "Bench execution used the modified build. "
            + scope
            + "\n"
            + log
            + "\n"
            + "Change identifier "
            + cid
            + " for the "
            + kind
            + ".\n"
            + "The release bar pass rate is "
            + pct_phrase
            + ". Ceiling for open major-severity defects: "
            + m
            + ".\n"
            + "The sheet was prepared for implementation and waits on the bench record."
        )
    if style == 5:
        return (
            "Implementation input from system test.\n"
            + "This input records bench execution of the modified build.\n"
            + "Open major-severity defect cap: "
            + m
            + ". Pass rate required: "
            + pct_phrase
            + ".\n"
            + sys_name
            + " hosts the "
            + kind
            + ". "
            + scope
            + "\n"
            + "Reference "
            + cid
            + ".\n"
            + log
            + "\n"
            + "The input was prepared for implementation."
        )
    if style == 6:
        return (
            "Laboratory system test record of the "
            + kind
            + ".\n"
            + "The lab ran the modified build during the evening cycle. "
            + scope
            + "\n"
            + "Change "
            + cid
            + " on "
            + sys_name
            + ".\n"
            + log
            + "\n"
            + "The record was prepared for the implementation cutoff meeting. "
            + "The floor pass rate is "
            + pct_phrase
            + " and the open major-severity count may be "
            + m
            + "."
        )
    if style == 7:
        return (
            "System test verification log.\n"
            + "Execution used the modified build in the integration lane.\n"
            + log
            + "\n"
            + "The log was prepared for implementation planning. "
            + "Lowest pass rate accepted is "
            + pct_phrase
            + ". Allowed open major-severity defects: "
            + m
            + ".\n"
            + "The modification id is "
            + cid
            + ". Application name: "
            + sys_name
            + ". It is the "
            + kind
            + ".\n"
            + scope
        )
    if style == 8:
        return (
            "System test desk record of the "
            + kind
            + " for "
            + sys_name
            + ".\n"
            + "The desk ran the modified build during the scheduled cycle. "
            + scope
            + "\n"
            + "The cycle accepts pass rate "
            + pct_phrase
            + ". The cycle accepts "
            + m
            + " open major-severity defects.\n"
            + log
            + "\n"
            + "Change "
            + cid
            + ". The record was prepared for the implementation queue by the QA desk."
        )
    return (
        "System test exercise log for the "
        + kind
        + ", reference "
        + cid
        + ".\n"
        + "The exercise used the modified build in the release lane. "
        + scope
        + "\n"
        + "Open major-severity allowance "
        + m
        + ". Accepted pass rate "
        + pct_phrase
        + ".\n"
        + "System recorded as "
        + sys_name
        + ".\n"
        + log
        + "\n"
        + "The log was prepared for the implementation decision packet."
    )


def choose_pct(seq, scenario):
    if scenario == "thin":
        return 0
    if scenario == "all_pass":
        return 100
    if scenario == "pass_note":
        return 99
    return seq.pick([50, 60, 70, 75, 80, 85, 90, 95])


def choose_maj(seq, scenario):
    if scenario == "single" or scenario == "all_pass":
        return 0
    if scenario == "majors_over":
        return 1
    return seq.pick([0, 1, 2, 3])


def number_tokens(text):
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            j = i + 1
            while j < n and text[j].isdigit():
                j += 1
            if j < n and text[j] == "." and (j + 1) < n and text[j + 1].isdigit():
                j += 1
                while j < n and text[j].isdigit():
                    j += 1
            tokens.append(text[i:j])
            i = j
        else:
            i += 1
    return tokens


def reference_numbers(facts):
    tokens = [num_token(facts["min_pass_percent"]), str(facts["max_major_allowed"])]
    tokens.append(facts["change_id"].split("-", 1)[1])
    for test in facts["tests"]:
        tokens.append(test["test_id"].split("-", 1)[1])
    return tokens


def covers(text):
    low = text.lower()
    if "modification" not in low:
        return False
    if "implementation" not in low:
        return False
    if "test" not in low:
        return False
    if "prepar" not in low:
        return False
    return True


def grounded(text, facts, cues, phrase):
    if list(facts.keys()) != FACT_KEYS:
        return "keys"
    if not covers(text):
        return "coverage"
    if not bounded(text, facts["change_id"]):
        return "change"
    if not bounded(text, facts["system_name"]):
        return "system"
    if count_bounded(text, phrase) != 1:
        return "percent phrase"
    if count_bounded(text, str(facts["max_major_allowed"])) < 1:
        return "major count"
    need = {}
    if not facts["tests"]:
        return "no tests"
    for test, cue in zip(facts["tests"], cues):
        if list(test.keys()) != TEST_KEYS:
            return "test keys"
        if cue[0] not in RESULT_CUES[test["result"]]:
            return "result cue"
        if cue[1] not in SEVERITY_CUES[test["severity"]]:
            return "severity cue"
        if not bounded(text, test["test_id"]):
            return "test id"
        need[cue[0]] = need.get(cue[0], 0) + 1
        need[cue[1]] = need.get(cue[1], 0) + 1
    for cue_phrase, wanted in need.items():
        got = count_bounded(text, cue_phrase)
        if got != wanted:
            return "cue " + cue_phrase + " " + str(got) + " " + str(wanted)
    if sorted(number_tokens(text)) != sorted(reference_numbers(facts)):
        return "numbers " + " ".join(number_tokens(text))
    return ""


def id_shape(ident):
    parts = ident.split("-")
    if len(parts) != 2:
        return False
    if not parts[0].isalpha() or not parts[0].isupper():
        return False
    if not parts[1].isdigit() or len(parts[1]) != 4:
        return False
    return True


def make_row(seq, index, pair, used):
    scenario = SCENARIOS[index % len(SCENARIOS)]
    style = index % 10
    sys_name, kind, scope = pair
    pct = choose_pct(seq, scenario)
    maj = choose_maj(seq, scenario)
    phrase = percent_phrase(pct, (index % 2) == 1)
    banned = bans_for(pct)
    cpfx = seq.pick(CHANGE_PFX)
    tpfx = seq.pick(TEST_PFX)
    if tpfx == cpfx:
        tpfx = TEST_PFX[(TEST_PFX.index(tpfx) + 3) % len(TEST_PFX)]
    cid = fresh_id(seq, cpfx, banned, used)
    if not id_shape(cid):
        raise RuntimeError("change shape")
    tests = []
    cues = []
    for result, severity in PLANS[scenario]:
        tid = fresh_id(seq, tpfx, banned, used)
        if not id_shape(tid):
            raise RuntimeError("test shape")
        tests.append({"test_id": tid, "result": result, "severity": severity})
        cues.append((seq.pick(RESULT_CUES[result]), seq.pick(SEVERITY_CUES[severity])))
    log = log_lines(style, tests, cues)
    text = render(style, sys_name, kind, scope, cid, phrase, maj, log)
    facts = {
        "change_id": cid,
        "system_name": sys_name,
        "min_pass_percent": pct,
        "max_major_allowed": maj,
        "tests": tests,
    }
    problem = grounded(text, facts, cues, phrase)
    if problem:
        raise RuntimeError(problem)
    return {
        "id": "v-t276-" + f"{index:02d}",
        "sample_no": 276,
        "input": text,
        "facts": facts,
    }


def fold_key(text):
    return " ".join(text.lower().split())


def wording_key(text):
    squashed = " ".join(text.split())
    out = []
    prev_digit = False
    for ch in squashed:
        if ch.isdigit():
            if not prev_digit:
                out.append("0")
            prev_digit = True
        else:
            prev_digit = False
            out.append(ch)
    return "".join(out)


def valid_id(value):
    if not value.startswith("v-"):
        return False
    rest = value[2:]
    if not rest or len(rest) > 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == "-"):
            return False
    return True


def disambiguate(rows):
    mark_i = 0
    guard = 0
    while guard < 40:
        guard += 1
        folds = {}
        words = {}
        for idx, row in enumerate(rows):
            folds.setdefault(fold_key(row["input"]), []).append(idx)
            words.setdefault(wording_key(row["input"]), []).append(idx)
        clash = None
        for idxs in folds.values():
            if len(idxs) > 1:
                clash = idxs[-1]
                break
        if clash is None and len(rows) >= 2:
            for idxs in words.values():
                if len(idxs) * 2 > len(rows):
                    clash = idxs[-1]
                    break
        if clash is None:
            return rows
        rows[clash]["input"] = rows[clash]["input"] + "\n" + ARCHIVES[mark_i % len(ARCHIVES)]
        mark_i += 1
    raise RuntimeError("variety")


def assert_rows(rows, count):
    if len(rows) != count:
        raise RuntimeError("count")
    seen_ids = set()
    seen_folds = set()
    words = {}
    results = set()
    severities = set()
    for row in rows:
        if set(row.keys()) != {"id", "sample_no", "input", "facts"}:
            raise RuntimeError("row keys")
        if not valid_id(row["id"]) or row["id"] in seen_ids:
            raise RuntimeError("id")
        seen_ids.add(row["id"])
        if row["sample_no"] != 276:
            raise RuntimeError("sample")
        folded = fold_key(row["input"])
        if folded in seen_folds:
            raise RuntimeError("fold")
        seen_folds.add(folded)
        key = wording_key(row["input"])
        words[key] = words.get(key, 0) + 1
        facts = row["facts"]
        if not facts["change_id"].strip() or not facts["system_name"].strip():
            raise RuntimeError("blank string")
        for test in facts["tests"]:
            if not test["test_id"].strip():
                raise RuntimeError("blank test")
            results.add(test["result"])
            severities.add(test["severity"])
    if count >= 2:
        for hits in words.values():
            if hits * 2 > count:
                raise RuntimeError("wording")
    if count >= len(SCENARIOS):
        if results != set(RESULT_CUES) or severities != set(SEVERITY_CUES):
            raise RuntimeError("enums")


def build(seed, count):
    if count <= 0:
        return []
    seq = Seq(seed)
    pairs = shuffled(seq, PAIRS)
    used = set()
    rows = []
    index = 0
    while index < count:
        rows.append(make_row(seq, index, pairs[index % len(pairs)], used))
        index += 1
    rows = disambiguate(rows)
    assert_rows(rows, count)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for row in build(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=True))


if __name__ == "__main__":
    main()
