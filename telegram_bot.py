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

    return {
        "http": proxy_addr,
        "https": proxy_addr
    }


def build_bot_api_url(method_name, bot_token):
    return f"https://api.telegram.org/bot{bot_token}/{method_name}"


def send_typing_action(chat_id, bot_token):
    if not bot_token or "your_" in bot_token:
        return

    url = build_bot_api_url("sendChatAction", bot_token)
    payload = {
        "chat_id": chat_id,
        "action": "typing"
    }

    try:
        requests.post(url, json=payload, proxies=build_proxies_dict(), timeout=10)
    except Exception:
        pass


def answer_callback_query(callback_query_id, bot_token, notice_text=""):
    if not bot_token or "your_" in bot_token:
        return

    url = build_bot_api_url("answerCallbackQuery", bot_token)
    payload = {
        "callback_query_id": callback_query_id
    }
    if notice_text != "":
        payload["text"] = notice_text

    try:
        requests.post(url, json=payload, proxies=build_proxies_dict(), timeout=10)
    except Exception:
        pass


def send_telegram_message(chat_id, text, inline_keyboard=None, bot_token=""):
    active_token = str(bot_token or "").strip()
    if active_token == "":
        active_token = config.get_live_telegram_token()

    if active_token == "" or "your_" in active_token:
        return False

    url = build_bot_api_url("sendMessage", active_token)
    payload = {
        "chat_id": chat_id,
        "text": text
    }

    if inline_keyboard is not None:
        payload["reply_markup"] = {
            "inline_keyboard": inline_keyboard
        }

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


def build_products_inline_keyboard(store_id):
    products = database.get_all_products(store_id=store_id)
    keyboard_rows = []

    for p in products:
        if p["stock"] > 0:
            btn_text = f"{p['name']} ({p['price']:,} تومان)"
            cb_data = f"prod_{p['id']}"
        else:
            btn_text = f"{p['name']} (ناموجود)"
            cb_data = f"out_{p['id']}"

        keyboard_rows.append([{
            "text": btn_text,
            "callback_data": cb_data
        }])

    return keyboard_rows


def build_colors_inline_keyboard(color_list):
    keyboard_rows = []
    current_row = []

    idx = 0
    while idx < len(color_list):
        color_name = color_list[idx]
        current_row.append({
            "text": f"🎨 {color_name}",
            "callback_data": f"color_{idx}"
        })

        if len(current_row) == 2:
            keyboard_rows.append(current_row)
            current_row = []

        idx = idx + 1

    if len(current_row) > 0:
        keyboard_rows.append(current_row)

    keyboard_rows.append([{
        "text": "❌ انصراف از خرید",
        "callback_data": "cancel_order"
    }])

    return keyboard_rows


def build_sizes_inline_keyboard(size_list):
    keyboard_rows = []
    current_row = []

    idx = 0
    while idx < len(size_list):
        size_name = size_list[idx]
        current_row.append({
            "text": f"📏 {size_name}",
            "callback_data": f"size_{idx}"
        })

        if len(current_row) == 3:
            keyboard_rows.append(current_row)
            current_row = []

        idx = idx + 1

    if len(current_row) > 0:
        keyboard_rows.append(current_row)

    keyboard_rows.append([{
        "text": "❌ انصراف از خرید",
        "callback_data": "cancel_order"
    }])

    return keyboard_rows


def send_products_step(chat_id, store_id, bot_token, header_text=""):
    keyboard = build_products_inline_keyboard(store_id)
    if len(keyboard) == 0:
        send_telegram_message(chat_id, "در حال حاضر هیچ محصولی در این فروشگاه ثبت نشده است.", bot_token=bot_token)
        return

    msg_text = header_text
    if msg_text == "":
        msg_text = "مرحله ۱: لطفا محصول مورد نظر خود را از دکمه‌های شیشه‌ای زیر انتخاب کنید:"

    send_telegram_message(chat_id, msg_text, inline_keyboard=keyboard, bot_token=bot_token)


