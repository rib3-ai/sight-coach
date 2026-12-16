"""Date helpers. Kenya is UTC+3 all year (no daylight saving), so a fixed offset is exact."""

from datetime import date, datetime, timedelta, timezone

EAT = timezone(timedelta(hours=3), "EAT")


def kenya_today() -> date:
    """Today's date in Kenya. Use this for ages and birthdays, not the server's UTC date."""
    return datetime.now(EAT).date()


def age_on(date_of_birth: date, on: date) -> int:
    """Whole years completed on `on`. Someone born 29 Feb turns a year older on 1 Mar."""
    had_birthday = (on.month, on.day) >= (date_of_birth.month, date_of_birth.day)
    return on.year - date_of_birth.year - (0 if had_birthday else 1)
