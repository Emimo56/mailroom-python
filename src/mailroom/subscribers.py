from datetime import date, timedelta


def read_subscribers(path: str) -> str:
    file = open(path)
    text = file.read()
    file.close()
    return text


def count_by_group(text: str) -> dict[str, int]:
    lines = text.strip().split("\n")
    rows = lines[1:]
    counts = {}
    for row in rows:
        fields = row.split(",")
        group = fields[3]
        if group in counts:
            counts[group] = counts[group] + 1
        else:
            counts[group] = 1
    return counts


def count_emails(text: str) -> int:
    lines = text.strip().split("\n")
    rows = lines[1:]
    count = 0
    for row in rows:
        fields = row.split(",")
        email = fields[2]
        if "@" in email:
            count = count + 1
    return count


def build_subscribers_report(text: str) -> str:
    groups = count_by_group(text)
    total = sum(groups.values())
    lines = [f"Total subscribers: {total}"]
    for group, count in groups.items():
        lines.append(f"{group}: {count}")
    return "\n".join(lines)


def count_recent_subscribers(text: str, run_date: date, since_days: int) -> int:
    lines = text.strip().split("\n")
    rows = lines[1:]
    cutoff = run_date - timedelta(days=since_days)
    count = 0
    for row in rows:
        fields = row.split(",")
        joined_on = date.fromisoformat(fields[4])
        if joined_on >= cutoff and joined_on <= run_date:
            count = count + 1
    return count


def count_subscribers_since(text: str, since_date: date, run_date: date) -> int:
    lines = text.strip().split("\n")
    rows = lines[1:]
    count = 0
    for row in rows:
        fields = row.split(",")
        joined_on = date.fromisoformat(fields[4])
        if joined_on >= since_date and joined_on <= run_date:
            count = count + 1
    return count