def proceed_to_size_or_quantity(chat_id, customer_key, product, store_id, bot_token):
    size_list = product["size_list"]
    if len(size_list) > 0:
        database.update_checkout_step(customer_key, "ask_size", "selected_size", "", store_id=store_id)
        size_kb = build_sizes_inline_keyboard(size_list)
        msg = f"مرحله ۳: لطفا سایز محصول ({product['name']}) را از دکمه‌های شیشه‌ای زیر انتخاب کنید:"
        send_telegram_message(chat_id, msg, inline_keyboard=size_kb, bot_token=bot_token)
        return

    database.update_checkout_step(customer_key, "ask_quantity", "selected_size", "تک‌سایز", store_id=store_id)
    msg = (
        f"مرحله ۴: لطفا تعداد مورد نظر خود از «{product['name']}» را به عدد وارد کنید "
        f"(موجودی انبار: {product['stock']} عدد):"
    )
    send_telegram_message(chat_id, msg, bot_token=bot_token)


def handle_callback_query(callback_obj, store_id, bot_token):
    cb_id = callback_obj.get("id", "")
    cb_data = callback_obj.get("data", "")

    message_obj = callback_obj.get("message")
    if not isinstance(message_obj, dict):
        answer_callback_query(cb_id, bot_token)
        return

    chat_obj = message_obj.get("chat")
    if not isinstance(chat_obj, dict):
        answer_callback_query(cb_id, bot_token)
        return

    chat_id = chat_obj.get("id")
    if chat_id is None:
        answer_callback_query(cb_id, bot_token)
        return

    customer_key = f"tg_{chat_id}"

    if cb_data == "cancel_order":
        database.clear_checkout_session(customer_key, store_id=store_id)
        answer_callback_query(cb_id, bot_token, "فرآیند خرید لغو شد")
        send_telegram_message(chat_id, "فرآیند خرید لغو شد. برای مشاهده مجدد محصولات دستور /buy را بزنید.", bot_token=bot_token)
        return

    if cb_data.startswith("out_"):
        answer_callback_query(cb_id, bot_token, "موجودی این محصول تمام شده است")
        send_telegram_message(chat_id, "متاسفانه موجودی این محصول در انبار به اتمام رسیده است. لطفا محصول دیگری انتخاب کنید.", bot_token=bot_token)
        return

    if cb_data.startswith("prod_"):
        raw_id = cb_data.replace("prod_", "")
        if not raw_id.isdigit():
            answer_callback_query(cb_id, bot_token)
            return

        prod_id = int(raw_id)
        product = database.get_product_by_id(prod_id, store_id=store_id)
        if product is None:
            answer_callback_query(cb_id, bot_token, "محصول یافت نشد")
            send_telegram_message(chat_id, "این محصول دیگر در فروشگاه موجود نیست.", bot_token=bot_token)
            return

        if product["stock"] <= 0:
            answer_callback_query(cb_id, bot_token, "موجودی تمام شده است")
            send_telegram_message(chat_id, f"متاسفانه موجودی «{product['name']}» تمام شده است.", bot_token=bot_token)
            return

        answer_callback_query(cb_id, bot_token, f"{product['name']} انتخاب شد")

        color_list = product["color_list"]
        if len(color_list) > 0:
            database.start_checkout_session(customer_key, prod_id, quantity=1, initial_step="ask_color", store_id=store_id)
            color_kb = build_colors_inline_keyboard(color_list)
            msg = (
                f"محصول انتخابی: {product['name']}\n"
                f"قیمت واحد: {product['price']:,} تومان | موجودی: {product['stock']} عدد\n\n"
                "مرحله ۲: لطفا رنگ مورد نظر خود را از دکمه‌های شیشه‌ای زیر انتخاب کنید:"
            )
            send_telegram_message(chat_id, msg, inline_keyboard=color_kb, bot_token=bot_token)
            return

        database.start_checkout_session(customer_key, prod_id, quantity=1, initial_step="ask_size", store_id=store_id)
        database.update_checkout_step(customer_key, "ask_size", "selected_color", "تک‌رنگ", store_id=store_id)
        proceed_to_size_or_quantity(chat_id, customer_key, product, store_id, bot_token)
        return

    if cb_data.startswith("color_"):
        session_data = database.get_checkout_session(customer_key, store_id=store_id)
        if session_data is None or session_data["step"] != "ask_color":
            answer_callback_query(cb_id, bot_token, "لطفا ابتدا محصول را انتخاب کنید")
            send_products_step(chat_id, store_id, bot_token, "نشست خرید منقضی شده است. لطفا دوباره محصول را انتخاب کنید:")
            return

        raw_idx = cb_data.replace("color_", "")
        if not raw_idx.isdigit():
            answer_callback_query(cb_id, bot_token)
            return

        color_idx = int(raw_idx)
        product = database.get_product_by_id(session_data["product_id"], store_id=store_id)
        if product is None:
            database.clear_checkout_session(customer_key, store_id=store_id)
            answer_callback_query(cb_id, bot_token, "محصول یافت نشد")
            return

        color_list = product["color_list"]
        if color_idx < 0 or color_idx >= len(color_list):
            answer_callback_query(cb_id, bot_token, "رنگ نامعتبر است")
            return

        chosen_color = color_list[color_idx]
        database.update_checkout_step(customer_key, "ask_size", "selected_color", chosen_color, store_id=store_id)
        answer_callback_query(cb_id, bot_token, f"رنگ {chosen_color} انتخاب شد")

        send_telegram_message(chat_id, f"رنگ انتخابی: {chosen_color} ✅", bot_token=bot_token)
        proceed_to_size_or_quantity(chat_id, customer_key, product, store_id, bot_token)
        return

    if cb_data.startswith("size_"):
        session_data = database.get_checkout_session(customer_key, store_id=store_id)
        if session_data is None or session_data["step"] != "ask_size":
            answer_callback_query(cb_id, bot_token, "لطفا ابتدا محصول و رنگ را انتخاب کنید")
            send_products_step(chat_id, store_id, bot_token, "نشست خرید منقضی شده است. لطفا دوباره محصول را انتخاب کنید:")
            return

        raw_idx = cb_data.replace("size_", "")
        if not raw_idx.isdigit():
            answer_callback_query(cb_id, bot_token)
            return

        size_idx = int(raw_idx)
        product = database.get_product_by_id(session_data["product_id"], store_id=store_id)
        if product is None:
            database.clear_checkout_session(customer_key, store_id=store_id)
            answer_callback_query(cb_id, bot_token, "محصول یافت نشد")
            return

        size_list = product["size_list"]
        if size_idx < 0 or size_idx >= len(size_list):
            answer_callback_query(cb_id, bot_token, "سایز نامعتبر است")
            return

        chosen_size = size_list[size_idx]
        database.update_checkout_step(customer_key, "ask_quantity", "selected_size", chosen_size, store_id=store_id)
        answer_callback_query(cb_id, bot_token, f"سایز {chosen_size} انتخاب شد")

        msg = (
            f"سایز انتخابی: {chosen_size} ✅\n\n"
            f"مرحله ۴: لطفا تعداد مورد نظر خود از «{product['name']}» را به عدد وارد کنید "
            f"(موجودی انبار: {product['stock']} عدد):"
        )
        send_telegram_message(chat_id, msg, bot_token=bot_token)
        return

    answer_callback_query(cb_id, bot_token)


