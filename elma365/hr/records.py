"""Сбор отчётных записей об отпусках из сырых ответов API и выгрузка в CSV."""
from __future__ import annotations

import csv
import re
from typing import Dict, List, Optional

NAME_IN_PARENS = re.compile(r"\(([^)]+)\)\s*$")
# Код подразделения в начале названия: «02-01 Отдел ...» → «02-01».
SUBDIVISION_CODE_RE = re.compile(r"^(\d+(?:-\d+)*)\s")

CSV_FIELDS = [
    "employee", "position", "subdivision", "type",
    "start", "end", "days", "status", "employee_id",
]


def extract_name_from_title(title: Optional[str]) -> Optional[str]:
    """Запасной вариант: имя из названия отпуска — «... (Иванов Иван Иванович)».

    Используется, когда у сотрудника нет активной учётной записи ELMA
    (у значительной части сотрудников портала его нет).
    """
    if not title:
        return None
    match = NAME_IN_PARENS.search(title)
    return match.group(1).strip() if match else None


def build_records(
    vacations: List[dict],
    users: Dict[str, dict],
    staff_divisions: Dict[str, str],
    staff_positions: Dict[str, str],
) -> List[dict]:
    """Собрать «чистые» записи из сырых ответов API и отсортировать по ФИО сотрудника."""
    records: List[dict] = []
    for v in vacations:
        user_ids = v.get("staff_user") or []
        user = users.get(user_ids[0]) if user_ids else None
        if user:
            full = user.get("fullname") or {}
            name = " ".join(
                part for part in (full.get("lastname"), full.get("firstname"), full.get("middlename")) if part
            ).strip()
        else:
            name = extract_name_from_title(v.get("__name")) or "(неизвестно)"
        # Актуальные подразделение и должность — по kedo_staff (sync с 1C);
        # запасные варианты — поле записи отпуска и учётная запись ELMA
        # (у значительной части сотрудников в портале нет активных записей).
        kedo_staff = (v.get("kedo_staff") or [None])[0]
        subdivision = staff_divisions.get(kedo_staff or "") or v.get("subdivision_name") or ""
        position = staff_positions.get(kedo_staff or "") or (
            (user.get("displayedPosition") if user else "") or ""
        )
        types = "; ".join(t.get("name") or t.get("code") or "" for t in (v.get("type_vacation") or []))
        records.append({
            "id": v.get("__id"),
            "employee": name,
            "employee_id": user_ids[0] if user_ids else "",
            "position": position,
            "subdivision": subdivision,
            "type": types,
            "start": v.get("start_string") or (v.get("start") or "")[:10],
            "end": v.get("end_string") or (v.get("end") or "")[:10],
            "days": v.get("duration") or v.get("days_amount") or "",
            "status": v.get("line_status") or "",
            "_sort_start": v.get("start") or "",
        })
    records.sort(key=lambda r: (r["employee"].casefold(), r["_sort_start"]))
    return records


def subdivision_code(name: str) -> str:
    """Короткий код подразделения из названия («02-01 Отдел ...» → «02-01»)."""
    match = SUBDIVISION_CODE_RE.match(name or "")
    return match.group(1) if match else (name or "")


def write_csv(records: List[dict], path: str) -> None:
    """Сохранить записи в CSV (UTF-8 с BOM, разделитель «;» — открывается в Excel)."""
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS, extrasaction="ignore", delimiter=";")
        writer.writeheader()
        writer.writerows(records)