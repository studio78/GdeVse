"""Пример конфигурации проекта.

Скопируйте этот файл в config.py и заполните значения:

    Copy-Item config.example.py config.py

config.py указан в .gitignore — ваш токен не попадёт в репозиторий.
Значения можно переопределить переменными окружения:
    ELMA_BASE_URL — базовый адрес ELMA365
    ELMA_TOKEN    — токен публичного Web API
"""
import datetime
import os

# Базовый адрес портала (без слэша на конце),
# например https://portal.example-company.ru
BASE_URL = os.environ.get("ELMA_BASE_URL", "https://<адрес портала>")

# Токен авторизации (Bearer) публичного Web API.
# Получите его в настройках ELMA365. НЕ коммитьте настоящий токен!
TOKEN = os.environ.get("ELMA_TOKEN", "<ваш токен ELMA365 API>")

# Путь приложения «Отпуска»: POST /pub/v1/app/{VACATIONS_APP}/list.
VACATIONS_APP = "app/absences/vacations"

# Справочник «Сотрудники» (актуальные данные, sync с 1C): kedo_staff в записях
# отпусков ссылается на элементы этого приложения.
STAFF_APP = "app/kedo/staff"

# Справочник «Структурные подразделения» (актуальная оргструктура).
SUBDIVISION_APP = "app/kedo/structural_subdivision"

# Справочник «Должности» (kedo/staff.position → названия должностей).
POSITION_APP = "app/kedo/position"

# Часовой пояс портала. API хранит даты в UTC, а человек читает их
# в локальном времени: укажите смещение от UTC (МСК = UTC + 3).
TIMEZONE_OFFSET = datetime.timedelta(hours=3)