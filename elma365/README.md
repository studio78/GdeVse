# elma365 — клиент публичного Web API ELMA365

Библиотека для работы с публичным Web API платформы ELMA365: получение списков
элементов приложений (отпуски, справочники сотрудников, подразделений, должностей)
и пользователей ELMA, построители серверных фильтров (raw-filter) и прикладная
логика для HR-отчётности.

- **Версия:** 0.1.0
- **Требования:** Python ≥ 3.9, `requests >= 2.28`
- **Репозиторий:** <https://github.com/studio78/GdeVse>

## Установка

В любой проект (из репозитория на GitHub):

```powershell
pip install git+https://github.com/studio78/GdeVse.git
```

В этом проекте (режим разработки — правки кода подхватываются сразу):

```powershell
pip install -e .
```

## Быстрый старт

```python
import datetime as dt

from elma365 import ElmaClient, hr

client = ElmaClient(base_url="https://portal.example.com", token="ваш-токен")

today = dt.date.today()
flt = hr.build_filter(today, today)           # отпуска, актуальные на сегодня
vacations = client.list_vacations(filter=flt)
print(len(vacations), "записей об отпусках")
```

## Настройка и аутентификация

### Конструктор `ElmaClient`

```python
ElmaClient(base_url=None, token=None, timeout=30, apps=None)
```

| Параметр | Тип | По умолчанию | Описание |
|---|---|---|---|
| `base_url` | `str \| None` | `None` | Базовый адрес портала ELMA365 (`https://portal.example.com`). Конечный слеш не важен |
| `token` | `str \| None` | `None` | Токен публичного Web API; передаётся в заголовке `Authorization: Bearer <token>` |
| `timeout` | `int` | `30` | Таймаут HTTP-запросов, секунд |
| `apps` | `dict \| None` | `None` | Переопределение путей приложений (см. ниже) |

Параметры подключения разрешаются в порядке приоритета:

1. явные аргументы конструктора;
2. переменные окружения `ELMA_BASE_URL` / `ELMA_TOKEN`;
3. если ни один источник не задал значение — исключение `ElmaConfigError`
   с понятным сообщением.

### Пути приложений (`apps`)

Клиент работает с элементами приложений ELMA365. Пути по умолчанию —
словарь `DEFAULT_APPS` (модуль `elma365.client`):

| Ключ | Путь по умолчанию | Что это |
|---|---|---|
| `vacations` | `app/absences/vacations` | Приложение «Отпуска» |
| `staff` | `app/kedo/staff` | Справочник «Сотрудники» (синхронизация с 1C) |
| `subdivision` | `app/kedo/structural_subdivision` | Справочник «Структурные подразделения» |
| `position` | `app/kedo/position` | Справочник «Должности» |

Переопределить пути можно двумя способами:

```python
# 1. Глобально — для всех методов клиента:
client = ElmaClient(apps={"vacations": "app/absences/vacations"})

# 2. Точечно — для отдельного вызова:
client.list_vacations(app="app/my_vacations")
```

## Эндпоинты и методы клиента

Все методы клиента возвращают «сырые» элементы API — списки словарей
(`List[dict]`), где каждый словарь — элемент приложения со своими полями
(`__id`, `__name` и т.д.). Постраничная выгрузка выполнена автоматически:
клиент сам запрашивает страницы (`from`/`size`), пока не получит все элементы
(ориентир — поле `total` в ответе). Максимальный размер страницы —
`ElmaClient.MAX_PAGE_SIZE = 10000`.

### Общий шаблон: `POST /pub/v1/app/{app}/list`

Список активных элементов любого приложения ELMA365. Тело запроса, которое
формирует клиент:

