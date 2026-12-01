from datetime import date
from typing import Literal

from pydantic import BaseModel, EmailStr, field_validator

Group = Literal["tea-curious", "gift-buyers", "daily-drinkers"]


class Subscriber(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    group: Group
    joined_on: date
    consent: str

    @field_validator("consent")
    @classmethod
    def consent_is_not_empty(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("consent must not be empty")
        return value
