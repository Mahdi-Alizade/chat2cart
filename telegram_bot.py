import time
import threading
import requests
import config
import database
import sales_agent
import cart_reminder


def build_proxies_dict():
    proxy_addr = config.get_live_telegram_proxy()
    if proxy_addr == "":
        return None

    proxies = {}
    proxies["http"] = proxy_addr
    proxies["https"] = proxy_addr
    return proxies


def build_bot_api_url(method_name):
    token = config.get_live_telegram_token()
    url = f"https://api.telegram.org/bot{token}/{method_name}"
    return url


def send_typing_action(chat_id):
    token = config.get_live_telegram_token()
    if token == "" or "your_" in token:
        return

    url = build_bot_api_url("sendChatAction")
    payload = {}
    payload["chat_id"] = chat_id
    payload["action"] = "typing"

    try:
        requests.post(url, json=payload, proxies=build_proxies_dict(), timeout=10)
    except Exception:
        pass


def answer_callback_query(callback_query_id, notice_text=""):
    token = config.get_live_telegram_token()
    if token == "" or "your_" in token:
        return

    url = build_bot_api_url("answerCallbackQuery")
    payload = {}
    payload["callback_query_id"] = callback_query_id
    if notice_text != "":
        payload["text"] = notice_text

    try:
        requests.post(url, json=payload, proxies=build_proxies_dict(), timeout=10)
    except Exception:
        pass


def send_telegram_message(chat_id, text, inline_keyboard=None):
    token = config.get_live_telegram_token()
    if token == "" or "your_" in token:
        print("Telegram token is not configured in .env")
        return False

    url = build_bot_api_url("sendMessage")
    payload = {}
    payload["chat_id"] = chat_id
    payload["text"] = text

    if inline_keyboard is not None:
        markup = {}
        markup["inline_keyboard"] = inline_keyboard
        payload["reply_markup"] = markup

    try:
        response = requests.post(url, json=payload, proxies=build_proxies_dict(), timeout=15)
        data = response.json()
        if data.get("ok") is True:
            return True
        print("Telegram sendMessage failed:", data)
        return False
    except Exception as exc:
        print("Telegram sendMessage error:", str(exc))
        return False


def build_products_inline_keyboard():
    products = database.get_all_products()
    keyboard_rows = []

    for p in products:
        if p["stock"] > 0:
            btn_text = f"{p['name']} ({p['price']:,} تومان)"
            cb_data = f"prod_{p['id']}"
        else:
            btn_text = f"{p['name']} (ناموجود)"
            cb_data = f"out_{p['id']}"

        btn_obj = {}
        btn_obj["text"] = btn_text
        btn_obj["callback_data"] = cb_data
        keyboard_rows.append([btn_obj])

    return keyboard_rows


def build_colors_inline_keyboard(color_list):
    keyboard_rows = []
    current_row = []

    idx = 0
    while idx < len(color_list):
        color_name = color_list[idx]
        btn_obj = {}
        btn_obj["text"] = f"🎨 {color_name}"
        btn_obj["callback_data"] = f"color_{idx}"
        current_row.append(btn_obj)

        if len(current_row) == 2:
            keyboard_rows.append(current_row)
            current_row = []

        idx = idx + 1

    if len(current_row) > 0:
        keyboard_rows.append(current_row)

    cancel_btn = {}
    cancel_btn["text"] = "❌ انصراف از خرید"
    cancel_btn["callback_data"] = "cancel_order"
    keyboard_rows.append([cancel_btn])

    return keyboard_rows


def build_sizes_inline_keyboard(size_list):
    keyboard_rows = []
    current_row = []

    idx = 0
    while idx < len(size_list):
        size_name = size_list[idx]
        btn_obj = {}
        btn_obj["text"] = f"📏 {size_name}"
        btn_obj["callback_data"] = f"size_{idx}"
        current_row.append(btn_obj)

        if len(current_row) == 3:
            keyboard_rows.append(current_row)
            current_row = []

        idx = idx + 1

    if len(current_row) > 0:
        keyboard_rows.append(current_row)

    cancel_btn = {}
    cancel_btn["text"] = "❌ انصراف از خرید"
    cancel_btn["callback_data"] = "cancel_order"
    keyboard_rows.append([cancel_btn])

    return keyboard_rows


