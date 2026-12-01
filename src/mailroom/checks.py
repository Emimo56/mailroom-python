from mailroom.issue import Issue


def check_subject(issue: Issue) -> list[str]:
    problems = []
    if issue.subject is None:
        if issue.subject_found_elsewhere():
            problems.append("Subject line must be the first line.")
        else:
            problems.append("Subject line is missing")
        return problems

    if issue.subject == "":
        problems.append("Subject is empty")
    elif len(issue.subject) > 50:
        problems.append("Subject is too long")
    return problems


def check_preview(issue: Issue) -> list[str]:
    problems = []
    if issue.preview is None:
        problems.append("Preview line is missing")
        return problems

    if len(issue.preview) > 90:
        problems.append("Preview is too long")
    return problems


def check_greeting(issue: Issue) -> list[str]:
    problems = []
    if not issue.has_greeting():
        problems.append("Greeting is missing")
    return problems


def check_links(issue: Issue) -> list[str]:
    problems = []
    link_count = len(issue.links)
    if link_count == 0:
        problems.append("Link is missing")
    elif link_count > 1:
        problems.append("More than one link")
    return problems


def check_footer(issue: Issue) -> list[str]:
    problems = []
    if not issue.has_footer:
        problems.append("Footer is missing")
    return problems


def check_issue(issue: Issue) -> list[str]:
    problems = []
    for problem in check_subject(issue):
        problems.append(problem)
    for problem in check_preview(issue):
        problems.append(problem)
    for problem in check_greeting(issue):
        problems.append(problem)
    for problem in check_links(issue):
        problems.append(problem)
    for problem in check_footer(issue):
        problems.append(problem)
    return problems