def format_orders_message(customer_id, store_id):
    orders = database.get_orders_by_customer(customer_id, store_id=store_id)
    if len(orders) == 0:
        return "شما هنوز هیچ سفارشی در این فروشگاه ثبت نکرده‌اید."

    lines = ["آخرین سفارش‌های شما:", ""]

    for item in orders:
        prod = database.get_product_by_id(item["product_id"], store_id=store_id)
        prod_name = prod["name"] if prod is not None else "محصول"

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


def handle_single_update(update_item, store_id, bot_token):
    callback_obj = update_item.get("callback_query")
    if isinstance(callback_obj, dict):
        handle_callback_query(callback_obj, store_id, bot_token)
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
        send_telegram_message(chat_id, "لطفا پیام خود را به صورت متنی ارسال کنید.", bot_token=bot_token)
        return

    clean_text = incoming_text.strip()
    customer_key = f"tg_{chat_id}"

    if clean_text == "/start":
        database.clear_checkout_session(customer_key, store_id=store_id)
        store = database.get_store_by_id(store_id)
        store_title = store["store_name"] if store is not None else "فروشگاه"
        first_name = chat_obj.get("first_name", "دوست عزیز")
        custom_welcome = str(store.get("welcome_message", "")).strip() if store is not None else ""

        if custom_welcome != "":
            intro_line = custom_welcome.replace("{name}", first_name).replace("{store}", store_title)
        else:
            intro_line = f"سلام {first_name}!\nبه ربات «{store_title}» خوش آمدید."

        welcome_text = (
            f"{intro_line}\n\n"
            "دستورات سریع:\n"
            "/buy - شروع خرید و انتخاب محصول\n"
            "/orders - پیگیری سفارش‌های شما\n\n"
            "مرحله ۱: محصول مورد نظر خود را از دکمه‌های شیشه‌ای زیر انتخاب کنید:"
        )
        send_products_step(chat_id, store_id, bot_token, header_text=welcome_text)
        return

    if clean_text == "/products" or clean_text == "/buy":
        database.clear_checkout_session(customer_key, store_id=store_id)
        send_products_step(chat_id, store_id, bot_token)
        return

    if clean_text == "/orders":
        orders_msg = format_orders_message(customer_key, store_id)
        send_telegram_message(chat_id, orders_msg, bot_token=bot_token)
        return

    active_session = database.get_checkout_session(customer_key, store_id=store_id)
    if active_session is not None:
        send_typing_action(chat_id, bot_token)
        step_reply = sales_agent.process_customer_message(customer_key, clean_text, store_id=store_id)
        send_telegram_message(chat_id, step_reply, bot_token=bot_token)
        return

    send_typing_action(chat_id, bot_token)
    ai_reply = sales_agent.process_customer_message(customer_key, clean_text, store_id=store_id)
    keyboard = build_products_inline_keyboard(store_id)
    if len(keyboard) > 0:
        send_telegram_message(chat_id, ai_reply, inline_keyboard=keyboard, bot_token=bot_token)
    else:
        send_telegram_message(chat_id, ai_reply, bot_token=bot_token)


