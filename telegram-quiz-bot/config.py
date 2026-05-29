import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
TESTS_DIR = DATA_DIR
DB_PATH = DATA_DIR / "quiz_bot.db"
SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"

load_dotenv(BASE_DIR / ".env")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

SUPERADMIN_CHAT_IDS = [
    item.strip()
    for item in os.getenv("SUPERADMIN_CHAT_IDS", "").split(",")
    if item.strip()
]

GIPHY_API_KEY = os.getenv("GIPHY_API_KEY", "")
GIPHY_MAX_PER_USER_HOUR = int(os.getenv("GIPHY_MAX_PER_USER_HOUR", "5"))
GIPHY_MAX_GLOBAL_HOUR = int(os.getenv("GIPHY_MAX_GLOBAL_HOUR", "50"))
GIPHY_SEND_ON = os.getenv("GIPHY_SEND_ON", "finish,sometimes")

TIMEZONE = os.getenv("TIMEZONE", "Europe/Kyiv")
MIN_QUESTIONS = 20  # рекомендований мінімум (лабораторна)
MIN_WIZARD_SAVE_QUESTIONS = 1  # мінімум для збереження через майстер
