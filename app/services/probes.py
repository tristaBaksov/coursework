"""Сетевые проверки доступности: ICMP (системный ping), TCP connect, HTTP-запрос."""
import asyncio
import ipaddress
import platform
import re
import subprocess
import time
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

IS_WINDOWS = platform.system().lower() == "windows"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PING_TIME_RE = re.compile(r"(?:time|время)\s*[=<]\s*([\d.,]+)\s*(?:ms|мс)", re.IGNORECASE)
_LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
_demo_probe_up: bool = True


def demo_probe_is_up() -> bool:
    return _demo_probe_up


def set_demo_probe_up(up: bool) -> bool:
    global _demo_probe_up
    _demo_probe_up = bool(up)
    return _demo_probe_up


def _is_local_demo_probe(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.hostname in _LOCAL_HOSTS and parsed.path.rstrip("/") == "/demo/probe"


@dataclass
class ProbeResult:
    ok: bool
    response_ms: float | None = None
    error: str | None = None


def ping_command(ip: str, timeout: int) -> list[str]:
    """Windows: -n число запросов, -w таймаут в мс; Linux: -c число запросов, -W таймаут в секундах."""
    version_flag = ["-6"] if ipaddress.ip_address(ip).version == 6 else []
    if IS_WINDOWS:
        return ["ping", *version_flag, "-n", "1", "-w", str(timeout * 1000), ip]
    return ["ping", *version_flag, "-c", "1", "-W", str(timeout), ip]


def _decode(raw: bytes) -> str:
    for encoding in ("utf-8", "cp866", "cp1251"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="ignore")


def parse_ping_output(output: str, returncode: int) -> tuple[bool, float | None]:
    # Windows может вернуть код 0 при «Заданный узел недоступен», поэтому успех подтверждаем по TTL
    ok = returncode == 0 and ("ttl=" in output.lower() or not IS_WINDOWS)
    match = PING_TIME_RE.search(output)
    value = float(match.group(1).replace(",", ".")) if match else None
    return ok, value


def _run_ping(ip: str, timeout: int) -> tuple[bytes, int]:
    # Запуск в отдельном потоке: на Windows с uvicorn --reload цикл событий не поддерживает подпроцессы
    proc = subprocess.run(ping_command(ip, timeout), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=timeout + 2, creationflags=NO_WINDOW)
    return proc.stdout, proc.returncode


async def icmp_probe(ip: str, timeout: int) -> ProbeResult:
    started = time.perf_counter()
    try:
        out, returncode = await asyncio.to_thread(_run_ping, ip, timeout)
    except subprocess.TimeoutExpired:
        return ProbeResult(False, error=f"ICMP: нет ответа за {timeout} с")
    except (FileNotFoundError, PermissionError) as exc:
        return ProbeResult(False, error=f"ICMP: команда ping недоступна ({exc.__class__.__name__})")
    ok, value = parse_ping_output(_decode(out), returncode)
    if not ok:
        return ProbeResult(False, error=f"ICMP: хост {ip} не ответил за {timeout} с")
    return ProbeResult(True, value if value is not None else round((time.perf_counter() - started) * 1000, 2))


async def tcp_probe(ip: str, port: int, timeout: int) -> ProbeResult:
    started = time.perf_counter()
    try:
        _, writer = await asyncio.wait_for(asyncio.open_connection(ip, port), timeout=timeout)
    except asyncio.TimeoutError:
        return ProbeResult(False, error=f"TCP {ip}:{port}: таймаут {timeout} с")
    except OSError as exc:
        return ProbeResult(False, error=f"TCP {ip}:{port}: {exc.strerror or exc.__class__.__name__}")
    elapsed = round((time.perf_counter() - started) * 1000, 2)
    writer.close()
    try:
        await writer.wait_closed()
    except OSError:
        pass
    return ProbeResult(True, elapsed)


def build_url(ip: str, port: int | None, url: str | None) -> str:
    if url:
        return url
    host = f"[{ip}]" if ipaddress.ip_address(ip).version == 6 else ip
    return f"http://{host}:{port}/" if port else f"http://{host}/"


async def http_probe(ip: str, port: int | None, url: str | None, timeout: int) -> ProbeResult:
    target = build_url(ip, port, url)
    if _is_local_demo_probe(target):
        if demo_probe_is_up():
            return ProbeResult(True, 1.0)
        return ProbeResult(False, 1.0, f"HTTP {target}: код ответа 503 (симуляция сбоя)")
    started = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True, verify=False) as client:
            response = await client.get(target)
    except httpx.TimeoutException:
        return ProbeResult(False, error=f"HTTP {target}: таймаут {timeout} с")
    except httpx.HTTPError as exc:
        return ProbeResult(False, error=f"HTTP {target}: {exc.__class__.__name__}")
    elapsed = round((time.perf_counter() - started) * 1000, 2)
    if response.status_code >= 400:
        return ProbeResult(False, elapsed, f"HTTP {target}: код ответа {response.status_code}")
    return ProbeResult(True, elapsed)


async def run_probe(method: str, ip: str, port: int | None, url: str | None, timeout: int) -> ProbeResult:
    if method == "tcp":
        if not port:
            return ProbeResult(False, error="TCP: не указан порт")
        return await tcp_probe(ip, port, timeout)
    if method == "http":
        return await http_probe(ip, port, url, timeout)
    return await icmp_probe(ip, timeout)
