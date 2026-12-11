"""Точка входа CLI «кто в отпуске» (ELMA365) — обратная совместимость.

Реализация переехала в пакет ``elma365`` (модуль ``elma365.cli``); этот файл
оставлен, чтобы ``python main.py`` и ``run.bat`` продолжали работать без
изменений. После ``pip install -e .`` доступна также консольная команда
``elma-vacations`` с теми же опциями.
"""
from elma365.cli import main

if __name__ == "__main__":
    raise SystemExit(main())