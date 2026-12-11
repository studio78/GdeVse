"""Библиотека для работы с публичным Web API ELMA365.

Базовые компоненты::

    from elma365 import ElmaClient, ElmaAPIError, filters

    client = ElmaClient(base_url="https://portal.example.com", token="...")

Прикладная логика для HR-отчётности (отпуски, справочники сотрудников)::

    from elma365 import hr

    flt = hr.build_filter(date_from, date_to)
    vacations = client.list_vacations(filter=flt)
"""
from . import filters
from .client import ElmaAPIError, ElmaClient, ElmaConfigError

__version__ = "0.1.0"

__all__ = ["ElmaClient", "ElmaAPIError", "ElmaConfigError", "filters", "__version__"]