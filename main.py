"""Получение списка сотрудников, находящихся в отпуске (ELMA365).

Примеры::

    python main.py
    python main.py --date 2026-11-05
    python main.py --date-from 2026-11-01 --date-to 2026-11-30
    python main.py --week
    python main.py --lastweek
    python main.py --type basic --name "Иванов"
    python main.py --subdivision 10 --date-from 2026-11-01 --date-to 2026-11-30
    python main.py --list-subdivisions
    python main.py --date-from 2026-11-01 --date-to 2026-11-30 --csv report.csv
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import sys
from typing import Dict, List, Optional

import filters
from config import TIMEZONE_OFFSET
from elma_client import ElmaAPIError, ElmaClient

NAME_IN_PARENS = re.compile(r"\(([^)]+)\)\s*$")
# Код подразделения в начале названия: «02-01 Отдел ...» → «02-01».
SUBDIVISION_CODE_RE = re.compile(r"^(\d+(?:-\d+)*)\s")
# Пользовательский ввод, похожий на код подразделения: «2», «10-03».
CODE_INPUT_RE = re.compile(r"^\d+(?:-\d+)*$")
CSV_FIELDS = [
    "employee", "position", "subdivision", "type",
    "start", "end", "days", "status", "employee_id",
]


def parse_date(value: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"некорректная дата {value!r}, ожидается формат ГГГГ-ММ-ДД"
        ) from exc


def week_range(today: dt.date, weeks_ago: int) -> tuple:
    """Неделя (понедельник–воскресенье) `weeks_ago` недель назад; 0 — текущая."""
    monday = today - dt.timedelta(days=today.weekday())
    start = monday - dt.timedelta(weeks=weeks_ago)
    return start, start + dt.timedelta(days=6)


def build_filter(
    date_from: dt.date,
    date_to: dt.date,
    name: Optional[str] = None,
) -> dict:
    """Собрать серверный фильтр: отпуска, пересекающиеся с периодом [date_from, date_to].

    API хранит даты в UTC, а пользователь задаёт локальные (московские) даты,
    поэтому границы периода сдвигаются на TIMEZONE_OFFSET.
    """
    if date_from > date_to:
        date_from, date_to = date_to, date_from
    utc_from = dt.datetime(date_from.year, date_from.month, date_from.day) - TIMEZONE_OFFSET
    utc_to = dt.datetime(date_to.year, date_to.month, date_to.day, 23, 59, 59) - TIMEZONE_OFFSET
    conditions = [
        filters.lte("start", utc_to.strftime("%Y-%m-%dT%H:%M:%SZ")),
        filters.gte("end", utc_from.strftime("%Y-%m-%dT%H:%M:%SZ")),
    ]
    if name:
        conditions.append(filters.like("__name", name))
    return filters.and_(*conditions)


def build_reference_maps(client: ElmaClient) -> tuple:
    """Собрать актуальные справочники (sync с 1C).

    Возвращает кортеж:
    - ``{subdivision_id: название}`` — справочник структурных подразделений;
    - ``{staff_uuid: название подразделения}`` — **текущее** подразделение
      каждого сотрудника из справочника kedo/staff;
    - ``{staff_uuid: должность}`` — должность из kedo/staff.position
      (справочник kedo/position; название очищено от суффикса «/подразделение/»).

    Поле ``subdivision_name`` в записях отпусков — устаревшая снапшот-копия
    (заполняется при создании записи), поэтому для фильтрации используется
    актуальное поле ``structural_subdivision`` справочника сотрудников.
    Должности берём из того же справочника, а не из ELMA-пользователей:
    у значительной части сотрудников в портале нет активных учётных записей.
    """
    subdivisions = client.list_structural_subdivisions()
    sub_names = {s["__id"]: s.get("__name") or "" for s in subdivisions}
    positions = client.list_positions()
    pos_names = {p["__id"]: (p.get("__name") or "").strip() for p in positions}
    staff_divisions: Dict[str, str] = {}
    staff_positions: Dict[str, str] = {}
    for s in client.list_staff(fields={"structural_subdivision": True, "position": True}):
        ss = s.get("structural_subdivision") or []
        if ss and ss[0] in sub_names:
            staff_divisions[s["__id"]] = sub_names[ss[0]]
        pos = (s.get("position") or [None])[0]
        if pos and pos in pos_names:
            staff_positions[s["__id"]] = clean_position_name(pos_names[pos])
    return sub_names, staff_divisions, staff_positions


def clean_position_name(name: str) -> str:
    """Убрать суффикс «/код Подразделение/» из названия должности.

    В справочнике kedo/position должности выглядят как
    «Программист-тестировщик /07 Отдел поддержки.../» — для отчёта
    оставляем только само название.
    """
    return name.split(" /", 1)[0].strip()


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


def list_subdivisions(client: ElmaClient) -> Dict[str, int]:
    """Справочник подразделений с текущим числом сотрудников: {название: число}."""
    sub_names, staff_divisions, _ = build_reference_maps(client)
    counts = {name: 0 for name in sub_names.values() if name}
    for name in staff_divisions.values():
        counts[name] = counts.get(name, 0) + 1
    return counts


def match_type(vacation: dict, type_filter: Optional[str]) -> bool:
    """Фильтр по типу отпуска (клиентский): по коду или части названия."""
    if not type_filter:
        return True
    wanted = type_filter.strip().lower()
    for item in vacation.get("type_vacation") or []:
        if wanted in (item.get("code") or "").lower() or wanted in (item.get("name") or "").lower():
            return True
    return False


def extract_name_from_title(title: Optional[str]) -> Optional[str]:
    """Запасной вариант: имя из названия отпуска — «... (Иванов Иван Иванович)»."""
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


def print_table(records: List[dict], period: str) -> None:
    print(f"Отпуска за период: {period}")
    print("=" * 110)
    print(f"{'Сотрудник':<40} {'Подразделение':<12} {'Тип отпуска':<28} {'Начало':<10} {'Конец':<10} {'Дней':<5}")
    print("-" * 110)
    for r in records:
        print(
            f"{r['employee']:<40} {subdivision_code(r['subdivision']):<12} "
            f"{r['type']:<28} {r['start']:<10} {r['end']:<10} {r['days']:<5}"
        )
    print("-" * 110)
    employees = {r["employee_id"] or r["employee"] for r in records}
    print(f"Всего: {len(records)} отпусков у {len(employees)} сотрудников.")


def print_subdivision_list(counts: Dict[str, int]) -> None:
    print("Подразделения (код | название | сотрудников):")
    print("=" * 110)

    def sort_key(name: str):
        match = SUBDIVISION_CODE_RE.match(name)
        return (match.group(1) if match else name, name)

    for name in sorted(counts, key=sort_key):
        code = subdivision_code(name)
        print(f"{code:<12} {name:<67} {counts[name]}")
    print("-" * 110)
    print(f"Всего подразделений: {len(counts)}")


def write_csv(records: List[dict], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS, extrasaction="ignore", delimiter=";")
        writer.writeheader()
        writer.writerows(records)
    print(f"Сохранено в файл: {path}")


def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Список сотрудников, находящихся в отпуске (ELMA365, приложение «absences/vacations»).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--date", type=parse_date, default=None,
                        help="дата: кто находится в отпуске в этот день (по умолчанию — сегодня)")
    parser.add_argument("--date-from", type=parse_date, default=None,
                        help="начало периода (перекрывает --date)")
    parser.add_argument("--date-to", type=parse_date, default=None,
                        help="конец периода (перекрывает --date)")
    parser.add_argument("--week", action="store_true", default=False,
                        help="период: текущая неделя (понедельник–воскресенье); "
                             "перекрывает --date, уступает --date-from/--date-to")
    parser.add_argument("--lastweek", action="store_true", default=False,
                        help="период: предыдущая неделя (понедельник–воскресенье); "
                             "перекрывает --date, уступает --date-from/--date-to")
    parser.add_argument("--name", default=None,
                        help="поиск по имени сотрудника (частичное совпадение)")
    parser.add_argument("--subdivision", default=None,
                        help="фильтр по подразделению сотрудника: точный код («10», «02-01»; подгруппы "
                             "НЕ включаются) или часть названия; список — --list-subdivisions")
    parser.add_argument("--list-subdivisions", action="store_true",
                        help="показать список подразделений (код, название, число сотрудников) и выйти")
    parser.add_argument("--type", dest="vacation_type", default=None,
                        help="тип отпуска: код (например, basic) или часть названия")
    parser.add_argument("--limit", type=int, default=None, help="показать только первые N записей")
    parser.add_argument("--csv", default=None, help="сохранить результат в CSV-файл (разделитель «;»)")
    parser.add_argument("--json", action="store_true", help="вывести результат в формате JSON")
    args = parser.parse_args(argv)
    if args.week and args.lastweek:
        parser.error("--week и --lastweek нельзя использовать вместе")
    return args


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)

    client = ElmaClient()

    if args.list_subdivisions:
        try:
            counts = list_subdivisions(client)
        except ElmaAPIError as exc:
            print(f"Ошибка: {exc}", file=sys.stderr)
            return 1
        print_subdivision_list(counts)
        return 0

    today = dt.date.today()
    if args.date_from or args.date_to:
        date_from = args.date_from or (args.date_to or today)
        date_to = args.date_to or (args.date_from or today)
    elif args.week:
        date_from, date_to = week_range(today, 0)
    elif args.lastweek:
        date_from, date_to = week_range(today, 1)
    else:
        date_from = date_to = args.date or today

    flt = build_filter(date_from, date_to, name=args.name)
    try:
        vacations = client.list_vacations(filter=flt)
    except ElmaAPIError as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1

    vacations = [v for v in vacations if match_type(v, args.vacation_type)]

    # Актуальные справочники: текущее подразделение и должность каждого сотрудника.
    try:
        _, staff_divisions, staff_positions = build_reference_maps(client)
    except ElmaAPIError as exc:
        print(f"Предупреждение: не удалось загрузить справочник сотрудников ({exc}); "
              f"фильтр по подразделению недоступен.", file=sys.stderr)
        staff_divisions = {}
        staff_positions = {}
    if args.subdivision:
        if not staff_divisions:
            print("Ошибка: фильтр по подразделению недоступен (нет данных справочника сотрудников).",
                  file=sys.stderr)
            return 1
        vacations = [v for v in vacations if match_subdivision(v, staff_divisions, args.subdivision)]

    user_ids = [uid for v in vacations for uid in (v.get("staff_user") or [])]
    try:
        users = client.get_users(user_ids)
    except ElmaAPIError:
        # Не критично: имена возьмём из названия отпуска.
        users = {}

    records = build_records(vacations, users, staff_divisions, staff_positions)
    if args.limit:
        records = records[: args.limit]

    period = date_from.isoformat() if date_from == date_to else f"{date_from.isoformat()} — {date_to.isoformat()}"

    if args.json:
        clean = [{k: v for k, v in r.items() if not k.startswith("_")} for r in records]
        print(json.dumps(clean, ensure_ascii=False, indent=2))
    else:
        print_table(records, period)

    if args.csv:
        write_csv(records, args.csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
