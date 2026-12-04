from datetime import date

from mailroom.subscribers import (
    read_subscribers,
    parse_subscribers,
    count_emails,
    count_by_group,
    build_subscribers_report,
    count_recent_subscribers,
    count_subscribers_since,
)
from mailroom.send_date import next_send_date
from mailroom.checks import (
    check_subject,
    check_preview,
    check_greeting,
    check_links,
    check_footer,
    check_issue,
)
from mailroom.issue import Issue
from mailroom.signups import read_signups, parse_signups, SignupsFileProblem
from mailroom.send import write_dry_run_plan, send_plan_sequential, send_plan_concurrent
from mailroom.resend import (
    SendGuardError,
    ServerResponseError,
    EmailNotFoundError,
    ServerUnreachableError,
    AuthenticationError,
    check_local_address,
    check_allowed_recipient,
    build_email,
    send_one,
    get_email_status,
)

import pytest
import json
import httpx
import asyncio

DATA_PATH = "data/subscribers.csv"
SIGNUPS_PATH = "data/new-signups.csv"
BAD_HEADER_SIGNUPS_PATH = "data/bad-header-signups.csv"
MISSING_SIGNUPS_PATH = "data/does-not-exist.csv"


def test_read_subscribers_returns_a_string() -> None:
    result = read_subscribers(DATA_PATH)
    assert isinstance(result, str), f"expected a string, got {type(result).__name__}"


def test_total_number_of_emails_is_24() -> None:
    subscribers = parse_subscribers(read_subscribers(DATA_PATH))
    result = count_emails(subscribers)
    assert result == 24, f"expected 24 emails, got {result}"


def test_daily_drinkers_group_has_8_rows() -> None:
    subscribers = parse_subscribers(read_subscribers(DATA_PATH))
    result = count_by_group(subscribers)["daily-drinkers"]
    assert result == 8, f"expected 8 daily-drinkers rows, got {result}"


def test_subscribers_report_shows_total_and_each_group() -> None:
    subscribers = parse_subscribers(read_subscribers(DATA_PATH))
    result = build_subscribers_report(subscribers)
    expected = "Total subscribers: 24\ntea-curious: 8\ngift-buyers: 8\ndaily-drinkers: 8"
    assert result == expected, f"expected:\n{expected}\n\ngot:\n{result}"


def test_recent_subscribers_in_last_30_days_is_7() -> None:
    subscribers = parse_subscribers(read_subscribers(DATA_PATH))
    result = count_recent_subscribers(subscribers, date(2026, 11, 20), 30)
    assert result == 7, f"expected 7 recent subscribers, got {result}"


def test_subscribers_since_2026_10_01_is_12() -> None:
    subscribers = parse_subscribers(read_subscribers(DATA_PATH))
    result = count_subscribers_since(subscribers, date(2026, 10, 1), date(2026, 11, 20))
    assert result == 12, f"expected 12 subscribers since 2026-10-01, got {result}"


def test_recent_subscribers_with_run_date_parsed_from_text_is_7() -> None:
    subscribers = parse_subscribers(read_subscribers(DATA_PATH))
    result = count_recent_subscribers(subscribers, date.fromisoformat("2026-11-20"), 30)
    assert result == 7, f"expected 7 recent subscribers, got {result}"


def test_next_send_after_2026_11_20_is_first_monday_of_december() -> None:
    result = next_send_date(date(2026, 11, 20))
    expected = date(2026, 12, 7)
    assert result == expected, f"expected {expected}, got {result}"


def test_next_send_after_2026_12_07_is_first_monday_of_january() -> None:
    result = next_send_date(date(2026, 12, 7))
    expected = date(2027, 1, 4)
    assert result == expected, f"expected {expected}, got {result}"


def test_subject_with_no_problems_has_no_problems() -> None:
    issue_text = "Subject: The Steep Club opens Monday\n"
    result = check_subject(Issue(issue_text))
    assert result == [], f"expected no problems, got {result}"


def test_subject_at_50_characters_has_no_problems() -> None:
    issue_text = "Subject: Your Steep Club box ships on Monday with new teas.\n"
    result = check_subject(Issue(issue_text))
    assert result == [], f"expected no problems, got {result}"


