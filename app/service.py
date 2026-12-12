"""
Правила библиотечного учёта. Веб-слой (main.py) только вызывает эти функции.

Правила:
  1. ISBN книги и номер читательского билета уникальны.
  2. Книгу можно выдать, только если есть свободный экземпляр.
  3. У читателя одновременно не более MAX_ACTIVE_LOANS книг.
  4. Один читатель не может держать два экземпляра одной книги.
  5. Читатель с просроченной книгой не получает новые книги.
  6. Срок выдачи — от 1 до 60 дней, по умолчанию 14.
  7. Нельзя вернуть уже возвращённую книгу.
  8. Нельзя уменьшить число экземпляров ниже числа выданных.
"""
from datetime import date, timedelta

import psycopg

MAX_ACTIVE_LOANS = 3
DEFAULT_LOAN_DAYS = 0   # ошибка: срок выдачи по умолчанию вне допустимого диапазона
MAX_LOAN_DAYS = 60


class LibraryError(Exception):
    """Нарушено правило учёта (HTTP 400)."""


class NotFoundError(Exception):
    """Объект не найден (HTTP 404)."""


# ------------------------------------------------------------------ книги
BOOK_SELECT = """
SELECT b.*, b.copies_total - COUNT(l.id) FILTER (WHERE l.returned_at IS NULL) AS available
FROM books b LEFT JOIN loans l ON l.book_id = b.id
"""


