"""Подключение к базе и подготовка схемы."""
import os
import time

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


def dsn() -> str:
    """Строка подключения берётся из окружения, а не из кода."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("Переменная окружения DATABASE_URL не задана")
    return url


def connect(retries: int = 30, delay: float = 1.0) -> psycopg.Connection:
    """Подключается с повторами: контейнер приложения может стартовать раньше СУБД."""
    last = None
    for _ in range(retries):
        try:
            return psycopg.connect(dsn(), connect_timeout=5, autocommit=True,
                                   row_factory=dict_row)
        except psycopg.OperationalError as e:
            last = e
            time.sleep(delay)
    raise RuntimeError(f"Не удалось подключиться к базе: {last}")


def init_schema(conn: psycopg.Connection, seed: bool = False) -> None:
    """Создаёт таблицы (идемпотентно). При seed=True добавляет демо-данные в пустую базу."""
    here = os.path.dirname(__file__)
    files = ["schema.sql"] + (["seed.sql"] if seed else [])
    # Несколько процессов uvicorn стартуют одновременно. Без блокировки два
    # CREATE TABLE IF NOT EXISTS конкурируют и один падает с UniqueViolation.
    # Advisory lock выстраивает инициализацию в очередь.
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(15001)")
        for name in files:
            with open(os.path.join(here, name), encoding="utf-8") as f:
                conn.execute(f.read())


def make_pool() -> ConnectionPool:
    """
    Пул соединений: каждый запрос получает своё соединение.
    Одно общее соединение нельзя делить между потоками FastAPI — транзакция выдачи
    книги из одного запроса смешалась бы с запросами других пользователей.
    """
    return ConnectionPool(dsn(), min_size=1, max_size=10, open=True, timeout=10,
                          kwargs={"autocommit": True, "row_factory": dict_row})
