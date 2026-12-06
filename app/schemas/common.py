from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("не может быть пустым")
        return v


class MembersIn(BaseModel):
    user_ids: list[int] = Field(max_length=1000)


class IncidentCreate(BaseModel):
    host_id: int
    description: str = Field(min_length=3, max_length=5000)


class NotifyIn(BaseModel):
    message: str = Field(min_length=3, max_length=2000)
    user_id: int | None = None


class RequestCreate(BaseModel):
    author: str = Field(min_length=2, max_length=100)
    contact_email: EmailStr | None = None
    description: str = Field(min_length=5, max_length=5000)


class RequestStatusIn(BaseModel):
    status: Literal["closed", "rejected"]


class Message(BaseModel):
    detail: str


class IssuedToken(BaseModel):
    id: int
    token: str
    token_prefix: str
    expires_at: datetime
    warning: str = "Токен показывается один раз. Сохраните его — в базе хранится только хеш."
