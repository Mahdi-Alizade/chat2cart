import json
from openai import OpenAI
import config
import database
import zarinpal


def normalize_digits(raw_text):
    digit_map = {
        "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4",
        "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9",
        "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
        "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9"
    }
    converted = raw_text
    for src_char, dst_char in digit_map.items():
        converted = converted.replace(src_char, dst_char)
    return converted


def validate_mobile_number(raw_phone):
    cleaned = normalize_digits(raw_phone)
    cleaned = cleaned.replace(" ", "").replace("-", "").replace("+", "")

    if cleaned.startswith("989") and len(cleaned) == 12:
        cleaned = "0" + cleaned[2:]

    if cleaned.isdigit() and cleaned.startswith("09") and len(cleaned) == 11:
        return cleaned

    return ""


def validate_postal_code(raw_postal):
    cleaned = normalize_digits(raw_postal)
    cleaned = cleaned.replace(" ", "").replace("-", "")

    if cleaned.isdigit() and len(cleaned) == 10:
        return cleaned

    return ""


def parse_positive_quantity(raw_text):
    normalized = normalize_digits(raw_text)
    cleaned = normalized.replace("تا", " ").replace("عدد", " ").strip()
    if cleaned.isdigit():
        num_val = int(cleaned)
        if num_val > 0:
            return num_val

    parts = cleaned.split(" ")
    for p in parts:
        token = p.strip()
        if token.isdigit():
            num_val = int(token)
            if num_val > 0:
                return num_val

    return 0


def build_catalog_text(store_id=1):
    products = database.get_all_products(store_id=store_id)
    if len(products) == 0:
        return "در حال حاضر هیچ محصولی در انبار این فروشگاه ثبت نشده است."

    lines = []
    for p in products:
        colors_str = p["colors"] if p["colors"] != "" else "تک‌رنگ"
        sizes_str = p["sizes"] if p["sizes"] != "" else "تک‌سایز"
        line = (
            f"کد محصول: {p['id']} | نام: {p['name']} | قیمت: {p['price']} تومان | "
            f"موجودی: {p['stock']} عدد | رنگ‌ها: {colors_str} | سایزها: {sizes_str} | توضیحات: {p['description']}"
        )
        lines.append(line)

    return "\n".join(lines)


def build_shipping_policy_text(store):
    if store is None:
        return "هزینه ارسال: رایگان"

    fee = store.get("shipping_fee", 0) or 0
    threshold = store.get("free_shipping_threshold", 0) or 0

    if fee <= 0:
        return "هزینه ارسال: رایگان برای تمام سفارش‌ها"
    if threshold > 0:
        return f"هزینه ارسال پستی: {fee:,} تومان (ارسال رایگان برای خریدهای بالای {threshold:,} تومان)"
    return f"هزینه ارسال پستی: {fee:,} تومان"


def build_system_prompt(store_id=1):
    store = database.get_store_by_id(store_id)
    store_title = store["store_name"] if store is not None else "فروشگاه آنلاین"
    catalog_info = build_catalog_text(store_id=store_id)
    shipping_info = build_shipping_policy_text(store)
    prompt = (
        f"تو دستیار فروش مودب و حرفه‌ای «{store_title}» هستی.\n"
        f"{shipping_info}\n"
        "فقط بر اساس لیست محصولات زیر به سوالات مشتری پاسخ بده:\n"
        f"{catalog_info}\n\n"
        "قوانین:\n"
        "1. کوتاه و محترمانه به زبان فارسی بنویس.\n"
        "2. برای ثبت سفارش، مشتری را راهنمایی کن که از دکمه‌های شیشه‌ای محصول مورد نظرش را انتخاب کند.\n"
        '3. در انتهای پیام خود همیشه بنویس: ###ORDER_JSON### {"ready_to_buy": false}'
    )
    return prompt


def parse_llm_response(raw_output):
    marker = "###ORDER_JSON###"
    if marker not in raw_output:
        return {
            "reply_text": raw_output.strip(),
            "order_intent": {"ready_to_buy": False}
        }

    parts = raw_output.split(marker, 1)
    clean_text = parts[0].strip()
    json_part = parts[1].strip()

    order_data = {"ready_to_buy": False}
    try:
        loaded = json.loads(json_part)
        if isinstance(loaded, dict):
            order_data = loaded
    except Exception:
        order_data = {"ready_to_buy": False}

    return {
        "reply_text": clean_text,
        "order_intent": order_data
    }


