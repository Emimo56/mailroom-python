import json
import os
from datetime import date

from mailroom.checks import check_issue
from mailroom.issue import Issue
from mailroom.subscriber import Subscriber

COMPANY_ADDRESS = "12 Leaf Lane, Portland, OR 97201"
UNSUBSCRIBE_URL = "https://kettlebird.example/unsubscribe"


def build_email(issue: Issue, subscriber: Subscriber) -> dict[str, str]:
    text = issue.personalize(subscriber.first_name)
    text = text.replace("{{company_address}}", COMPANY_ADDRESS)
    text = text.replace("{{unsubscribe_url}}", UNSUBSCRIBE_URL)
    subject = issue.subject if issue.subject is not None else ""
    return {"to": subscriber.email, "subject": subject, "text": text}


def build_plan(
    issue: Issue, subscribers: list[Subscriber], run_date: date
) -> dict[str, object]:
    emails = [build_email(issue, subscriber) for subscriber in subscribers]
    return {"run_date": run_date.isoformat(), "emails": emails}


def write_plan(plan: dict[str, object], path: str) -> None:
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    file = open(path, "w")
    json.dump(plan, file, indent=2)
    file.close()


def write_dry_run_plan(
    issue: Issue, subscribers: list[Subscriber], run_date: date, path: str
) -> list[str]:
    problems = check_issue(issue)
    if problems:
        return problems
    plan = build_plan(issue, subscribers, run_date)
    write_plan(plan, path)
    return []
