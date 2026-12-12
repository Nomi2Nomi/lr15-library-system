"""Проверка правил библиотечного учёта (service.py). Один тест — одно правило."""
from datetime import date, timedelta

import pytest

from app import service

TODAY = date(2026, 12, 1)


# ------------------------------------------------------------------ каталог
def test_новая_книга_доступна_целиком(connection):
    b = service.add_book(connection, "978-1", "Docker на практике", "И. Милл", 2020, 3)
    assert b["copies_total"] == 3 and b["available"] == 3


def test_isbn_уникален(connection, book):
    with pytest.raises(service.LibraryError, match="уже есть в каталоге"):
        service.add_book(connection, book["isbn"], "Другая книга", "Автор")


def test_пустой_isbn_отклоняется(connection):
    with pytest.raises(service.LibraryError, match="ISBN обязателен"):
        service.add_book(connection, "   ", "Книга", "Автор")


def test_недопустимый_год_отклоняется(connection):
    with pytest.raises(service.LibraryError, match="год"):
        service.add_book(connection, "978-2", "Книга", "Автор", year=3000)


def test_поиск_по_автору_без_учёта_регистра(connection, book):
    service.add_book(connection, "978-3", "SRE", "Б. Бейер")
    found = service.list_books(connection, "мартин")
    assert [b["isbn"] for b in found] == [book["isbn"]]


# ---------------------------------------------------------------- читатели
def test_номер_билета_уникален(connection, reader):
    with pytest.raises(service.LibraryError, match="уже выдан"):
        service.add_reader(connection, "Б-0001", "Петров Пётр")


def test_неизвестный_читатель(connection, book):
    with pytest.raises(service.NotFoundError):
        service.issue_book(connection, book["id"], 999, today=TODAY)


# ------------------------------------------------------------------ выдача
def test_выдача_уменьшает_число_свободных(connection, book, reader):
    loan = service.issue_book(connection, book["id"], reader["id"], today=TODAY)
    assert loan["due_date"] == TODAY + timedelta(days=service.DEFAULT_LOAN_DAYS)
    assert service.get_book(connection, book["id"])["available"] == 1


def test_нельзя_выдать_при_отсутствии_экземпляров(connection, reader):
    b = service.add_book(connection, "978-4", "Редкая книга", "Автор", copies_total=1)
    other = service.add_reader(connection, "Б-0002", "Сидорова Анна")
    service.issue_book(connection, b["id"], other["id"], today=TODAY)
    with pytest.raises(service.LibraryError, match="Нет свободных экземпляров"):
        service.issue_book(connection, b["id"], reader["id"], today=TODAY)


def test_не_больше_трёх_книг_на_руках(connection, reader):
    for i in range(service.MAX_ACTIVE_LOANS):
        b = service.add_book(connection, f"978-5{i}", f"Книга {i}", "Автор")
        service.issue_book(connection, b["id"], reader["id"], today=TODAY)
    extra = service.add_book(connection, "978-59", "Ещё одна", "Автор")
    with pytest.raises(service.LibraryError, match="максимум"):
        service.issue_book(connection, extra["id"], reader["id"], today=TODAY)


def test_нельзя_взять_второй_экземпляр_той_же_книги(connection, book, reader):
    service.issue_book(connection, book["id"], reader["id"], today=TODAY)
    with pytest.raises(service.LibraryError, match="уже взял"):
        service.issue_book(connection, book["id"], reader["id"], today=TODAY)


def test_должник_не_получает_новые_книги(connection, book, reader):
    service.issue_book(connection, book["id"], reader["id"], days=7, today=TODAY)
    other = service.add_book(connection, "978-6", "Другая", "Автор")
    later = TODAY + timedelta(days=10)
    with pytest.raises(service.LibraryError, match="просроченная"):
        service.issue_book(connection, other["id"], reader["id"], today=later)


@pytest.mark.parametrize("days", [0, 61])
def test_срок_выдачи_ограничен(connection, book, reader, days):
    with pytest.raises(service.LibraryError, match="Срок выдачи"):
        service.issue_book(connection, book["id"], reader["id"], days=days, today=TODAY)


# ----------------------------------------------------------------- возврат
def test_возврат_освобождает_экземпляр(connection, book, reader):
    loan = service.issue_book(connection, book["id"], reader["id"], today=TODAY)
    service.return_book(connection, loan["id"], today=TODAY + timedelta(days=3))
    assert service.get_book(connection, book["id"])["available"] == 2


def test_повторный_возврат_запрещён(connection, book, reader):
    loan = service.issue_book(connection, book["id"], reader["id"], today=TODAY)
    service.return_book(connection, loan["id"], today=TODAY)
    with pytest.raises(service.LibraryError, match="уже возвращена"):
        service.return_book(connection, loan["id"], today=TODAY)


def test_просрочки_видны_в_отчёте(connection, book, reader):
    service.issue_book(connection, book["id"], reader["id"], days=5, today=TODAY)
    report = service.overdue(connection, today=TODAY + timedelta(days=8))
    assert len(report) == 1 and report[0]["days_overdue"] == 3


def test_нельзя_списать_выданные_экземпляры(connection, book, reader):
    service.issue_book(connection, book["id"], reader["id"], today=TODAY)
    with pytest.raises(service.LibraryError, match="на руках"):
        service.set_copies(connection, book["id"], 0)
    assert service.set_copies(connection, book["id"], 1)["available"] == 0
