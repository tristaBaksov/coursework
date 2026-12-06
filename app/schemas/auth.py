import re

from pydantic import BaseModel, EmailStr, Field, field_validator

LOGIN_RE = re.compile(r"^[A-Za-z0-9_.-]{3,50}$")


def check_password_strength(value: str) -> str:
    if len(value) < 8:
        raise ValueError("не короче 8 символов")
    if not re.search(r"[A-Za-zА-Яа-я]", value) or not re.search(r"\d", value):
        raise ValueError("должен содержать буквы и цифры")
    return value


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=128)


class RegisterIn(BaseModel):
    login: str = Field(min_length=3, max_length=50)
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=100)
    password: str = Field(max_length=128)

    @field_validator("login")
    @classmethod
    def login_format(cls, v: str) -> str:
        if not LOGIN_RE.match(v):
            raise ValueError("допустимы латинские буквы, цифры, точка, дефис и подчёркивание (3–50 символов)")
        return v

    @field_validator("full_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("слишком короткое значение")
        return v

    @field_validator("password")
    @classmethod
    def strong(cls, v: str) -> str:
        return check_password_strength(v)


class RefreshIn(BaseModel):
    refresh_token: str


class ChangePasswordIn(BaseModel):
    old_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(max_length=128)

    @field_validator("new_password")
    @classmethod
    def strong(cls, v: str) -> str:
        return check_password_strength(v)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class ProfileOut(BaseModel):
    id: int
    login: str
    email: str
    full_name: str
    role: str
    role_title: str
    project_ids: list[int]
