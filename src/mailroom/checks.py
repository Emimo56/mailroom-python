from mailroom.issue import split_off_footer


def check_subject(issue_text: str) -> list[str]:
    lines = issue_text.split("\n")

    problems = []
    if len(lines) == 0 or not lines[0].startswith("Subject:"):
        found_elsewhere = False
        for line in lines[1:]:
            if line.startswith("Subject:"):
                found_elsewhere = True
                break
        if found_elsewhere:
            problems.append("Subject line must be the first line.")
        else:
            problems.append("Subject line is missing")
        return problems

    subject_line = lines[0]
    subject = subject_line[len("Subject:"):].strip()
    if subject == "":
        problems.append("Subject is empty")
    elif len(subject) > 50:
        problems.append("Subject is too long")
    return problems


def check_preview(issue_text: str) -> list[str]:
    lines = issue_text.split("\n")
    preview_line = None
    for line in lines:
        if line.startswith("Preview:"):
            preview_line = line
            break

    problems = []
    if preview_line is None:
        problems.append("Preview line is missing")
        return problems

    preview = preview_line[len("Preview:"):].strip()
    if len(preview) > 90:
        problems.append("Preview is too long")
    return problems


def check_greeting(issue_text: str) -> list[str]:
    lines = issue_text.split("\n")
    has_greeting_line = False
    for line in lines:
        if line.startswith("Hi") and "{{first_name}}" in line:
            has_greeting_line = True
            break

    problems = []
    if not has_greeting_line:
        problems.append("Greeting is missing")
    return problems


def check_links(issue_text: str) -> list[str]:
    body_text, _ = split_off_footer(issue_text)

    link_count = 0
    i = 0
    while i < len(body_text):
        if body_text[i:i + len("http://")] == "http://":
            link_count = link_count + 1
        elif body_text[i:i + len("https://")] == "https://":
            link_count = link_count + 1
        i = i + 1

    problems = []
    if link_count == 0:
        problems.append("Link is missing")
    elif link_count > 1:
        problems.append("More than one link")
    return problems


def check_footer(issue_text: str) -> list[str]:
    _, has_footer = split_off_footer(issue_text)

    problems = []
    if not has_footer:
        problems.append("Footer is missing")
    return problems


def check_issue(issue_text: str) -> list[str]:
    problems = []
    for problem in check_subject(issue_text):
        problems.append(problem)
    for problem in check_preview(issue_text):
        problems.append(problem)
    for problem in check_greeting(issue_text):
        problems.append(problem)
    for problem in check_links(issue_text):
        problems.append(problem)
    for problem in check_footer(issue_text):
        problems.append(problem)
    return problems
