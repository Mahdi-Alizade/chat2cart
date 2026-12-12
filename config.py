import os
from dotenv import load_dotenv

load_dotenv(override=True)

APP_ENV = os.getenv("APP_ENV", "development")

raw_port = os.getenv("APP_PORT", "8000")
if raw_port.isdigit():
    APP_PORT = int(raw_port)
else:
    APP_PORT = 8000

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8000").rstrip("/")

ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin1234")

raw_abandoned = os.getenv("ABANDONED_CART_MINUTES", "30")
if raw_abandoned.isdigit():
    ABANDONED_CART_MINUTES = int(raw_abandoned)
else:
    ABANDONED_CART_MINUTES = 30

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_PROXY = os.getenv("TELEGRAM_PROXY", "")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

ZARINPAL_MERCHANT_ID = os.getenv("ZARINPAL_MERCHANT_ID", "")

raw_sandbox = os.getenv("ZARINPAL_SANDBOX", "true").lower()
if raw_sandbox == "true" or raw_sandbox == "1":
    ZARINPAL_SANDBOX = True
else:
    ZARINPAL_SANDBOX = False

raw_direct = os.getenv("ZARINPAL_DIRECT", "true").lower()
if raw_direct == "true" or raw_direct == "1":
    ZARINPAL_DIRECT = True
else:
    ZARINPAL_DIRECT = False

raw_db_url = os.getenv("DATABASE_URL", "sqlite:///./chat2cart.db")
clean_db_name = raw_db_url.replace("sqlite:///./", "")
clean_db_name = clean_db_name.replace("sqlite:///", "")
if clean_db_name == "":
    clean_db_name = "chat2cart.db"

DB_FILE = clean_db_name


def get_live_admin_password():
    load_dotenv(override=True)
    pwd = os.getenv("ADMIN_PASSWORD", "admin1234")
    return pwd.strip()


def get_live_abandoned_cart_minutes():
    load_dotenv(override=True)
    raw_val = os.getenv("ABANDONED_CART_MINUTES", "30").strip()
    if raw_val.isdigit():
        num_val = int(raw_val)
        if num_val > 0:
            return num_val
    return 30


def get_live_zarinpal_merchant_id():
    load_dotenv(override=True)
    merchant = os.getenv("ZARINPAL_MERCHANT_ID", "")
    return merchant.strip()


def get_live_zarinpal_sandbox():
    load_dotenv(override=True)
    val = os.getenv("ZARINPAL_SANDBOX", "true").strip().lower()
    if val == "true" or val == "1":
        return True
    return False


def get_live_zarinpal_direct():
    load_dotenv(override=True)
    val = os.getenv("ZARINPAL_DIRECT", "true").strip().lower()
    if val == "true" or val == "1":
        return True
    return False


def get_live_openai_key():
    load_dotenv(override=True)
    current_key = os.getenv("OPENAI_API_KEY", "")
    return current_key.strip()


def get_live_openai_base_url():
    load_dotenv(override=True)
    current_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    return current_url.strip()


def get_live_openai_model():
    load_dotenv(override=True)
    current_model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    return current_model.strip()


def get_live_telegram_token():
    load_dotenv(override=True)
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    return token.strip()


def get_live_telegram_proxy():
    load_dotenv(override=True)
    proxy_url = os.getenv("TELEGRAM_PROXY", "")
    return proxy_url.strip()


def check_missing_secrets():
    missing_list = []

    live_tg = get_live_telegram_token()
    if live_tg == "" or "your_" in live_tg:
        missing_list.append("TELEGRAM_BOT_TOKEN")

    live_key = get_live_openai_key()
    if live_key == "" or "your_" in live_key:
        missing_list.append("OPENAI_API_KEY")

    live_merchant = get_live_zarinpal_merchant_id()
    if live_merchant == "":
        missing_list.append("ZARINPAL_MERCHANT_ID")

    return missing_list