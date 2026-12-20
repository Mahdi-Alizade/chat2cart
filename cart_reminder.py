import os
import time
import logging
import datetime
import threading
from urllib.parse import quote

import config
import database
import telegram_bot


def _get_int_env(name: str, default: int, min_val: int = 1) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return max(min_val, int(raw.strip()))
    except ValueError:
        return default


logger = logging.getLogger("chat2cart.reminders")
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(
        logging.Formatter("[%(asctime)s] [%(levelname)s] %(name)s: %(message)s")
    )
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False

_REMINDER_LOCK = threading.Lock()
_FAILED_ATTEMPTS = {}

MAX_SEND_RETRIES = _get_int_env("REMINDER_MAX_RETRIES", 3, min_val=1)
RETRY_COOLDOWN_SECONDS = _get_int_env("REMINDER_RETRY_COOLDOWN_SECONDS", 900, min_val=60)
DEFAULT_MAX_AGE_HOURS = _get_int_env("REMINDER_MAX_AGE_HOURS", 72, min_val=1)


def _utc_now_naive() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def _parse_utc_naive(iso_str: str):
    if not iso_str:
        return None
    try:
        dt = datetime.datetime.fromisoformat(str(iso_str))
        if dt.tzinfo is not None:
            dt = dt.astimezone(datetime.timezone.utc).replace(tzinfo=None)
        return dt
    except ValueError:
        return None


def _get_public_base_url() -> str:
    raw = (
        os.getenv("PUBLIC_BASE_URL")
        or os.getenv("BASE_URL")
        or getattr(config, "BASE_URL", "")
        or "http://127.0.0.1:8000"
    )
    return str(raw).strip().rstrip("/")


def _build_payment_url(store: dict, order: dict) -> str:
    authority = str(order.get("authority") or "").strip()
    if not authority:
        return ""
    encoded_auth = quote(authority, safe="")
    if bool(store.get("zarinpal_sandbox", 1)):
        return f"{_get_public_base_url()}/pay/sandbox/{encoded_auth}"
    # در صورت تفاوت آدرس درگاه اصلی در zarinpal.py، این خط را هماهنگ کنید
    return f"https://payment.zarinpal.com/pg/StartPay/{encoded_auth}"


def _build_reminder_message(store: dict, order: dict) -> str:
    store_name = str(store.get("store_name") or "فروشگاه").strip()
    items = order.get("items") or []
    lines = []

    if items:
        for idx, it in enumerate(items, start=1):
            meta = []
            if it.get("selected_color"):
                meta.append(f"رنگ: {it['selected_color']}")
            if it.get("selected_size"):
                meta.append(f"سایز: {it['selected_size']}")
            meta_str = f" ({' | '.join(meta)})" if meta else ""
            lines.append(f"{idx}. {it['product_name']}{meta_str} × {it['quantity']} عدد")
    else:
        product = database.get_product_by_id(order["product_id"], store_id=store["id"])
        prod_name = product["name"] if product else f"محصول #{order['product_id']}"
        lines.append(f"1. {prod_name} × {order.get('quantity', 1)} عدد")

    items_block = "\n".join(lines)
    total_amount = int(order.get("total_amount") or 0)
    pay_url = _build_payment_url(store, order)

    parts = [
        f"سلام! سفارش #{order['id']} شما در «{store_name}» هنوز تکمیل نشده است.",
        "",
        "اقلام سبد خرید شما:",
        items_block,
        "",
        f"مبلغ قابل پرداخت: {total_amount:,} تومان",
    ]
    if pay_url:
        parts.extend(["", "برای تکمیل پرداخت روی لینک زیر کلیک کنید:", pay_url])
    else:
        parts.extend(["", "برای تکمیل سفارش می‌توانید دوباره به همین گفتگو برگردید."])

    return "\n".join(parts)


def _prune_failed_attempts():
    if len(_FAILED_ATTEMPTS) <= 2000:
        return
    ordered = sorted(_FAILED_ATTEMPTS.items(), key=lambda kv: kv[1][1])
    for order_id, _ in ordered[: len(_FAILED_ATTEMPTS) - 1000]:
        _FAILED_ATTEMPTS.pop(order_id, None)


