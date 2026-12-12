"""Общие фикстуры. Тесты работают с настоящим PostgreSQL (в CI — сервис-контейнер)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import db, service  # noqa: E402


@pytest.fixture(scope="session")
def connection():
    conn = db.connect()
    db.init_schema(conn, seed=False)
    yield conn
    conn.close()


@pytest.fixture(autouse=True)
def clean(connection):
    """Чистая база перед каждым тестом — тесты не влияют друг на друга."""
    connection.execute("TRUNCATE loans, books, readers RESTART IDENTITY CASCADE")
    yield


@pytest.fixture
def book(connection):
    return service.add_book(connection, "978-0-00-000001-1", "Чистый код", "Р. Мартин", 2019, 2)


@pytest.fixture
def reader(connection):
    return service.add_reader(connection, "Б-0001", "Иванов Иван", "ivanov@univ.kz")