def poll_store_bot_worker(store_id, store_slug, bot_token, stop_event):
    print(f"[Bot Worker Started] Store #{store_id} ({store_slug})")
    last_update_id = 0

    while not stop_event.is_set():
        url = build_bot_api_url("getUpdates", bot_token)
        params = {
            "timeout": 20
        }
        if last_update_id > 0:
            params["offset"] = last_update_id + 1

        try:
            response = requests.get(url, params=params, proxies=build_proxies_dict(), timeout=30)
            payload = response.json()

            if payload.get("ok") is True:
                updates_list = payload.get("result", [])
                for upd in updates_list:
                    upd_id = upd.get("update_id", 0)
                    if upd_id > last_update_id:
                        last_update_id = upd_id
                    handle_single_update(upd, store_id, bot_token)
            else:
                print(f"[Bot Worker Error] Store #{store_id}:", payload)
                time.sleep(5)
        except Exception as exc:
            if not stop_event.is_set():
                print(f"[Bot Connection Error] Store #{store_id}:", str(exc))
                time.sleep(4)

    print(f"[Bot Worker Stopped] Store #{store_id} ({store_slug})")


def run_bot_polling():
    database.init_db()

    reminder_thread = threading.Thread(
        target=cart_reminder.start_reminder_background_loop,
        args=(30,),
        daemon=True
    )
    reminder_thread.start()

    print("Multi-Tenant Telegram Bot Manager started...")
    active_workers = {}

    while True:
        try:
            stores = database.get_all_stores_internal()
            valid_store_ids = set()

            for st in stores:
                st_id = st["id"]
                st_slug = st["slug"]
                token = str(st["telegram_bot_token"] or "").strip()

                if st["is_active"] == 1 and token != "" and "your_" not in token:
                    valid_store_ids.add(st_id)
                    existing = active_workers.get(st_id)

                    if existing is None:
                        stop_ev = threading.Event()
                        th = threading.Thread(
                            target=poll_store_bot_worker,
                            args=(st_id, st_slug, token, stop_ev),
                            daemon=True
                        )
                        th.start()
                        active_workers[st_id] = {
                            "token": token,
                            "stop_event": stop_ev,
                            "thread": th
                        }
                    elif existing["token"] != token:
                        existing["stop_event"].set()
                        stop_ev = threading.Event()
                        th = threading.Thread(
                            target=poll_store_bot_worker,
                            args=(st_id, st_slug, token, stop_ev),
                            daemon=True
                        )
                        th.start()
                        active_workers[st_id] = {
                            "token": token,
                            "stop_event": stop_ev,
                            "thread": th
                        }

            for tracked_id in list(active_workers.keys()):
                if tracked_id not in valid_store_ids:
                    active_workers[tracked_id]["stop_event"].set()
                    del active_workers[tracked_id]

        except Exception as exc:
            print("Bot manager sync error:", str(exc))

        time.sleep(10)


if __name__ == "__main__":
    run_bot_polling()