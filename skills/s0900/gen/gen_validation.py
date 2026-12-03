import argparse
import hashlib
import json
import sys

SAMPLE_NO = 900

TITLES = [
    "Graveyard Pit Sweep",
    "High Limit Baccarat",
    "Soft Count Corridor",
    "Main Cage Review",
    "Tournament Rail",
    "Keno Lounge Circuit",
    "Sports Book Desk",
    "Salon Prive Watch",
    "Shuttle Drop Lane",
    "North Poker Annex",
    "Midway Slot Circuit",
    "East Craps Oversight",
]
LOCATIONS = [
    "Blackjack Table 12",
    "Roulette Wheel 3",
    "Pai Gow Table 2",
    "Cage Window 4",
    "Slot Bank North",
    "Craps Pit East",
    "Poker Table 11",
    "Baccarat Table 8",
    "Keno Counter 2",
    "Sports Book Window",
    "High Limit Salon",
    "Count Room Vestibule",
]
SUBJECTS = [
    "Seat 3 patron",
    "Woman in gray coat",
    "Man with navy cap",
    "Dealer at the shoe",
    "Seat 6 player",
    "Pair at the rail",
    "Cashier on window",
    "Patron in seat 1",
    "Unidentified woman",
    "Floor supervisor",
    "Guest in green vest",
    "Man holding a program",
]
ACTIVITIES = [
    "Asked the server for water",
    "Cashed out a full rack",
    "Reached across the layout",
    "Left with a chip cup",
    "Picked up cards from the discard",
    "Broke large bills into smaller ones",
    "Remained at the rail without a wager",
    "Slid chips toward the next seat",
    "Tapped the table for a hit",
    "Stood up during the deal",
    "Signaled for a color change",
    "Counted chips under the rail",
]
TIMES = [
    "21:40",
    "09:05",
    "9:47",
    "00:12",
    "23:59",
    "7:03",
    "14:28",
    "18:16",
    "3:55",
    "22:07",
    "11:11",
    "6:40",
]
COUNTS = [1, 4, 3, 2, 2, 3, 5, 3, 4, 6]


def draw(seed, n, tag):
    base = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()
    return hashlib.sha256(f"{base}-{tag}".encode()).hexdigest()


def permutation(seed, n, tag, options):
    order = sorted(range(len(options)), key=lambda i: draw(seed, n, f"{tag}-{i}"))
    return [options[i] for i in order]


def file_code(seed, n):
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    digest = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()
    return "".join(alphabet[int(digest[i * 2:i * 2 + 2], 16) % len(alphabet)] for i in range(4))


def row_id(seed, n):
    base = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()
    num = f"{n:02d}" if 0 <= n < 100 else str(n)
    suffix = f"t900-{base[:8]}-{num}"
    if len(suffix) > 40:
        suffix = "t900-" + hashlib.sha256(f"{base}-{n}".encode()).hexdigest()[:16]
    return "v-" + suffix


def observations(seed, n, count):
    times = permutation(seed, n, "time", TIMES)
    places = permutation(seed, n, "loc", LOCATIONS)
    people = permutation(seed, n, "sub", SUBJECTS)
    acts = permutation(seed, n, "act", ACTIVITIES)
    return [
        {
            "time": times[i],
            "location": places[i],
            "subject": people[i],
            "activity": acts[i],
        }
        for i in range(count)
    ]


def render_develop_slips(title, obs, ref):
    body = []
    for index, obs_row in enumerate(obs, 1):
        body.append(
            f"Slip {index}\n"
            f"Clock {obs_row['time']}\n"
            f"Area {obs_row['location']}\n"
            f"Party {obs_row['subject']}\n"
            f"Seen {obs_row['activity']}"
        )
    return (
        "Surveillance department\n"
        f"Camera packet {ref}\n"
        "\n"
        "Watch name\n"
        f"{title}\n"
        "\n"
        "Develop the surveillance observation log from the slips in this packet. "
        "No log is open for this watch yet. Enter the slips in the order printed.\n"
        "\n"
        + "\n\n".join(body)
        + "\n\nGlare on the glass was noted. The picture is still clear enough to log. "
        "Audio was not captured.\n"
    )


