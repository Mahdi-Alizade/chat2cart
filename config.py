import os
from dotenv import load_dotenv

# بارگذاری متغیرها از فایل .env
load_dotenv()

APP_ENV = os.getenv("APP_ENV", "development")

raw_port = os.getenv("APP_PORT", "8000")
if raw_port.isdigit():
    APP_PORT = int(raw_port)
else:
    APP_PORT = 8000

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
ZARINPAL_MERCHANT_ID = os.getenv("ZARINPAL_MERCHANT_ID", "")

raw_db_url = os.getenv("DATABASE_URL", "sqlite:///./chat2cart.db")
clean_db_name = raw_db_url.replace("sqlite:///./", "")
clean_db_name = clean_db_name.replace("sqlite:///", "")
if clean_db_name == "":
    clean_db_name = "chat2cart.db"

DB_FILE = clean_db_name


def check_missing_secrets():
    missing_list = []

    if TELEGRAM_BOT_TOKEN == "" or "your_" in TELEGRAM_BOT_TOKEN:
        missing_list.append("TELEGRAM_BOT_TOKEN")

    if OPENAI_API_KEY == "" or "your_" in OPENAI_API_KEY:
        missing_list.append("OPENAI_API_KEY")

    if ZARINPAL_MERCHANT_ID == "" or "your_" in ZARINPAL_MERCHANT_ID:
        missing_list.append("ZARINPAL_MERCHANT_ID")

    return missing_list