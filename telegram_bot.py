import os
import time
import json
import requests
import config
import database
import sales_agent
import cart_reminder


def resolve_bot_token(bot_token=None):
    token = str(bot_token or "").strip()
    if token == "":
        token = config.get_live_telegram_token()
    return token


def send_telegram_message(chat_id, text, reply_markup=None, bot_token=None):
    token = resolve_bot_token(bot_token)
    if token == "" or "your_" in token:
        return False

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text
    }
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup

    try:
        response = requests.post(url, json=payload, timeout=15)
        data = response.json()
        return bool(data.get("ok"))
    except Exception:
        return False


def send_seller_order_alert(store, order, event_type="paid"):
    if store is None or order is None:
        return False

    bot_token = resolve_bot_token(store.get("telegram_bot_token", ""))
    seller_chat_id = str(store.get("owner_telegram_chat_id", "")).strip()
    if bot_token == "" or "your_" in bot_token or seller_chat_id == "":
        return False

    channel_label = "ربات تلگرام" if str(order["customer_id"]).startswith("tg_") else "وب‌سایت فروشگاه"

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
            c_lbl = it["selected_color"] if it.get("selected_color") else "-"
            s_lbl = it["selected_size"] if it.get("selected_size") else "-"
            item_lines.append(
                f"{idx}. {it['product_name']} | رنگ: {c_lbl} | سایز: {s_lbl} | تعداد: {it['quantity']} عدد ({it['line_total']:,} تومان)"
            )
    else:
        product = database.get_product_by_id(order["product_id"], store_id=store["id"])
        prod_name = product["name"] if product is not None else "محصول"
        color_label = order["selected_color"] if order["selected_color"] != "" else "-"
        size_label = order["selected_size"] if order["selected_size"] != "" else "-"
        item_lines.append(
            f"1. {prod_name} | رنگ: {color_label} | سایز: {size_label} | تعداد: {order['quantity']} عدد"
        )

    items_block = "\n".join(item_lines)
    shipping_line = f"{order['shipping_cost']:,} تومان" if order.get("shipping_cost", 0) > 0 else "رایگان"
    discount_line = ""
    if order.get("discount_code") and order.get("discount_amount", 0) > 0:
        discount_line = f"\nکد تخفیف ({order['discount_code']}): {order['discount_amount']:,}- تومان"

    alert_text = (
        f"{header_line}\n"
        f"فروشگاه: {store['store_name']} | کانال: {channel_label}\n"
        f"{status_line}\n\n"
        f"اقلام سفارش ({len(item_lines)} ردیف):\n"
        f"{items_block}\n\n"
        f"هزینه ارسال: {shipping_line}{discount_line}\n"
        f"مبلغ کل: {order['total_amount']:,} تومان\n\n"
        f"مشخصات گیرنده:\n"
        f"نام: {order['recipient_name'] or '-'}\n"
        f"موبایل: {order['phone_number'] or '-'}\n"
        f"مقصد: استان {order['province'] or '-'} - شهر {order['city'] or '-'}\n"
        f"آدرس: {order['shipping_address'] or '-'}\n"
        f"کد پستی: {order['postal_code'] or '-'}"
    )

    return send_telegram_message(seller_chat_id, alert_text, bot_token=bot_token)


