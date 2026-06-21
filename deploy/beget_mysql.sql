-- Выполните в phpMyAdmin на Beget, если базу создаёте вручную.
-- Обычно проще создать через панель «MySQL» с теми же именами.

CREATE DATABASE IF NOT EXISTS vladokio_woody
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

-- На Beget пользователя и права лучше создать через панель:
--   имя БД:  vladokio_woody
--   пользователь: vladokio_woody
--   пароль: Woody12345
