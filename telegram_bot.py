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


def send_telegram_message(chat_id, text):
    token = config.get_live_telegram_token()
    if token == "" or "your_" in token:
        print("Telegram token is not configured in .env")
        return False

    url = build_bot_api_url("sendMessage")
    payload = {}
    payload["chat_id"] = chat_id
    payload["text"] = text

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


def format_products_message():
    products = database.get_all_products()
    if len(products) == 0:
        return "در حال حاضر محصولی در فروشگاه ثبت نشده است."

    lines = []
    lines.append("لیست محصولات موجود در فروشگاه:")
    lines.append("")

    for p in products:
        lines.append(f"• {p['name']}")
        lines.append(f"  قیمت: {p['price']:,} تومان | موجودی: {p['stock']} عدد")
        if p["description"]:
            lines.append(f"  توضیحات: {p['description']}")
        lines.append("")

    lines.append("برای خرید، نام محصول و تعداد را همین‌جا بنویسید.")
    return "\n".join(lines)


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

        lines.append(f"سفارش #{item['id']} - {prod_name} ({item['quantity']} عدد)")
        lines.append(f"مبلغ: {item['total_amount']:,} تومان | وضعیت: {status_fa}")
        if item["ref_id"]:
            lines.append(f"کد پیگیری بانکی: {item['ref_id']}")
        lines.append("-------------------")

    return "\n".join(lines)


def handle_single_update(update_item):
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
        first_name = chat_obj.get("first_name", "دوست عزیز")
        welcome_text = (
            f"سلام {first_name}!\n"
            "به دستیار هوشمند فروش خوش آمدید.\n\n"
            "می‌توانید درباره محصولات سوال بپرسید، موجودی بگیرید یا مستقیماً سفارش دهید تا لینک پرداخت آنلاین برایتان صادر شود.\n\n"
            "دستورات سریع:\n"
            "/products - مشاهده لیست محصولات و قیمت‌ها\n"
            "/orders - پیگیری سفارش‌های شما"
        )
        send_telegram_message(chat_id, welcome_text)
        return

    if clean_text == "/products":
        products_msg = format_products_message()
        send_telegram_message(chat_id, products_msg)
        return

    if clean_text == "/orders":
        orders_msg = format_orders_message(customer_key)
        send_telegram_message(chat_id, orders_msg)
        return

    send_typing_action(chat_id)
    ai_reply = sales_agent.process_customer_message(customer_key, clean_text)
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