def check_and_send_abandoned_reminders(
    target_store_id=None,
    max_age_hours=None,
    wait_for_lock: bool = False,
    lock_timeout: float = 15.0,
    should_stop=None,
    ignore_backoff: bool = False,
) -> int:
    if wait_for_lock:
        acquired = _REMINDER_LOCK.acquire(timeout=lock_timeout)
        if not acquired:
            raise RuntimeError(
                "بررسی یادآوری سبد خرید هم‌اکنون در حال اجرا است. چند ثانیه دیگر دوباره تلاش کنید."
            )
    else:
        acquired = _REMINDER_LOCK.acquire(blocking=False)
        if not acquired:
            logger.info("Skipping reminder cycle because another cycle is already running.")
            return 0

    sent_count = 0
    try:
        effective_max_age = (
            DEFAULT_MAX_AGE_HOURS if max_age_hours is None else max(1, int(max_age_hours))
        )
        age_cutoff = _utc_now_naive() - datetime.timedelta(hours=effective_max_age)

        if target_store_id is not None:
            st = database.get_store_by_id(target_store_id)
            stores = [st] if (st is not None and st.get("is_active")) else []
        else:
            stores = database.get_all_active_stores()

        for store in stores:
            if should_stop and should_stop():
                break

            bot_token = str(store.get("telegram_bot_token") or "").strip()
            if not bot_token or "your_" in bot_token.lower():
                continue

            minutes_threshold = max(5, int(store.get("abandoned_cart_minutes") or 30))

            try:
                pending_orders = database.get_abandoned_pending_orders(
                    store_id=store["id"],
                    minutes_threshold=minutes_threshold,
                )
            except Exception as exc:
                logger.exception(
                    "Failed to query abandoned orders for store %s: %s",
                    store.get("id"),
                    exc,
                )
                continue

            for order in pending_orders:
                if should_stop and should_stop():
                    break

                order_id = order["id"]
                customer_id = str(order.get("customer_id") or "")
                if not customer_id.startswith("tg_"):
                    continue

                created_dt = _parse_utc_naive(order.get("created_at", ""))
                if created_dt is not None and created_dt < age_cutoff:
                    continue

                if not ignore_backoff and order_id in _FAILED_ATTEMPTS:
                    attempts, last_ts = _FAILED_ATTEMPTS[order_id]
                    if attempts >= MAX_SEND_RETRIES:
                        continue
                    if (time.monotonic() - last_ts) < RETRY_COOLDOWN_SECONDS:
                        continue

                # بازخوانی لحظه‌ای وضعیت برای جلوگیری از ارسال بعد از پرداخت هم‌زمان
                fresh_order = database.get_order_by_id(order_id)
                if (
                    fresh_order is None
                    or fresh_order.get("status") != "pending"
                    or int(fresh_order.get("reminder_sent") or 0) != 0
                ):
                    _FAILED_ATTEMPTS.pop(order_id, None)
                    continue

                raw_chat_id = customer_id.replace("tg_", "", 1)
                message = _build_reminder_message(store, fresh_order)

                try:
                    sent = bool(
                        telegram_bot.send_telegram_message(
                            raw_chat_id,
                            message,
                            bot_token=bot_token,
                        )
                    )
                except Exception as exc:
                    logger.warning(
                        "Telegram send error for order #%s (store %s): %s",
                        order_id,
                        store.get("id"),
                        exc,
                    )
                    sent = False

                if sent:
                    database.mark_order_reminder_sent(order_id)
                    _FAILED_ATTEMPTS.pop(order_id, None)
                    sent_count += 1
                    time.sleep(0.05)
                else:
                    prev_attempts = _FAILED_ATTEMPTS.get(order_id, (0, 0.0))[0]
                    new_attempts = prev_attempts + 1
                    _FAILED_ATTEMPTS[order_id] = (new_attempts, time.monotonic())
                    logger.warning(
                        "Failed to send reminder for order #%s (attempt %s/%s).",
                        order_id,
                        new_attempts,
                        MAX_SEND_RETRIES,
                    )

        _prune_failed_attempts()
        return sent_count
    finally:
        _REMINDER_LOCK.release()


if __name__ == "__main__":
    database.init_db()
    total = check_and_send_abandoned_reminders()
    print(f"Sent {total} abandoned cart reminder(s).")