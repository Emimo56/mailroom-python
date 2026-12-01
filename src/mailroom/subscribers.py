from datetime import date, timedelta

from mailroom.subscriber import Subscriber


def read_subscribers(path: str) -> str:
    file = open(path)
    text = file.read()
    file.close()
    return text


def parse_subscribers(text: str) -> list[Subscriber]:
    lines = text.strip().split("\n")
    rows = lines[1:]
    subscribers = []
    for row in rows:
        fields = row.split(",")
        subscribers.append(
            Subscriber.model_validate(
                {
                    "first_name": fields[0],
                    "last_name": fields[1],
                    "email": fields[2],
                    "group": fields[3],
                    "joined_on": fields[4],
                    "consent": fields[5],
                }
            )
        )
    return subscribers


def count_by_group(subscribers: list[Subscriber]) -> dict[str, int]:
    counts = {}
    for subscriber in subscribers:
        group = subscriber.group
        if group in counts:
            counts[group] = counts[group] + 1
        else:
            counts[group] = 1
    return counts


def count_emails(subscribers: list[Subscriber]) -> int:
    count = 0
    for subscriber in subscribers:
        if "@" in subscriber.email:
            count = count + 1
    return count


def build_subscribers_report(subscribers: list[Subscriber]) -> str:
    groups = count_by_group(subscribers)
    total = sum(groups.values())
    lines = [f"Total subscribers: {total}"]
    for group, count in groups.items():
        lines.append(f"{group}: {count}")
    return "\n".join(lines)


def count_recent_subscribers(
    subscribers: list[Subscriber], run_date: date, since_days: int
) -> int:
    cutoff = run_date - timedelta(days=since_days)
    count = 0
    for subscriber in subscribers:
        if subscriber.joined_on >= cutoff and subscriber.joined_on <= run_date:
            count = count + 1
    return count


def count_subscribers_since(
    subscribers: list[Subscriber], since_date: date, run_date: date
) -> int:
    count = 0
    for subscriber in subscribers:
        if subscriber.joined_on >= since_date and subscriber.joined_on <= run_date:
            count = count + 1
    return count
