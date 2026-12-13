"""Отправка писем: реальные адреса через SMTP, адреса-заглушки только в демо-лог."""
import smtplib
from types import SimpleNamespace

import pytest

from app.services import mailer


@pytest.mark.parametrize("address,stub", [
    ("admin@hostmonitor.local", True),
    ("devops1@hostmonitor.local", True),
    ("user@example.com", True),
    ("user@example.org", True),
    ("user@example.net", True),
    ("user@some.local", True),
    ("user@host.invalid", True),
    ("user@service.test", True),
    ("lexayan2007@gmail.com", False),
    ("ivan.petrov@company.by", False),
    ("user@mail.ru", False),
])
def test_is_stub_email(address, stub):
    assert mailer.is_stub_email(address) is stub


@pytest.fixture
def sent(monkeypatch):
    calls = {"smtp": [], "demo": []}
    monkeypatch.setattr(mailer, "_smtp_send", lambda to, s, b: calls["smtp"].append(list(to)))
    monkeypatch.setattr(mailer, "_demo_write", lambda to, s, b: calls["demo"].append(list(to)))
    monkeypatch.setattr(mailer, "get_settings", lambda: SimpleNamespace(smtp_enabled=True))
    return calls


def test_mixed_recipients_split(sent):
    mailer.send_sync(["admin@hostmonitor.local", "real@gmail.com"], "Тема", "Текст")
    assert sent["smtp"] == [["real@gmail.com"]]
    assert sent["demo"] == [["admin@hostmonitor.local"]]


def test_all_stub_no_smtp(sent):
    mailer.send_sync(["admin@hostmonitor.local", "devops1@hostmonitor.local"], "Тема", "Текст")
    assert sent["smtp"] == []
    assert sent["demo"] == [["admin@hostmonitor.local", "devops1@hostmonitor.local"]]


def test_smtp_disabled_all_to_demo(sent, monkeypatch):
    monkeypatch.setattr(mailer, "get_settings", lambda: SimpleNamespace(smtp_enabled=False))
    mailer.send_sync(["real@gmail.com", "admin@hostmonitor.local"], "Тема", "Текст")
    assert sent["smtp"] == []
    assert sent["demo"] == [["admin@hostmonitor.local"], ["real@gmail.com"]]


def test_smtp_failure_falls_back_to_demo(sent, monkeypatch):
    def fail(to, s, b):
        raise smtplib.SMTPException("auth failed")

    monkeypatch.setattr(mailer, "_smtp_send", fail)
    mailer.send_sync(["real@gmail.com"], "Тема", "Текст")
    assert sent["demo"] == [["real@gmail.com"]]


def test_empty_recipients_noop(sent):
    mailer.send_sync([], "Тема", "Текст")
    mailer.send_sync([""], "Тема", "Текст")
    assert sent["smtp"] == [] and sent["demo"] == []