def finalize_order_and_payment(
    customer_id,
    product_id,
    qty,
    selected_color,
    selected_size,
    recipient_name,
    phone_number,
    province,
    city,
    shipping_address,
    postal_code,
    store_id=1,
    discount_code=""
):
    can_order, quota_reason = database.check_store_can_accept_order(store_id)
    if not can_order:
        return quota_reason

    store = database.get_store_by_id(store_id)
    if store is None:
        return "اطلاعات این فروشگاه در سیستم یافت نشد."

    product = database.get_product_by_id(product_id, store_id=store_id)
    if product is None:
        return "متاسفانه محصول انتخابی دیگر در این فروشگاه موجود نیست."

    if product["stock"] < qty:
        return f"متاسفانه موجودی فعلی {product['name']} به {product['stock']} عدد کاهش یافته و امکان ثبت {qty} عدد وجود ندارد."

    subtotal_price = product["price"] * qty
    applied_code = ""
    applied_discount = 0
    net_items_price = subtotal_price

    if str(discount_code or "").strip() != "":
        disc_res = database.validate_discount_code(store_id, discount_code, subtotal_price)
        if disc_res.get("ok") is True:
            applied_code = disc_res["code"]
            applied_discount = disc_res["discount_amount"]
            net_items_price = disc_res["final_amount"]

    shipping_cost = database.calculate_shipping_cost(store, net_items_price)
    final_price = net_items_price + shipping_cost

    order_id = database.create_order(
        customer_id=customer_id,
        product_id=product_id,
        quantity=qty,
        total_amount=final_price,
        selected_color=selected_color,
        selected_size=selected_size,
        recipient_name=recipient_name,
        phone_number=phone_number,
        province=province,
        city=city,
        shipping_address=shipping_address,
        postal_code=postal_code,
        store_id=store_id,
        discount_code=applied_code,
        discount_amount=applied_discount,
        shipping_cost=shipping_cost
    )

    callback = f"{config.BASE_URL}/payment/callback"
    desc = f"{store['store_name']} - سفارش #{order_id} - {product['name']} ({qty} عدد)"

    payment_res = zarinpal.create_payment_link(
        amount_toman=final_price,
        description=desc,
        callback_url=callback,
        merchant_id=store["zarinpal_merchant_id"],
        is_sandbox=bool(store["zarinpal_sandbox"])
    )

    if payment_res.get("ok") is True:
        auth_code = payment_res.get("authority", "")
        pay_link = payment_res.get("payment_url", "")
        database.set_order_authority(order_id, auth_code)

        color_label = selected_color if selected_color != "" else "-"
        size_label = selected_size if selected_size != "" else "-"
        shipping_label = f"{shipping_cost:,} تومان" if shipping_cost > 0 else "رایگان"

        price_lines = f"مبلغ محصولات: {subtotal_price:,} تومان\n"
        if applied_discount > 0:
            price_lines = price_lines + f"کد تخفیف ({applied_code}): {applied_discount:,}- تومان\n"
        price_lines = price_lines + (
            f"هزینه ارسال پستی: {shipping_label}\n"
            f"مبلغ قابل پرداخت: {final_price:,} تومان\n\n"
        )

        invoice_msg = (
            f"سفارش شما در «{store['store_name']}» ثبت شد (شماره سفارش: #{order_id})\n\n"
            f"محصول: {product['name']}\n"
            f"رنگ: {color_label} | سایز: {size_label} | تعداد: {qty} عدد\n"
            f"گیرنده: {recipient_name}\n"
            f"تلفن همراه: {phone_number}\n"
            f"استان: {province}\n"
            f"شهر: {city}\n"
            f"آدرس: {shipping_address}\n"
            f"کد پستی: {postal_code}\n"
            f"{price_lines}"
            f"لینک پرداخت آنلاین:\n{pay_link}"
        )
        return invoice_msg

    err_detail = payment_res.get("error", "")
    return f"سفارش #{order_id} ثبت شد اما در ساخت لینک درگاه خطا رخ داد:\n{err_detail}"


