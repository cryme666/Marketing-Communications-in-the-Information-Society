#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
  echo "Створюю віртуальне середовище..."
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi

if [ ! -f ".env" ]; then
  echo "Файл .env не знайдено. Скопіюйте .env.example і додайте TELEGRAM_BOT_TOKEN."
  exit 1
fi

echo "Запуск бота..."
.venv/bin/python main.py
