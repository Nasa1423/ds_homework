-- Применять только к выделенной новой базе: эта схема сама базу не выбирает.
-- Изоляцию обеспечивает запускатель с отдельным каталогом и проверкой маркера.
CREATE TABLE IF NOT EXISTS processing_guard (id integer PRIMARY KEY);
INSERT INTO processing_guard VALUES (1) ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS processed_numbers (number bigint PRIMARY KEY);
CREATE TABLE IF NOT EXISTS request_history (number bigint NOT NULL, outcome text NOT NULL);