def test_subject_at_51_characters_is_too_long() -> None:
    issue_text = "Subject: Your Steep Club box ships on Monday with fresh teas\n"
    result = check_subject(Issue(issue_text))
    assert result == ["Subject is too long"], f"expected one too-long problem, got {result}"


def test_empty_subject_is_empty() -> None:
    issue_text = "Subject: \n"
    result = check_subject(Issue(issue_text))
    assert result == ["Subject is empty"], f"expected one empty problem, got {result}"


def test_subject_of_only_spaces_is_empty() -> None:
    issue_text = "Subject:     \n"
    result = check_subject(Issue(issue_text))
    assert result == ["Subject is empty"], f"expected one empty problem, got {result}"


def test_no_subject_line_at_all_is_missing() -> None:
    issue_text = "Preview: Your monthly tea box, chosen by our blenders.\n"
    result = check_subject(Issue(issue_text))
    assert result == ["Subject line is missing"], f"expected one missing problem, got {result}"


def test_subject_not_on_first_line_must_be_first() -> None:
    issue_text = "\nSubject: The Steep Club opens Monday\n"
    result = check_subject(Issue(issue_text))
    expected = ["Subject line must be the first line."]
    assert result == expected, f"expected {expected}, got {result}"


def test_subject_length_counts_emoji_as_two_characters() -> None:
    # "\U0001F44D\U0001F3FD" is one emoji (thumbs up + skin tone) that a
    # person sees as 1 character, but Python's len() counts it as 2.
    # 2 (emoji) + 1 (space) + 48 (rest) = 51 by len() -- over the limit --
    # even though a person counting visible characters would get 50.
    issue_text = "Subject: \U0001F44D\U0001F3FD Thanks so much for joining the Steep Club family\n"
    result = check_subject(Issue(issue_text))
    assert result == ["Subject is too long"], f"expected one too-long problem, got {result}"


def test_no_preview_line_at_all_is_missing() -> None:
    issue_text = "Subject: The Steep Club opens Monday\n"
    result = check_preview(Issue(issue_text))
    assert result == ["Preview line is missing"], f"expected one missing problem, got {result}"


def test_no_link_at_all_is_missing() -> None:
    issue_text = "Hi {{first_name}},\n\nNo link here.\n"
    result = check_links(Issue(issue_text))
    assert result == ["Link is missing"], f"expected one missing-link problem, got {result}"


def test_bare_url_with_no_brackets_counts_as_a_link() -> None:
    issue_text = "Hi {{first_name}},\n\nVisit https://kettlebird.example/steep-club for tea.\n"
    result = check_links(Issue(issue_text))
    assert result == [], f"expected no problems, got {result}"


def test_two_bare_urls_is_more_than_one_link() -> None:
    issue_text = (
        "Hi {{first_name}},\n\n"
        "Visit https://kettlebird.example/steep-club or https://kettlebird.example/blog.\n"
    )
    result = check_links(Issue(issue_text))
    assert result == ["More than one link"], f"expected one too-many-links problem, got {result}"


def test_footer_unsubscribe_link_does_not_count_toward_link_limit() -> None:
    issue_text = (
        "Hi {{first_name}},\n\n"
        "[Join The Steep Club](https://kettlebird.example/steep-club)\n\n"
        "Steep well,\n"
        "The Kettlebird Tea team\n\n"
        "You're getting this because you joined the waitlist.\n"
        "Unsubscribe here: https://kettlebird.example/unsub?u={{unsubscribe_url}}\n"
    )
    result = check_links(Issue(issue_text))
    assert result == [], f"expected no problems, got {result}"


def test_greeting_placeholder_outside_a_hi_line_is_missing() -> None:
    issue_text = (
        "Subject: The Steep Club opens Monday\n"
        "Preview: {{first_name}}, your tea box is here.\n\n"
        "Hi there,\n\n"
        "Welcome to the club.\n"
    )
    result = check_greeting(Issue(issue_text))
    assert result == ["Greeting is missing"], f"expected one missing-greeting problem, got {result}"


