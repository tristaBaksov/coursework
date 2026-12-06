"""Экспорт табличных данных в CSV и XLSX."""
import csv
import io
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HOST_COLUMNS = [
    ("id", "ID"), ("name", "Имя"), ("ip_address", "IP-адрес"), ("type", "Тип"), ("cpu", "CPU"),
    ("ram_gb", "RAM, ГБ"), ("storage_gb", "Накопитель, ГБ"), ("status", "Статус"),
    ("project_name", "Проект"), ("environment_name", "Окружение"), ("responsible_name", "Ответственный"),
    ("location", "Расположение"), ("check_method", "Метод проверки"), ("last_response_ms", "Отклик, мс"),
    ("last_check_at", "Последняя проверка"),
]
CHECK_COLUMNS = [
    ("checked_at", "Время проверки"), ("host_name", "Хост"), ("ip_address", "IP-адрес"),
    ("project_name", "Проект"), ("method", "Метод"), ("status", "Статус"),
    ("response_ms", "Отклик, мс"), ("error_text", "Ошибка"),
]
AVAILABILITY_COLUMNS = [
    ("host_name", "Хост"), ("ip_address", "IP-адрес"), ("project_name", "Проект"),
    ("environment_name", "Окружение"), ("checks_total", "Проверок"), ("checks_up", "Успешных"),
    ("uptime_pct", "Uptime, %"), ("avg_response_ms", "Средний отклик, мс"),
    ("incidents_count", "Инцидентов"), ("downtime_seconds", "Простой, с"),
]
DISTRIBUTION_COLUMNS = [
    ("project_name", "Проект"), ("environment_name", "Окружение"), ("hosts_total", "Хостов"),
    ("hosts_up", "UP"), ("hosts_down", "DOWN"), ("hosts_unknown", "UNKNOWN"),
    ("cpu_total", "CPU всего"), ("ram_gb_total", "RAM, ГБ"), ("storage_gb_total", "Диск, ГБ"),
]


def _cell(value):
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@"):
        return "'" + value  # защита от CSV-инъекций формул в Excel
    return value


def to_csv(rows: list[dict], columns: list[tuple[str, str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow([title for _, title in columns])
    for row in rows:
        writer.writerow(["" if row.get(key) is None else _cell(row.get(key)) for key, _ in columns])
    return ("﻿" + buffer.getvalue()).encode("utf-8")


def _fill_sheet(ws, rows: list[dict], columns: list[tuple[str, str]]) -> None:
    ws.append([title for _, title in columns])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="4F46E5")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for row in rows:
        ws.append([_cell(row.get(key)) for key, _ in columns])
    for idx, (key, title) in enumerate(columns, start=1):
        width = max([len(title)] + [len(str(r.get(key) or "")) for r in rows[:200]])
        ws.column_dimensions[get_column_letter(idx)].width = min(max(width + 2, 10), 60)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def to_xlsx(sheets: list[tuple[str, list[dict], list[tuple[str, str]]]]) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for title, rows, columns in sheets:
        _fill_sheet(wb.create_sheet(title[:31]), rows, columns)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def report_xlsx(report: dict) -> bytes:
    summary = report["summary"] or {}
    period = report["period"]
    summary_rows = [
        {"k": "Период с", "v": _cell(period["from"])}, {"k": "Период по", "v": _cell(period["to"])},
        {"k": "Хостов", "v": summary.get("hosts_total")}, {"k": "Проверок", "v": summary.get("checks_total")},
        {"k": "Uptime, %", "v": summary.get("uptime_pct")}, {"k": "Инцидентов", "v": summary.get("incidents_total")},
        {"k": "Суммарный простой, с", "v": summary.get("downtime_seconds")},
    ]
    return to_xlsx([
        ("Сводка", summary_rows, [("k", "Показатель"), ("v", "Значение")]),
        ("Доступность хостов", report["hosts"], AVAILABILITY_COLUMNS),
        ("По дням", report["daily"], [("day", "День"), ("checks_total", "Проверок"),
                                      ("uptime_pct", "Uptime, %"), ("avg_response_ms", "Средний отклик, мс")]),
        ("Распределение", report["distribution"], DISTRIBUTION_COLUMNS),
    ])
