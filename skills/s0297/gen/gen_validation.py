#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 297
NL = chr(10)

SITES = [
    "Harbor Supply Portal",
    "Cedar Ledger",
    "Maple Goods Desk",
    "Lantern Clinic Roster",
    "Quarry Parts Exchange",
    "Northline Permit Desk",
    "Bramble Library Catalog",
    "Fieldstone Payroll Hub",
    "Copper Kettle Ordering",
    "Westfork Vendor Gate",
]

FEATURES = [
    "Order Tracking",
    "Batch Approvals",
    "Shelf Count",
    "Appointment Search",
    "Quote Builder",
    "Permit Renewal",
    "Hold Requests",
    "Deduction Preview",
    "Menu Publishing",
    "Invoice Upload",
]

MESSAGES = [
    "Order status pages are returning blank panels.",
    "Overnight approval runs stop after 40 minutes.",
    "Shelf totals now refresh when a clerk saves a bin.",
    "The search page will open on a separate screen after the cutover.",
    "Quotes, once submitted after noon, never reach the warehouse queue.",
    "Renewal forms stall on the signature step.",
    "Requests from the reading room take several minutes to appear.",
    "Deduction totals on the preview screen disagree with the pay stub.",
    "The dinner menu stays on yesterday after a cook saves the card.",
    "Invoice files sit in the queue and never post to the ledger.",
]

TAGS = [
    "amber",
    "birch",
    "cobalt",
    "dune",
    "elm",
    "flint",
    "grove",
    "hazel",
    "iris",
    "juniper",
]

SCENARIOS = [
    ("problem", "investigating", "retry later", "is down", "try again later"),
    ("problem", "identified", "clear cache", "failing", "clear your cache"),
    ("problem", "scheduled", "none", "outage", "no action needed"),
    ("problem", "investigating", "re-login", "error", "log in again"),
    ("resolution", "resolved", "none", "resolved", "no action needed"),
    ("resolution", "deployed", "re-login", "restored", "re-login"),
    ("resolution", "resolved", "clear cache", "fixed", "clear your cache"),
    ("change", "scheduled", "update bookmarks", "release", "update bookmarks"),
    ("change", "deployed", "none", "new version", "no action needed"),
    ("change", "identified", "re-login", "update", "log in again"),
]

LAYOUTS = ["email", "minutes", "log", "calendar", "checklist"]

NOTICE_CUES = {
    "problem": ("outage", "error", "is down", "failing"),
    "resolution": ("resolved", "restored", "fixed"),
    "change": ("release", "update", "deployed change", "new version"),
}

STATUS_VALUES = (
    "investigating",
    "identified",
    "resolved",
    "scheduled",
    "deployed",
)

ACTION_CUES = {
    "none": ("no action needed",),
    "re-login": ("log in again", "re-login"),
    "clear cache": ("clear your cache",),
    "update bookmarks": ("update bookmarks",),
    "retry later": ("try again later",),
}

STATUS_CLAUSE = {
    "investigating": "still investigating",
    "identified": "already identified",
    "resolved": "now resolved",
    "scheduled": "currently scheduled",
    "deployed": "already deployed",
}


