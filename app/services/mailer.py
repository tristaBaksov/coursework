"""Отправка email. Без SMTP_HOST — демо-режим (письма в лог и файл).
Адреса-заглушки (например, *@hostmonitor.local из демо-данных) всегда только в лог,
реальные адреса из профилей пользователей отправляются через SMTP."""
import asyncio
import logging
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path

from app.core.config import BASE_DIR, get_settings

log = logging.getLogger("hostmonitor.mail")

# Адреса-заглушки (демо-данные и зарезервированные домены RFC 2606/6761): письма им только в лог
STUB_DOMAINS = {"hostmonitor.local", "example.local", "example.com", "example.org", "example.net"}
STUB_SUFFIXES = (".local", ".invalid", ".test", ".example", ".localhost")


def is_stub_email(address: str) -> bool:
    domain = address.rsplit("@", 1)[-1].lower()
    return domain in STUB_DOMAINS or domain.endswith(STUB_SUFFIXES)


def _demo_write(to: list[str], subject: str, body: str) -> None:
    settings = get_settings()
    path = Path(settings.email_log_file)
    path = path if path.is_absolute() else BASE_DIR / path
    path.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with path.open("a", encoding="utf-8") as fh:
        fh.write(f"[{stamp}] TO: {', '.join(to)}\nSUBJECT: {subject}\n{body}\n{'-' * 60}\n")
    log.info("[DEMO EMAIL] кому=%s тема=%s", ", ".join(to), subject)


def _smtp_send(to: list[str], subject: str, body: str) -> None:
    settings = get_settings()
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = settings.smtp_from, ", ".join(to), subject
    msg.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        if settings.smtp_tls:
            smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(msg)


def send_sync(to: list[str], subject: str, body: str) -> None:
    to = sorted({addr for addr in to if addr})
    if not to:
        return
    stub = [addr for addr in to if is_stub_email(addr)]
    real = [addr for addr in to if not is_stub_email(addr)]
    if stub:
        _demo_write(stub, subject, body)
    if not real:
        return
    if not get_settings().smtp_enabled:
        _demo_write(real, subject, body)
        return
    try:
        _smtp_send(real, subject, body)
        log.info("Письмо отправлено через SMTP: кому=%s тема=%s", ", ".join(real), subject)
    except (OSError, smtplib.SMTPException) as exc:
        # почта не должна ломать мониторинг: фиксируем ошибку и сохраняем письмо в демо-лог
        log.warning("Не удалось отправить письмо через SMTP: %s", exc)
        _demo_write(real, subject, body)


async def send(to: list[str], subject: str, body: str) -> None:
    await asyncio.to_thread(send_sync, to, subject, body)