def test_greeting_on_a_hi_line_has_no_problems() -> None:
    issue_text = "Hi {{first_name}},\n\nWelcome to the club.\n"
    result = check_greeting(Issue(issue_text))
    assert result == [], f"expected no problems, got {result}"


def test_footer_accepts_any_wording_on_each_line() -> None:
    issue_text = (
        "Steep well,\n"
        "The Kettlebird Tea team\n\n"
        "We email you because you signed up for Steep Club updates.\n"
        "Stop these emails: {{unsubscribe_url}}\n"
    )
    result = check_footer(Issue(issue_text))
    assert result == [], f"expected no problems, got {result}"


def test_footer_without_the_unsubscribe_placeholder_is_missing() -> None:
    issue_text = (
        "Steep well,\n"
        "The Kettlebird Tea team\n\n"
        "You're getting this because you joined the waitlist.\n"
        "Unsubscribe: https://kettlebird.example/unsub\n"
    )
    result = check_footer(Issue(issue_text))
    assert result == ["Footer is missing"], f"expected one missing problem, got {result}"


def test_footer_not_at_the_end_of_file_is_missing() -> None:
    issue_text = (
        "You're getting this because you joined the waitlist.\n"
        "Unsubscribe: {{unsubscribe_url}}\n\n"
        "P.S. Tell a friend!\n"
    )
    result = check_footer(Issue(issue_text))
    assert result == ["Footer is missing"], f"expected one missing problem, got {result}"


def read_issue(path: str) -> str:
    file = open(path)
    text = file.read()
    file.close()
    return text


def test_issue_01_has_no_problems() -> None:
    issue_text = read_issue("issues/issue-01.md")
    result = check_issue(Issue(issue_text))
    assert result == [], f"expected no problems, got {result}"


def test_issue_with_91_character_preview_is_too_long() -> None:
    issue_text = read_issue("issues/issue-02-long-preview.md")
    result = check_issue(Issue(issue_text))
    assert result == ["Preview is too long"], f"expected one too-long problem, got {result}"


def test_issue_without_first_name_greeting_is_missing() -> None:
    issue_text = read_issue("issues/issue-03-no-greeting.md")
    result = check_issue(Issue(issue_text))
    assert result == ["Greeting is missing"], f"expected one missing-greeting problem, got {result}"


def test_issue_with_two_links_has_more_than_one_link() -> None:
    issue_text = read_issue("issues/issue-04-two-links.md")
    result = check_issue(Issue(issue_text))
    assert result == ["More than one link"], f"expected one too-many-links problem, got {result}"


def test_issue_without_greeting_or_footer_has_two_problems() -> None:
    issue_text = read_issue("issues/issue-05-no-greeting-no-footer.md")
    result = check_issue(Issue(issue_text))
    expected = ["Greeting is missing", "Footer is missing"]
    assert result == expected, f"expected {expected}, got {result}"


def test_issue_01_has_one_link_to_the_steep_club() -> None:
    issue_text = read_issue("issues/issue-01.md")
    issue = Issue(issue_text)
    expected = ["https://kettlebird.example/steep-club"]
    assert issue.links == expected, f"expected {expected}, got {issue.links}"


def test_personalize_fills_in_first_name_and_leaves_unsubscribe_url_alone() -> None:
    issue_text = read_issue("issues/issue-01.md")
    issue = Issue(issue_text)
    result = issue.personalize("Ayesha")
    assert "Hi Ayesha," in result, f"expected 'Hi Ayesha,' in the result, got:\n{result}"
    assert "{{first_name}}" not in result, f"expected no {{{{first_name}}}} left, got:\n{result}"
    assert "{{unsubscribe_url}}" in result, f"expected {{{{unsubscribe_url}}}} left untouched, got:\n{result}"


RUN_DATE = date(2026, 11, 20)


def test_new_signups_has_2_good_subscribers_and_6_problems() -> None:
    report = parse_signups(read_signups(SIGNUPS_PATH), RUN_DATE)
    assert len(report.subscribers) == 2, f"expected 2 good subscribers, got {len(report.subscribers)}"
    assert len(report.problems) == 6, f"expected 6 problems, got {len(report.problems)}"