def send_telegram_photo(chat_id, image_url, caption="", reply_markup=None, bot_token=None):
    token = resolve_bot_token(bot_token)
    if token == "" or "your_" in token:
        return False

    clean_image = str(image_url or "").strip()
    if clean_image == "":
        return send_telegram_message(chat_id, caption, reply_markup=reply_markup, bot_token=token)

    safe_caption = caption[:1020] if len(caption) > 1020 else caption
    url = f"https://api.telegram.org/bot{token}/sendPhoto"

    if clean_image.startswith("/static/"):
        rel_path = clean_image.replace("/static/", "", 1).lstrip("/\\")
        local_file_path = os.path.join("frontend", rel_path)
        if os.path.isfile(local_file_path):
            form_data = {
                "chat_id": str(chat_id),
                "caption": safe_caption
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
            except Exception:
                pass

    full_photo_url = clean_image
    if clean_image.startswith("/"):
        full_photo_url = f"{config.BASE_URL.rstrip('/')}{clean_image}"

    payload = {
        "chat_id": chat_id,
        "photo": full_photo_url,
        "caption": safe_caption
    }
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup

    try:
        response = requests.post(url, json=payload, timeout=20)
        data = response.json()
        if data.get("ok"):
            return True
    except Exception:
        pass

    return send_telegram_message(chat_id, caption, reply_markup=reply_markup, bot_token=token)


def answer_callback_query(callback_query_id, text="", bot_token=None):
    token = resolve_bot_token(bot_token)
    if token == "" or "your_" in token:
        return

    url = f"https://api.telegram.org/bot{token}/answerCallbackQuery"
    payload = {"callback_query_id": callback_query_id}
    if text != "":
        payload["text"] = text
    try:
        requests.post(url, json=payload, timeout=10)
    except Exception:
        pass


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
        if it["selected_color"]:
            meta.append(f"رنگ: {it['selected_color']}")
        if it["selected_size"]:
            meta.append(f"سایز: {it['selected_size']}")
        meta_str = f" ({' | '.join(meta)})" if meta else ""
        lines.append(
            f"{idx}. {it['product_name']}{meta_str} — {it['quantity']} × {it['unit_price']:,} = {it['line_total']:,} تومان"
        )
        subtotal = subtotal + it["line_total"]
        total_units = total_units + it["quantity"]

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
    bot_token = store["telegram_bot_token"]
    cq_id = callback_query.get("id", "")
    data_str = callback_query.get("data", "")
    msg = callback_query.get("message", {})
    chat_id = msg.get("chat", {}).get("id")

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
        raw_cid = data_str.replace("cart_del_", "")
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

        raw_id = data_str.replace("buy_prod_", "")
        if not raw_id.isdigit():
            return

        prod_id = int(raw_id)
        product = database.get_product_by_id(prod_id, store_id=store_id)
        if product is None or product["stock"] <= 0:
            send_telegram_message(chat_id, "این محصول در حال حاضر ناموجود است.", bot_token=bot_token)
            return

        color_list = product["color_list"]
        size_list = product["size_list"]
        desc_line = f"\nتوضیحات: {product['description']}" if product["description"] != "" else ""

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

        if product.get("image_url", "") != "":
            send_telegram_photo(
                chat_id=chat_id,
                image_url=product["image_url"],
                caption=caption_text,
                reply_markup=kb,
                bot_token=bot_token
            )
        else:
            send_telegram_message(chat_id, caption_text, reply_markup=kb, bot_token=bot_token)
        return

    if data_str.startswith("sel_color_"):
        parts = data_str.replace("sel_color_", "").split("_")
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
        parts = data_str.replace("sel_size_", "").split("_")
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
    bot_token = store["telegram_bot_token"]
    chat_id = message_obj.get("chat", {}).get("id")
    text = str(message_obj.get("text", "")).strip()
    first_name = message_obj.get("from", {}).get("first_name", "مشتری عزیز")

    if chat_id is None or text == "":
        return

    customer_id = f"tg_{chat_id}"

    if text == "/myid" or text == "/id":
        id_msg = (
            f"شناسه عددی چت تلگرام شما (Chat ID):\n{chat_id}\n\n"
            "اگر مدیر این فروشگاه هستید، این عدد را در بخش «تنظیمات فروشگاه و اعلان تلگرام» در داشبورد وارد کنید تا سفارش‌های جدید به صورت آنی برایتان ارسال شوند."
        )
        send_telegram_message(chat_id, id_msg, bot_token=bot_token)
        return

    if text == "/cart" or text == "سبد خرید":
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

    if text == "/start":
        database.clear_checkout_session(customer_id, store_id=store_id)
        cart_items = database.get_customer_cart(store_id, customer_id)
        custom_welcome = store.get("welcome_message", "").strip()
        if custom_welcome != "":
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

    if text == "/buy" or text == "/products" or text == "خرید":
        database.clear_checkout_session(customer_id, store_id=store_id)
        cart_items = database.get_customer_cart(store_id, customer_id)
        kb = build_products_keyboard(store_id=store_id, cart_count=len(cart_items))
        if kb is None:
            send_telegram_message(chat_id, "در حال حاضر محصولی در این فروشگاه ثبت نشده است.", bot_token=bot_token)
        else:
            send_telegram_message(chat_id, "محصول مورد نظر خود را برای افزودن به سبد خرید انتخاب کنید:", reply_markup=kb, bot_token=bot_token)
        return

    if text == "/orders" or text == "سفارشات من":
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
            track_part = f"\nکد رهگیری پست: {o['tracking_code']} (tracking.post.ir)" if o["tracking_code"] else ""
            lines.append(
                f"• سفارش #{o['id']} | {items_desc} | "
                f"{o['total_amount']:,} تومان | وضعیت: {f_text}{track_part}"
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

                if prod.get("image_url", "") != "" and active_sess["step"] in ("ask_color", "ask_size", "ask_quantity"):
                    send_telegram_photo(
                        chat_id=chat_id,
                        image_url=prod["image_url"],
                        caption=reply_text,
                        reply_markup=kb,
                        bot_token=bot_token
                    )
                    return

    if kb is None and active_sess is None:
        kb = build_products_keyboard(store_id=store_id, cart_count=len(cart_items))

    send_telegram_message(chat_id, reply_text, reply_markup=kb, bot_token=bot_token)


def run_polling_loop():
    database.init_db()
    offsets_by_store = {}
    last_reminder_check = 0.0

    print("Chat2Cart Multi-Tenant Telegram Bot Worker started...")

    while True:
        try:
            stores = database.get_all_stores_internal()
            for st in stores:
                if st["is_active"] != 1:
                    continue

                token = str(st.get("telegram_bot_token", "")).strip()
                if token == "" or "your_" in token or len(token) < 15:
                    continue

                st_id = st["id"]
                current_offset = offsets_by_store.get(st_id, 0)
                url = f"https://api.telegram.org/bot{token}/getUpdates"
                params = {
                    "offset": current_offset,
                    "timeout": 5
                }

                try:
                    resp = requests.get(url, params=params, timeout=10)
                    payload = resp.json()
                    if payload.get("ok"):
                        for update in payload.get("result", []):
                            upd_id = update.get("update_id", 0)
                            offsets_by_store[st_id] = upd_id + 1

                            if "callback_query" in update:
                                handle_callback_query(update["callback_query"], st)
                            elif "message" in update:
                                handle_text_message(update["message"], st)
                except Exception:
                    pass

            now_ts = time.time()
            if now_ts - last_reminder_check >= 60:
                cart_reminder.check_and_send_abandoned_reminders()
                last_reminder_check = now_ts

        except Exception:
            time.sleep(3)

        time.sleep(1)


if __name__ == "__main__":
    run_polling_loop()