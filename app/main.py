"""Веб-слой библиотечной системы: принимает запросы и отдаёт ответы.

Все правила учёта находятся в service.py, здесь только HTTP.
"""
import logging
import os
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import db, service

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("library")
pool = None


@asynccontextmanager
async def lifespan(app):
    global pool
    with db.connect() as c:          # connect() повторяет попытки, пока СУБД стартует
        db.init_schema(c, seed=os.environ.get("SEED_DATA", "1") == "1")
    pool = db.make_pool()
    log.info("Библиотечная система запущена, версия %s", app.version)
    yield
    pool.close()


app = FastAPI(title="Библиотечная система", version=os.environ.get("APP_VERSION", "1.0.0"),
              lifespan=lifespan, root_path="/api")


def get_conn():
    with pool.connection() as c:
        yield c


Conn = Depends(get_conn)


@app.middleware("http")
async def access_log(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    ms = (time.perf_counter() - start) * 1000
    level = logging.WARNING if response.status_code >= 400 else logging.INFO
    log.log(level, "%s %s -> %d (%.1f мс)", request.method, request.url.path,
            response.status_code, ms)
    return response


@app.exception_handler(service.LibraryError)
def library_error(request, exc):
    return JSONResponse(status_code=400, content={"error": str(exc)})


@app.exception_handler(service.NotFoundError)
def not_found(request, exc):
    return JSONResponse(status_code=404, content={"error": str(exc)})


class BookIn(BaseModel):
    isbn: str
    title: str
    author: str
    year: int | None = None
    copies_total: int = Field(1, ge=0, le=1000)


class CopiesIn(BaseModel):
    copies_total: int = Field(ge=0, le=1000)


class ReaderIn(BaseModel):
    ticket_number: str
    full_name: str
    email: str | None = None


class LoanIn(BaseModel):
    book_id: int
    reader_id: int
    days: int = service.DEFAULT_LOAN_DAYS


# ---------------------------------------------------------------- служебное
@app.get("/health")
def health():
    """Живость приложения (без обращения к базе)."""
    return {"status": "ok", "service": "library", "version": app.version}


@app.get("/db-health")
def db_health():
    """Доступность базы данных."""
    try:
        with pool.connection(timeout=3) as c:
            c.execute("SELECT 1")
        return {"db": "ok"}
    except Exception as e:  # noqa: BLE001 — любой сбой означает «база недоступна»
        log.error("База данных недоступна: %s", e)
        return JSONResponse(status_code=503, content={"db": "unavailable"})


# -------------------------------------------------------------------- книги
@app.get("/books")
def books(q: str | None = None, c=Conn):
    return service.list_books(c, q)


@app.post("/books", status_code=201)
def create_book(b: BookIn, c=Conn):
    return service.add_book(c, b.isbn, b.title, b.author, b.year, b.copies_total)


@app.get("/books/{book_id}")
def book(book_id: int, c=Conn):
    return service.get_book(c, book_id)


@app.put("/books/{book_id}/copies")
def update_copies(book_id: int, body: CopiesIn, c=Conn):
    return service.set_copies(c, book_id, body.copies_total)


# ----------------------------------------------------------------- читатели
@app.get("/readers")
def readers(c=Conn):
    return service.list_readers(c)


@app.post("/readers", status_code=201)
def create_reader(r: ReaderIn, c=Conn):
    return service.add_reader(c, r.ticket_number, r.full_name, r.email)


# ------------------------------------------------------------------- выдачи
@app.get("/loans")
def loans(active: bool = False, c=Conn):
    return service.list_loans(c, active)


@app.post("/loans", status_code=201)
def issue(loan: LoanIn, c=Conn):
    return service.issue_book(c, loan.book_id, loan.reader_id, loan.days)


@app.post("/loans/{loan_id}/return")
def give_back(loan_id: int, c=Conn):
    return service.return_book(c, loan_id)


@app.get("/overdue")
def overdue_list(c=Conn):
    return service.overdue(c)


@app.get("/stats")
def stats(c=Conn):
    return service.stats(c)
