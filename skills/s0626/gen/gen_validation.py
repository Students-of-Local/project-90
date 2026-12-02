import argparse
import hashlib
import json
import sys

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()

    sample_no = 626
    N = args.per_task
    seed = args.seed

    # Enum values
    course_topics = ["architectural history", "building technology", "urban design", "sustainable design", "architectural theory"]
    course_cues = {
        "architectural history": "history",
        "building technology": "technology",
        "urban design": "urban",
        "sustainable design": "sustainable",
        "architectural theory": "theory"
    }
    authors = ["A. Ortega", "M. Lindqvist", "J. Achebe", "R. Sato", "T. Brandt"]
    author_cues = {
        "A. Ortega": "Ortega",
        "M. Lindqvist": "Lindqvist",
        "J. Achebe": "Achebe",
        "R. Sato": "Sato",
        "T. Brandt": "Brandt"
    }
    titles = ["Form and Measure", "Concrete Cities", "The Stressed Frame", "Light and Shelter", "Public Space Reconsidered"]
    title_cues = {
        "Form and Measure": "Form and Measure",
        "Concrete Cities": "Concrete Cities",
        "The Stressed Frame": "Stressed Frame",
        "Light and Shelter": "Light and Shelter",
        "Public Space Reconsidered": "Public Space"
    }

    # Create a seed-dependent permutation of course topics to guarantee at least 2 values
    seed_hash = hashlib.sha256(seed.encode()).hexdigest()
    permuted_topics = course_topics[:]
    # Simple deterministic shuffle using seed_hash
    for i in range(len(permuted_topics)-1, 0, -1):
        j = int(seed_hash[i*4:i*4+4], 16) % (i+1)
        permuted_topics[i], permuted_topics[j] = permuted_topics[j], permuted_topics[i]

    for i in range(N):
        # Row-specific hash
        h = hashlib.sha256(f"{seed}-{i}".encode()).hexdigest()

        # Course topic: cycle through permuted list
        course_topic = permuted_topics[i % len(permuted_topics)]
        cue_topic = course_cues[course_topic]

        # Sources needed: 3-10
        sources_needed = 3 + (int(h[0:4], 16) % 8)

        # Number of entries: sources_needed+2 to 15
        max_entries = 15
        min_entries = sources_needed + 2
        if min_entries > max_entries:
            min_entries = max_entries
        num_entries = min_entries + (int(h[4:8], 16) % (max_entries - min_entries + 1))

        entries = []
        for j in range(num_entries):
            sub_h = hashlib.sha256(f"{seed}-{i}-{j}".encode()).hexdigest()
            author_idx = int(sub_h[0:4], 16) % len(authors)
            title_idx = int(sub_h[4:8], 16) % len(titles)
            year = 1990 + (int(sub_h[8:12], 16) % 34)  # 1990-2023
            author = authors[author_idx]
            title = titles[title_idx]
            entries.append({"author": author, "title": title, "year": year})

        facts = {
            "course_topic": course_topic,
            "sources_needed": sources_needed,
            "entries": entries
        }

        # Generate input text
        template_idx = int(h[8:12], 16) % 5
        input_text = generate_input(template_idx, course_topic, cue_topic, sources_needed, entries, author_cues, title_cues, h)

        id_str = f"v-626-{i:02d}"
        row = {
            "id": id_str,
            "sample_no": sample_no,
            "input": input_text,
            "facts": facts
        }
        print(json.dumps(row, ensure_ascii=False))

