from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.auth import LOGIN_RE, check_password_strength

RoleName = Literal["admin", "devops", "support"]


class UserCreate(BaseModel):
    login: str = Field(min_length=3, max_length=50)
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=100)
    password: str = Field(max_length=128)
    role: RoleName = "support"
    project_ids: list[int] = []

    @field_validator("login")
    @classmethod
    def login_format(cls, v: str) -> str:
        if not LOGIN_RE.match(v):
            raise ValueError("допустимы латинские буквы, цифры, точка, дефис и подчёркивание (3–50 символов)")
        return v

    @field_validator("password")
    @classmethod
    def strong(cls, v: str) -> str:
        return check_password_strength(v)


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    role: RoleName | None = None
    is_blocked: bool | None = None
    project_ids: list[int] | None = None


class PasswordReset(BaseModel):
    new_password: str = Field(max_length=128)

    @field_validator("new_password")
    @classmethod
    def strong(cls, v: str) -> str:
        return check_password_strength(v)


class UserOut(BaseModel):
    id: int
    login: str
    email: str
    full_name: str
    role: str
    role_title: str
    is_blocked: bool
    created_at: datetime
    project_ids: list[int] = []


class RoleOut(BaseModel):
    id: int
    name: str
    title: str
