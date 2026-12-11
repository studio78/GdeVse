"""Фильтры и выборка отпусков (ELMA365, приложение ``absences/vacations``)."""
from __future__ import annotations

import datetime as dt
import re
from typing import Dict, Optional

from .. import filters

# Пользовательский ввод, похожий на код подразделения: «2», «10-03».
CODE_INPUT_RE = re.compile(r"^\d+(?:-\d+)*$")

# Смещение часового пояса по умолчанию (МСК = UTC + 3). API хранит даты
# в UTC, а пользователь задаёт локальные — см. build_filter().
DEFAULT_TZ_OFFSET = dt.timedelta(hours=3)


def week_range(today: dt.date, weeks_ago: int) -> tuple:
    """Неделя (понедельник–воскресенье) `weeks_ago` недель назад; 0 — текущая."""
    monday = today - dt.timedelta(days=today.weekday())
    start = monday - dt.timedelta(weeks=weeks_ago)
    return start, start + dt.timedelta(days=6)


def build_filter(
    date_from: dt.date,
    date_to: dt.date,
    name: Optional[str] = None,
    tz_offset: dt.timedelta = DEFAULT_TZ_OFFSET,
) -> dict:
    """Собрать серверный фильтр: отпуска, пересекающиеся с периодом [date_from, date_to].

    API хранит даты в UTC, а пользователь задаёт локальные даты,
    поэтому границы периода сдвигаются на ``tz_offset`` (по умолчанию МСК).
    """
    if date_from > date_to:
        date_from, date_to = date_to, date_from
    utc_from = dt.datetime(date_from.year, date_from.month, date_from.day) - tz_offset
    utc_to = dt.datetime(date_to.year, date_to.month, date_to.day, 23, 59, 59) - tz_offset
    conditions = [
        filters.lte("start", utc_to.strftime("%Y-%m-%dT%H:%M:%SZ")),
        filters.gte("end", utc_from.strftime("%Y-%m-%dT%H:%M:%SZ")),
    ]
    if name:
        conditions.append(filters.like("__name", name))
    return filters.and_(*conditions)


def match_subdivision(vacation: dict, staff_divisions: Dict[str, str], subdivision: str) -> bool:
    """Фильтр по подразделению сотрудника (через kedo_staff).

    :param subdivision: точный код («10», «02-01») или часть названия
        (частичное совпадение). Для кода — жёсткое совпадение: подгруппы
        («07-01», «07-02» ...) НЕ включаются.
    """
    kedo_staff = (vacation.get("kedo_staff") or [None])[0]
    name = staff_divisions.get(kedo_staff or "")
    if not name:
        return False
    if CODE_INPUT_RE.match(subdivision):
        # Точный код: «07» совпадает только с «07 ...», но не с «07-01 ...».
        return name == subdivision or name.startswith(subdivision + " ")
    return subdivision.lower() in name.lower()


def match_type(vacation: dict, type_filter: Optional[str]) -> bool:
    """Фильтр по типу отпуска (клиентский): по коду или части названия."""
    if not type_filter:
        return True
    wanted = type_filter.strip().lower()
    for item in vacation.get("type_vacation") or []:
        if wanted in (item.get("code") or "").lower() or wanted in (item.get("name") or "").lower():
            return True
    return False