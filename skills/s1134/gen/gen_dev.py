import argparse
import hashlib
import json

PROJECTS = [
    "Harbor Supply Co catalog",
    "Riverside Clinic newsletter",
    "Northgate annual report",
    "Pinecrest menu booklet",
    "Summit Realty brochure",
    "Lakeview school bulletin",
]

ITEMS = [
    ("Modify the cover logo spacing", "yes"),
    ("Page 4 approved as is", "no"),
    ("Revise the margin on page 2", "yes"),
    ("Change the body font to the house serif", "yes"),
    ("No change needed on the sidebar", "no"),
    ("Correct the caption spelling on figure 3", "yes"),
    ("Table layout approved", "no"),
    ("Color swatch needs adjustment on the banner", "yes"),
    ("Headline kerning as is", "no"),
    ("Please change the footer date format", "yes"),
]

YES_PHRASES = ["Modify", "Revise", "Change", "Correct", "needs"]
STATUS_OPEN = ["status pending", "status open", "in progress"]
STATUS_DONE = ["status applied", "status completed", "status done"]


def h(seed, n):
    return int(hashlib.sha256(f"{seed}-{n}".encode()).hexdigest(), 16)


def build(seed, n):
    k = h(seed, n)
    project = PROJECTS[k % len(PROJECTS)]
    count = 2 + (k // 7) % 3
    items = []
    for i in range(count):
        j = h(seed, f"{n}-{i}")
        text, rev = ITEMS[j % len(ITEMS)]
        # Make the revision cue explicit when text has none
        if rev == "yes" and not any(p.lower() in text.lower() for p in YES_PHRASES):
            text = "Modify: " + text
        status = "done" if (j // 13) % 2 else "open"
        if rev == "no":
            status = "done" if (j // 13) % 2 else "done"
        items.append({
            "item_id": f"FB-{seed}{n}{i + 1}",
            "instruction": text,
            "revision_needed": rev,
            "status": status,
        })
    return project, items


def render(seed, n, project, items):
    lines = [f"Monitor log - {project}"]
    for idx, it in enumerate(items):
        st = it["status"]
        if st == "open":
            stword = STATUS_OPEN[idx % 3]
        else:
            stword = STATUS_DONE[idx % 3]
        lines.append(f"{it['item_id']}: {it['instruction']} ({stword})")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        project, items = build(a.seed, n)
        inp = render(a.seed, n, project, items)
        row = {
            "id": f"d-s{a.seed}-t1134-{n:02d}",
            "sample_no": 1134,
            "input": inp,
            "facts": {"project": project, "feedback_items": items},
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
