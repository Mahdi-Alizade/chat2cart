import json
import re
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
    converted = str(raw_text or "")
    for src_char, dst_char in digit_map.items():
        converted = converted.replace(src_char, dst_char)
    return converted


def normalize_persian_text(raw_text):
    text = normalize_digits(raw_text).lower()
    char_map = {
        "ي": "ی",
        "ك": "ک",
        "ة": "ه",
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "\u200c": " "
    }
    for src_char, dst_char in char_map.items():
        text = text.replace(src_char, dst_char)
    text = re.sub(r"\s+", " ", text).strip()
    return text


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
    normalized = normalize_persian_text(raw_text)
    word_numbers = {
        "یک": 1,
        "یه": 1,
        "دو": 2,
        "سه": 3,
        "چهار": 4,
        "پنج": 5,
        "شش": 6,
        "هفت": 7,
        "هشت": 8,
        "نه": 9,
        "ده": 10
    }

    cleaned = normalized.replace("تا", " ").replace("عدد", " ").replace("دونه", " ").strip()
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
        if token in word_numbers:
            return word_numbers[token]

    return 0


def match_option_from_list(raw_value, available_options):
    if not raw_value or not available_options:
        return ""

    norm_input = normalize_persian_text(raw_value)
    if norm_input == "":
        return ""

    for opt in available_options:
        if normalize_persian_text(opt) == norm_input:
            return opt

    for opt in available_options:
        norm_opt = normalize_persian_text(opt)
        if norm_opt in norm_input or norm_input in norm_opt:
            return opt

    return ""


def find_complementary_product(primary_product_id, store_id=1, preferred_product_id=None):
    all_products = database.get_all_products(store_id=store_id)
    in_stock_others = [
        p for p in all_products
        if p["id"] != primary_product_id and p["stock"] > 0
    ]

    if len(in_stock_others) == 0:
        return None

    if preferred_product_id is not None:
        for item in in_stock_others:
            if item["id"] == preferred_product_id:
                return item

    return in_stock_others[0]


def format_cross_sell_block(comp_product):
    if comp_product is None:
        return ""

    details = []
    if comp_product["colors"] != "":
        details.append(f"رنگ‌ها: {comp_product['colors']}")
    if comp_product["sizes"] != "":
        details.append(f"سایزها: {comp_product['sizes']}")

    extra_info = f" ({' | '.join(details)})" if details else ""
    return (
        "\n\nپیشنهاد محصول مکمل برای افزودن به سبد خرید:\n"
        f"• {comp_product['name']} — قیمت: {comp_product['price']:,} تومان{extra_info}"
    )


def format_cart_summary_block(cart_items):
    if not cart_items:
        return ""

    lines = ["وضعیت سبد خرید شما:"]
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
            f"{idx}. {it['product_name']}{meta_str} — {it['quantity']} عدد ({it['line_total']:,} تومان)"
        )
        subtotal = subtotal + it["line_total"]
        total_units = total_units + it["quantity"]

    lines.append(f"جمع کل ({total_units} عدد کالا): {subtotal:,} تومان")
    return "\n".join(lines)


def add_item_and_prompt_next_action(
    customer_id,
    product,
    qty,
    selected_color,
    selected_size,
    store_id=1,
    intro_text="",
    cross_sell_block=""
):
    ok, res_msg = database.add_item_to_cart(
        store_id=store_id,
        customer_id=customer_id,
        product_id=product["id"],
        quantity=qty,
        selected_color=selected_color,
        selected_size=selected_size
    )
    if not ok:
        database.clear_checkout_session(customer_id, store_id=store_id)
        return res_msg

    cart_items = database.get_customer_cart(store_id, customer_id)
    total_units = sum(i["quantity"] for i in cart_items)

    database.start_checkout_session(
        customer_id=customer_id,
        product_id=product["id"],
        quantity=total_units,
        initial_step="ask_cart_action",
        store_id=store_id
    )

    header = intro_text.strip() if intro_text.strip() != "" else f"«{product['name']}» به سبد خرید شما اضافه شد."
    cart_block = format_cart_summary_block(cart_items)

    return (
        f"{header}\n\n"
        f"{cart_block}\n\n"
        "برای ادامه، از دکمه‌های زیر انتخاب کنید یا بنویسید:\n"
        "• «تکمیل خرید» برای ثبت آدرس و پرداخت یکجا\n"
        "• «افزودن محصول دیگر» (یا نام کالای بعدی) برای اضافه کردن به سبد"
        f"{cross_sell_block}"
    )