| Поле тела | Тип | Значение в клиенте | Описание |
|---|---|---|---|
| `from` | `int` | смещение | Номер первого элемента страницы (0, 1000, 2000, ...) |
| `size` | `int` | `page_size` | Размер страницы, 1...10000 |
| `active` | `bool` | всегда `true` | Только активные элементы |
| `withoutCount` | `bool` | всегда `false` | Запрашивать общее число элементов (`total`) |
| `filter` | `dict` | если передан | Серверный фильтр raw-filter (см. модуль `filters`) |
| `fields` | `dict` | если передан | Частичная загрузка полей, например `{"structural_subdivision": true}` |

Успешный ответ: `{"success": true, "result": {"result": [...], "total": N}}`;
клиент возвращает только список элементов (`result.result`).

### `list_vacations` — записи об отпусках

```python
client.list_vacations(filter=None, page_size=1000, fields=None, app=None) -> List[dict]
```

Эндпоинт: `POST /pub/v1/app/absences/vacations/list` (или путь из аргумента `app`).

| Параметр | Тип | По умолчанию | Описание |
|---|---|---|---|
| `filter` | `dict \| None` | `None` | Серверный raw-filter; `None` — без фильтрации. См. модуль `filters` и `hr.build_filter` |
| `page_size` | `int` | `1000` | Размер страницы (1...10000) |
| `fields` | `dict \| None` | `None` | Частичная загрузка полей записи |
| `app` | `str \| None` | `None` | Путь приложения; по умолчанию `apps["vacations"]` |

Пример — отпуска, пересекающиеся с периодом:

```python
import datetime as dt
from elma365 import hr

flt = hr.build_filter(dt.date(2026, 12, 1), dt.date(2026, 12, 31))
vacations = client.list_vacations(filter=flt)
```

Основные поля записи отпуска (возвращаются «как есть»): `__id`, `__name`
(название вида «... (Иванов И. И.)»), `start` / `end` (дата/время UTC),
`start_string` / `end_string` (локальные даты), `duration` (длительность, дней),
`line_status` (статус, вид «signed;Утверждено»), `type_vacation` (список
`{"code", "name"}`), `staff_user` (ID учётной записи ELMA), `kedo_staff`
(ID элемента справочника сотрудников), `subdivision_name` (устаревший
снапшот подразделения — только для отображения).

### `list_staff` — сотрудники

```python
client.list_staff(fields=None, app=None) -> List[dict]
```

Эндпоинт: `POST /pub/v1/app/kedo/staff/list`. Возвращает всех сотрудников
справочника, включая уволенных; страницы по 10000.

| Параметр | Тип | По умолчанию | Описание |
|---|---|---|---|
| `fields` | `dict \| None` | `None` | Частичная загрузка, например `{"structural_subdivision": True, "position": True}` |
| `app` | `str \| None` | `None` | Путь приложения; по умолчанию `apps["staff"]` |

Полезные поля элемента: `__id`, `__name`, `structural_subdivision` (список
ID элемента справочника подразделений), `position` (список ID элемента
справочника должностей).

### `list_structural_subdivisions` — структурные подразделения

```python
client.list_structural_subdivisions(app=None) -> List[dict]
```

Эндпоинт: `POST /pub/v1/app/kedo/structural_subdivision/list`.
Поля элементов: `__id`, `__name` (вид «02-01 Отдел ...»).

### `list_positions` — должности

```python
client.list_positions(app=None) -> List[dict]
```

Эндпоинт: `POST /pub/v1/app/kedo/position/list`.
Поля элементов: `__id`, `__name` (может содержать суффикс «/код Подразделение/» —
см. `hr.clean_position_name`).

### `get_users` — пользователи ELMA

```python
client.get_users(user_ids, chunk_size=200) -> Dict[str, dict]
```

Эндпоинт: `POST /pub/v1/user/list`.

| Параметр | Тип | По умолчанию | Описание |
|---|---|---|---|
| `user_ids` | `Iterable[str]` | — | ID учётных записей ELMA (GUID). Дубликаты и пустые значения отбрасываются автоматически |
| `chunk_size` | `int` | `200` | Размер батча: IDs отправляются запросами не больше такого размера |

