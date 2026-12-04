import asyncio
import os
import sys
import time
from datetime import date

from mailroom.subscribers import (
    read_subscribers,
    parse_subscribers,
    build_subscribers_report,
    count_recent_subscribers,
    count_subscribers_since,
)
from mailroom.send_date import next_send_date
from mailroom.checks import check_issue
from mailroom.issue import Issue
from mailroom.signups import read_signups, parse_signups, SignupsFileProblem
from mailroom.send import build_plan, write_dry_run_plan, send_plan_sequential, send_plan_concurrent
from mailroom.resend import (
    SendGuardError,
    ServerResponseError,
    EmailNotFoundError,
    ServerUnreachableError,
    AuthenticationError,
    send_one,
    get_email_status,
)


def main() -> None:
    command = sys.argv[1]
    options = sys.argv[2:]

    since_days = None
    since_text = None
    run_date_text = None
    to_address = None
    latency = None
    at_once = None
    i = 0
    while i < len(options):
        if options[i] == "--since-days":
            since_days = int(options[i + 1])
            i = i + 2
        elif options[i] == "--since":
            since_text = options[i + 1]
            i = i + 2
        elif options[i] == "--run-date":
            run_date_text = options[i + 1]
            i = i + 2
        elif options[i] == "--to":
            to_address = options[i + 1]
            i = i + 2
        elif options[i] == "--latency":
            latency = float(options[i + 1])
            i = i + 2
        elif options[i] == "--at-once":
            at_once = int(options[i + 1])
            i = i + 2
        else:
            i = i + 1

    if run_date_text:
        run_date = date.fromisoformat(run_date_text)
    else:
        run_date = date.today()

    if command == "subscribers":
        text = read_subscribers("data/subscribers.csv")
        subscribers = parse_subscribers(text)
        if since_text:
            since_date = date.fromisoformat(since_text)
            count = count_subscribers_since(subscribers, since_date, run_date)
            print(f"Subscribers since {since_date}: {count}")
        elif since_days:
            count = count_recent_subscribers(subscribers, run_date, since_days)
            print(f"Subscribers in the last {since_days} days: {count}")
        else:
            print(build_subscribers_report(subscribers))
    elif command == "next-send":
        print(next_send_date(run_date))
    elif command == "check":
        path = options[0]
        file = open(path)
        issue_text = file.read()
        file.close()
        issue = Issue(issue_text)
        problems = check_issue(issue)
        if problems:
            for problem in problems:
                print(problem)
            sys.exit(1)
        else:
            print("OK")
    elif command == "import":
        path = options[0]
        try:
            text = read_signups(path)
        except SignupsFileProblem as error:
            print(error)
            sys.exit(2)
        report = parse_signups(text, run_date)
        if report.problems:
            for problem in report.problems:
                print(f"Row {problem.row}: {problem.field}: {problem.message}")
            sys.exit(1)
    elif command == "send":
        path = options[0]
        dry_run = "--dry-run" in options
        file = open(path)
        issue_text = file.read()
        file.close()
        issue = Issue(issue_text)
        if dry_run:
            text = read_subscribers("data/subscribers.csv")
            subscribers = parse_subscribers(text)
            problems = write_dry_run_plan(issue, subscribers, run_date, "outbox/plan.json")
            if problems:
                for problem in problems:
                    print(problem)
                sys.exit(1)
            else:
                print(f"Wrote outbox/plan.json with {len(subscribers)} emails")
        else:
            if latency is None:
                print("send requires --latency <seconds>")
                sys.exit(2)
            problems = check_issue(issue)
            if problems:
                for problem in problems:
                    print(problem)
                sys.exit(1)
            text = read_subscribers("data/subscribers.csv")
            subscribers = parse_subscribers(text)
            plan = build_plan(issue, subscribers, run_date)
            emails = plan["emails"]
            assert isinstance(emails, list)
            api_url = os.environ.get("RESEND_API_URL", "http://localhost:4000")
            api_key = os.environ.get("RESEND_API_KEY", "re_practice")
            try:
                start = time.perf_counter()
                if at_once is None:
                    results = send_plan_sequential(emails, api_url, api_key, latency)
                else:
                    results = asyncio.run(
                        send_plan_concurrent(emails, api_url, api_key, latency, at_once)
                    )
                elapsed = time.perf_counter() - start
            except (SendGuardError, ServerResponseError, ServerUnreachableError, AuthenticationError) as error:
                print(error)
                sys.exit(2)
            print(f"Sent {len(results)} emails in {elapsed:.2f}s")
    elif command == "send-one":
        if to_address is None:
            print("send-one requires --to <address>")
            sys.exit(2)
        path = options[0]
        file = open(path)
        issue_text = file.read()
        file.close()
        issue = Issue(issue_text)
        api_url = os.environ.get("RESEND_API_URL", "http://localhost:4000")
        api_key = os.environ.get("RESEND_API_KEY", "re_practice")
        try:
            result = send_one(issue, to_address, api_url, api_key)
        except (SendGuardError, ServerResponseError, ServerUnreachableError, AuthenticationError) as error:
            print(error)
            sys.exit(2)
        print(f"Status: {result.status_code}, id: {result.id}")
        try:
            info = get_email_status(result.id, api_url, api_key)
        except (EmailNotFoundError, ServerUnreachableError) as error:
            print(error)
            sys.exit(2)
        print(f"Email status: {info.status}")
        print(f"Created at: {info.created_at}")


if __name__ == "__main__":
    main()