def add_book(conn, isbn, title, author, year=None, copies_total=1):
    isbn, title, author = (isbn or "").strip(), (title or "").strip(), (author or "").strip()
    if not isbn:
        raise LibraryError("ISBN обязателен")
    if not title or not author:
        raise LibraryError("Название и автор обязательны")
    if copies_total < 0:
        raise LibraryError("Число экземпляров не может быть отрицательным")
    try:
        row = conn.execute(
            "INSERT INTO books (isbn, title, author, year, copies_total) "
            "VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (isbn, title, author, year, copies_total)).fetchone()
    except psycopg.errors.UniqueViolation:
        raise LibraryError(f"Книга с ISBN {isbn} уже есть в каталоге") from None
    except psycopg.errors.CheckViolation:
        raise LibraryError("Недопустимый год издания") from None
    return get_book(conn, row["id"])


def get_book(conn, book_id):
    row = conn.execute(BOOK_SELECT + " WHERE b.id = %s GROUP BY b.id", (book_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"Книга {book_id} не найдена")
    return row


def list_books(conn, query=None):
    if query:
        like = f"%{query}%"
        return conn.execute(BOOK_SELECT + " WHERE b.title ILIKE %s OR b.author ILIKE %s "
                            "GROUP BY b.id ORDER BY b.title", (like, like)).fetchall()
    return conn.execute(BOOK_SELECT + " GROUP BY b.id ORDER BY b.title").fetchall()


def set_copies(conn, book_id, copies_total):
    book = get_book(conn, book_id)
    on_loan = book["copies_total"] - book["available"]
    if copies_total < on_loan:
        raise LibraryError(f"Нельзя оставить {copies_total} экз.: {on_loan} сейчас на руках")
    conn.execute("UPDATE books SET copies_total = %s WHERE id = %s", (copies_total, book_id))
    return get_book(conn, book_id)


# ---------------------------------------------------------------- читатели
def add_reader(conn, ticket_number, full_name, email=None):
    ticket_number, full_name = (ticket_number or "").strip(), (full_name or "").strip()
    if not ticket_number or not full_name:
        raise LibraryError("Номер билета и ФИО обязательны")
    try:
        row = conn.execute(
            "INSERT INTO readers (ticket_number, full_name, email) VALUES (%s, %s, %s) "
            "RETURNING *", (ticket_number, full_name, email)).fetchone()
    except psycopg.errors.UniqueViolation:
        raise LibraryError(f"Читательский билет {ticket_number} уже выдан") from None
    return row


def get_reader(conn, reader_id):
    row = conn.execute("SELECT * FROM readers WHERE id = %s", (reader_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"Читатель {reader_id} не найден")
    return row


def list_readers(conn):
    return conn.execute(
        "SELECT r.*, COUNT(l.id) FILTER (WHERE l.returned_at IS NULL) AS active_loans "
        "FROM readers r LEFT JOIN loans l ON l.reader_id = r.id "
        "GROUP BY r.id ORDER BY r.full_name").fetchall()


# ------------------------------------------------------------------ выдачи
def issue_book(conn, book_id, reader_id, days=DEFAULT_LOAN_DAYS, today=None):
    today = today or date.today()
    if not 1 <= days <= MAX_LOAN_DAYS:
        raise LibraryError(f"Срок выдачи должен быть от 1 до {MAX_LOAN_DAYS} дней")
    with conn.transaction():
        # Блокировка строки книги: две одновременные выдачи последнего экземпляра
        # выполнятся по очереди, и вторая увидит, что свободных экземпляров нет
        conn.execute("SELECT id FROM books WHERE id = %s FOR UPDATE", (book_id,))
        book = get_book(conn, book_id)
        get_reader(conn, reader_id)
        if book["available"] <= 0:
            raise LibraryError(f"Нет свободных экземпляров книги «{book['title']}»")
        active = conn.execute(
            "SELECT book_id, due_date FROM loans WHERE reader_id = %s AND returned_at IS NULL",
            (reader_id,)).fetchall()
        if any(a["due_date"] < today for a in active):
            raise LibraryError("У читателя есть просроченная книга — сначала нужно её вернуть")
        if len(active) >= MAX_ACTIVE_LOANS:
            raise LibraryError(f"У читателя уже {MAX_ACTIVE_LOANS} книги — это максимум")
        if any(a["book_id"] == book_id for a in active):
            raise LibraryError("Этот читатель уже взял экземпляр этой книги")
        return conn.execute(
            "INSERT INTO loans (book_id, reader_id, issued_at, due_date) "
            "VALUES (%s, %s, %s, %s) RETURNING *",
            (book_id, reader_id, today, today + timedelta(days=days))).fetchone()


def return_book(conn, loan_id, today=None):
    today = today or date.today()
    loan = conn.execute("SELECT * FROM loans WHERE id = %s", (loan_id,)).fetchone()
    if loan is None:
        raise NotFoundError(f"Выдача {loan_id} не найдена")
    if loan["returned_at"] is not None:
        raise LibraryError("Книга по этой выдаче уже возвращена")
    return conn.execute("UPDATE loans SET returned_at = %s WHERE id = %s RETURNING *",
                        (max(today, loan["issued_at"]), loan_id)).fetchone()


def list_loans(conn, active_only=False):
    where = "WHERE l.returned_at IS NULL" if active_only else ""
    return conn.execute(
        "SELECT l.*, b.title, r.full_name, r.ticket_number, "
        "(l.returned_at IS NULL AND l.due_date < CURRENT_DATE) AS overdue "
        "FROM loans l JOIN books b ON b.id = l.book_id JOIN readers r ON r.id = l.reader_id "
        f"{where} ORDER BY l.id DESC").fetchall()


def overdue(conn, today=None):
    today = today or date.today()
    return conn.execute(
        "SELECT l.id, b.title, r.full_name, l.due_date, %s - l.due_date AS days_overdue "
        "FROM loans l JOIN books b ON b.id = l.book_id JOIN readers r ON r.id = l.reader_id "
        "WHERE l.returned_at IS NULL AND l.due_date < %s ORDER BY l.due_date",
        (today, today)).fetchall()


def stats(conn):
    return conn.execute(
        "SELECT (SELECT COUNT(*) FROM books) AS titles, "
        "(SELECT COALESCE(SUM(copies_total), 0) FROM books) AS copies, "
        "(SELECT COUNT(*) FROM readers) AS readers, "
        "(SELECT COUNT(*) FROM loans WHERE returned_at IS NULL) AS on_loan, "
        "(SELECT COUNT(*) FROM loans WHERE returned_at IS NULL AND due_date < CURRENT_DATE) "
        "AS overdue").fetchone()