Тело запроса: `{"size": <размер батча>, "ids": [...]}`.
Возвращает словарь `{user_id: пользователь}`; пользователи, не найденные в
портале, в результат не попадают (у значительной части сотрудников учётных
записей ELMA нет). Полезные поля: `__id`, `fullname` (`lastname`, `firstname`,
`middlename`), `displayedPosition`.

## Ошибки

| Класс | Когда возникает | Поля / атрибуты |
|---|---|---|
| `ElmaAPIError` | HTTP-код ≠ 200 или в ответе `success: false` | `message`, `status_code` (для ошибок самого API — `None`), `payload` (тело ответа при `success: false`) |
| `ElmaConfigError` (подкласс `ElmaAPIError`) | Не задан адрес портала или токен — ни аргументами, ни переменными окружения | — |

Оба класса наследуются от `RuntimeError`. Перехватывать можно так:

```python
from elma365 import ElmaAPIError

try:
    vacations = client.list_vacations(filter=flt)
except ElmaAPIError as exc:
    print("Ошибка API:", exc)
    print("HTTP-код:", exc.status_code)   # None для ошибок самого API
```

## Модуль `filters` — построители raw-filter

Серверная фильтрация в ELMA365 выполняется «raw-filter»-условиями — вложенными
JSON-словарями. Модуль `elma365.filters` строит их без ручного JSON.
Полный справочник синтаксиса: <https://api.elma365.com/ru/public-api/guides/Filter/>.

### Сравнения

| Функция | Оператор raw-filter | Параметры | Примечание |
|---|---|---|---|
| `eq(field, value)` | `eq` | `field: str`, `value: Any` | `value=None` — условие «равно пустому значению» |
| `neq(field, value)` | `neq` | `field: str`, `value: Any` | `value=None` — условие «значение не пустое» |
| `lt(field, value)` | `lt` | `field: str`, `value: Any` | Меньше |
| `lte(field, value)` | `lte` | `field: str`, `value: Any` | Меньше или равно |
| `gt(field, value)` | `gt` | `field: str`, `value: Any` | Больше |
| `gte(field, value)` | `gte` | `field: str`, `value: Any` | Больше или равно |
| `like(field, value)` | `like` | `field: str`, `value: str` | Вхождение подстроки (строковые поля) |
| `in_list(field, values)` | `in` | `field: str`, `values: List[Any]` | Значение поля входит в множество |
| `not_in(field, values)` | `not_in` | `field: str`, `values: List[Any]` | Значение поля не входит в множество |

### Логические операции

| Функция | Оператор | Параметры | Описание |
|---|---|---|---|
| `and_(*conditions)` | `and` | произвольное число условий | Все условия должны выполняться |
| `or_(*conditions)` | `or` | произвольное число условий | Достаточно одного условия |
| `not_(condition)` | `not` | одно условие | Инвертирует условие |

Пример составного фильтра:

```python
from elma365 import filters

flt = filters.and_(
    filters.lte("start", "2026-12-31T21:00:00Z"),   # начался не позже конца периода (UTC)
    filters.gte("end", "2026-12-01T20:59:59Z"),     # и ещё не закончился
    filters.like("__name", "Иванов"),               # по фамилии в названии записи
)
vacations = client.list_vacations(filter=flt)
```

Типовые поля для фильтров записей отпусков: `start`, `end` (дата/время UTC),
`__name` (название записи), `line_status` (статус); поля-связи: `staff_user`,
`kedo_staff`, `type_vacation`. Точный набор полей и допустимые операции —
в официальном справочнике фильтров.

## Модуль `hr` — прикладная логика HR-отчётности

Импортируется отдельно: `from elma365 import hr`. Состоит из трёх подмодулей:
`vacations` (фильтры отпусков), `references` (справочники), `records`
(отчётные записи и CSV). Все функции доступны напрямую из `hr`.

### Фильтры и выборка отпусков

#### `build_filter`

```python
hr.build_filter(date_from, date_to, name=None, tz_offset=DEFAULT_TZ_OFFSET) -> dict
```