def test_new_signups_good_subscribers_are_maria_and_ines() -> None:
    report = parse_signups(read_signups(SIGNUPS_PATH), RUN_DATE)
    names = [subscriber.first_name for subscriber in report.subscribers]
    expected = ["Maria", "Ines"]
    assert names == expected, f"expected {expected}, got {names}"


def test_new_signups_problem_rows_are_3_4_5_6_7_8() -> None:
    report = parse_signups(read_signups(SIGNUPS_PATH), RUN_DATE)
    rows = [problem.row for problem in report.problems]
    expected = [3, 4, 5, 6, 7, 8]
    assert rows == expected, f"expected {expected}, got {rows}"


def test_new_signups_problem_fields_are_email_consent_group_joined_on_email_joined_on() -> None:
    report = parse_signups(read_signups(SIGNUPS_PATH), RUN_DATE)
    fields = [problem.field for problem in report.problems]
    expected = ["email", "consent", "group", "joined_on", "email", "joined_on"]
    assert fields == expected, f"expected {expected}, got {fields}"


def test_sara_is_a_problem_for_a_non_example_email() -> None:
    report = parse_signups(read_signups(SIGNUPS_PATH), RUN_DATE)
    sara = next(problem for problem in report.problems if problem.row == 7)
    assert sara.field == "email", f"expected field 'email', got {sara.field!r}"
    expected = "must be @example.com"
    assert sara.message == expected, f"expected {expected!r}, got {sara.message!r}"


def test_tom_is_a_problem_for_joining_after_the_run_date() -> None:
    report = parse_signups(read_signups(SIGNUPS_PATH), RUN_DATE)
    tom = next(problem for problem in report.problems if problem.row == 8)
    assert tom.field == "joined_on", f"expected field 'joined_on', got {tom.field!r}"
    expected = "cannot be after the run date"
    assert tom.message == expected, f"expected {expected!r}, got {tom.message!r}"


def test_reading_a_missing_signups_file_raises_a_plain_error() -> None:
    with pytest.raises(SignupsFileProblem) as excinfo:
        read_signups(MISSING_SIGNUPS_PATH)
    expected = f"File not found: {MISSING_SIGNUPS_PATH}"
    assert str(excinfo.value) == expected, f"expected {expected!r}, got {str(excinfo.value)!r}"


def test_reading_a_signups_file_with_wrong_columns_raises_a_plain_error() -> None:
    with pytest.raises(SignupsFileProblem) as excinfo:
        read_signups(BAD_HEADER_SIGNUPS_PATH)
    expected = "Expected columns: first_name,last_name,email,group,joined_on,consent"
    assert str(excinfo.value) == expected, f"expected {expected!r}, got {str(excinfo.value)!r}"


SEND_RUN_DATE = date(2026, 12, 7)


def test_dry_run_plan_has_24_entries(tmp_path) -> None:
    issue = Issue(read_issue("issues/issue-01.md"))
    subscribers = parse_subscribers(read_subscribers(DATA_PATH))
    plan_path = str(tmp_path / "plan.json")
    problems = write_dry_run_plan(issue, subscribers, SEND_RUN_DATE, plan_path)
    assert problems == [], f"expected no problems, got {problems}"
    with open(plan_path) as file:
        plan = json.load(file)
    assert len(plan["emails"]) == 24, f"expected 24 entries, got {len(plan['emails'])}"


def test_dry_run_plan_first_entry_is_fatima_with_filled_placeholders(tmp_path) -> None:
    issue = Issue(read_issue("issues/issue-01.md"))
    subscribers = parse_subscribers(read_subscribers(DATA_PATH))
    plan_path = str(tmp_path / "plan.json")
    write_dry_run_plan(issue, subscribers, SEND_RUN_DATE, plan_path)
    with open(plan_path) as file:
        plan = json.load(file)
    first = plan["emails"][0]
    assert first["to"] == "fatima.ali@example.com", f"expected fatima.ali@example.com, got {first['to']}"
    assert "Hi Fatima" in first["text"], f"expected 'Hi Fatima' in the text, got:\n{first['text']}"
    assert "{{first_name}}" not in first["text"], f"expected no placeholders left, got:\n{first['text']}"
    assert "{{company_address}}" not in first["text"], f"expected no placeholders left, got:\n{first['text']}"
    assert "{{unsubscribe_url}}" not in first["text"], f"expected no placeholders left, got:\n{first['text']}"
    assert "12 Leaf Lane, Portland, OR 97201" in first["text"], f"expected company address, got:\n{first['text']}"
    assert "https://kettlebird.example/unsubscribe" in first["text"], f"expected unsubscribe link, got:\n{first['text']}"


