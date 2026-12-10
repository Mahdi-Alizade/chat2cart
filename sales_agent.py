import json
from openai import OpenAI
import config
import database
import zarinpal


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
        "3. اگر مشتری به صراحت اعلام کرد که قصد خرید یک محصول مشخص را دارد (مثلا گفت میخوام بخرم، سفارش بده، لینک پرداخت بفرست)، در انتهای پیام خود حتما یک خط جدید با عبارت ###ORDER_JSON### بزن و بلافاصله بعد از آن یک JSON معتبر با این ساختار قرار بده:\n"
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


def extract_quantity_from_text(text):
    persian_digits = {
        "۱": "1",
        "۲": "2",
        "۳": "3",
        "۴": "4",
        "۵": "5",
        "۶": "6",
        "۷": "7",
        "۸": "8",
        "۹": "9"
    }
    normalized = text
    for fa_num, en_num in persian_digits.items():
        normalized = normalized.replace(fa_num, en_num)

    words = normalized.split(" ")
    for w in words:
        clean_w = w.strip()
        if clean_w.isdigit():
            val = int(clean_w)
            if val > 0 and val < 50:
                return val

    return 1


def generate_mock_llm_output(user_message):
    products = database.get_all_products()
    selected_product = None

    for item in products:
        first_word = item["name"].split(" ")[0]
        if item["name"] in user_message or first_word in user_message:
            selected_product = item
            break

    if selected_product is None and len(products) > 0:
        selected_product = products[0]

    buy_keywords = ["میخوام", "می‌خوام", "خرید", "سفارش", "لینک", "بده", "بخرم"]
    wants_to_buy = False
    for kw in buy_keywords:
        if kw in user_message:
            wants_to_buy = True
            break

    if selected_product is None:
        return 'سلام! در حال حاضر محصولی در انبار موجود نیست.\n###ORDER_JSON### {"ready_to_buy": false}'

    if wants_to_buy:
        qty = extract_quantity_from_text(user_message)
        order_json = json.dumps({
            "ready_to_buy": True,
            "product_id": selected_product["id"],
            "quantity": qty
        })
        text_part = f"حتما! {qty} عدد {selected_product['name']} برای شما در نظر گرفته شد. در حال صدور فاکتور و لینک پرداخت هستم..."
        return f"{text_part}\n###ORDER_JSON### {order_json}"

    info_text = (
        f"سلام! محصول {selected_product['name']} با مشخصات ({selected_product['description']}) موجود است. "
        f"قیمت هر عدد {selected_product['price']:,} تومان و موجودی انبار {selected_product['stock']} عدد می‌باشد. "
        "اگر قصد خرید دارید تعداد را بفرمایید تا لینک پرداخت برایتان ارسال شود."
    )
    return f'{info_text}\n###ORDER_JSON### {{"ready_to_buy": false}}'


def process_customer_message(customer_id, user_message):
    database.save_chat_message(customer_id, "user", user_message)

    api_key = config.get_live_openai_key()
    if api_key == "" or "your_" in api_key:
        fallback_msg = "کلید OPENAI_API_KEY در فایل .env تنظیم نشده است. لطفا کلید API یا عبارت mock را وارد کنید."
        database.save_chat_message(customer_id, "assistant", fallback_msg)
        return fallback_msg

    if api_key.lower() == "mock":
        raw_reply = generate_mock_llm_output(user_message)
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
            total_price = product["price"] * qty
            order_id = database.create_order(customer_id, prod_id, qty, total_price)

            callback = f"{config.BASE_URL}/payment/callback"
            desc = f"سفارش شماره {order_id} - {product['name']} ({qty} عدد)"

            payment_res = zarinpal.create_payment_link(total_price, desc, callback)
            if payment_res.get("ok") is True:
                auth_code = payment_res.get("authority", "")
                pay_link = payment_res.get("payment_url", "")
                database.set_order_authority(order_id, auth_code)

                final_reply = (
                    final_reply
                    + f"\n\nسفارش شما ثبت شد (شماره سفارش: {order_id})"
                    + f"\nمبلغ قابل پرداخت: {total_price:,} تومان"
                    + f"\nلینک پرداخت آنلاین:\n{pay_link}"
                )
            else:
                err_detail = payment_res.get("error", "")
                final_reply = final_reply + f"\n\nسفارش ثبت شد اما در ساخت لینک درگاه خطا رخ داد: {err_detail}"

    database.save_chat_message(customer_id, "assistant", final_reply)
    return final_reply