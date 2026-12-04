from dataclasses import dataclass
from typing import Callable, Protocol
from urllib.parse import urlparse

import httpx

from mailroom.issue import Issue

FROM_ADDRESS = "onboarding@resend.dev"
COMPANY_ADDRESS = "12 Leaf Lane, Portland, OR 97201"
UNSUBSCRIBE_URL = "https://kettlebird.example/unsubscribe"


class ResponseLike(Protocol):
    status_code: int

    def json(self) -> dict[str, object]: ...


PostFunc = Callable[..., ResponseLike]
GetFunc = Callable[..., ResponseLike]


class SendGuardError(Exception):
    pass


class ServerResponseError(Exception):
    pass


class EmailNotFoundError(Exception):
    pass


class ServerUnreachableError(Exception):
    pass


class AuthenticationError(Exception):
    pass


UNREACHABLE_MESSAGE = "Practice server is not running. Start it with: npx emulate@0.12.3 start --service resend"


def check_local_address(api_url: str) -> None:
    if urlparse(api_url).hostname != "localhost":
        raise SendGuardError("Refusing to send: RESEND_API_URL must be localhost")


def check_allowed_recipient(to: str) -> None:
    if not (to.endswith("@example.com") or to.endswith("@resend.dev")):
        raise SendGuardError("recipient must be @example.com or @resend.dev.")


def build_email(issue: Issue, to: str) -> dict[str, str]:
    text = issue.personalize("there")
    text = text.replace("{{company_address}}", COMPANY_ADDRESS)
    text = text.replace("{{unsubscribe_url}}", UNSUBSCRIBE_URL)
    subject = issue.subject if issue.subject is not None else ""
    return {"from": FROM_ADDRESS, "to": to, "subject": subject, "text": text}


@dataclass
class SendResult:
    status_code: int
    id: str


def post_email(
    email: dict[str, str],
    api_url: str,
    api_key: str,
    post: PostFunc = httpx.post,
) -> SendResult:
    try:
        response = post(
            f"{api_url}/emails",
            json=email,
            headers={"Authorization": f"Bearer {api_key}"},
        )
    except httpx.ConnectError:
        raise ServerUnreachableError(UNREACHABLE_MESSAGE)
    body = response.json()
    if response.status_code == 401:
        message = body["message"]
        assert isinstance(message, str)
        raise AuthenticationError(message)
    if response.status_code == 422:
        message = body["message"]
        assert isinstance(message, str)
        raise ServerResponseError(message)
    email_id = body["id"]
    assert isinstance(email_id, str)
    return SendResult(status_code=response.status_code, id=email_id)


def send_one(
    issue: Issue,
    to: str,
    api_url: str,
    api_key: str,
    post: PostFunc = httpx.post,
) -> SendResult:
    check_local_address(api_url)
    check_allowed_recipient(to)
    email = build_email(issue, to)
    return post_email(email, api_url, api_key, post)


@dataclass
class EmailInfo:
    status: str
    created_at: str


def get_email_status(
    email_id: str,
    api_url: str,
    api_key: str,
    get: GetFunc = httpx.get,
) -> EmailInfo:
    try:
        response = get(
            f"{api_url}/emails/{email_id}",
            headers={"Authorization": f"Bearer {api_key}"},
        )
    except httpx.ConnectError:
        raise ServerUnreachableError(UNREACHABLE_MESSAGE)
    if response.status_code == 404:
        raise EmailNotFoundError(f"Email id {email_id} is unknown")
    body = response.json()
    status = body["status"]
    created_at = body["created_at"]
    assert isinstance(status, str)
    assert isinstance(created_at, str)
    return EmailInfo(status=status, created_at=created_at)