def render_maintain_continuation(title, obs, ref):
    mid = len(obs) // 2

    def block(obs_row):
        return (
            f"When {obs_row['time']}\n"
            f"Place {obs_row['location']}\n"
            f"Who {obs_row['subject']}\n"
            f"Conduct {obs_row['activity']}"
        )

    posted = "\n\n".join(block(obs_row) for obs_row in obs[:mid])
    late = "\n\n".join(block(obs_row) for obs_row in obs[mid:])
    return (
        "Surveillance department\n"
        f"Continuation {ref}\n"
        "\n"
        "Open under the name\n"
        f"{title}\n"
        "\n"
        "Maintain the surveillance observation log. Keep every line already posted, "
        "then append the late calls under it, in the order shown.\n"
        "\n"
        "Already posted\n"
        f"{posted}\n"
        "\n"
        "Late calls\n"
        f"{late}\n"
        "\n"
        "The mezzanine recorder was rebooted during the watch and is back in service.\n"
    )


def render_develop_register(title, obs, ref):
    rows = "\n".join(
        f"{obs_row['subject']}; {obs_row['activity']}; {obs_row['location']}; {obs_row['time']}"
        for obs_row in obs
    )
    return (
        "Surveillance department\n"
        f"Floor register {ref}\n"
        "\n"
        "Register heading\n"
        f"{title}\n"
        "\n"
        "Develop the surveillance observation log from this register. "
        "Read the rows from top to bottom. The columns are party, conduct, place, and clock.\n"
        "\n"
        "Party; Conduct; Place; Clock\n"
        f"{rows}\n"
        "\n"
        "A dark monitor on the west wall is equipment downtime, not an observation.\n"
    )


def render_maintain_transcript(title, obs, ref):
    chunks = []
    for index, obs_row in enumerate(obs):
        lead = "Earlier call" if index == 0 else "Following call"
        chunks.append(
            f"{lead}. {obs_row['subject']} was beside {obs_row['location']}. "
            f"The clock read {obs_row['time']}. Dispatch wrote {obs_row['activity']}."
        )
    return (
        "Surveillance department\n"
        f"Dispatch transcript {ref}\n"
        "\n"
        "Filed under\n"
        f"{title}\n"
        "\n"
        "Maintain the surveillance observation log. "
        "The transcript below is the log as it should stand, earlier call first.\n"
        "\n"
        + "\n".join(chunks)
        + "\n\nThe radio stayed on the pit channel. No second recorder was used.\n"
    )


def render_develop_jacket(title, obs, ref):
    blocks = []
    for obs_row in obs:
        blocks.append(
            f"Activity {obs_row['activity']}\n"
            f"Subject {obs_row['subject']}\n"
            f"Location {obs_row['location']}\n"
            f"Time {obs_row['time']}"
        )
    return (
        "Surveillance department\n"
        f"Slip jacket {ref}\n"
        "\n"
        "Jacket heading\n"
        f"{title}\n"
        "\n"
        "Develop the surveillance observation log from these jacket slips. "
        "They have not been posted before. Keep each slip in jacket order.\n"
        "\n"
        + "\n\n".join(blocks)
        + "\n\nOne ceiling camera over the salon was dark. That outage is not an observation.\n"
    )


def render_maintain_folio(title, obs, ref):
    rows = "\n".join(
        f"{obs_row['subject']}, {obs_row['location']}, {obs_row['activity']}, {obs_row['time']}"
        for obs_row in obs
    )
    return (
        "Surveillance department\n"
        f"Handover folio {ref}\n"
        "\n"
        "Folio name\n"
        f"{title}\n"
        "\n"
        "Maintain the surveillance observation log across the shift change. "
        "Every printed row stays on the log. Columns are who, where, what, and clock.\n"
        "\n"
        f"{rows}\n"
        "\n"
        "The folio sat on the console at shift change. The chip float is tracked on a separate sheet.\n"
    )


