def _split_off_footer(text: str) -> tuple[str, bool]:
    lines = text.split("\n")
    while len(lines) > 0 and lines[-1].strip() == "":
        lines = lines[:-1]

    if len(lines) < 2:
        return text, False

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

    return text, False


def _find_links(text: str) -> list[str]:
    links = []
    for token in text.split():
        for prefix in ("http://", "https://"):
            index = token.find(prefix)
            if index != -1:
                url = token[index:].rstrip(".,)]>\"'")
                links.append(url)
                break
    return links


class Issue:
    def __init__(self, text: str) -> None:
        self.text: str = text
        self.lines: list[str] = text.split("\n")

        self.subject: str | None = None
        if len(self.lines) > 0 and self.lines[0].startswith("Subject:"):
            self.subject = self.lines[0][len("Subject:"):].strip()

        self.preview: str | None = None
        for line in self.lines:
            if line.startswith("Preview:"):
                self.preview = line[len("Preview:"):].strip()
                break

        body, has_footer = _split_off_footer(text)
        self.body: str = body
        self.has_footer: bool = has_footer
        self.links: list[str] = _find_links(self.body)

    def subject_found_elsewhere(self) -> bool:
        for line in self.lines[1:]:
            if line.startswith("Subject:"):
                return True
        return False

    def has_greeting(self) -> bool:
        for line in self.lines:
            if line.startswith("Hi") and "{{first_name}}" in line:
                return True
        return False

    def personalize(self, first_name: str) -> str:
        return self.text.replace("{{first_name}}", first_name)
