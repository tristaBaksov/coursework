import ipaddress
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

HostType = Literal["physical", "virtual", "container"]
HostStatus = Literal["UP", "DOWN", "UNKNOWN"]
CheckMethod = Literal["icmp", "http", "tcp"]


def validate_ip(value: str) -> str:
    value = value.strip()
    if value.lower() == "localhost":
        return "127.0.0.1"
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        raise ValueError("некорректный IPv4/IPv6-адрес")


class HealthCheckSettings(BaseModel):
    method: CheckMethod = "icmp"
    interval_seconds: int = Field(default=60, ge=10, le=86400)
    timeout_seconds: int = Field(default=3, ge=1, le=60)
    port: int | None = Field(default=None, ge=1, le=65535)
    http_url: str | None = Field(default=None, max_length=500)
    enabled: bool = True

    @field_validator("http_url")
    @classmethod
    def url_scheme(cls, v: str | None) -> str | None:
        if v in (None, ""):
            return None
        if not v.lower().startswith(("http://", "https://")):
            raise ValueError("URL должен начинаться с http:// или https://")
        return v

    @model_validator(mode="after")
    def consistency(self):
        if self.timeout_seconds >= self.interval_seconds:
            raise ValueError("таймаут должен быть меньше интервала проверки")
        if self.method == "tcp" and self.port is None:
            raise ValueError("для TCP-проверки укажите порт")
        return self


class HostIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    ip_address: str
    type: HostType
    cpu: int = Field(ge=1, le=1024)
    ram_gb: int = Field(ge=1, le=65536)
    storage_gb: int = Field(ge=1, le=1048576)
    project_id: int
    environment_id: int
    responsible_user_id: int | None = None
    location: str | None = Field(default=None, max_length=100)
    health_check: HealthCheckSettings | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("не может быть пустым")
        return v

    @field_validator("ip_address")
    @classmethod
    def ip_valid(cls, v: str) -> str:
        return validate_ip(v)


class BulkEnvironmentIn(BaseModel):
    host_ids: list[int] = Field(min_length=1, max_length=1000)
    environment_id: int


class BulkDeleteIn(BaseModel):
    host_ids: list[int] = Field(min_length=1, max_length=1000)


class HostOut(BaseModel):
    id: int
    name: str
    ip_address: str
    type: str
    cpu: int
    ram_gb: int
    storage_gb: int
    status: str
    project_id: int
    project_name: str
    environment_id: int
    environment_name: str
    responsible_user_id: int | None
    responsible_name: str | None
    location: str | None
    last_check_at: datetime | None
    created_at: datetime
    updated_at: datetime
    check_method: str | None
    interval_seconds: int | None
    timeout_seconds: int | None
    check_port: int | None
    check_url: str | None
    check_enabled: bool
    open_incident_id: int | None
    open_incident_since: datetime | None
    last_response_ms: float | None
    last_error: str | None


class HostPage(BaseModel):
    items: list[HostOut]
    total: int
