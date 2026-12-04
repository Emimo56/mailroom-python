import asyncio
import json
import os
import time
from datetime import date
from typing import Awaitable, Callable

from mailroom.checks import check_issue
from mailroom.issue import Issue
from mailroom.resend import PostFunc, SendResult, check_allowed_recipient, check_local_address, post_email
from mailroom.subscriber import Subscriber

import httpx

COMPANY_ADDRESS = "12 Leaf Lane, Portland, OR 97201"
UNSUBSCRIBE_URL = "https://kettlebird.example/unsubscribe"
FROM_ADDRESS = "onboarding@resend.dev"

SleepFunc = Callable[[float], None]
AsyncSleepFunc = Callable[[float], Awaitable[None]]


def build_email(issue: Issue, subscriber: Subscriber) -> dict[str, str]:
    text = issue.personalize(subscriber.first_name)
    text = text.replace("{{company_address}}", COMPANY_ADDRESS)
    text = text.replace("{{unsubscribe_url}}", UNSUBSCRIBE_URL)
    subject = issue.subject if issue.subject is not None else ""
    return {"from": FROM_ADDRESS, "to": subscriber.email, "subject": subject, "text": text}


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


def send_plan_sequential(
    emails: list[dict[str, str]],
    api_url: str,
    api_key: str,
    latency: float,
    post: PostFunc = httpx.post,
    sleep: SleepFunc = time.sleep,
) -> list[SendResult]:
    check_local_address(api_url)
    results: list[SendResult] = []
    for email in emails:
        check_allowed_recipient(email["to"])
        sleep(latency)
        results.append(post_email(email, api_url, api_key, post))
    return results


async def send_plan_concurrent(
    emails: list[dict[str, str]],
    api_url: str,
    api_key: str,
    latency: float,
    at_once: int,
    post: PostFunc = httpx.post,
    sleep: AsyncSleepFunc = asyncio.sleep,
) -> list[SendResult]:
    check_local_address(api_url)
    for email in emails:
        check_allowed_recipient(email["to"])
    semaphore = asyncio.Semaphore(at_once)

    async def send_one_email(email: dict[str, str]) -> SendResult:
        async with semaphore:
            await sleep(latency)
            return post_email(email, api_url, api_key, post)

    return list(await asyncio.gather(*(send_one_email(email) for email in emails)))
