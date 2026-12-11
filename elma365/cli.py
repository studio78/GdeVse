"""Командный интерфейс: список сотрудников, находящихся в отпуске (ELMA365).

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

После установки пакета (`pip install -e .` или `pip install git+...`)
те же опции доступны как консольная команда ``elma-vacations``.

Параметры подключения разрешаются так: переменные окружения
``ELMA_BASE_URL`` / ``ELMA_TOKEN``, либо ``config.py`` в текущем каталоге
(шаблон — ``config.example.py``; сам файл с токеном в репозиторий не
попадает).
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional

from .client import ElmaAPIError, ElmaClient
from .hr.records import SUBDIVISION_CODE_RE, build_records, subdivision_code, write_csv
from .hr.references import build_reference_maps, list_subdivisions
from .hr.vacations import DEFAULT_TZ_OFFSET, build_filter, match_subdivision, match_type, week_range

# Ключи apps в ElmaClient и соответствующие имена в локальном config.py.
_APP_CONFIG_KEYS = {
    "vacations": "VACATIONS_APP",
    "staff": "STAFF_APP",
    "subdivision": "SUBDIVISION_APP",
    "position": "POSITION_APP",
}


def parse_date(value: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"некорректная дата {value!r}, ожидается формат ГГГГ-ММ-ДД"
        ) from exc


def load_local_config() -> Optional[object]:
    """Загрузить ``config.py`` из текущего каталога, если он там есть.

    Запасной источник параметров подключения и путей приложений
    (обратная совместимость с прежней структурой проекта). Файл
    игнорируется, если его нет или загрузить его не удалось.
    """
    path = Path.cwd() / "config.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("_elma_local_config", path)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as exc:  # noqa: BLE001 — повреждённый config.py не должен ронять CLI
        print(f"Предупреждение: не удалось загрузить {path} ({exc})", file=sys.stderr)
        return None
    return module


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

    # Параметры подключения: переменные окружения, иначе config.py в текущем каталоге.
    local = load_local_config()
    base_url = os.environ.get("ELMA_BASE_URL") or getattr(local, "BASE_URL", None)
    token = os.environ.get("ELMA_TOKEN") or getattr(local, "TOKEN", None)
    tz_offset = getattr(local, "TIMEZONE_OFFSET", None)
    if tz_offset is None:
        tz_offset = DEFAULT_TZ_OFFSET
    apps = {
        key: getattr(local, attr)
        for key, attr in _APP_CONFIG_KEYS.items()
        if local is not None and getattr(local, attr, None)
    }

    try:
        client = ElmaClient(base_url=base_url, token=token, apps=apps or None)
    except ElmaAPIError as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1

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

    flt = build_filter(date_from, date_to, name=args.name, tz_offset=tz_offset)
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
        print(f"Сохранено в файл: {args.csv}")
    return 0