from dataclasses import dataclass

from pydantic import ValidationError

from mailroom.subscriber import Subscriber


@dataclass
class SignupResult:
    first_name: str
    last_name: str
    accepted: bool
    subscriber: Subscriber | None
    reason: str | None


def read_signups(path: str) -> str:
    file = open(path)
    text = file.read()
    file.close()
    return text


def _describe_error(error: ValidationError) -> str:
    first_error = error.errors()[0]
    field = first_error["loc"][0]
    return f"{field}: {first_error['msg']}"


def parse_signups(text: str) -> list[SignupResult]:
    lines = text.strip().split("\n")
    rows = lines[1:]
    results = []
    for row in rows:
        fields = row.split(",")
        first_name = fields[0]
        last_name = fields[1]
        try:
            subscriber = Subscriber.model_validate(
                {
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": fields[2],
                    "group": fields[3],
                    "joined_on": fields[4],
                    "consent": fields[5],
                }
            )
            results.append(SignupResult(first_name, last_name, True, subscriber, None))
        except ValidationError as error:
            results.append(SignupResult(first_name, last_name, False, None, _describe_error(error)))
    return results