def handle_active_checkout(customer_id, user_message, session_data, store_id=1):
    clean_input = user_message.strip()

    if clean_input == "لغو" or clean_input == "انصراف" or clean_input == "/cancel":
        database.clear_checkout_session(customer_id, store_id=store_id)
        return "فرآیند خرید لغو شد. برای مشاهده مجدد محصولات دستور /buy را ارسال کنید."

    current_step = session_data["step"]

    if current_step == "ask_color":
        return "لطفا رنگ مورد نظر خود را از بین دکمه‌های شیشه‌ای بالا انتخاب کنید (یا عبارت «لغو» را بفرستید)."

    if current_step == "ask_size":
        return "لطفا سایز مورد نظر خود را از بین دکمه‌های شیشه‌ای بالا انتخاب کنید (یا عبارت «لغو» را بفرستید)."

    if current_step == "ask_quantity":
        qty_val = parse_positive_quantity(clean_input)
        if qty_val <= 0:
            return "لطفا تعداد محصول را فقط به صورت عدد وارد کنید (مثلا: 1 یا 2):"

        product = database.get_product_by_id(session_data["product_id"], store_id=store_id)
        if product is None:
            database.clear_checkout_session(customer_id, store_id=store_id)
            return "محصول انتخابی یافت نشد. لطفا دوباره از لیست محصولات انتخاب کنید."

        if qty_val > product["stock"]:
            return f"موجودی انبار برای این محصول فقط {product['stock']} عدد است. لطفا تعدادی بین 1 تا {product['stock']} وارد کنید:"

        database.update_checkout_step(customer_id, "ask_name", "quantity", qty_val, store_id=store_id)
        return (
            f"تعداد {qty_val} عدد ثبت شد.\n\n"
            "مرحله ۵: لطفا نام و نام خانوادگی گیرنده را بنویسید:"
        )

    if current_step == "ask_name":
        if len(clean_input) < 3:
            return "نام وارد شده خیلی کوتاه است. لطفا نام و نام خانوادگی کامل گیرنده را وارد کنید:"

        database.update_checkout_step(customer_id, "ask_phone", "recipient_name", clean_input, store_id=store_id)
        return (
            "ثبت شد.\n\n"
            "مرحله ۶: لطفا شماره تلفن همراه گیرنده را وارد کنید (مثلا: 09123456789):"
        )

    if current_step == "ask_phone":
        valid_phone = validate_mobile_number(clean_input)
        if valid_phone == "":
            return "شماره تلفن همراه معتبر نیست. لطفا شماره ۱۱ رقمی که با 09 شروع می‌شود را وارد کنید:"

        database.update_checkout_step(customer_id, "ask_province", "phone_number", valid_phone, store_id=store_id)
        return (
            "ثبت شد.\n\n"
            "مرحله ۷: لطفا فقط نام استان را بنویسید (مثلا: تهران، اردبیل، اصفهان):"
        )

    if current_step == "ask_province":
        if len(clean_input) < 2 or len(clean_input) > 35:
            return "لطفا فقط نام استان را کوتاه و دقیق بنویسید (مثلا: اردبیل):"

        database.update_checkout_step(customer_id, "ask_city", "province", clean_input, store_id=store_id)
        return (
            "ثبت شد.\n\n"
            "مرحله ۸: لطفا فقط نام شهر را بنویسید (مثلا: اردبیل، کرج، شیراز):"
        )

    if current_step == "ask_city":
        if len(clean_input) < 2 or len(clean_input) > 35:
            return "لطفا فقط نام شهر را کوتاه و دقیق بنویسید (مثلا: اردبیل):"

        database.update_checkout_step(customer_id, "ask_address", "city", clean_input, store_id=store_id)
        return (
            "ثبت شد.\n\n"
            "مرحله ۹: لطفا آدرس کامل پستی (خیابان، کوچه، پلاک و واحد) را بنویسید:"
        )

    if current_step == "ask_address":
        if len(clean_input) < 6:
            return "آدرس وارد شده خیلی کوتاه است. لطفا خیابان، کوچه و پلاک را کامل‌تر بنویسید:"

        database.update_checkout_step(customer_id, "ask_postal", "shipping_address", clean_input, store_id=store_id)
        return (
            "ثبت شد.\n\n"
            "مرحله ۱۰: لطفا کد پستی ۱۰ رقمی را بدون خط تیره وارد کنید:"
        )

    if current_step == "ask_postal":
        valid_postal = validate_postal_code(clean_input)
        if valid_postal == "":
            return "کد پستی باید دقیقاً ۱۰ رقم عددی باشد. لطفا کد پستی ۱۰ رقمی را مجددا وارد کنید:"

        database.update_checkout_step(customer_id, "ask_discount", "postal_code", valid_postal, store_id=store_id)
        return (
            "کد پستی ثبت شد.\n\n"
            "مرحله ۱۱ (آخر): اگر کد تخفیف دارید وارد کنید، در غیر این صورت کلمه «ندارم» را بفرستید:"
        )

    if current_step == "ask_discount":
        skip_words = ["ندارم", "خیر", "نه", "رد", "skip", "/skip", "-"]
        chosen_code = ""

        if clean_input.lower() not in skip_words:
            product = database.get_product_by_id(session_data["product_id"], store_id=store_id)
            if product is None:
                database.clear_checkout_session(customer_id, store_id=store_id)
                return "محصول انتخابی یافت نشد. لطفا دوباره از لیست محصولات انتخاب کنید."

            subtotal = product["price"] * session_data["quantity"]
            check_res = database.validate_discount_code(store_id, clean_input, subtotal)
            if not check_res.get("ok"):
                return f"{check_res.get('message', 'کد تخفیف نامعتبر است.')}\nلطفا کد تخفیف معتبر دیگری وارد کنید یا عبارت «ندارم» را بفرستید:"

            chosen_code = check_res["code"]

        prod_id = session_data["product_id"]
        qty = session_data["quantity"]
        sel_color = session_data["selected_color"]
        sel_size = session_data["selected_size"]
        rec_name = session_data["recipient_name"]
        rec_phone = session_data["phone_number"]
        rec_province = session_data["province"]
        rec_city = session_data["city"]
        rec_address = session_data["shipping_address"]
        rec_postal = session_data["postal_code"]

        database.clear_checkout_session(customer_id, store_id=store_id)

        final_invoice = finalize_order_and_payment(
            customer_id=customer_id,
            product_id=prod_id,
            qty=qty,
            selected_color=sel_color,
            selected_size=sel_size,
            recipient_name=rec_name,
            phone_number=rec_phone,
            province=rec_province,
            city=rec_city,
            shipping_address=rec_address,
            postal_code=rec_postal,
            store_id=store_id,
            discount_code=chosen_code
        )
        return final_invoice

    database.clear_checkout_session(customer_id, store_id=store_id)
    return "خطایی در مراحل خرید رخ داد. لطفا دوباره از لیست محصولات انتخاب کنید."


