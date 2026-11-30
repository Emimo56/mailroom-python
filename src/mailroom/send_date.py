from datetime import date, timedelta


def next_send_date(run_date: date) -> date:
    if run_date.month == 12:
        year = run_date.year + 1
        month = 1
    else:
        year = run_date.year
        month = run_date.month + 1
    candidate = date(year, month, 1)
    while candidate.weekday() != 0:
        candidate = candidate + timedelta(days=1)
    return candidate