def token(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def permute(seed, tag, items):
    keyed = []
    for i, item in enumerate(items):
        keyed.append((token(seed, f"{tag}-{i}"), i, item))
    keyed.sort()
    return [item for _, _, item in keyed]


def contains_phrase(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i else " "
        after_i = i + len(phrase)
        after = text[after_i] if after_i < len(text) else " "
        if not (before.isalnum() or before == "_") and not (after.isalnum() or after == "_"):
            return True
        start = i + 1


def notice_clause(feature, cue):
    if cue == "is down":
        return f"{feature} is down"
    if cue == "outage":
        return f"there is an outage on {feature}"
    if cue == "error":
        return f"there is an error in {feature}"
    if cue == "failing":
        return f"{feature} is failing"
    if cue == "restored":
        return f"{feature} was restored"
    if cue == "fixed":
        return f"{feature} is fixed"
    if cue == "resolved":
        return f"{feature} is resolved"
    if cue == "release":
        return f"a release of {feature} is ready for users"
    if cue == "new version":
        return f"a new version of {feature} is ready for users"
    if cue == "update":
        return f"an update to {feature} is ready for users"
    raise RuntimeError("unknown cue")


def action_clause(layout, cue):
    frames = {
        "email": "Instruction for web site users is {cue}",
        "minutes": "Agreed wording for web site users is {cue}",
        "log": "Banner line for web site users is {cue}",
        "calendar": "Reader line for web site users is {cue}",
        "checklist": "User line on the form is {cue}",
    }
    return frames[layout].format(cue=cue)


def make_date(seed, r):
    raw = token(seed, f"date-{r}")
    year = 2026 + (raw[0] % 3)
    month = 1 + (raw[1] % 12)
    day = 1 + (raw[2] % 28)
    return f"{year:04d}-{month:02d}-{day:02d}"


def render(layout, variant, p):
    notice = p["notice"]
    status = p["status"]
    action = p["action"]
    if layout == "email":
        head = (
            "Email from web operations"
            + NL
            + f"This note is about the banner going up on {p['date']}."
            + NL
            + NL
        )
        if variant == 0:
            body = " ".join([
                f"Please put the banner on {p['site']}.",
                f"We will tell web site users that {notice}.",
                f"Use this sentence as written. {p['message']}",
                f"Our internal mark is {status}.",
                f"{action}.",
                f"Reference {p['tag']}.",
                "Accounts will see the banner on the signed-in home screen.",
            ])
        else:
            body = " ".join([
                f"Use this sentence as written. {p['message']}",
                f"{action}.",
                f"We will tell web site users that {notice}.",
                f"Our internal mark is {status}.",
                f"Please put the banner on {p['site']}.",
                "Accounts will see the banner on the signed-in home screen.",
                f"Reference {p['tag']}.",
            ])
        return head + body
    if layout == "minutes":
        if variant == 0:
            lines = [
                "Minutes, user-communications huddle",
                f"Filed {p['date']} by the web editor for {p['site']}.",
                f"The editor read this sentence aloud. {p['message']}",
                f"The room agreed that {notice}.",
                f"The officer reports it {status}.",
                f"{action}.",
                f"Reference {p['tag']}.",
                "These minutes are the source the editor will post to web site users.",
            ]
        else:
            lines = [
                "Minutes, user-communications huddle",
                f"Reference {p['tag']}.",
                f"{action}.",
                f"The officer reports it {status}.",
                f"The room agreed that {notice}.",
                f"The editor read this sentence aloud. {p['message']}",
                f"Filed {p['date']} by the web editor for {p['site']}.",
                "These minutes are the source the editor will post to web site users.",
            ]
        return NL.join(lines)
    if layout == "log":
        if variant == 0:
            lines = [
                "Duty log for the user banner",
                f"{p['date']} shift for {p['site']}. Reference {p['tag']}.",
                f"First entry says that {notice}.",
                f"Support locked the sentence. {p['message']}",
                f"{action}.",
                f"The log closes with it {status}.",
                "Keep this log next to the banner queue.",
            ]
        else:
            lines = [
                "Duty log for the user banner",
                f"Support locked the sentence. {p['message']}",
                f"{action}.",
                f"The log closes with it {status}.",
                f"First entry says that {notice}.",
                f"Reference {p['tag']}. Shift date {p['date']} for {p['site']}.",
                "Keep this log next to the banner queue.",
            ]
        return NL.join(lines)
    if layout == "calendar":
        if variant == 0:
            parts = [
                f"Calendar narrative, reference {p['tag']}.",
                f"The application {p['site']} has a user-facing entry on {p['date']}.",
                f"Copy this sentence into the entry. {p['message']}",
                f"The entry exists because {notice}.",
                f"{action}.",
                f"Work on the entry is {status}.",
                "Editors use the entry when they inform web site users.",
            ]
        else:
            parts = [
                f"Calendar narrative, reference {p['tag']}.",
                f"Work on the entry is {status}.",
                f"{action}.",
                f"The entry exists because {notice}.",
                f"Copy this sentence into the entry. {p['message']}",
                f"On {p['date']} the application {p['site']} gets that user-facing entry.",
                "Editors use the entry when they inform web site users.",
            ]
        return " ".join(parts)
    if layout == "checklist":
        if variant == 0:
            parts = [
                f"Ship form {p['tag']}, kept by web operations to inform web site users about {p['site']}.",
                f"On {p['date']} paste the panel sentence. {p['message']}",
                f"The form records that {notice}.",
                f"{action}.",
                f"The build record says it is {status}.",
                "Ship the panel only after the sentence is pasted as written.",
            ]
        else:
            parts = [
                f"Ship form {p['tag']}, kept by web operations to inform web site users about {p['site']}.",
                f"The build record says it is {status}.",
                f"{action}.",
                f"The form records that {notice}.",
                f"Paste the panel sentence. {p['message']}",
                f"The show date is {p['date']}.",
                "Ship the panel only after the sentence is pasted as written.",
            ]
        return " ".join(parts)
    raise RuntimeError("unknown layout")


def wording_key(text):
    out = []
    prev_digit = False
    for ch in text:
        if ch.isdigit():
            if not prev_digit:
                out.append("0")
            prev_digit = True
        else:
            prev_digit = False
            out.append(ch)
    return " ".join("".join(out).lower().split())


def fold_key(text):
    return " ".join(text.lower().split())


def assert_row(text, facts, notice_cue, action_cue):
    for key in ("site", "feature", "effective_date", "message"):
        if not contains_phrase(text, facts[key]):
            raise RuntimeError("missing " + key)
    if not contains_phrase(text, notice_cue):
        raise RuntimeError("missing notice cue")
    if not contains_phrase(text, facts["status"]):
        raise RuntimeError("missing status")
    if not contains_phrase(text, action_cue):
        raise RuntimeError("missing action cue")
    notice = facts["notice_type"]
    status = facts["status"]
    action = facts["user_action"]
    for kind, cues in NOTICE_CUES.items():
        for cue in cues:
            if not contains_phrase(text, cue):
                continue
            if kind == notice:
                continue
            if cue == "resolved" and status == "resolved":
                continue
            if cue == "update" and action == "update bookmarks":
                continue
            raise RuntimeError("stray notice cue")
    for st in STATUS_VALUES:
        if st != status and contains_phrase(text, st):
            raise RuntimeError("stray status")
    for act, cues in ACTION_CUES.items():
        for cue in cues:
            if act != action and contains_phrase(text, cue):
                raise RuntimeError("stray action")
    for banned in ("problem", "resolution", "change"):
        if contains_phrase(text, banned):
            raise RuntimeError("stray label")
    for key in ("site", "feature", "message"):
        if not facts[key].strip():
            raise RuntimeError("blank fact")


def build(seed, n):
    scenarios = permute(seed, "scenario", list(SCENARIOS))
    sites = permute(seed, "site", SITES)
    features = permute(seed, "feature", FEATURES)
    messages = permute(seed, "message", MESSAGES)
    tags = permute(seed, "tag", TAGS)
    layout_bag = []
    for name in permute(seed, "layout", LAYOUTS):
        layout_bag.append(name)
        layout_bag.append(name)
    layouts = permute(seed, "layout-slot", layout_bag)
    rows = []
    seen_ids = set()
    seen_fold = set()
    seen_wording = {}
    for r in range(n):
        notice, status, action, notice_cue, action_cue = scenarios[r % len(scenarios)]
        site = sites[r % len(sites)]
        feature = features[r % len(features)]
        message = messages[r % len(messages)]
        tag = tags[r % len(tags)]
        date = make_date(seed, r)
        layout = layouts[r % len(layouts)]
        variant = token(seed, f"variant-{r}")[0] % 2
        pack = {
            "site": site,
            "date": date,
            "message": message,
            "tag": tag,
            "notice": notice_clause(feature, notice_cue),
            "status": STATUS_CLAUSE[status],
            "action": action_clause(layout, action_cue),
        }
        text = render(layout, variant, pack)
        facts = {
            "site": site,
            "feature": feature,
            "notice_type": notice,
            "status": status,
            "effective_date": date,
            "user_action": action,
            "message": message,
        }
        assert_row(text, facts, notice_cue, action_cue)
        row_id = f"v-t{SAMPLE_NO}-{r:02d}"
        body = row_id[2:]
        if not (1 <= len(body) <= 40) or row_id in seen_ids:
            raise RuntimeError("bad id")
        for ch in body:
            if not (ch.isalnum() or ch == "-"):
                raise RuntimeError("bad id")
        seen_ids.add(row_id)
        folded = fold_key(text)
        if folded in seen_fold:
            raise RuntimeError("dup input")
        seen_fold.add(folded)
        wk = wording_key(text)
        seen_wording[wk] = seen_wording.get(wk, 0) + 1
        rows.append({
            "id": row_id,
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        })
    if n >= 2:
        for count in seen_wording.values():
            if count * 2 > n:
                raise RuntimeError("wording")
    if n >= len(SCENARIOS):
        notices = {row["facts"]["notice_type"] for row in rows}
        statuses = {row["facts"]["status"] for row in rows}
        actions = {row["facts"]["user_action"] for row in rows}
        if "problem" not in notices or "resolution" not in notices or "change" not in notices:
            raise RuntimeError("coverage")
        if statuses != set(STATUS_VALUES) or actions != set(ACTION_CUES):
            raise RuntimeError("coverage")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 1:
        raise SystemExit(2)
    for row in build(args.seed, args.per_task):
        json.dump(row, sys.stdout, ensure_ascii=True)
        sys.stdout.write(NL)


if __name__ == "__main__":
    main()
