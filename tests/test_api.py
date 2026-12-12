"""Проверка HTTP-слоя: коды ответов и формат данных."""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:          # запускает lifespan: схема + пул соединений
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_db_health(client):
    assert client.get("/db-health").json() == {"db": "ok"}


def test_полный_цикл_выдачи_через_api(client):
    b = client.post("/books", json={"isbn": "978-api", "title": "API", "author": "Автор"})
    assert b.status_code == 201
    r = client.post("/readers", json={"ticket_number": "Б-API", "full_name": "Тестов Тест"})
    assert r.status_code == 201
    loan = client.post("/loans", json={"book_id": b.json()["id"], "reader_id": r.json()["id"]})
    assert loan.status_code == 201
    assert client.get(f"/books/{b.json()['id']}").json()["available"] == 0
    assert client.post(f"/loans/{loan.json()['id']}/return").status_code == 200


def test_ошибка_правила_даёт_400(client):
    payload = {"isbn": "978-dup", "title": "Дубль", "author": "Автор"}
    client.post("/books", json=payload)
    r = client.post("/books", json=payload)
    assert r.status_code == 400 and "уже есть" in r.json()["error"]


def test_несуществующая_книга_даёт_404(client):
    assert client.get("/books/99999").status_code == 404


def test_некорректные_данные_дают_422(client):
    assert client.post("/books", json={"isbn": "x"}).status_code == 422