def test_dry_run_plan_includes_the_run_date(tmp_path) -> None:
    issue = Issue(read_issue("issues/issue-01.md"))
    subscribers = parse_subscribers(read_subscribers(DATA_PATH))
    plan_path = str(tmp_path / "plan.json")
    write_dry_run_plan(issue, subscribers, SEND_RUN_DATE, plan_path)
    with open(plan_path) as file:
        plan = json.load(file)
    assert plan["run_date"] == "2026-12-07", f"expected 2026-12-07, got {plan['run_date']}"


def test_dry_run_plan_writes_nothing_when_the_issue_fails_the_check(tmp_path) -> None:
    issue = Issue(read_issue("issues/issue-03-no-greeting.md"))
    subscribers = parse_subscribers(read_subscribers(DATA_PATH))
    plan_path = str(tmp_path / "plan.json")
    problems = write_dry_run_plan(issue, subscribers, SEND_RUN_DATE, plan_path)
    assert problems == ["Greeting is missing"], f"expected one problem, got {problems}"
    import os
    assert not os.path.exists(plan_path), "expected no plan.json to be written"


class FakeResponse:
    def __init__(self, status_code: int, body: dict[str, object]) -> None:
        self.status_code = status_code
        self.body = body

    def json(self) -> dict[str, object]:
        return self.body


def test_check_local_address_allows_localhost() -> None:
    check_local_address("http://localhost:4000")  # must not raise


def test_check_local_address_refuses_the_real_service() -> None:
    with pytest.raises(SendGuardError) as excinfo:
        check_local_address("https://api.resend.com")
    expected = "Refusing to send: RESEND_API_URL must be localhost"
    assert str(excinfo.value) == expected, f"expected {expected!r}, got {str(excinfo.value)!r}"


def test_check_allowed_recipient_allows_resend_dev() -> None:
    check_allowed_recipient("delivered@resend.dev")  # must not raise


def test_check_allowed_recipient_allows_example_com() -> None:
    check_allowed_recipient("fatima.ali@example.com")  # must not raise


def test_check_allowed_recipient_refuses_a_real_address() -> None:
    with pytest.raises(SendGuardError) as excinfo:
        check_allowed_recipient("sara.ali@gmail.com")
    expected = "recipient must be @example.com or @resend.dev."
    assert str(excinfo.value) == expected, f"expected {expected!r}, got {str(excinfo.value)!r}"


def test_build_email_fills_placeholders_with_there_as_the_greeting() -> None:
    issue = Issue(read_issue("issues/issue-01.md"))
    result = build_email(issue, "delivered@resend.dev")
    assert result["from"] == "onboarding@resend.dev", f"expected onboarding@resend.dev, got {result['from']}"
    assert result["to"] == "delivered@resend.dev", f"expected delivered@resend.dev, got {result['to']}"
    assert "Hi there" in result["text"], f"expected 'Hi there' in the text, got:\n{result['text']}"
    assert "{{first_name}}" not in result["text"], f"expected no placeholders left, got:\n{result['text']}"
    assert "{{unsubscribe_url}}" not in result["text"], f"expected no placeholders left, got:\n{result['text']}"


