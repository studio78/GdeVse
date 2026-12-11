"""Справочники ELMA365: подразделения, должности, сотрудники."""
from __future__ import annotations

from typing import Dict

from ..client import ElmaClient


def clean_position_name(name: str) -> str:
    """Убрать суффикс «/код Подразделение/» из названия должности.

    В справочнике kedo/position должности выглядят как
    «Программист-тестировщик /07 Отдел поддержки.../» — для отчёта
    оставляем только само название.
    """
    return name.split(" /", 1)[0].strip()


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


def list_subdivisions(client: ElmaClient) -> Dict[str, int]:
    """Справочник подразделений с текущим числом сотрудников: {название: число}."""
    sub_names, staff_divisions, _ = build_reference_maps(client)
    counts = {name: 0 for name in sub_names.values() if name}
    for name in staff_divisions.values():
        counts[name] = counts.get(name, 0) + 1
    return counts