from dataclasses import dataclass
from datetime import date

from pydantic import ValidationError

from mailroom.subscriber import Subscriber

EXPECTED_HEADER = "first_name,last_name,email,group,joined_on,consent"


class SignupsFileProblem(Exception):
    pass


@dataclass
class Problem:
    row: int
    field: str
    message: str


@dataclass
class SignupsReport:
    subscribers: list[Subscriber]
    problems: list[Problem]


def read_signups(path: str) -> str:
    try:
        file = open(path)
    except FileNotFoundError:
        raise SignupsFileProblem(f"File not found: {path}")
    text = file.read()
    file.close()
    header = text.strip().split("\n")[0]
    if header != EXPECTED_HEADER:
        raise SignupsFileProblem(f"Expected columns: {EXPECTED_HEADER}")
    return text


def _describe_errors(row: int, error: ValidationError) -> list[Problem]:
    problems = []
    for item in error.errors():
        field = item["loc"][0]
        problems.append(Problem(row, str(field), item["msg"]))
    return problems


def _signup_rule_violations(row: int, subscriber: Subscriber, run_date: date) -> list[Problem]:
    problems = []
    if not subscriber.email.endswith("@example.com"):
        problems.append(Problem(row, "email", "must be @example.com"))
    if subscriber.joined_on > run_date:
        problems.append(Problem(row, "joined_on", "cannot be after the run date"))
    return problems


def parse_signups(text: str, run_date: date) -> SignupsReport:
    lines = text.strip().split("\n")
    rows = lines[1:]
    subscribers = []
    problems = []
    for row_number, row in enumerate(rows, start=2):
        fields = row.split(",")
        try:
            subscriber = Subscriber.model_validate(
                {
                    "first_name": fields[0],
                    "last_name": fields[1],
                    "email": fields[2],
                    "group": fields[3],
                    "joined_on": fields[4],
                    "consent": fields[5],
                }
            )
        except ValidationError as error:
            problems.extend(_describe_errors(row_number, error))
            continue
        violations = _signup_rule_violations(row_number, subscriber, run_date)
        if violations:
            problems.extend(violations)
        else:
            subscribers.append(subscriber)
    return SignupsReport(subscribers, problems)