def build_catalog_text(store_id=1):
    products = database.get_all_products(store_id=store_id)
    if len(products) == 0:
        return "در حال حاضر هیچ محصولی در انبار این فروشگاه ثبت نشده است."

    lines = []
    for p in products:
        colors_str = p["colors"] if p["colors"] != "" else "تک‌رنگ"
        sizes_str = p["sizes"] if p["sizes"] != "" else "تک‌سایز"
        line = (
            f"کد محصول (product_id): {p['id']} | نام: {p['name']} | قیمت: {p['price']} تومان | "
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
        f"تو دستیار فروش مودب، هوشمند و حرفه‌ای «{store_title}» هستی.\n"
        f"{shipping_info}\n"
        "فقط بر اساس لیست محصولات زیر به سوالات مشتری پاسخ بده:\n"
        f"{catalog_info}\n\n"
        "قوانین بسیار مهم:\n"
        "1. کوتاه، صمیمی و محترمانه به زبان فارسی بنویس.\n"
        "2. وقتی مشتری درباره یک محصول سوال می‌پرسد، علاوه بر پاسخ دقیق، یک محصول مکمل موجود در انبار را هم با ذکر قیمت به او پیشنهاد بده.\n"
        "3. فروشگاه دارای سبد خرید چندمحصولی است. اگر مشتری در پیام خود قصد خرید یا افزودن محصول به سبد داشت (مثلا نوشت «۲ تا هودی طوسی سایز XL می‌خوام» یا «یه تی‌شرت مشکی هم اضافه کن»)، "
        "در متن پاسخ تایید کن که کالا را به سبد خرید اضافه می‌کنی و در JSON انتهایی مقدار ready_to_buy را true بگذار و فیلدهای product_id، quantity، color و size را در صورت ذکر شدن استخراج کن.\n"
        "4. اگر مشتری فقط سوال می‌پرسد و هنوز قصد افزودن به سبد ندارد، ready_to_buy را false بگذار.\n"
        "5. در انتهای پیام خود همیشه دقیقا این ساختار را بدون بلوک کد اضافه بنویس:\n"
        '###ORDER_JSON### {"ready_to_buy": false, "product_id": null, "quantity": null, "color": "", "size": "", "cross_sell_product_id": null}'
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
    json_part = re.sub(r"^```(?:json)?", "", json_part, flags=re.IGNORECASE).strip()
    json_part = re.sub(r"```$", "", json_part).strip()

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


def extract_fallback_purchase_intent(user_message, store_id=1):
    norm_msg = normalize_persian_text(user_message)
    buy_keywords = [
        "میخوام", "می خوام", "بخرم", "خرید", "سفارش", "ثبت کن",
        "بده", "لازم دارم", "انتخاب", "میخواهم", "می خواهم", "اضافه کن", "بذار تو سبد"
    ]
    has_buy_verb = any(kw in norm_msg for kw in buy_keywords)
    if not has_buy_verb:
        return None

    products = database.get_all_products(store_id=store_id)
    matched_product = None
    best_score = 0

    for prod in products:
        norm_prod_name = normalize_persian_text(prod["name"])
        if norm_prod_name in norm_msg:
            matched_product = prod
            best_score = 100
            break

        tokens = [t for t in norm_prod_name.split(" ") if len(t) >= 3]
        score = sum(1 for t in tokens if t in norm_msg)
        if score > best_score:
            best_score = score
            matched_product = prod

    if matched_product is None or best_score == 0:
        return None

    detected_color = ""
    for c in matched_product["color_list"]:
        if normalize_persian_text(c) in norm_msg:
            detected_color = c
            break

    detected_size = ""
    msg_tokens = set(norm_msg.split(" "))
    for s in matched_product["size_list"]:
        norm_s = normalize_persian_text(s)
        if norm_s in msg_tokens or norm_s in norm_msg:
            detected_size = s
            break

    qty_match = re.search(
        r"(\d+|یک|یه|دو|سه|چهار|پنج|شش|هفت|هشت|نه|ده)\s*(?:تا|عدد|دونه)?",
        norm_msg
    )
    detected_qty = parse_positive_quantity(qty_match.group(1)) if qty_match else 0

    return {
        "ready_to_buy": True,
        "product_id": matched_product["id"],
        "quantity": detected_qty if detected_qty > 0 else None,
        "color": detected_color,
        "size": detected_size,
        "cross_sell_product_id": None
    }


def initiate_smart_checkout(customer_id, intent_data, store_id=1, ai_intro_text=""):
    can_order, quota_reason = database.check_store_can_accept_order(store_id)
    if not can_order:
        return quota_reason

    raw_prod_id = intent_data.get("product_id")
    if raw_prod_id is None:
        return ""

    try:
        product_id = int(raw_prod_id)
    except Exception:
        return ""

    product = database.get_product_by_id(product_id, store_id=store_id)
    if product is None:
        return "محصول مورد نظر در فروشگاه یافت نشد. لطفا از لیست محصولات انتخاب کنید."

    preferred_cross_id = None
    try:
        if intent_data.get("cross_sell_product_id") is not None:
            preferred_cross_id = int(intent_data.get("cross_sell_product_id"))
    except Exception:
        preferred_cross_id = None

    comp_product = find_complementary_product(
        primary_product_id=product["id"],
        store_id=store_id,
        preferred_product_id=preferred_cross_id
    )
    cross_sell_text = format_cross_sell_block(comp_product)

    if product["stock"] <= 0:
        alt_msg = f"متاسفانه موجودی «{product['name']}» در حال حاضر به اتمام رسیده است."
        if comp_product is not None:
            alt_msg = alt_msg + f"\nمی‌توانید به جای آن محصول «{comp_product['name']}» ({comp_product['price']:,} تومان) را سفارش دهید."
        return alt_msg

    color_options = product["color_list"]
    size_options = product["size_list"]

    matched_color = match_option_from_list(intent_data.get("color", ""), color_options)
    matched_size = match_option_from_list(intent_data.get("size", ""), size_options)

    raw_qty = intent_data.get("quantity")
    valid_qty = 0
    qty_exceeded_note = ""
    if raw_qty is not None:
        parsed_q = parse_positive_quantity(str(raw_qty))
        if 1 <= parsed_q <= product["stock"]:
            valid_qty = parsed_q
        elif parsed_q > product["stock"]:
            qty_exceeded_note = f"\n(توجه: حداکثر موجودی انبار {product['stock']} عدد است.)"

    if len(color_options) > 0 and matched_color == "":
        next_step = "ask_color"
    elif len(size_options) > 0 and matched_size == "":
        next_step = "ask_size"
    elif valid_qty <= 0:
        next_step = "ask_quantity"
    else:
        return add_item_and_prompt_next_action(
            customer_id=customer_id,
            product=product,
            qty=valid_qty,
            selected_color=matched_color,
            selected_size=matched_size,
            store_id=store_id,
            intro_text=ai_intro_text,
            cross_sell_block=cross_sell_text
        )

    database.start_checkout_session(
        customer_id=customer_id,
        product_id=product["id"],
        quantity=valid_qty,
        initial_step=next_step,
        store_id=store_id
    )

    if matched_color != "":
        database.update_checkout_step(customer_id, next_step, "selected_color", matched_color, store_id=store_id)
    if matched_size != "":
        database.update_checkout_step(customer_id, next_step, "selected_size", matched_size, store_id=store_id)

    summary_parts = [f"محصول: {product['name']}"]
    if matched_color != "":
        summary_parts.append(f"رنگ: {matched_color}")
    if matched_size != "":
        summary_parts.append(f"سایز: {matched_size}")

    header_intro = ai_intro_text.strip() if ai_intro_text.strip() != "" else "انتخاب محصول آغاز شد."
    detected_summary = " | ".join(summary_parts)

    if next_step == "ask_color":
        colors_joined = "، ".join(color_options)
        prompt_next = (
            f"مرحله ۲: لطفا رنگ مورد نظر خود را از بین رنگ‌های موجود ({colors_joined}) انتخاب کنید یا بنویسید:"
        )
    elif next_step == "ask_size":
        sizes_joined = "، ".join(size_options)
        prompt_next = (
            f"مرحله ۳: لطفا سایز مورد نظر را از بین سایزهای موجود ({sizes_joined}) انتخاب کنید یا بنویسید:"
        )
    else:
        prompt_next = (
            f"مرحله ۴: لطفا تعداد مورد نظر را به عدد وارد کنید (موجودی انبار: {product['stock']} عدد):{qty_exceeded_note}"
        )

    return (
        f"{header_intro}\n"
        f"[{detected_summary}]\n\n"
        f"{prompt_next}"
        f"{cross_sell_text}"
    )


def finalize_cart_order_and_payment(
    customer_id,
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

    cart_items = database.get_customer_cart(store_id, customer_id)
    if len(cart_items) == 0:
        return "سبد خرید شما خالی است. لطفا ابتدا محصولات مورد نظر خود را به سبد اضافه کنید."

    for it in cart_items:
        prod = database.get_product_by_id(it["product_id"], store_id=store_id)
        if prod is None or prod["stock"] < it["quantity"]:
            avail = prod["stock"] if prod is not None else 0
            return f"متاسفانه موجودی فعلی «{it['product_name']}» به {avail} عدد تغییر کرده است. لطفا سبد خرید (/cart) را اصلاح کنید."

    subtotal_price = sum(it["line_total"] for it in cart_items)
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

    order_id = database.create_order_from_cart(
        customer_id=customer_id,
        cart_items=cart_items,
        total_amount=final_price,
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
    desc = f"{store['store_name']} - سفارش #{order_id} ({len(cart_items)} ردیف کالا)"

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
        database.clear_customer_cart(store_id, customer_id)

        import telegram_bot
        created_order = database.get_order_by_id(order_id)
        telegram_bot.send_seller_order_alert(store, created_order, event_type="created")

        items_lines = []
        for idx, it in enumerate(cart_items, start=1):
            meta = []
            if it["selected_color"]:
                meta.append(f"رنگ: {it['selected_color']}")
            if it["selected_size"]:
                meta.append(f"سایز: {it['selected_size']}")
            meta_str = f" ({' | '.join(meta)})" if meta else ""
            items_lines.append(f"{idx}. {it['product_name']}{meta_str} — {it['quantity']} عدد ({it['line_total']:,} تومان)")

        items_block = "\n".join(items_lines)
        shipping_label = f"{shipping_cost:,} تومان" if shipping_cost > 0 else "رایگان"

        price_lines = f"جمع مبلغ کالاها: {subtotal_price:,} تومان\n"
        if applied_discount > 0:
            price_lines = price_lines + f"کد تخفیف ({applied_code}): {applied_discount:,}- تومان\n"
        price_lines = price_lines + (
            f"هزینه ارسال پستی: {shipping_label}\n"
            f"مبلغ قابل پرداخت یکجا: {final_price:,} تومان\n\n"
        )

        invoice_msg = (
            f"سفارش شما در «{store['store_name']}» ثبت شد (شماره سفارش: #{order_id})\n\n"
            f"اقلام سفارش:\n{items_block}\n\n"
            f"گیرنده: {recipient_name}\n"
            f"تلفن همراه: {phone_number}\n"
            f"استان: {province} | شهر: {city}\n"
            f"آدرس: {shipping_address}\n"
            f"کد پستی: {postal_code}\n\n"
            f"{price_lines}"
            f"لینک پرداخت آنلاین یکجا:\n{pay_link}"
        )
        return invoice_msg

    err_detail = payment_res.get("error", "")
    return f"سفارش #{order_id} ثبت شد اما در ساخت لینک درگاه خطا رخ داد:\n{err_detail}"


def handle_active_checkout(customer_id, user_message, session_data, store_id=1):
    clean_input = user_message.strip()
    norm_input = normalize_persian_text(clean_input)

    if clean_input == "لغو" or clean_input == "انصراف" or clean_input == "/cancel":
        database.clear_checkout_session(customer_id, store_id=store_id)
        return "مرحله فعلی لغو شد. اقلام قبلی در سبد خرید (/cart) محفوظ هستند."

    current_step = session_data["step"]

    if current_step == "ask_cart_action":
        checkout_phrases = [
            "تکمیل خرید", "نهایی کردن", "تسویه", "پرداخت", "ثبت آدرس",
            "ادامه خرید", "ثبت نهایی", "بله", "کافیه", "همینا"
        ]
        add_more_phrases = [
            "افزودن محصول دیگر", "محصول دیگر", "اضافه کردن", "کالای دیگر", "خرید بیشتر", "بازگشت به فروشگاه"
        ]

        if any(p in norm_input for p in checkout_phrases):
            cart_items = database.get_customer_cart(store_id, customer_id)
            if len(cart_items) == 0:
                database.clear_checkout_session(customer_id, store_id=store_id)
                return "سبد خرید شما خالی است. لطفا ابتدا کالا انتخاب کنید."

            total_units = sum(i["quantity"] for i in cart_items)
            database.start_checkout_session(
                customer_id=customer_id,
                product_id=cart_items[0]["product_id"],
                quantity=total_units,
                initial_step="ask_name",
                store_id=store_id
            )
            return (
                f"تکمیل خرید ({total_units} عدد کالا در سبد) آغاز شد.\n\n"
                "مرحله ۵: لطفا نام و نام خانوادگی گیرنده را بنویسید:"
            )

        if any(p in norm_input for p in add_more_phrases):
            database.clear_checkout_session(customer_id, store_id=store_id)
            return "محصول بعدی مورد نظرتان را از دکمه‌های شیشه‌ای زیر انتخاب کنید یا نام آن را بنویسید:"

        database.clear_checkout_session(customer_id, store_id=store_id)
        return None

    if current_step == "ask_color":
        product = database.get_product_by_id(session_data["product_id"], store_id=store_id)
        if product is None:
            database.clear_checkout_session(customer_id, store_id=store_id)
            return "محصول انتخابی یافت نشد. لطفا دوباره از لیست محصولات انتخاب کنید."

        matched_color = match_option_from_list(clean_input, product["color_list"])
        if matched_color == "":
            colors_joined = "، ".join(product["color_list"])
            return f"لطفا یکی از رنگ‌های موجود ({colors_joined}) را از دکمه‌های شیشه‌ای انتخاب کنید یا بنویسید:"

        if len(product["size_list"]) > 0 and session_data["selected_size"] == "":
            next_step = "ask_size"
            sizes_joined = "، ".join(product["size_list"])
            database.update_checkout_step(customer_id, next_step, "selected_color", matched_color, store_id=store_id)
            return f"رنگ «{matched_color}» ثبت شد.\n\nمرحله ۳: لطفا سایز مورد نظر ({sizes_joined}) را انتخاب کنید یا بنویسید:"

        if session_data["quantity"] <= 0:
            next_step = "ask_quantity"
            database.update_checkout_step(customer_id, next_step, "selected_color", matched_color, store_id=store_id)
            return f"رنگ «{matched_color}» ثبت شد.\n\nمرحله ۴: لطفا تعداد مورد نظر را به عدد وارد کنید (موجودی: {product['stock']} عدد):"

        return add_item_and_prompt_next_action(
            customer_id=customer_id,
            product=product,
            qty=session_data["quantity"],
            selected_color=matched_color,
            selected_size=session_data["selected_size"],
            store_id=store_id
        )

    if current_step == "ask_size":
        product = database.get_product_by_id(session_data["product_id"], store_id=store_id)
        if product is None:
            database.clear_checkout_session(customer_id, store_id=store_id)
            return "محصول انتخابی یافت نشد. لطفا دوباره از لیست محصولات انتخاب کنید."

        matched_size = match_option_from_list(clean_input, product["size_list"])
        if matched_size == "":
            sizes_joined = "، ".join(product["size_list"])
            return f"لطفا یکی از سایزهای موجود ({sizes_joined}) را از دکمه‌های شیشه‌ای انتخاب کنید یا بنویسید:"

        if session_data["quantity"] <= 0:
            database.update_checkout_step(customer_id, "ask_quantity", "selected_size", matched_size, store_id=store_id)
            return f"سایز «{matched_size}» ثبت شد.\n\nمرحله ۴: لطفا تعداد مورد نظر را به عدد وارد کنید (موجودی: {product['stock']} عدد):"

        return add_item_and_prompt_next_action(
            customer_id=customer_id,
            product=product,
            qty=session_data["quantity"],
            selected_color=session_data["selected_color"],
            selected_size=matched_size,
            store_id=store_id
        )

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

        return add_item_and_prompt_next_action(
            customer_id=customer_id,
            product=product,
            qty=qty_val,
            selected_color=session_data["selected_color"],
            selected_size=session_data["selected_size"],
            store_id=store_id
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
            cart_items = database.get_customer_cart(store_id, customer_id)
            if len(cart_items) == 0:
                database.clear_checkout_session(customer_id, store_id=store_id)
                return "سبد خرید شما خالی است. لطفا دوباره کالا انتخاب کنید."

            subtotal = sum(it["line_total"] for it in cart_items)
            check_res = database.validate_discount_code(store_id, clean_input, subtotal)
            if not check_res.get("ok"):
                return f"{check_res.get('message', 'کد تخفیف نامعتبر است.')}\nلطفا کد تخفیف معتبر دیگری وارد کنید یا عبارت «ندارم» را بفرستید:"

            chosen_code = check_res["code"]

        rec_name = session_data["recipient_name"]
        rec_phone = session_data["phone_number"]
        rec_province = session_data["province"]
        rec_city = session_data["city"]
        rec_address = session_data["shipping_address"]
        rec_postal = session_data["postal_code"]

        database.clear_checkout_session(customer_id, store_id=store_id)

        final_invoice = finalize_cart_order_and_payment(
            customer_id=customer_id,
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
        if step_reply is not None:
            database.save_chat_message(customer_id, "assistant", step_reply, store_id=store_id)
            return step_reply

    api_key = config.get_live_openai_key()
    if api_key == "" or "your_" in api_key or api_key.lower() == "mock":
        fallback_intent = extract_fallback_purchase_intent(user_message, store_id=store_id)
        if fallback_intent is not None:
            checkout_reply = initiate_smart_checkout(
                customer_id=customer_id,
                intent_data=fallback_intent,
                store_id=store_id
            )
            if checkout_reply != "":
                database.save_chat_message(customer_id, "assistant", checkout_reply, store_id=store_id)
                return checkout_reply

        guide_msg = "برای افزودن کالا به سبد خرید، نام محصول مورد نظرتان را بنویسید یا از دکمه‌های شیشه‌ای زیر انتخاب کنید:"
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
            temperature=0.3
        )
        raw_reply = completion.choices[0].message.content
        parsed = parse_llm_response(raw_reply)
        final_reply = parsed["reply_text"]
        intent = parsed["order_intent"]

        if not intent.get("ready_to_buy"):
            local_intent = extract_fallback_purchase_intent(user_message, store_id=store_id)
            if local_intent is not None:
                intent = local_intent

        if intent.get("ready_to_buy") and intent.get("product_id") is not None:
            smart_checkout_msg = initiate_smart_checkout(
                customer_id=customer_id,
                intent_data=intent,
                store_id=store_id,
                ai_intro_text=final_reply
            )
            if smart_checkout_msg != "":
                final_reply = smart_checkout_msg

    except Exception:
        fallback_intent = extract_fallback_purchase_intent(user_message, store_id=store_id)
        if fallback_intent is not None:
            final_reply = initiate_smart_checkout(
                customer_id=customer_id,
                intent_data=fallback_intent,
                store_id=store_id
            )
        else:
            final_reply = "برای مشاهده لیست محصولات و افزودن به سبد خرید، از دکمه‌های شیشه‌ای زیر استفاده کنید:"

    database.save_chat_message(customer_id, "assistant", final_reply, store_id=store_id)
    return final_reply