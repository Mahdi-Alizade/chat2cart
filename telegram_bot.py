import os
import time
import json
import signal
import logging
import threading
import requests

import config
import database
import sales_agent
import cart_reminder


def _get_bool_env(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _get_int_env(name: str, default: int, min_val: int = 1) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return max(min_val, int(raw.strip()))
    except ValueError:
        return default


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_REAL_DIR = os.path.realpath(os.path.join(BASE_DIR, "frontend"))

BOT_RUN_REMINDERS = _get_bool_env("BOT_RUN_REMINDERS", False)
BOT_REMINDER_INTERVAL_SECONDS = _get_int_env("BOT_REMINDER_INTERVAL_SECONDS", 300, min_val=30)
BOT_POLL_TIMEOUT_SECONDS = _get_int_env("BOT_POLL_TIMEOUT_SECONDS", 10, min_val=1)
BOT_STORE_REFRESH_SECONDS = _get_int_env("BOT_STORE_REFRESH_SECONDS", 10, min_val=3)
BOT_ALLOW_GLOBAL_TOKEN_FALLBACK = _get_bool_env("BOT_ALLOW_GLOBAL_TOKEN_FALLBACK", True)
TELEGRAM_MAX_MESSAGE_LEN = 4000

logger = logging.getLogger("chat2cart.telegram")
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(
        logging.Formatter("[%(asctime)s] [%(levelname)s] %(name)s: %(message)s")
    )
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def _mask_token(text, token: str) -> str:
    msg = str(text or "")
    tok = str(token or "").strip()
    if tok:
        msg = msg.replace(tok, "***")
    return msg


def _is_valid_bot_token(token: str) -> bool:
    tok = str(token or "").strip()
    if not tok or "your_" in tok.lower() or len(tok) < 15:
        return False
    return True


def _get_public_base_url() -> str:
    raw = (
        os.getenv("PUBLIC_BASE_URL")
        or os.getenv("BASE_URL")
        or getattr(config, "BASE_URL", "")
        or "http://127.0.0.1:8000"
    )
    return str(raw).strip().rstrip("/")


def _split_telegram_text(text: str, max_len: int = TELEGRAM_MAX_MESSAGE_LEN):
    full = str(text or "")
    if len(full) <= max_len:
        return [full]

    chunks = []
    remaining = full
    while len(remaining) > max_len:
        split_at = remaining.rfind("\n", 0, max_len)
        if split_at <= 0:
            split_at = max_len
        part = remaining[:split_at].rstrip("\n")
        if part:
            chunks.append(part)
        remaining = remaining[split_at:].lstrip("\n")

    if remaining:
        chunks.append(remaining)
    return chunks


def _resolve_local_static_path(clean_image: str):
    path_only = clean_image.split("?", 1)[0].split("#", 1)[0]
    if not path_only.startswith("/static/"):
        return None
    rel_path = path_only[len("/static/"):].lstrip("/\\")
    if not rel_path:
        return None

    candidate = os.path.realpath(os.path.join(FRONTEND_REAL_DIR, rel_path))
    try:
        if os.path.commonpath([FRONTEND_REAL_DIR, candidate]) != FRONTEND_REAL_DIR:
            return None
    except ValueError:
        return None

    if os.path.isfile(candidate):
        return candidate
    return None


def resolve_bot_token(bot_token=None):
    token = str(bot_token or "").strip()
    if token == "" and BOT_ALLOW_GLOBAL_TOKEN_FALLBACK:
        token = str(config.get_live_telegram_token() or "").strip()
    return token


def send_telegram_message(chat_id, text, reply_markup=None, bot_token=None):
    token = resolve_bot_token(bot_token)
    if not token or "your_" in token.lower():
        return False

    clean_text = str(text or "")
    if not clean_text.strip():
        return False

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    chunks = _split_telegram_text(clean_text, TELEGRAM_MAX_MESSAGE_LEN)
    all_ok = True

    for idx, chunk in enumerate(chunks):
        payload = {
            "chat_id": chat_id,
            "text": chunk
        }
        if reply_markup is not None and idx == len(chunks) - 1:
            payload["reply_markup"] = reply_markup

        try:
            response = requests.post(url, json=payload, timeout=15)
            data = response.json()
            if not data.get("ok"):
                logger.warning(
                    "sendMessage rejected for chat %s (code=%s): %s",
                    chat_id,
                    data.get("error_code"),
                    _mask_token(data.get("description", ""), token),
                )
                all_ok = False
        except Exception as exc:
            logger.warning(
                "sendMessage failed for chat %s: %s",
                chat_id,
                _mask_token(exc, token),
            )
            all_ok = False

    return all_ok


def send_seller_order_alert(store, order, event_type="paid"):
    if store is None or order is None:
        return False

    bot_token = resolve_bot_token(store.get("telegram_bot_token") or "")
    seller_chat_id = str(store.get("owner_telegram_chat_id") or "").strip()
    if not bot_token or "your_" in bot_token.lower() or not seller_chat_id:
        return False

    channel_label = "ربات تلگرام" if str(order.get("customer_id") or "").startswith("tg_") else "وب‌سایت فروشگاه"

    if event_type == "paid":
        header_line = f"سفارش جدید پرداخت شد! (شماره سفارش: #{order['id']})"
        status_line = f"وضعیت مالی: پرداخت موفق (کد پیگیری بانکی: {order.get('ref_id') or '-'})"
    else:
        header_line = f"سفارش جدید ثبت شد - در انتظار پرداخت (شماره سفارش: #{order['id']})"
        status_line = "وضعیت مالی: در انتظار تکمیل پرداخت در درگاه"

    items = order.get("items") or database.get_order_items(order["id"])
    item_lines = []
    if len(items) > 0:
        for idx, it in enumerate(items, start=1):
            c_lbl = it.get("selected_color") or "-"
            s_lbl = it.get("selected_size") or "-"
            item_lines.append(
                f"{idx}. {it['product_name']} | رنگ: {c_lbl} | سایز: {s_lbl} | تعداد: {it['quantity']} عدد ({int(it['line_total']):,} تومان)"
            )
    else:
        product = database.get_product_by_id(order["product_id"], store_id=store["id"])
        prod_name = product["name"] if product is not None else "محصول"
        color_label = str(order.get("selected_color") or "").strip() or "-"
        size_label = str(order.get("selected_size") or "").strip() or "-"
        item_lines.append(
            f"1. {prod_name} | رنگ: {color_label} | سایز: {size_label} | تعداد: {order.get('quantity', 1)} عدد"
        )

    items_block = "\n".join(item_lines)
    shipping_cost = int(order.get("shipping_cost") or 0)
    shipping_line = f"{shipping_cost:,} تومان" if shipping_cost > 0 else "رایگان"
    discount_amount = int(order.get("discount_amount") or 0)
    discount_line = ""
    if order.get("discount_code") and discount_amount > 0:
        discount_line = f"\nکد تخفیف ({order['discount_code']}): {discount_amount:,}- تومان"

    alert_text = (
        f"{header_line}\n"
        f"فروشگاه: {store['store_name']} | کانال: {channel_label}\n"
        f"{status_line}\n\n"
        f"اقلام سفارش ({len(item_lines)} ردیف):\n"
        f"{items_block}\n\n"
        f"هزینه ارسال: {shipping_line}{discount_line}\n"
        f"مبلغ کل: {int(order.get('total_amount') or 0):,} تومان\n\n"
        f"مشخصات گیرنده:\n"
        f"نام: {order.get('recipient_name') or '-'}\n"
        f"موبایل: {order.get('phone_number') or '-'}\n"
        f"مقصد: استان {order.get('province') or '-'} - شهر {order.get('city') or '-'}\n"
        f"آدرس: {order.get('shipping_address') or '-'}\n"
        f"کد پستی: {order.get('postal_code') or '-'}"
    )

    return send_telegram_message(seller_chat_id, alert_text, bot_token=bot_token)


def _send_photo_request(chat_id, clean_image: str, caption: str, reply_markup, token: str) -> bool:
    url = f"https://api.telegram.org/bot{token}/sendPhoto"

    local_file_path = _resolve_local_static_path(clean_image)
    if local_file_path:
        form_data = {
            "chat_id": str(chat_id),
            "caption": caption
        }
        if reply_markup is not None:
            form_data["reply_markup"] = json.dumps(reply_markup, ensure_ascii=False)
        try:
            with open(local_file_path, "rb") as photo_file:
                files = {"photo": (os.path.basename(local_file_path), photo_file)}
                response = requests.post(url, data=form_data, files=files, timeout=25)
            data = response.json()
            if data.get("ok"):
                return True
            logger.warning(
                "sendPhoto (upload) rejected for chat %s (code=%s): %s",
                chat_id,
                data.get("error_code"),
                _mask_token(data.get("description", ""), token),
            )
        except Exception as exc:
            logger.warning(
                "sendPhoto (upload) failed for chat %s: %s",
                chat_id,
                _mask_token(exc, token),
            )

    full_photo_url = clean_image
    if clean_image.startswith("/"):
        full_photo_url = f"{_get_public_base_url()}{clean_image}"

    payload = {
        "chat_id": chat_id,
        "photo": full_photo_url,
        "caption": caption
    }
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup

    try:
        response = requests.post(url, json=payload, timeout=20)
        data = response.json()
        if data.get("ok"):
            return True
        logger.warning(
            "sendPhoto (url) rejected for chat %s (code=%s): %s",
            chat_id,
            data.get("error_code"),
            _mask_token(data.get("description", ""), token),
        )
    except Exception as exc:
        logger.warning(
            "sendPhoto (url) failed for chat %s: %s",
            chat_id,
            _mask_token(exc, token),
        )

    return False


def send_telegram_photo(chat_id, image_url, caption="", reply_markup=None, bot_token=None):
    token = resolve_bot_token(bot_token)
    if not token or "your_" in token.lower():
        return False

    clean_image = str(image_url or "").strip()
    full_caption = str(caption or "")
    if not clean_image:
        return send_telegram_message(chat_id, full_caption, reply_markup=reply_markup, bot_token=token)

    if len(full_caption) > 1020:
        _send_photo_request(chat_id, clean_image, "", None, token)
        return send_telegram_message(chat_id, full_caption, reply_markup=reply_markup, bot_token=token)

    if _send_photo_request(chat_id, clean_image, full_caption, reply_markup, token):
        return True

    return send_telegram_message(chat_id, full_caption, reply_markup=reply_markup, bot_token=token)


def answer_callback_query(callback_query_id, text="", bot_token=None):
    token = resolve_bot_token(bot_token)
    if not token or "your_" in token.lower():
        return

    url = f"https://api.telegram.org/bot{token}/answerCallbackQuery"
    payload = {"callback_query_id": callback_query_id}
    if text:
        payload["text"] = text
    try:
        requests.post(url, json=payload, timeout=10)
    except Exception as exc:
        logger.warning("answerCallbackQuery failed: %s", _mask_token(exc, token))


def build_products_keyboard(store_id=1, cart_count=0):
    products = database.get_all_products(store_id=store_id)
    rows = []
    for p in products:
        if p["stock"] > 0:
            btn_label = f"{p['name']} — {p['price']:,} تومان (موجودی: {p['stock']})"
            rows.append([
                {"text": btn_label, "callback_data": f"buy_prod_{p['id']}"}
            ])
        else:
            rows.append([
                {"text": f"{p['name']} (ناموجود)", "callback_data": f"out_prod_{p['id']}"}
            ])

    if cart_count > 0:
        rows.append([
            {"text": f"مشاهده و تکمیل سبد خرید ({cart_count} کالا)", "callback_data": "cart_view"}
        ])

    if len(rows) == 0:
        return None
    return {"inline_keyboard": rows}


def build_cart_action_keyboard(cart_items):
    total_units = sum(it["quantity"] for it in cart_items)
    rows = [
        [
            {"text": f"تکمیل خرید و ثبت آدرس ({total_units} عدد)", "callback_data": "cart_checkout"}
        ],
        [
            {"text": "افزودن محصول دیگر", "callback_data": "cart_add_more"},
            {"text": "خالی کردن سبد", "callback_data": "cart_clear"}
        ]
    ]
    for it in cart_items:
        rows.append([
            {"text": f"حذف: {it['product_name']} ({it['quantity']} عدد)", "callback_data": f"cart_del_{it['id']}"}
        ])
    return {"inline_keyboard": rows}


def format_cart_message(cart_items, store_name):
    if len(cart_items) == 0:
        return f"سبد خرید شما در «{store_name}» در حال حاضر خالی است.\nبرای مشاهده محصولات دستور /buy را ارسال کنید."

    lines = [f"سبد خرید فعلی شما در «{store_name}»:"]
    subtotal = 0
    total_units = 0

    for idx, it in enumerate(cart_items, start=1):
        meta = []
        if it.get("selected_color"):
            meta.append(f"رنگ: {it['selected_color']}")
        if it.get("selected_size"):
            meta.append(f"سایز: {it['selected_size']}")
        meta_str = f" ({' | '.join(meta)})" if meta else ""
        lines.append(
            f"{idx}. {it['product_name']}{meta_str} — {it['quantity']} × {it['unit_price']:,} = {it['line_total']:,} تومان"
        )
        subtotal += it["line_total"]
        total_units += it["quantity"]

    lines.append(f"\nتعداد کل اقلام: {total_units} عدد")
    lines.append(f"جمع مبلغ کالاها: {subtotal:,} تومان")
    lines.append("\nمی‌توانید محصول دیگری به سبد اضافه کنید یا فرآیند ثبت آدرس و پرداخت یکجا را انجام دهید:")
    return "\n".join(lines)


def build_options_keyboard(prefix, product_id, options_list):
    rows = []
    current_row = []
    for idx, opt in enumerate(options_list):
        current_row.append({
            "text": opt,
            "callback_data": f"{prefix}_{product_id}_{idx}"
        })
        if len(current_row) == 2:
            rows.append(current_row)
            current_row = []

    if len(current_row) > 0:
        rows.append(current_row)

    return {"inline_keyboard": rows}


def handle_callback_query(callback_query, store):
    store_id = store["id"]
    bot_token = str(store.get("telegram_bot_token") or "").strip()
    cq_id = callback_query.get("id", "")
    data_str = str(callback_query.get("data") or "")
    msg = callback_query.get("message") or {}
    chat_id = (msg.get("chat") or {}).get("id")

    if chat_id is None:
        return

    customer_id = f"tg_{chat_id}"
    answer_callback_query(cq_id, bot_token=bot_token)

    if data_str == "cart_view":
        cart_items = database.get_customer_cart(store_id, customer_id)
        if len(cart_items) == 0:
            kb = build_products_keyboard(store_id=store_id, cart_count=0)
            send_telegram_message(chat_id, "سبد خرید شما خالی است. محصولی را انتخاب کنید:", reply_markup=kb, bot_token=bot_token)
            return
        database.start_checkout_session(
            customer_id,
            cart_items[0]["product_id"],
            quantity=sum(i["quantity"] for i in cart_items),
            initial_step="ask_cart_action",
            store_id=store_id
        )
        cart_text = format_cart_message(cart_items, store["store_name"])
        kb = build_cart_action_keyboard(cart_items)
        send_telegram_message(chat_id, cart_text, reply_markup=kb, bot_token=bot_token)
        return

    if data_str == "cart_add_more":
        database.clear_checkout_session(customer_id, store_id=store_id)
        cart_items = database.get_customer_cart(store_id, customer_id)
        kb = build_products_keyboard(store_id=store_id, cart_count=len(cart_items))
        send_telegram_message(
            chat_id,
            "محصول بعدی مورد نظرتان را از لیست زیر انتخاب کنید یا نام آن را بنویسید:",
            reply_markup=kb,
            bot_token=bot_token
        )
        return

    if data_str == "cart_clear":
        database.clear_customer_cart(store_id, customer_id)
        database.clear_checkout_session(customer_id, store_id=store_id)
        kb = build_products_keyboard(store_id=store_id, cart_count=0)
        send_telegram_message(
            chat_id,
            "سبد خرید شما خالی شد. برای شروع مجدد یکی از محصولات زیر را انتخاب کنید:",
            reply_markup=kb,
            bot_token=bot_token
        )
        return

    if data_str.startswith("cart_del_"):
        raw_cid = data_str.replace("cart_del_", "", 1)
        if raw_cid.isdigit():
            database.remove_cart_item(store_id, customer_id, int(raw_cid))
        cart_items = database.get_customer_cart(store_id, customer_id)
        if len(cart_items) == 0:
            database.clear_checkout_session(customer_id, store_id=store_id)
            kb = build_products_keyboard(store_id=store_id, cart_count=0)
            send_telegram_message(chat_id, "آیتم حذف شد و سبد خرید شما اکنون خالی است.", reply_markup=kb, bot_token=bot_token)
            return
        cart_text = format_cart_message(cart_items, store["store_name"])
        kb = build_cart_action_keyboard(cart_items)
        send_telegram_message(chat_id, "آیتم از سبد حذف شد.\n\n" + cart_text, reply_markup=kb, bot_token=bot_token)
        return

    if data_str == "cart_checkout":
        can_order, quota_reason = database.check_store_can_accept_order(store_id)
        if not can_order:
            send_telegram_message(chat_id, quota_reason, bot_token=bot_token)
            return

        cart_items = database.get_customer_cart(store_id, customer_id)
        if len(cart_items) == 0:
            kb = build_products_keyboard(store_id=store_id, cart_count=0)
            send_telegram_message(chat_id, "سبد خرید شما خالی است. ابتدا کالا اضافه کنید:", reply_markup=kb, bot_token=bot_token)
            return

        total_units = sum(i["quantity"] for i in cart_items)
        database.start_checkout_session(
            customer_id=customer_id,
            product_id=cart_items[0]["product_id"],
            quantity=total_units,
            initial_step="ask_name",
            store_id=store_id
        )
        send_telegram_message(
            chat_id,
            f"تکمیل خرید ({total_units} عدد کالا در سبد) آغاز شد.\n\nمرحله ۵: لطفا نام و نام خانوادگی گیرنده را بنویسید:",
            bot_token=bot_token
        )
        return

    if data_str.startswith("out_prod_"):
        send_telegram_message(chat_id, "متاسفانه موجودی این محصول در حال حاضر به اتمام رسیده است.", bot_token=bot_token)
        return

    if data_str.startswith("buy_prod_"):
        can_order, quota_reason = database.check_store_can_accept_order(store_id)
        if not can_order:
            send_telegram_message(chat_id, quota_reason, bot_token=bot_token)
            return

        raw_id = data_str.replace("buy_prod_", "", 1)
        if not raw_id.isdigit():
            return

        prod_id = int(raw_id)
        product = database.get_product_by_id(prod_id, store_id=store_id)
        if product is None or product["stock"] <= 0:
            send_telegram_message(chat_id, "این محصول در حال حاضر ناموجود است.", bot_token=bot_token)
            return

        color_list = product["color_list"]
        size_list = product["size_list"]
        desc_text = str(product.get("description") or "").strip()
        desc_line = f"\nتوضیحات: {desc_text}" if desc_text else ""

        header_text = (
            f"محصول انتخابی: {product['name']}\n"
            f"قیمت واحد: {product['price']:,} تومان | موجودی: {product['stock']} عدد"
            f"{desc_line}\n\n"
        )

        if len(color_list) > 0:
            database.start_checkout_session(customer_id, prod_id, quantity=0, initial_step="ask_color", store_id=store_id)
            kb = build_options_keyboard("sel_color", prod_id, color_list)
            caption_text = header_text + "مرحله ۲: لطفا رنگ مورد نظر خود را انتخاب کنید:"
        elif len(size_list) > 0:
            database.start_checkout_session(customer_id, prod_id, quantity=0, initial_step="ask_size", store_id=store_id)
            kb = build_options_keyboard("sel_size", prod_id, size_list)
            caption_text = header_text + "مرحله ۳: لطفا سایز مورد نظر خود را انتخاب کنید:"
        else:
            database.start_checkout_session(customer_id, prod_id, quantity=0, initial_step="ask_quantity", store_id=store_id)
            kb = None
            caption_text = header_text + f"مرحله ۴: لطفا تعداد مورد نظر را به عدد وارد کنید (حداکثر {product['stock']}):"

        image_url = str(product.get("image_url") or "").strip()
        if image_url:
            send_telegram_photo(
                chat_id=chat_id,
                image_url=image_url,
                caption=caption_text,
                reply_markup=kb,
                bot_token=bot_token
            )
        else:
            send_telegram_message(chat_id, caption_text, reply_markup=kb, bot_token=bot_token)
        return

    if data_str.startswith("sel_color_"):
        parts = data_str.replace("sel_color_", "", 1).split("_")
        if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
            return

        prod_id = int(parts[0])
        color_idx = int(parts[1])
        product = database.get_product_by_id(prod_id, store_id=store_id)
        if product is None or color_idx >= len(product["color_list"]):
            return

        chosen_color = product["color_list"][color_idx]
        size_list = product["size_list"]

        if len(size_list) > 0:
            database.update_checkout_step(customer_id, "ask_size", "selected_color", chosen_color, store_id=store_id)
            kb = build_options_keyboard("sel_size", prod_id, size_list)
            send_telegram_message(
                chat_id,
                f"رنگ «{chosen_color}» ثبت شد.\n\nمرحله ۳: لطفا سایز مورد نظر را انتخاب کنید:",
                reply_markup=kb,
                bot_token=bot_token
            )
        else:
            database.update_checkout_step(customer_id, "ask_quantity", "selected_color", chosen_color, store_id=store_id)
            send_telegram_message(
                chat_id,
                f"رنگ «{chosen_color}» ثبت شد.\n\nمرحله ۴: لطفا تعداد مورد نظر را به عدد وارد کنید (موجودی: {product['stock']} عدد):",
                bot_token=bot_token
            )
        return

    if data_str.startswith("sel_size_"):
        parts = data_str.replace("sel_size_", "", 1).split("_")
        if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
            return

        prod_id = int(parts[0])
        size_idx = int(parts[1])
        product = database.get_product_by_id(prod_id, store_id=store_id)
        if product is None or size_idx >= len(product["size_list"]):
            return

        chosen_size = product["size_list"][size_idx]
        database.update_checkout_step(customer_id, "ask_quantity", "selected_size", chosen_size, store_id=store_id)
        send_telegram_message(
            chat_id,
            f"سایز «{chosen_size}» ثبت شد.\n\nمرحله ۴: لطفا تعداد مورد نظر را به عدد وارد کنید (موجودی: {product['stock']} عدد):",
            bot_token=bot_token
        )


def handle_text_message(message_obj, store):
    store_id = store["id"]
    bot_token = str(store.get("telegram_bot_token") or "").strip()
    chat_id = (message_obj.get("chat") or {}).get("id")
    text = str(message_obj.get("text") or "").strip()
    first_name = (message_obj.get("from") or {}).get("first_name") or "مشتری عزیز"

    if chat_id is None or not text:
        return

    customer_id = f"tg_{chat_id}"
    cmd = text.split()[0].split("@", 1)[0].lower()

    if cmd in ("/myid", "/id"):
        id_msg = (
            f"شناسه عددی چت تلگرام شما (Chat ID):\n{chat_id}\n\n"
            "اگر مدیر این فروشگاه هستید، این عدد را در بخش «تنظیمات فروشگاه و اعلان تلگرام» در داشبورد وارد کنید تا سفارش‌های جدید به صورت آنی برایتان ارسال شوند."
        )
        send_telegram_message(chat_id, id_msg, bot_token=bot_token)
        return

    if cmd == "/cart" or text == "سبد خرید":
        cart_items = database.get_customer_cart(store_id, customer_id)
        if len(cart_items) == 0:
            kb = build_products_keyboard(store_id=store_id, cart_count=0)
            send_telegram_message(chat_id, format_cart_message([], store["store_name"]), reply_markup=kb, bot_token=bot_token)
        else:
            database.start_checkout_session(
                customer_id,
                cart_items[0]["product_id"],
                quantity=sum(i["quantity"] for i in cart_items),
                initial_step="ask_cart_action",
                store_id=store_id
            )
            kb = build_cart_action_keyboard(cart_items)
            send_telegram_message(chat_id, format_cart_message(cart_items, store["store_name"]), reply_markup=kb, bot_token=bot_token)
        return

    if cmd == "/start":
        database.clear_checkout_session(customer_id, store_id=store_id)
        cart_items = database.get_customer_cart(store_id, customer_id)
        custom_welcome = str(store.get("welcome_message") or "").strip()
        if custom_welcome:
            welcome_text = custom_welcome.replace("{name}", first_name).replace("{store}", store["store_name"])
        else:
            welcome_text = (
                f"سلام {first_name}!\n"
                f"به ربات فروش هوشمند «{store['store_name']}» خوش آمدید.\n\n"
                "می‌توانید چند محصول را به سبد خرید اضافه کنید و یکجا پرداخت نمایید:\n"
                "• مشاهده محصولات: /buy\n"
                "• مشاهده سبد خرید: /cart\n"
                "• پیگیری سفارش‌ها: /orders"
            )
        kb = build_products_keyboard(store_id=store_id, cart_count=len(cart_items))
        send_telegram_message(chat_id, welcome_text, reply_markup=kb, bot_token=bot_token)
        return

    if cmd in ("/buy", "/products") or text == "خرید":
        database.clear_checkout_session(customer_id, store_id=store_id)
        cart_items = database.get_customer_cart(store_id, customer_id)
        kb = build_products_keyboard(store_id=store_id, cart_count=len(cart_items))
        if kb is None:
            send_telegram_message(chat_id, "در حال حاضر محصولی در این فروشگاه ثبت نشده است.", bot_token=bot_token)
        else:
            send_telegram_message(chat_id, "محصول مورد نظر خود را برای افزودن به سبد خرید انتخاب کنید:", reply_markup=kb, bot_token=bot_token)
        return

    if cmd == "/orders" or text == "سفارشات من":
        orders = database.get_orders_by_customer(customer_id, store_id=store_id)
        if len(orders) == 0:
            send_telegram_message(chat_id, "شما هنوز سفارشی در این فروشگاه ثبت نکرده‌اید.", bot_token=bot_token)
            return

        fulfill_map = {
            "pending_payment": "در انتظار پرداخت",
            "preparing": "در حال آماده‌سازی",
            "shipped": "ارسال‌شده با پست",
            "delivered": "تحویل‌شده"
        }

        lines = [f"سفارش‌های اخیر شما در «{store['store_name']}»:"]
        for o in orders:
            if o.get("items_summary"):
                items_desc = o["items_summary"]
            else:
                prod = database.get_product_by_id(o["product_id"], store_id=store_id)
                p_name = prod["name"] if prod is not None else "محصول"
                items_desc = f"{p_name} ({o['quantity']} عدد)"

            f_text = fulfill_map.get(o["fulfillment_status"], o["fulfillment_status"])
            tracking_code = str(o.get("tracking_code") or "").strip()
            track_part = f"\nکد رهگیری پست: {tracking_code} (tracking.post.ir)" if tracking_code else ""
            lines.append(
                f"• سفارش #{o['id']} | {items_desc} | "
                f"{int(o['total_amount']):,} تومان | وضعیت: {f_text}{track_part}"
            )
        send_telegram_message(chat_id, "\n\n".join(lines), bot_token=bot_token)
        return

    reply_text = sales_agent.process_customer_message(customer_id, text, store_id=store_id)
    active_sess = database.get_checkout_session(customer_id, store_id=store_id)
    cart_items = database.get_customer_cart(store_id, customer_id)
    kb = None

    if active_sess is not None:
        if active_sess["step"] == "ask_cart_action" and len(cart_items) > 0:
            kb = build_cart_action_keyboard(cart_items)
        else:
            prod = database.get_product_by_id(active_sess["product_id"], store_id=store_id)
            if prod is not None:
                if active_sess["step"] == "ask_color" and len(prod["color_list"]) > 0:
                    kb = build_options_keyboard("sel_color", prod["id"], prod["color_list"])
                elif active_sess["step"] == "ask_size" and len(prod["size_list"]) > 0:
                    kb = build_options_keyboard("sel_size", prod["id"], prod["size_list"])

                image_url = str(prod.get("image_url") or "").strip()
                if image_url and active_sess["step"] in ("ask_color", "ask_size", "ask_quantity"):
                    send_telegram_photo(
                        chat_id=chat_id,
                        image_url=image_url,
                        caption=reply_text,
                        reply_markup=kb,
                        bot_token=bot_token
                    )
                    return

    if kb is None and active_sess is None:
        kb = build_products_keyboard(store_id=store_id, cart_count=len(cart_items))

    send_telegram_message(chat_id, reply_text, reply_markup=kb, bot_token=bot_token)


class _StoreWorker:
    def __init__(self, store_dict: dict, token: str):
        self.store_id = store_dict["id"]
        self.token = token
        self.stop_event = threading.Event()
        self._store_lock = threading.Lock()
        self._store_data = dict(store_dict)
        self.thread = threading.Thread(
            target=self._poll_loop,
            name=f"tg-store-{self.store_id}",
            daemon=True,
        )

    def start(self):
        self.thread.start()

    def update_store(self, store_dict: dict):
        with self._store_lock:
            self._store_data = dict(store_dict)

    def get_store(self) -> dict:
        with self._store_lock:
            return dict(self._store_data)

    def stop(self):
        self.stop_event.set()

    def join(self, timeout: float):
        self.thread.join(timeout=timeout)

    def _poll_loop(self):
        offset = 0
        consecutive_errors = 0
        url = f"https://api.telegram.org/bot{self.token}/getUpdates"
        session = requests.Session()
        logger.info("Polling started for store #%s.", self.store_id)

        try:
            while not self.stop_event.is_set():
                try:
                    resp = session.get(
                        url,
                        params={
                            "offset": offset,
                            "timeout": BOT_POLL_TIMEOUT_SECONDS,
                        },
                        timeout=BOT_POLL_TIMEOUT_SECONDS + 10,
                    )
                    payload = resp.json()
                except (requests.RequestException, ValueError) as exc:
                    consecutive_errors += 1
                    if consecutive_errors == 1 or consecutive_errors % 5 == 0:
                        logger.warning(
                            "Polling error for store #%s (count=%s): %s",
                            self.store_id,
                            consecutive_errors,
                            _mask_token(exc, self.token),
                        )
                    backoff = min(30, 2 * consecutive_errors)
                    self.stop_event.wait(backoff)
                    continue

                if not payload.get("ok"):
                    error_code = payload.get("error_code")
                    desc = _mask_token(payload.get("description", ""), self.token)
                    if error_code == 409:
                        logger.error(
                            "Store #%s got 409 Conflict (another bot instance or webhook is active): %s",
                            self.store_id,
                            desc,
                        )
                        self.stop_event.wait(15)
                    elif error_code in (401, 404):
                        logger.error(
                            "Store #%s bot token looks invalid or revoked (code=%s): %s",
                            self.store_id,
                            error_code,
                            desc,
                        )
                        self.stop_event.wait(60)
                    elif error_code == 429:
                        raw_retry = (payload.get("parameters") or {}).get("retry_after") or 5
                        try:
                            retry_after = max(1, min(60, int(raw_retry)))
                        except (TypeError, ValueError):
                            retry_after = 5
                        logger.warning("Store #%s rate-limited; backing off %ss.", self.store_id, retry_after)
                        self.stop_event.wait(retry_after)
                    else:
                        logger.warning("Store #%s getUpdates rejected (code=%s): %s", self.store_id, error_code, desc)
                        self.stop_event.wait(5)
                    continue

                if consecutive_errors > 0:
                    logger.info("Polling recovered for store #%s.", self.store_id)
                    consecutive_errors = 0

                for update in payload.get("result", []):
                    upd_id = update.get("update_id")
                    if upd_id is not None:
                        offset = upd_id + 1

                    if self.stop_event.is_set():
                        break

                    current_store = self.get_store()
                    try:
                        if "callback_query" in update:
                            handle_callback_query(update["callback_query"], current_store)
                        elif "message" in update:
                            handle_text_message(update["message"], current_store)
                    except Exception as exc:
                        logger.exception(
                            "Error processing update %s for store #%s: %s",
                            upd_id,
                            self.store_id,
                            _mask_token(exc, self.token),
                        )
        finally:
            session.close()
            logger.info("Polling stopped cleanly for store #%s.", self.store_id)


def _run_optional_reminder_loop(stop_event: threading.Event):
    logger.warning(
        "BOT_RUN_REMINDERS=true — make sure AUTO_REMINDER_ENABLED=false in main.py to avoid duplicate reminders."
    )
    while not stop_event.is_set():
        try:
            sent = cart_reminder.check_and_send_abandoned_reminders(
                should_stop=stop_event.is_set
            )
            if sent > 0:
                logger.info("Sent %s abandoned cart reminder(s) from bot worker.", sent)
        except Exception as exc:
            logger.exception("Error in bot reminder loop: %s", exc)
        stop_event.wait(BOT_REMINDER_INTERVAL_SECONDS)


def run_polling_loop():
    database.init_db()
    stop_event = threading.Event()
    workers = {}
    warned_duplicate_pairs = set()

    if threading.current_thread() is threading.main_thread():
        def _handle_stop(signum, frame):
            stop_event.set()

        signal.signal(signal.SIGINT, _handle_stop)
        if hasattr(signal, "SIGTERM"):
            signal.signal(signal.SIGTERM, _handle_stop)

    reminder_thread = None
    if BOT_RUN_REMINDERS:
        reminder_thread = threading.Thread(
            target=_run_optional_reminder_loop,
            args=(stop_event,),
            name="tg-reminders",
            daemon=True,
        )
        reminder_thread.start()
    else:
        logger.info("Bot-side abandoned cart reminders are disabled (handled by FastAPI lifespan).")

    logger.info("Chat2Cart Multi-Tenant Telegram Bot Worker started...")

    try:
        while not stop_event.is_set():
            try:
                stores = sorted(database.get_all_stores_internal(), key=lambda s: s["id"])
                desired = {}
                seen_tokens = {}
                current_duplicate_pairs = set()

                for st in stores:
                    if not st.get("is_active"):
                        continue

                    token = str(st.get("telegram_bot_token") or "").strip()
                    if not _is_valid_bot_token(token):
                        continue

                    st_id = st["id"]
                    if token in seen_tokens:
                        pair = (st_id, seen_tokens[token])
                        current_duplicate_pairs.add(pair)
                        if pair not in warned_duplicate_pairs:
                            logger.warning(
                                "Skipping store #%s because it shares the exact same bot token as store #%s.",
                                st_id,
                                seen_tokens[token],
                            )
                        continue

                    seen_tokens[token] = st_id
                    desired[st_id] = (st, token)

                warned_duplicate_pairs = current_duplicate_pairs

                for st_id in list(workers.keys()):
                    worker = workers[st_id]
                    if st_id not in desired or desired[st_id][1] != worker.token:
                        logger.info("Stopping polling worker for store #%s (deactivated or token changed).", st_id)
                        worker.stop()
                        workers.pop(st_id)

                for st_id, (st, token) in desired.items():
                    if st_id in workers:
                        workers[st_id].update_store(st)
                    else:
                        new_worker = _StoreWorker(st, token)
                        workers[st_id] = new_worker
                        new_worker.start()

            except Exception as exc:
                logger.exception("Error refreshing store workers: %s", exc)

            stop_event.wait(BOT_STORE_REFRESH_SECONDS)
    except KeyboardInterrupt:
        stop_event.set()
    finally:
        for worker in workers.values():
            worker.stop()
        deadline = time.monotonic() + 15.0
        for worker in workers.values():
            remaining = max(0.1, deadline - time.monotonic())
            worker.join(timeout=remaining)
        if reminder_thread is not None:
            remaining = max(0.1, deadline - time.monotonic())
            reminder_thread.join(timeout=remaining)
        logger.info("Chat2Cart Telegram Bot Worker stopped cleanly.")


if __name__ == "__main__":
    run_polling_loop()