def render_develop_worksheet(title, obs, ref):
    blocks = []
    for obs_row in obs:
        blocks.append(
            f"Patron {obs_row['subject']}\n"
            f"Place {obs_row['location']}\n"
            f"What happened {obs_row['activity']}\n"
            f"Recorded {obs_row['time']}"
        )
    return (
        "Surveillance department\n"
        f"Opening worksheet {ref}\n"
        "\n"
        "Worksheet heading\n"
        f"{title}\n"
        "\n"
        "Develop the surveillance observation log. These worksheet lines are its first entries. "
        "Keep the worksheet order.\n"
        "\n"
        + "\n\n".join(blocks)
        + "\n\nThe worksheet was written in pencil and then typed. The overhead picture stayed clear.\n"
    )


def render_maintain_addendum(title, obs, ref):
    rows = "\n".join(
        f"{obs_row['subject']} / {obs_row['activity']} / {obs_row['time']} / {obs_row['location']}"
        for obs_row in obs
    )
    return (
        "Surveillance department\n"
        f"Addendum {ref}\n"
        "\n"
        "Addendum name\n"
        f"{title}\n"
        "\n"
        "Maintain the surveillance observation log. "
        "The lines below are the full log after this update, carried lines included. "
        "Each line runs subject, activity, clock, place.\n"
        "\n"
        f"{rows}\n"
        "\n"
        "The update was requested by the pit podium. No separate incident report was opened.\n"
    )


def render_develop_cards(title, obs, ref):
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    cards = []
    for index, obs_row in enumerate(obs):
        cards.append(
            f"Card {letters[index]}. Observed {obs_row['time']} inside {obs_row['location']}. "
            f"Focus was {obs_row['subject']}. Action on the card: {obs_row['activity']}."
        )
    return (
        "Surveillance department\n"
        f"Card stack {ref}\n"
        "\n"
        "Stack name\n"
        f"{title}\n"
        "\n"
        "Develop the surveillance observation log from the card stack, starting with the top card.\n"
        "\n"
        + "\n".join(cards)
        + "\n\nThe stack was clipped together. A blank card at the back has no observation on it.\n"
    )


def render_maintain_binder(title, obs, ref):
    mid = len(obs) // 2

    def row(obs_row):
        return (
            f"Spot {obs_row['location']} // Person {obs_row['subject']} // "
            f"Moment {obs_row['time']} // Event {obs_row['activity']}"
        )

    return (
        "Surveillance department\n"
        f"Binder update {ref}\n"
        "\n"
        "Binder name\n"
        f"{title}\n"
        "\n"
        "Maintain the surveillance observation log in this binder. "
        "Part one is what the log already holds. Part two is added after it. "
        "The maintained log reads part one, then part two.\n"
        "\n"
        "Part one\n"
        + "\n".join(row(obs_row) for obs_row in obs[:mid])
        + "\n\nPart two\n"
        + "\n".join(row(obs_row) for obs_row in obs[mid:])
        + "\n\nThe binder tab was loose and was retaped. Nothing else was inserted.\n"
    )


RENDERERS = [
    render_develop_slips,
    render_maintain_continuation,
    render_develop_register,
    render_maintain_transcript,
    render_develop_jacket,
    render_maintain_folio,
    render_develop_worksheet,
    render_maintain_addendum,
    render_develop_cards,
    render_maintain_binder,
]


def build(seed, n):
    layout = n % len(RENDERERS)
    count = COUNTS[layout]
    title = permutation(seed, 0, "title", TITLES)[n % len(TITLES)]
    obs = observations(seed, n, count)
    if layout == 4 and count > 1:
        obs[1]["time"] = obs[0]["time"]
    if layout == 6 and count > 2:
        obs[-1]["location"] = obs[0]["location"]
    text = RENDERERS[layout](title, obs, file_code(seed, n))
    return {
        "id": row_id(seed, n),
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {"log_title": title, "observations": obs},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args()
    for n in range(args.per_task):
        sys.stdout.write(json.dumps(build(args.seed, n), ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