def send_products_step(chat_id, header_text=""):
    keyboard = build_products_inline_keyboard()
    if len(keyboard) == 0:
        send_telegram_message(chat_id, "در حال حاضر هیچ محصولی در فروشگاه ثبت نشده است.")
        return

    msg_text = header_text
    if msg_text == "":
        msg_text = "مرحله ۱: لطفا محصول مورد نظر خود را از دکمه‌های شیشه‌ای زیر انتخاب کنید:"

    send_telegram_message(chat_id, msg_text, inline_keyboard=keyboard)


def proceed_to_size_or_quantity(chat_id, customer_key, product):
    size_list = product["size_list"]
    if len(size_list) > 0:
        database.update_checkout_step(customer_key, "ask_size", "selected_size", "")
        size_kb = build_sizes_inline_keyboard(size_list)
        msg = f"مرحله ۳: لطفا **سایز** محصول ({product['name']}) را از دکمه‌های شیشه‌ای زیر انتخاب کنید:"
        send_telegram_message(chat_id, msg, inline_keyboard=size_kb)
        return

    database.update_checkout_step(customer_key, "ask_quantity", "selected_size", "تک‌سایز")
    msg = (
        f"مرحله ۴: لطفا **تعداد** مورد نظر خود از «{product['name']}» را به عدد وارد کنید "
        f"(موجودی انبار: {product['stock']} عدد):"
    )
    send_telegram_message(chat_id, msg)