def generate_input(template_idx, course_topic, cue_topic, sources_needed, entries, author_cues, title_cues, hash_str):
    def choose_phrase(idx, options):
        val = int(hash_str[idx:idx+4], 16)
        return options[val % len(options)]

    # Synonyms for variety
    compile_verbs = ["compile", "assemble", "prepare", "put together", "create"]
    bibliography_terms = ["bibliography", "reading list", "list of references", "source list", "annotated bibliography"]
    outside_reading_terms = ["outside reading", "supplementary reading", "additional sources", "independent study materials", "extra readings"]
    catalog_terms = ["catalog extract", "library catalog excerpt", "available materials list", "candidate materials", "resource list"]
    request_terms = ["request", "ask", "need", "require", "want"]
    select_terms = ["select", "choose", "pick", "identify", "determine"]

    if template_idx == 0:
        # Syllabus snippet
        lines = []
        lines.append(f"Course: {course_topic.title()} Seminar")
        lines.append(f"Instructor: Prof. {choose_phrase(12, ['Adams', 'Baker', 'Clark', 'Davis', 'Evans'])}")
        lines.append(f"Outside Reading Assignment: Students must {choose_phrase(16, compile_verbs)} a {choose_phrase(20, bibliography_terms)} of {sources_needed} specialized sources on {cue_topic}.")
        lines.append(f"{choose_phrase(24, catalog_terms).title()} - Candidate Materials:")
        for idx, entry in enumerate(entries):
            lines.append(f"  {idx+1}. {entry['author']}, \"{entry['title']}\", {entry['year']}.")
        lines.append(f"Please {choose_phrase(28, select_terms)} the most relevant items for the {choose_phrase(32, outside_reading_terms)}.")
        return "\n".join(lines)

    elif template_idx == 1:
        # Email request
        lines = []
        lines.append("From: Department Chair")
        lines.append("To: Architecture Faculty")
        lines.append(f"Subject: {choose_phrase(16, ['Reading List', 'Bibliography Request', 'Source Compilation', 'Outside Reading', 'Reference List'])} for {course_topic.title()} Course")
        lines.append("")
        lines.append(f"Dear Colleagues,")
        lines.append(f"For the upcoming {cue_topic} module, we {choose_phrase(20, request_terms)} to {choose_phrase(24, compile_verbs)} a {choose_phrase(28, bibliography_terms)} of {sources_needed} {choose_phrase(32, outside_reading_terms)}.")
        lines.append(f"Below is a {choose_phrase(36, catalog_terms)} of available materials:")
        lines.append("")
        for idx, entry in enumerate(entries):
            lines.append(f"- {entry['author']}. {entry['title']}. {entry['year']}.")
        lines.append("")
        lines.append(f"Please {choose_phrase(40, select_terms)} the most relevant items.")
        lines.append("Regards,")
        lines.append("Chair")
        return "\n".join(lines)

    elif template_idx == 2:
        # Spreadsheet-like list
        lines = []
        lines.append(f"{choose_phrase(12, catalog_terms).title()} for {course_topic.title()} - Reading List Candidates")
        lines.append(f"Required Sources: {sources_needed}")
        lines.append("")
        lines.append("Author | Title | Year")
        lines.append("------ | ----- | ----")
        for entry in entries:
            lines.append(f"{entry['author']} | {entry['title']} | {entry['year']}")
        lines.append("")
        lines.append("End of extract.")
        return "\n".join(lines)

    elif template_idx == 3:
        # Reading assignment handout
        lines = []
        lines.append(f"Outside Reading Assignment: {course_topic.title()}")
        lines.append(f"Number of sources to consult: {sources_needed}")
        lines.append("")
        lines.append(f"Available Materials ({choose_phrase(16, catalog_terms).title()}):")
        for idx, entry in enumerate(entries):
            lines.append(f"{idx+1}) {entry['title']} by {entry['author']} ({entry['year']})")
        lines.append("")
        lines.append(f"Students should {choose_phrase(20, compile_verbs)} a {choose_phrase(24, bibliography_terms)} of selected sources.")
        return "\n".join(lines)

    else:
        # Departmental memo
        lines = []
        lines.append("MEMORANDUM")
        lines.append(f"TO: Architecture Faculty")
        lines.append(f"FROM: Curriculum Committee")
        lines.append(f"RE: Bibliography Compilation for {course_topic.title()}")
        lines.append("")
        lines.append(f"The committee {choose_phrase(12, request_terms)}s a {choose_phrase(16, bibliography_terms)} of {sources_needed} specialized sources for {choose_phrase(20, outside_reading_terms)} in the area of {cue_topic}.")
        lines.append(f"The following {choose_phrase(24, catalog_terms)} lists candidate materials:")
        lines.append("")
        for entry in entries:
            lines.append(f"  • {entry['author']}, {entry['title']}, {entry['year']}")
        lines.append("")
        lines.append(f"Please submit compiled {choose_phrase(28, bibliography_terms)} by end of week.")
        return "\n".join(lines)

if __name__ == "__main__":
    main()