Серверный raw-filter: отпуска, **пересекающиеся** с периодом
`[date_from, date_to]`.

| Параметр | Тип | По умолчанию | Описание |
|---|---|---|---|
| `date_from` | `dt.date` | — | Начало периода (включительно) |
| `date_to` | `dt.date` | — | Конец периода (включительно). Если меньше `date_from` — границы меняются местами |
| `name` | `str \| None` | `None` | Частичное совпадение с именем сотрудника (`like` по полю `__name`) |
| `tz_offset` | `dt.timedelta` | `dt.timedelta(hours=3)` | Смещение часового пояса: API хранит даты в UTC, пользователь задаёт локальные. По умолчанию МСК (UTC+3) |

#### `week_range`

```python
hr.week_range(today, weeks_ago) -> tuple
```

Неделя (понедельник–воскресенье), отстоит на `weeks_ago` недель от даты `today`
(`0` — текущая неделя). Возвращает кортеж `(начало, конец)`.

#### `match_subdivision`

```python
hr.match_subdivision(vacation, staff_divisions, subdivision) -> bool
```

Клиентский фильтр по подразделению сотрудника (через связь `kedo_staff`).

| Параметр | Тип | Описание |
|---|---|---|
| `vacation` | `dict` | Запись отпуска (сырой элемент API) |
| `staff_divisions` | `Dict[str, str]` | Карта `{staff_uuid: название подразделения}` — элемент 2 из `hr.build_reference_maps` |
| `subdivision` | `str` | Точный код («10», «02-01») — жёсткое совпадение, подгруппы («07-01») НЕ включаются; либо часть названия — частичное совпадение без учёта регистра |

#### `match_type`

```python
hr.match_type(vacation, type_filter) -> bool
```

Клиентский фильтр по типу отпуска: код (например, `basic`) или часть названия,
без учёта регистра. Пустое значение `type_filter` пропускает все записи.
Коды типов отпуска — в [README корня репозитория](../README.md), секция «Опции».

### Справочники

#### `build_reference_maps`

```python
hr.build_reference_maps(client) -> tuple
```

Собирает актуальные справочники (синхронизация с 1C) — внутри вызывает
`list_structural_subdivisions`, `list_positions` и `list_staff`.
Возвращает кортеж из трёх словарей:

| № | Словарь | Содержимое |
|---|---|---|
| 1 | `sub_names` | `{id подразделения: название}` |
| 2 | `staff_divisions` | `{staff_uuid: название текущего подразделения}` |
| 3 | `staff_positions` | `{staff_uuid: должность}` — очищенная от суффикса «/подразделение/» |

#### `list_subdivisions`

```python
hr.list_subdivisions(client) -> Dict[str, int]
```

Справочник подразделений с текущим числом сотрудников: `{название: число}`.

#### `clean_position_name`

```python
hr.clean_position_name(name) -> str
```

Убирает суффикс «/код Подразделение/» из названия должности:
«Программист /07 Отдел поддержки/» → «Программист».

### Отчётные записи и CSV

#### `build_records`

```python
hr.build_records(vacations, users, staff_divisions, staff_positions) -> List[dict]
```

Собирает «чистые» отчётные записи из сырых ответов API, сортирует по ФИО
сотрудника.

| Параметр | Тип | Описание |
|---|---|---|
| `vacations` | `List[dict]` | Записи отпусков — результат `list_vacations` |
| `users` | `Dict[str, dict]` | Пользователи — результат `get_users`; может быть пустым |
| `staff_divisions` | `Dict[str, str]` | Элемент 2 из `build_reference_maps` |
| `staff_positions` | `Dict[str, str]` | Элемент 3 из `build_reference_maps` |

Поля записи результата:

| Поле | Содержимое |
|---|---|
| `id` | `__id` записи отпуска |
| `employee` | ФИО: из учётной записи ELMA или из названия отпуска |
| `employee_id` | ID учётной записи ELMA (пустая строка, если её нет) |
| `position` | Должность из HR-справочника; запасной вариант — `displayedPosition` |
| `subdivision` | Актуальное подразделение «код + название»; запасной вариант — `subdivision_name` |
| `type` | Тип(ы) отпуска, несколько — через «; » |
| `start` / `end` | Даты начала/окончания (`start_string`/`end_string`, иначе `start`/`end`) |
| `days` | Длительность в днях |
| `status` | Статус записи (`line_status`) |

#### `extract_name_from_title`

```python
hr.extract_name_from_title(title) -> str | None
```

ФИО из названия отпуска вида «... (Иванов Иван Иванович)» — запасной вариант,
когда у сотрудника нет учётной записи ELMA.

#### `subdivision_code`

```python
hr.subdivision_code(name) -> str
```

Короткий код подразделения из названия: «02-01 Отдел ...» → «02-01».

#### `write_csv`

```python
hr.write_csv(records, path) -> None
```

Сохраняет записи в CSV: UTF-8 с BOM, разделитель «;» — файл открывается
в Excel без дополнительных настроек. Лишние ключи записей игнорируются.
Колонки — `hr.CSV_FIELDS`: `employee`, `position`, `subdivision`, `type`,
`start`, `end`, `days`, `status`, `employee_id`.

### Константы модуля

| Константа | Значение | Описание |
|---|---|---|
| `hr.DEFAULT_TZ_OFFSET` | `timedelta(hours=3)` | Смещение МСК по умолчанию |
| `hr.CSV_FIELDS` | список из 9 имён | Колонки CSV-отчёта |
| `hr.SUBDIVISION_CODE_RE` | regex | Выделение кода подразделения в начале названия |

## Полный пример: недельный отчёт в CSV

```python
import datetime as dt

from elma365 import ElmaClient, hr

client = ElmaClient()                            # base_url/token — из ELMA_BASE_URL / ELMA_TOKEN
today = dt.date.today()
date_from, date_to = hr.week_range(today, 0)     # текущая неделя (пн–вс)

# 1. Отпуски, актуальные на неделю
flt = hr.build_filter(date_from, date_to)
vacations = client.list_vacations(filter=flt)

# 2. Актуальные справочники: подразделения и должности сотрудников
_, staff_divisions, staff_positions = hr.build_reference_maps(client)

# 3. Учётные записи ELMA (для ФИО)
user_ids = [uid for v in vacations for uid in v.get("staff_user") or []]
users = client.get_users(user_ids)

# 4. Отчётные записи и CSV
records = hr.build_records(vacations, users, staff_divisions, staff_positions)
hr.write_csv(records, f"vacations_{today}.csv")
print(f"{len(records)} записей сохранено")
```

## Командный интерфейс (CLI)

В репозитории доступен готовый CLI с теми же возможностями:

```powershell
python main.py --week                     # или: elma-vacations --week
python main.py --list-subdivisions
python main.py --subdivision 07 --date-from 2026-12-01 --date-to 2026-12-31 --csv report.csv
```

Полное описание опций — в [README корня репозитория](../README.md).
CLI берёт адрес портала и токен из переменных окружения `ELMA_BASE_URL` /
`ELMA_TOKEN` либо из файла `config.py` в текущем каталоге (шаблон —
`config.example.py`).

## Документация ELMA365

- Публичное Web API ELMA365: <https://api.elma365.com/ru/public-api/>
- Синтаксис raw-filter: <https://api.elma365.com/ru/public-api/guides/Filter/>

Библиотека реализует два шаблона эндпоинтов: `app/{app}/list` (списки элементов
приложений) и `user/list` (пользователи). Для остальных возможностей публичного
API (создание и редактирование элементов, подписи и т.д.) можно использовать
HTTP-сессию клиента — ответ проверяйте так же, как в `ElmaClient._post`:

```python
response = client.session.post(
    f"{client.base_url}/pub/v1/<путь>",
    json={<тело запроса>},
    timeout=client.timeout,
)
```