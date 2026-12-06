import ipaddress
from decimal import Decimal

from asyncpg import Record


def to_plain(value):
    if isinstance(value, (ipaddress.IPv4Address, ipaddress.IPv6Address)):
        return str(value)
    if isinstance(value, (ipaddress.IPv4Interface, ipaddress.IPv6Interface)):
        return str(value.ip)
    if isinstance(value, Decimal):
        return float(value)
    return value


def row_dict(row: Record | None) -> dict | None:
    if row is None:
        return None
    return {k: to_plain(v) for k, v in row.items()}


def rows_list(rows: list[Record]) -> list[dict]:
    return [row_dict(r) for r in rows]


def page(rows: list[Record]) -> dict:
    items = rows_list(rows)
    total = items[0].pop("total_count") if items else 0
    for item in items[1:]:
        item.pop("total_count", None)
    return {"items": items, "total": total}


def safe_ip(value: str | None) -> str | None:
    try:
        return str(ipaddress.ip_address(value)) if value else None
    except ValueError:
        return None