def handle_callback_query(callback_obj):
    cb_id = callback_obj.get("id", "")
    cb_data = callback_obj.get("data", "")

    message_obj = callback_obj.get("message")
    if not isinstance(message_obj, dict):
        answer_callback_query(cb_id)
        return

    chat_obj = message_obj.get("chat")
    if not isinstance(chat_obj, dict):
        answer_callback_query(cb_id)
        return

    chat_id = chat_obj.get("id")
    if chat_id is None:
        answer_callback_query(cb_id)
        return

    customer_key = f"tg_{chat_id}"

    if cb_data == "cancel_order":
        database.clear_checkout_session(customer_key)
        answer_callback_query(cb_id, "فرآیند خرید لغو شد")
        send_telegram_message(chat_id, "فرآیند خرید لغو شد. برای مشاهده مجدد محصولات دستور /buy را بزنید.")
        return

    if cb_data.startswith("out_"):
        answer_callback_query(cb_id, "موجودی این محصول تمام شده است")
        send_telegram_message(chat_id, "متاسفانه موجودی این محصول در انبار به اتمام رسیده است. لطفا محصول دیگری انتخاب کنید.")
        return

    if cb_data.startswith("prod_"):
        raw_id = cb_data.replace("prod_", "")
        if not raw_id.isdigit():
            answer_callback_query(cb_id)
            return

        prod_id = int(raw_id)
        product = database.get_product_by_id(prod_id)
        if product is None:
            answer_callback_query(cb_id, "محصول یافت نشد")
            send_telegram_message(chat_id, "این محصول دیگر در فروشگاه موجود نیست.")
            return

        if product["stock"] <= 0:
            answer_callback_query(cb_id, "موجودی تمام شده است")
            send_telegram_message(chat_id, f"متاسفانه موجودی «{product['name']}» تمام شده است.")
            return

        answer_callback_query(cb_id, f"{product['name']} انتخاب شد")

        color_list = product["color_list"]
        if len(color_list) > 0:
            database.start_checkout_session(customer_key, prod_id, quantity=1, initial_step="ask_color")
            color_kb = build_colors_inline_keyboard(color_list)
            msg = (
                f"محصول انتخابی: **{product['name']}**\n"
                f"قیمت واحد: {product['price']:,} تومان | موجودی: {product['stock']} عدد\n\n"
                "مرحله ۲: لطفا **رنگ** مورد نظر خود را از دکمه‌های شیشه‌ای زیر انتخاب کنید:"
            )
            send_telegram_message(chat_id, msg, inline_keyboard=color_kb)
            return

        database.start_checkout_session(customer_key, prod_id, quantity=1, initial_step="ask_size")
        database.update_checkout_step(customer_key, "ask_size", "selected_color", "تک‌رنگ")
        proceed_to_size_or_quantity(chat_id, customer_key, product)
        return

    if cb_data.startswith("color_"):
        session_data = database.get_checkout_session(customer_key)
        if session_data is None or session_data["step"] != "ask_color":
            answer_callback_query(cb_id, "لطفا ابتدا محصول را انتخاب کنید")
            send_products_step(chat_id, "نشست خرید منقضی شده است. لطفا دوباره محصول را انتخاب کنید:")
            return

        raw_idx = cb_data.replace("color_", "")
        if not raw_idx.isdigit():
            answer_callback_query(cb_id)
            return

        color_idx = int(raw_idx)
        product = database.get_product_by_id(session_data["product_id"])
        if product is None:
            database.clear_checkout_session(customer_key)
            answer_callback_query(cb_id, "محصول یافت نشد")
            return

        color_list = product["color_list"]
        if color_idx < 0 or color_idx >= len(color_list):
            answer_callback_query(cb_id, "رنگ نامعتبر است")
            return

        chosen_color = color_list[color_idx]
        database.update_checkout_step(customer_key, "ask_size", "selected_color", chosen_color)
        answer_callback_query(cb_id, f"رنگ {chosen_color} انتخاب شد")

        send_telegram_message(chat_id, f"رنگ انتخابی: **{chosen_color}** ✅")
        proceed_to_size_or_quantity(chat_id, customer_key, product)
        return

    if cb_data.startswith("size_"):
        session_data = database.get_checkout_session(customer_key)
        if session_data is None or session_data["step"] != "ask_size":
            answer_callback_query(cb_id, "لطفا ابتدا محصول و رنگ را انتخاب کنید")
            send_products_step(chat_id, "نشست خرید منقضی شده است. لطفا دوباره محصول را انتخاب کنید:")
            return

        raw_idx = cb_data.replace("size_", "")
        if not raw_idx.isdigit():
            answer_callback_query(cb_id)
            return

        size_idx = int(raw_idx)
        product = database.get_product_by_id(session_data["product_id"])
        if product is None:
            database.clear_checkout_session(customer_key)
            answer_callback_query(cb_id, "محصول یافت نشد")
            return

        size_list = product["size_list"]
        if size_idx < 0 or size_idx >= len(size_list):
            answer_callback_query(cb_id, "سایز نامعتبر است")
            return

        chosen_size = size_list[size_idx]
        database.update_checkout_step(customer_key, "ask_quantity", "selected_size", chosen_size)
        answer_callback_query(cb_id, f"سایز {chosen_size} انتخاب شد")

        msg = (
            f"سایز انتخابی: **{chosen_size}** ✅\n\n"
            f"مرحله ۴: لطفا **تعداد** مورد نظر خود از «{product['name']}» را به عدد وارد کنید "
            f"(موجودی انبار: {product['stock']} عدد):"
        )
        send_telegram_message(chat_id, msg)
        return

    answer_callback_query(cb_id)


def format_orders_message(customer_id):
    orders = database.get_orders_by_customer(customer_id)
    if len(orders) == 0:
        return "شما هنوز هیچ سفارشی ثبت نکرده‌اید."

    lines = []
    lines.append("آخرین سفارش‌های شما:")
    lines.append("")

    for item in orders:
        prod = database.get_product_by_id(item["product_id"])
        prod_name = "محصول"
        if prod is not None:
            prod_name = prod["name"]

        status_fa = "در انتظار پرداخت"
        if item["status"] == "paid":
            status_fa = "پرداخت شده"

        color_str = item["selected_color"] if item["selected_color"] != "" else "-"
        size_str = item["selected_size"] if item["selected_size"] != "" else "-"

        lines.append(f"سفارش #{item['id']} - {prod_name} ({item['quantity']} عدد)")
        lines.append(f"رنگ: {color_str} | سایز: {size_str}")
        if item["province"] != "" or item["city"] != "":
            lines.append(f"مقصد: استان {item['province']}، شهر {item['city']}")
        lines.append(f"مبلغ: {item['total_amount']:,} تومان | وضعیت: {status_fa}")
        if item["ref_id"]:
            lines.append(f"کد پیگیری بانکی: {item['ref_id']}")
        lines.append("-------------------")

    return "\n".join(lines)


