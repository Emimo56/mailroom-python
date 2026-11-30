def split_off_footer(issue_text: str) -> tuple[str, bool]:
    lines = issue_text.split("\n")
    while len(lines) > 0 and lines[-1].strip() == "":
        lines = lines[:-1]

    if len(lines) < 2:
        return issue_text, False

    disclosure_line = lines[-2]
    unsubscribe_line = lines[-1]
    has_disclosure = disclosure_line.strip() != ""
    has_unsubscribe = (
        "unsubscribe" in unsubscribe_line.lower()
        and "{{unsubscribe_url}}" in unsubscribe_line
    )

    if has_disclosure and has_unsubscribe:
        body_lines = lines[:-2]
        body_text = "\n".join(body_lines)
        return body_text, True

    return issue_text, False