def process_customer_message(customer_id, user_message, store_id=1):
    database.save_chat_message(customer_id, "user", user_message, store_id=store_id)

    active_session = database.get_checkout_session(customer_id, store_id=store_id)
    if active_session is not None:
        step_reply = handle_active_checkout(customer_id, user_message, active_session, store_id=store_id)
        database.save_chat_message(customer_id, "assistant", step_reply, store_id=store_id)
        return step_reply

    api_key = config.get_live_openai_key()
    if api_key == "" or "your_" in api_key or api_key.lower() == "mock":
        guide_msg = "برای شروع خرید، یکی از محصولات زیر را از دکمه‌های شیشه‌ای انتخاب کنید:"
        database.save_chat_message(customer_id, "assistant", guide_msg, store_id=store_id)
        return guide_msg

    client = OpenAI(
        api_key=api_key,
        base_url=config.get_live_openai_base_url()
    )

    history = database.get_recent_chat_history(customer_id, limit=8, store_id=store_id)

    messages_for_llm = [
        {"role": "system", "content": build_system_prompt(store_id=store_id)}
    ]
    for h in history:
        messages_for_llm.append(h)

    try:
        completion = client.chat.completions.create(
            model=config.get_live_openai_model(),
            messages=messages_for_llm,
            temperature=0.4
        )
        raw_reply = completion.choices[0].message.content
        parsed = parse_llm_response(raw_reply)
        final_reply = parsed["reply_text"]
    except Exception:
        final_reply = "برای مشاهده لیست محصولات و شروع خرید، از دکمه‌های شیشه‌ای زیر استفاده کنید:"

    database.save_chat_message(customer_id, "assistant", final_reply, store_id=store_id)
    return final_reply