def handle_single_update(update_item):
    callback_obj = update_item.get("callback_query")
    if isinstance(callback_obj, dict):
        handle_callback_query(callback_obj)
        return

    message = update_item.get("message")
    if not isinstance(message, dict):
        return

    chat_obj = message.get("chat")
    if not isinstance(chat_obj, dict):
        return

    chat_id = chat_obj.get("id")
    if chat_id is None:
        return

    incoming_text = message.get("text", "")
    if not isinstance(incoming_text, str) or incoming_text.strip() == "":
        send_telegram_message(chat_id, "لطفا پیام خود را به صورت متنی ارسال کنید.")
        return

    clean_text = incoming_text.strip()
    customer_key = f"tg_{chat_id}"

    if clean_text == "/start":
        database.clear_checkout_session(customer_key)
        first_name = chat_obj.get("first_name", "دوست عزیز")
        welcome_text = (
            f"سلام {first_name}!\n"
            "به ربات فروشگاه خوش آمدید.\n\n"
            "دستورات سریع:\n"
            "/buy - شروع خرید و انتخاب محصول\n"
            "/orders - پیگیری سفارش‌های شما\n\n"
            "مرحله ۱: محصول مورد نظر خود را از دکمه‌های شیشه‌ای زیر انتخاب کنید:"
        )
        send_products_step(chat_id, header_text=welcome_text)
        return

    if clean_text == "/products" or clean_text == "/buy":
        database.clear_checkout_session(customer_key)
        send_products_step(chat_id)
        return

    if clean_text == "/orders":
        orders_msg = format_orders_message(customer_key)
        send_telegram_message(chat_id, orders_msg)
        return

    active_session = database.get_checkout_session(customer_key)
    if active_session is not None:
        send_typing_action(chat_id)
        step_reply = sales_agent.process_customer_message(customer_key, clean_text)
        send_telegram_message(chat_id, step_reply)
        return

    send_typing_action(chat_id)
    ai_reply = sales_agent.process_customer_message(customer_key, clean_text)
    keyboard = build_products_inline_keyboard()
    if len(keyboard) > 0:
        send_telegram_message(chat_id, ai_reply, inline_keyboard=keyboard)
    else:
        send_telegram_message(chat_id, ai_reply)


def run_bot_polling():
    database.init_db()

    token = config.get_live_telegram_token()
    if token == "" or "your_" in token:
        print("Error: TELEGRAM_BOT_TOKEN is missing in .env file.")
        return

    reminder_thread = threading.Thread(
        target=cart_reminder.start_reminder_background_loop,
        args=(30,),
        daemon=True
    )
    reminder_thread.start()

    print("Telegram bot started polling...")
    last_update_id = 0

    while True:
        url = build_bot_api_url("getUpdates")
        params = {}
        params["timeout"] = 25
        if last_update_id > 0:
            params["offset"] = last_update_id + 1

        try:
            response = requests.get(url, params=params, proxies=build_proxies_dict(), timeout=35)
            payload = response.json()

            if payload.get("ok") is True:
                updates_list = payload.get("result", [])
                for upd in updates_list:
                    upd_id = upd.get("update_id", 0)
                    if upd_id > last_update_id:
                        last_update_id = upd_id
                    handle_single_update(upd)
            else:
                print("Telegram API returned error:", payload)
                time.sleep(3)
        except Exception as exc:
            print("Polling connection error:", str(exc))
            time.sleep(3)


if __name__ == "__main__":
    run_bot_polling()