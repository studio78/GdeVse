"""Построители «raw-filter» публичного Web API ELMA365.

Справочник по синтаксису:
    https://api.elma365.com/ru/public-api/guides/Filter/

Пример::

    from elma365 import filters

    flt = filters.and_(
        filters.lte("start", "2026-10-27T21:00:00Z"),
        filters.gte("end", "2026-10-28T20:59:59Z"),
        filters.like("__name", "Иванов"),
    )
    body = {"filter": flt, "size": 1000}
"""
from __future__ import annotations

from typing import Any, List, Union


def _field(field: str) -> dict:
    return {"field": field}


def _const(value: Any) -> dict:
    return {"const": value}


def eq(field: str, value: Any) -> dict:
    """Равенство. ``value=None`` — условие «равно пустому значению»."""
    return {"eq": [_field(field), None if value is None else _const(value)]}


def neq(field: str, value: Any) -> dict:
    """Неравенство. ``value=None`` — условие «значение не пустое»."""
    return {"neq": [_field(field), None if value is None else _const(value)]}


def lt(field: str, value: Any) -> dict:
    """Меньше."""
    return {"lt": [_field(field), _const(value)]}


def lte(field: str, value: Any) -> dict:
    """Меньше или равно."""
    return {"lte": [_field(field), _const(value)]}


def gt(field: str, value: Any) -> dict:
    """Больше."""
    return {"gt": [_field(field), _const(value)]}


def gte(field: str, value: Any) -> dict:
    """Больше или равно."""
    return {"gte": [_field(field), _const(value)]}


def like(field: str, value: str) -> dict:
    """Вхождение подстроки (для строковых полей)."""
    return {"like": [_field(field), _const(value)]}


def in_list(field: str, values: List[Any]) -> dict:
    """Вхождение значения одиночного поля в множество."""
    return {"in": [_field(field), {"list": values}]}


def not_in(field: str, values: List[Any]) -> dict:
    """Невхождение значения одиночного поля из множества."""
    return {"not_in": [_field(field), {"list": values}]}


def and_(*conditions: dict) -> dict:
    """Логическая операция «И»: все условия должны выполняться."""
    return {"and": list(conditions)}


def or_(*conditions: dict) -> dict:
    """Логическая операция «ИЛИ»: достаточно одного условия."""
    return {"or": list(conditions)}


def not_(condition: dict) -> dict:
    """Логическая операция «НЕ»: инвертирует условие."""
    return {"not": condition}


AnyFilter = Union[dict, None]