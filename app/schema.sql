-- Библиотечная система: каталог книг, читатели, выдачи
CREATE TABLE IF NOT EXISTS books (
    id           SERIAL PRIMARY KEY,
    isbn         VARCHAR(20)  NOT NULL UNIQUE,
    title        VARCHAR(255) NOT NULL,
    author       VARCHAR(255) NOT NULL,
    year         SMALLINT CHECK (year BETWEEN 1450 AND 2100),
    copies_total SMALLINT NOT NULL DEFAULT 1 CHECK (copies_total >= 0)
);

CREATE TABLE IF NOT EXISTS readers (
    id            SERIAL PRIMARY KEY,
    ticket_number VARCHAR(20)  NOT NULL UNIQUE,
    full_name     VARCHAR(150) NOT NULL,
    email         VARCHAR(150)
);

CREATE TABLE IF NOT EXISTS loans (
    id          SERIAL PRIMARY KEY,
    book_id     INTEGER NOT NULL REFERENCES books(id),
    reader_id   INTEGER NOT NULL REFERENCES readers(id),
    issued_at   DATE NOT NULL DEFAULT CURRENT_DATE,
    due_date    DATE NOT NULL,
    returned_at DATE,
    CHECK (due_date >= issued_at)
);

CREATE INDEX IF NOT EXISTS loans_active_idx ON loans (book_id) WHERE returned_at IS NULL;
