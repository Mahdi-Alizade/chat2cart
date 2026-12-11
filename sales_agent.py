import json
from openai import OpenAI
import config
import database
import zarinpal


def normalize_digits(raw_text):
    digit_map = {
        "۰": "0",
        "۱": "1",
        "۲": "2",
        "۳": "3",
        "۴": "4",
        "۵": "5",
        "۶": "6",
        "۷": "7",
        "۸": "8",
        "۹": "9",
        "٠": "0",
        "١": "1",
        "٢": "2",
        "٣": "3",
        "٤": "4",
        "٥": "5",
        "٦": "6",
        "٧": "7",
        "٨": "8",
        "٩": "9"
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


def build_catalog_text():
    products = database.get_all_products()
    if len(products) == 0:
        return "در حال حاضر هیچ محصولی در انبار ثبت نشده است."

    lines = []
    for p in products:
        line = f"کد محصول: {p['id']} | نام: {p['name']} | قیمت: {p['price']} تومان | موجودی: {p['stock']} عدد | توضیحات: {p['description']}"
        lines.append(line)

    catalog_str = "\n".join(lines)
    return catalog_str


def build_system_prompt():
    catalog_info = build_catalog_text()
    prompt = (
        "تو یک فروشنده حرفه‌ای، مودب و صمیمی در یک فروشگاه آنلاین ایرانی هستی.\n"
        "فقط بر اساس لیست محصولات زیر به مشتری مشاوره بده و قیمت و موجودی را اعلام کن:\n"
        f"{catalog_info}\n\n"
        "قوانین پاسخ‌گویی:\n"
        "1. کوتاه، محترمانه و فارسی بنویس.\n"
        "2. اگر مشتری درباره محصولی سوال پرسید، مشخصات، قیمت و موجودی آن را بگو و برای خرید راهنمایی‌اش کن.\n"
        "3. اگر مشتری اعلام کرد قصد خرید دارد یا نام محصول را همراه با تعداد نوشت (مثلا هودی 2) یا در ادامه صحبت درباره یک محصول فقط تعداد را فرستاد (مثلا 2 یا ۲ تا)، در انتهای پیام خود حتما یک خط جدید با عبارت ###ORDER_JSON### بزن و بلافاصله بعد از آن یک JSON معتبر با این ساختار قرار بده:\n"
        '{"ready_to_buy": true, "product_id": 1, "quantity": 1}\n'
        "4. اگر مشتری هنوز فقط سوال می‌پرسد و خرید را نهایی نکرده است، در انتهای پیام بنویس:\n"
        '###ORDER_JSON### {"ready_to_buy": false}'
    )
    return prompt


def parse_llm_response(raw_output):
    marker = "###ORDER_JSON###"
    if marker not in raw_output:
        parsed = {}
        parsed["reply_text"] = raw_output.strip()
        parsed["order_intent"] = {"ready_to_buy": False}
        return parsed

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

    parsed = {}
    parsed["reply_text"] = clean_text
    parsed["order_intent"] = order_data
    return parsed


def extract_quantity_info(text):
    normalized = normalize_digits(text)
    cleaned_for_words = normalized.replace("تا", " ").replace("عدد", " ")
    words = cleaned_for_words.split(" ")

    for w in words:
        clean_w = w.strip()
        if clean_w.isdigit():
            val = int(clean_w)
            if val > 0 and val < 50:
                res = {}
                res["found"] = True
                res["qty"] = val
                return res

    res = {}
    res["found"] = False
    res["qty"] = 1
    return res


def match_product_in_text(text_to_search, products_list):
    for item in products_list:
        if item["name"] in text_to_search:
            return item

    for item in products_list:
        name_parts = item["name"].split(" ")
        first_word = name_parts[0]
        if len(first_word) > 2 and first_word in text_to_search:
            return item

    return None


def find_product_from_recent_history(customer_id, products_list):
    history = database.get_recent_chat_history(customer_id, limit=6)
    idx = len(history) - 1
    while idx >= 0:
        msg_item = history[idx]
        content_str = msg_item.get("content", "")
        found_prod = match_product_in_text(content_str, products_list)
        if found_prod is not None:
            return found_prod
        idx = idx - 1

    return None


def generate_mock_llm_output(customer_id, user_message):
    products = database.get_all_products()
    if len(products) == 0:
        return 'سلام! در حال حاضر محصولی در انبار موجود نیست.\n###ORDER_JSON### {"ready_to_buy": false}'

    explicit_product = match_product_in_text(user_message, products)
    selected_product = explicit_product

    if selected_product is None:
        selected_product = find_product_from_recent_history(customer_id, products)

    if selected_product is None:
        selected_product = products[0]

    qty_info = extract_quantity_info(user_message)
    has_number = qty_info["found"]
    qty = qty_info["qty"]

    buy_keywords = ["میخوام", "می‌خوام", "خرید", "سفارش", "لینک", "بده", "بخرم", "ثبت"]
    has_buy_keyword = False
    for kw in buy_keywords:
        if kw in user_message:
            has_buy_keyword = True
            break

    wants_to_buy = False
    if has_buy_keyword:
        wants_to_buy = True
    elif has_number and (explicit_product is not None or len(user_message.strip()) <= 10):
        wants_to_buy = True

    if wants_to_buy:
        order_json = json.dumps({
            "ready_to_buy": True,
            "product_id": selected_product["id"],
            "quantity": qty
        })
        text_part = f"حتما! {qty} عدد {selected_product['name']} برای شما در نظر گرفته شد."
        return f"{text_part}\n###ORDER_JSON### {order_json}"

    info_text = (
        f"سلام! محصول {selected_product['name']} با مشخصات ({selected_product['description']}) موجود است. "
        f"قیمت هر عدد {selected_product['price']:,} تومان و موجودی انبار {selected_product['stock']} عدد می‌باشد. "
        "اگر قصد خرید دارید تعداد را بفرمایید تا فرآیند ثبت سفارش شروع شود."
    )
    return f'{info_text}\n###ORDER_JSON### {{"ready_to_buy": false}}'


def finalize_order_and_payment(customer_id, product_id, qty, recipient_name, phone_number, shipping_address, postal_code):
    product = database.get_product_by_id(product_id)
    if product is None:
        return "متاسفانه محصول انتخابی دیگر در سیستم موجود نیست."

    if product["stock"] < qty:
        return f"متاسفانه موجودی فعلی {product['name']} به {product['stock']} عدد کاهش یافته و امکان ثبت {qty} عدد وجود ندارد."

    total_price = product["price"] * qty
    order_id = database.create_order(
        customer_id=customer_id,
        product_id=product_id,
        quantity=qty,
        total_amount=total_price,
        recipient_name=recipient_name,
        phone_number=phone_number,
        shipping_address=shipping_address,
        postal_code=postal_code
    )

    callback = f"{config.BASE_URL}/payment/callback"
    desc = f"سفارش شماره {order_id} - {product['name']} ({qty} عدد) - {recipient_name}"

    payment_res = zarinpal.create_payment_link(total_price, desc, callback)
    if payment_res.get("ok") is True:
        auth_code = payment_res.get("authority", "")
        pay_link = payment_res.get("payment_url", "")
        database.set_order_authority(order_id, auth_code)

        invoice_msg = (
            f"سفارش شما با موفقیت ثبت شد (شماره سفارش: #{order_id})\n\n"
            f"محصول: {product['name']} ({qty} عدد)\n"
            f"گیرنده: {recipient_name}\n"
            f"شماره تماس: {phone_number}\n"
            f"آدرس ارسال: {shipping_address}\n"
            f"کد پستی: {postal_code}\n"
            f"مبلغ قابل پرداخت: {total_price:,} تومان\n\n"
            f"لینک پرداخت آنلاین:\n{pay_link}"
        )
        return invoice_msg

    err_detail = payment_res.get("error", "")
    return f"سفارش #{order_id} ثبت شد اما در ساخت لینک درگاه خطا رخ داد: {err_detail}"


def handle_active_checkout(customer_id, user_message, session_data):
    clean_input = user_message.strip()

    if clean_input == "لغو" or clean_input == "انصراف" or clean_input == "/cancel":
        database.clear_checkout_session(customer_id)
        return "فرآیند ثبت سفارش لغو شد. هر زمان سوالی داشتید یا قصد خرید مجدد داشتید در خدمتم."

    current_step = session_data["step"]

    if current_step == "ask_name":
        if len(clean_input) < 3:
            return "نام وارد شده خیلی کوتاه است. لطفا نام و نام خانوادگی کامل گیرنده را بنویسید:"

        database.update_checkout_step(customer_id, "ask_phone", "recipient_name", clean_input)
        return "سپاسگزارم.\nمرحله ۲ از ۴: لطفا شماره موبایل گیرنده را وارد کنید (مثلا 09123456789):"

    if current_step == "ask_phone":
        valid_phone = validate_mobile_number(clean_input)
        if valid_phone == "":
            return "شماره موبایل معتبر نیست. لطفا یک شماره ۱۱ رقمی که با 09 شروع می‌شود وارد کنید:"

        database.update_checkout_step(customer_id, "ask_address", "phone_number", valid_phone)
        return "ثبت شد.\nمرحله ۳ از ۴: لطفا استان، شهر و آدرس کامل پستی را بنویسید:"

    if current_step == "ask_address":
        if len(clean_input) < 8:
            return "آدرس وارد شده ناقص است. لطفا استان، شهر، خیابان و پلاک را کامل‌تر بنویسید:"

        database.update_checkout_step(customer_id, "ask_postal", "shipping_address", clean_input)
        return "مرحله آخر (۴ از ۴): لطفا کد پستی ۱۰ رقمی را بدون خط تیره وارد کنید:"

    if current_step == "ask_postal":
        valid_postal = validate_postal_code(clean_input)
        if valid_postal == "":
            return "کد پستی باید دقیقاً ۱۰ رقم عددی باشد. لطفا کد پستی را مجددا وارد کنید:"

        prod_id = session_data["product_id"]
        qty = session_data["quantity"]
        rec_name = session_data["recipient_name"]
        rec_phone = session_data["phone_number"]
        rec_address = session_data["shipping_address"]

        database.clear_checkout_session(customer_id)

        final_invoice = finalize_order_and_payment(
            customer_id=customer_id,
            product_id=prod_id,
            qty=qty,
            recipient_name=rec_name,
            phone_number=rec_phone,
            shipping_address=rec_address,
            postal_code=valid_postal
        )
        return final_invoice

    database.clear_checkout_session(customer_id)
    return "خطایی در مراحل ثبت سفارش رخ داد. لطفا دوباره سفارش خود را اعلام کنید."


def process_customer_message(customer_id, user_message):
    database.save_chat_message(customer_id, "user", user_message)

    active_session = database.get_checkout_session(customer_id)
    if active_session is not None:
        step_reply = handle_active_checkout(customer_id, user_message, active_session)
        database.save_chat_message(customer_id, "assistant", step_reply)
        return step_reply

    api_key = config.get_live_openai_key()
    if api_key == "" or "your_" in api_key:
        fallback_msg = "کلید OPENAI_API_KEY در فایل .env تنظیم نشده است. لطفا کلید API یا عبارت mock را وارد کنید."
        database.save_chat_message(customer_id, "assistant", fallback_msg)
        return fallback_msg

    if api_key.lower() == "mock":
        raw_reply = generate_mock_llm_output(customer_id, user_message)
    else:
        client = OpenAI(
            api_key=api_key,
            base_url=config.get_live_openai_base_url()
        )

        history = database.get_recent_chat_history(customer_id, limit=8)

        messages_for_llm = []
        sys_msg = {}
        sys_msg["role"] = "system"
        sys_msg["content"] = build_system_prompt()
        messages_for_llm.append(sys_msg)

        for h in history:
            messages_for_llm.append(h)

        try:
            completion = client.chat.completions.create(
                model=config.get_live_openai_model(),
                messages=messages_for_llm,
                temperature=0.4
            )
            raw_reply = completion.choices[0].message.content
        except Exception as exc:
            err_reply = f"خطا در ارتباط با سرویس هوش مصنوعی: {str(exc)}"
            database.save_chat_message(customer_id, "assistant", err_reply)
            return err_reply

    parsed = parse_llm_response(raw_reply)
    final_reply = parsed["reply_text"]
    intent = parsed["order_intent"]

    if intent.get("ready_to_buy") is True:
        prod_id = intent.get("product_id")
        qty = intent.get("quantity", 1)

        if not isinstance(qty, int) or qty < 1:
            qty = 1

        product = database.get_product_by_id(prod_id)
        if product is None:
            final_reply = final_reply + "\n\nمتاسفانه محصول انتخابی در سیستم پیدا نشد. لطفا نام محصول را دقیق‌تر بفرمایید."
        elif product["stock"] < qty:
            final_reply = final_reply + f"\n\nمتاسفانه موجودی فعلی {product['name']} فقط {product['stock']} عدد است."
        else:
            database.start_checkout_session(customer_id, prod_id, qty)
            final_reply = (
                final_reply
                + "\n\nبرای تکمیل سفارش و صدور لینک پرداخت، لطفا اطلاعات ارسال را وارد کنید (برای انصراف عبارت «لغو» را بفرستید)."
                + "\nمرحله ۱ از ۴: لطفا نام و نام خانوادگی گیرنده را بنویسید:"
            )

    database.save_chat_message(customer_id, "assistant", final_reply)
    return final_reply