"""Прикладная логика ELMA365 для HR-отчётности.

Отпуски (фильтрация по периоду, типу, подразделению), справочники
сотрудников и выгрузка отчётных записей в CSV.

Пример::

    import datetime as dt

    from elma365 import ElmaClient, hr

    client = ElmaClient()
    today = dt.date.today()
    vacations = client.list_vacations(filter=hr.build_filter(today, today))
    _, staff_divisions, staff_positions = hr.build_reference_maps(client)
    users = client.get_users([uid for v in vacations for uid in v.get("staff_user") or []])
    records = hr.build_records(vacations, users, staff_divisions, staff_positions)
"""
from .records import (
    CSV_FIELDS,
    SUBDIVISION_CODE_RE,
    build_records,
    extract_name_from_title,
    subdivision_code,
    write_csv,
)
from .references import build_reference_maps, clean_position_name, list_subdivisions
from .vacations import (
    DEFAULT_TZ_OFFSET,
    build_filter,
    match_subdivision,
    match_type,
    week_range,
)

__all__ = [
    "CSV_FIELDS",
    "SUBDIVISION_CODE_RE",
    "DEFAULT_TZ_OFFSET",
    "build_filter",
    "build_records",
    "build_reference_maps",
    "clean_position_name",
    "extract_name_from_title",
    "list_subdivisions",
    "match_subdivision",
    "match_type",
    "subdivision_code",
    "week_range",
    "write_csv",
]