def test_send_one_returns_the_status_code_and_id_from_the_server() -> None:
    issue = Issue(read_issue("issues/issue-01.md"))

    def fake_post(url: str, json: dict[str, object], headers: dict[str, str]) -> FakeResponse:
        return FakeResponse(200, {"id": "270f5a9b-43d0-495c-9340-cb41cae322f1"})

    result = send_one(issue, "delivered@resend.dev", "http://localhost:4000", "re_practice", post=fake_post)
    assert result.status_code == 200, f"expected 200, got {result.status_code}"
    expected_id = "270f5a9b-43d0-495c-9340-cb41cae322f1"
    assert result.id == expected_id, f"expected {expected_id}, got {result.id}"


def test_send_one_refuses_a_real_address_before_any_request() -> None:
    issue = Issue(read_issue("issues/issue-01.md"))

    def fake_post(url: str, json: dict[str, object], headers: dict[str, str]) -> FakeResponse:
        raise AssertionError("should not send a request when the recipient is refused")

    with pytest.raises(SendGuardError):
        send_one(issue, "sara.ali@gmail.com", "http://localhost:4000", "re_practice", post=fake_post)


def test_send_one_refuses_a_non_localhost_address_before_any_request() -> None:
    issue = Issue(read_issue("issues/issue-01.md"))

    def fake_post(url: str, json: dict[str, object], headers: dict[str, str]) -> FakeResponse:
        raise AssertionError("should not send a request when the address is refused")

    with pytest.raises(SendGuardError):
        send_one(issue, "delivered@resend.dev", "https://api.resend.com", "re_practice", post=fake_post)


def test_get_email_status_returns_status_and_created_at() -> None:
    def fake_get(url: str, headers: dict[str, str]) -> FakeResponse:
        return FakeResponse(
            200,
            {
                "id": "270f5a9b-43d0-495c-9340-cb41cae322f1",
                "status": "delivered",
                "created_at": "2026-12-02T17:04:38.671Z",
            },
        )

    result = get_email_status(
        "270f5a9b-43d0-495c-9340-cb41cae322f1", "http://localhost:4000", "re_practice", get=fake_get
    )
    assert result.status == "delivered", f"expected delivered, got {result.status}"
    expected_created_at = "2026-12-02T17:04:38.671Z"
    assert result.created_at == expected_created_at, f"expected {expected_created_at}, got {result.created_at}"


def test_send_one_raises_server_response_error_on_422() -> None:
    issue = Issue(read_issue("issues/issue-01.md"))

    def fake_post(url: str, json: dict[str, object], headers: dict[str, str]) -> FakeResponse:
        return FakeResponse(422, {"statusCode": 422, "name": "validation_error", "message": "Missing required field: subject"})

    with pytest.raises(ServerResponseError) as excinfo:
        send_one(issue, "delivered@resend.dev", "http://localhost:4000", "re_practice", post=fake_post)
    expected = "Missing required field: subject"
    assert str(excinfo.value) == expected, f"expected {expected!r}, got {str(excinfo.value)!r}"


def test_send_one_raises_server_unreachable_when_the_server_is_not_running() -> None:
    issue = Issue(read_issue("issues/issue-01.md"))

    def fake_post(url: str, json: dict[str, object], headers: dict[str, str]) -> FakeResponse:
        raise httpx.ConnectError("Connection refused")

    with pytest.raises(ServerUnreachableError) as excinfo:
        send_one(issue, "delivered@resend.dev", "http://localhost:4000", "re_practice", post=fake_post)
    expected = "Practice server is not running. Start it with: npx emulate@0.12.3 start --service resend"
    assert str(excinfo.value) == expected, f"expected {expected!r}, got {str(excinfo.value)!r}"


def make_plan_emails(count: int) -> list[dict[str, str]]:
    return [
        {"from": "onboarding@resend.dev", "to": f"user{i}@example.com", "subject": "s", "text": "t"}
        for i in range(count)
    ]


def test_send_plan_sequential_waits_latency_before_each_request() -> None:
    waited: list[float] = []

    def fake_sleep(seconds: float) -> None:
        waited.append(seconds)

    def fake_post(url: str, json: dict[str, object], headers: dict[str, str]) -> FakeResponse:
        return FakeResponse(200, {"id": "x"})

    emails = make_plan_emails(3)
    send_plan_sequential(emails, "http://localhost:4000", "re_practice", 0.3, post=fake_post, sleep=fake_sleep)
    assert waited == [0.3, 0.3, 0.3], f"expected three 0.3s waits, got {waited}"


