"""Минимальный клиент публичного Web API ELMA365 для задач проекта."""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

import requests

import config


class ElmaAPIError(RuntimeError):
    """Ошибка при работе с API ELMA365."""

    def __init__(self, message: str, status_code: Optional[int] = None, payload: Optional[dict] = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload


class ElmaClient:
    """Клиент: список отпусков и справочник пользователей."""

    MAX_PAGE_SIZE = 10000

    def __init__(self, base_url: str = config.BASE_URL, token: str = config.TOKEN, timeout: int = 30):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        })

    # ------------------------------------------------------------------ #
    # Внутренние методы
    # ------------------------------------------------------------------ #

    def _post(self, path: str, payload: Dict[str, Any]) -> dict:
        """Выполнить POST-запрос и вернуть `result` ответа.

        :param path: путь после /pub/v1, например ``absences/vacations/list``.
        """
        url = f"{self.base_url}/pub/v1/{path}"
        response = self.session.post(url, json=payload, timeout=self.timeout)
        if response.status_code != 200:
            raise ElmaAPIError(
                f"запрос {path!r} вернул HTTP {response.status_code}: {response.text[:300]}",
                status_code=response.status_code,
            )
        data = response.json()
        if not data.get("success", False):
            raise ElmaAPIError(
                f"запрос {path!r} завершён ошибкой: {data.get('error')}",
                payload=data,
            )
        return data.get("result") or {}

    # ------------------------------------------------------------------ #
    # Публичные методы
    # ------------------------------------------------------------------ #

    def _list_app(
        self,
        app: str,
        filter: Optional[dict] = None,
        page_size: int = 1000,
        fields: Optional[dict] = None,
    ) -> List[dict]:
        """Общая постраничная выгрузка списка элементов приложения.

        :param app: путь приложения, например ``app/absences/vacations`` или ``app/kedo/staff``.
        :param filter: «raw-filter» (см. :mod:`filters`), ``None`` — без фильтрации.
        :param page_size: размер страницы, максимум 10000.
        :param fields: частичная загрузка полей, например ``{"structural_subdivision": True}``.
        """
        page_size = max(1, min(page_size, self.MAX_PAGE_SIZE))
        items: List[dict] = []
        offset = 0
        total: Optional[int] = None
        while True:
            payload: Dict[str, Any] = {
                "from": offset,
                "size": page_size,
                "active": True,
                "withoutCount": False,
            }
            if filter is not None:
                payload["filter"] = filter
            if fields:
                payload["fields"] = fields
            result = self._post(f"{app}/list", payload)
            page = result.get("result") or []
            items.extend(page)
            if total is None:
                total = result.get("total") or 0
            offset += len(page)
            if not page or (total is not None and offset >= total):
                break
        return items

    def list_vacations(
        self,
        filter: Optional[dict] = None,
        page_size: int = 1000,
        fields: Optional[dict] = None,
    ) -> List[dict]:
        """Получить все записи о отпусках с учётом постраничной выгрузки."""
        return self._list_app(config.VACATIONS_APP, filter=filter, page_size=page_size, fields=fields)

    def list_staff(self, fields: Optional[dict] = None) -> List[dict]:
        """Получить всех сотрудников справочника kedo/staff (включая уволенных)."""
        return self._list_app(config.STAFF_APP, page_size=self.MAX_PAGE_SIZE, fields=fields)

    def list_structural_subdivisions(self) -> List[dict]:
        """Получить справочник структурных подразделений (kedo/structural_subdivision)."""
        return self._list_app(config.SUBDIVISION_APP, page_size=self.MAX_PAGE_SIZE)

    def list_positions(self) -> List[dict]:
        """Получить справочник должностей (kedo/position)."""
        return self._list_app(config.POSITION_APP, page_size=self.MAX_PAGE_SIZE)

    def get_users(self, user_ids: Iterable[str], chunk_size: int = 200) -> Dict[str, dict]:
        """Получить пользователей по списку ID.

        :return: словарь ``{user_id: пользователь}`` (не найденные не включаются).
        """
        ids = sorted({uid for uid in user_ids if uid})
        users: Dict[str, dict] = {}
        for i in range(0, len(ids), chunk_size):
            chunk = ids[i:i + chunk_size]
            result = self._post("user/list", {"size": len(chunk), "ids": chunk})
            for user in result.get("result") or []:
                uid = user.get("__id")
                if uid:
                    users[uid] = user
        return users
