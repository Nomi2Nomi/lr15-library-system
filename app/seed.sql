-- Демонстрационные данные (добавляются, только если каталог пуст)
INSERT INTO books (isbn, title, author, year, copies_total)
SELECT * FROM (VALUES
    ('978-5-4461-1033-3', 'Чистый код', 'Роберт Мартин', 2019, 3),
    ('978-5-9775-6680-4', 'Docker на практике', 'Иан Милл', 2020, 2),
    ('978-5-4461-0946-7', 'Проект «Феникс»', 'Джин Ким', 2018, 2),
    ('978-5-97060-618-3', 'PostgreSQL. Основы языка SQL', 'Евгений Моргунов', 2018, 1),
    ('978-5-4461-1566-6', 'Site Reliability Engineering', 'Бетси Бейер', 2021, 1)
) AS v(isbn, title, author, year, copies_total)
WHERE NOT EXISTS (SELECT 1 FROM books);

INSERT INTO readers (ticket_number, full_name, email)
SELECT * FROM (VALUES
    ('Б-0001', 'Иванов Иван', 'ivanov@univ.kz'),
    ('Б-0002', 'Сидорова Анна', 'sidorova@univ.kz'),
    ('Б-0003', 'Ахметова Дана', 'akhmetova@univ.kz')
) AS v(ticket_number, full_name, email)
WHERE NOT EXISTS (SELECT 1 FROM readers);