def test_send_plan_sequential_returns_results_in_plan_order() -> None:
    def fake_sleep(seconds: float) -> None:
        pass

    def fake_post(url: str, json: dict[str, object], headers: dict[str, str]) -> FakeResponse:
        return FakeResponse(200, {"id": json["to"]})

    emails = make_plan_emails(5)
    results = send_plan_sequential(emails, "http://localhost:4000", "re_practice", 0.3, post=fake_post, sleep=fake_sleep)
    ids = [result.id for result in results]
    expected = [email["to"] for email in emails]
    assert ids == expected, f"expected {expected}, got {ids}"


def test_send_plan_concurrent_keeps_plan_order_even_when_later_ones_finish_first() -> None:
    delays = iter([0.03, 0.02, 0.01, 0.0, 0.0])

    async def fake_sleep(seconds: float) -> None:
        await asyncio.sleep(next(delays))

    def fake_post(url: str, json: dict[str, object], headers: dict[str, str]) -> FakeResponse:
        return FakeResponse(200, {"id": json["to"]})

    emails = make_plan_emails(5)
    results = asyncio.run(
        send_plan_concurrent(emails, "http://localhost:4000", "re_practice", 0.3, 5, post=fake_post, sleep=fake_sleep)
    )
    ids = [result.id for result in results]
    expected = [email["to"] for email in emails]
    assert ids == expected, f"expected {expected}, got {ids}"


def test_send_plan_concurrent_never_runs_more_than_at_once() -> None:
    current = 0
    max_seen = 0

    async def fake_sleep(seconds: float) -> None:
        nonlocal current, max_seen
        current += 1
        max_seen = max(max_seen, current)
        await asyncio.sleep(0)
        current -= 1

    def fake_post(url: str, json: dict[str, object], headers: dict[str, str]) -> FakeResponse:
        return FakeResponse(200, {"id": json["to"]})

    emails = make_plan_emails(24)
    asyncio.run(
        send_plan_concurrent(emails, "http://localhost:4000", "re_practice", 0.3, 5, post=fake_post, sleep=fake_sleep)
    )
    assert max_seen <= 5, f"expected at most 5 concurrent, got {max_seen}"


def test_get_email_status_raises_email_not_found_on_404() -> None:
    def fake_get(url: str, headers: dict[str, str]) -> FakeResponse:
        return FakeResponse(404, {"statusCode": 404, "name": "not_found", "message": "Email not found"})

    with pytest.raises(EmailNotFoundError) as excinfo:
        get_email_status("does-not-exist", "http://localhost:4000", "re_practice", get=fake_get)
    expected = "Email id does-not-exist is unknown"
    assert str(excinfo.value) == expected, f"expected {expected!r}, got {str(excinfo.value)!r}"


def test_send_one_raises_authentication_error_on_401() -> None:
    issue = Issue(read_issue("issues/issue-01.md"))

    def fake_post(url: str, json: dict[str, object], headers: dict[str, str]) -> FakeResponse:
        return FakeResponse(401, {"statusCode": 401, "name": "authentication_error", "message": "Invalid API key"})

    with pytest.raises(AuthenticationError) as excinfo:
        send_one(issue, "delivered@resend.dev", "http://localhost:4000", "re_practice", post=fake_post)
    expected = "Invalid API key"
    assert str(excinfo.value) == expected, f"expected {expected!r}, got {str(excinfo.value)!r}"


def test_get_email_status_raises_server_unreachable_when_the_server_is_not_running() -> None:
    def fake_get(url: str, headers: dict[str, str]) -> FakeResponse:
        raise httpx.ConnectError("Connection refused")

    with pytest.raises(ServerUnreachableError) as excinfo:
        get_email_status("270f5a9b-43d0-495c-9340-cb41cae322f1", "http://localhost:4000", "re_practice", get=fake_get)
    expected = "Practice server is not running. Start it with: npx emulate@0.12.3 start --service resend"
    assert str(excinfo.value) == expected, f"expected {expected!r}, got {str(excinfo.value)!r}"
