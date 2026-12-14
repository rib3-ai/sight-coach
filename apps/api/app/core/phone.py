"""Phone numbers are stored in E.164 (+2547XXXXXXXX). Kenyan local formats are accepted."""

from typing import Annotated

import phonenumbers
from pydantic import AfterValidator


def normalize_phone(value: str, default_region: str = "KE") -> str:
    try:
        parsed = phonenumbers.parse(value, default_region)
    except phonenumbers.NumberParseException as exc:
        raise ValueError("invalid phone number") from exc
    if not phonenumbers.is_valid_number(parsed):
        raise ValueError("invalid phone number")
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


PhoneE164 = Annotated[str, AfterValidator(normalize_phone)]
