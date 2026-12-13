import time
import database
import telegram_bot


def build_zarinpal_start_url(authority_code, is_sandbox=True):
    if is_sandbox:
        base_pay = "https://sandbox.zarinpal.com/pg/StartPay/"
    else:
        base_pay = "https://payment.zarinpal.com/pg/StartPay/"

    return base_pay + authority_code


def process_store_abandoned_orders(store):
    store_id = store["id"]
    bot_token = store["telegram_bot_token"]
    if not bot_token or "your_" in bot_token:
        return 0

    wait_minutes = store["abandoned_cart_minutes"]
    is_sandbox = bool(store["zarinpal_sandbox"])
    abandoned_orders = database.get_abandoned_orders_for_store(store_id, wait_minutes)

    if len(abandoned_orders) == 0:
        return 0

    sent_total = 0

    for order in abandoned_orders:
        order_id = order["id"]
        cust_id = order["customer_id"]
        prod_id = order["product_id"]
        qty = order["quantity"]
        amount = order["total_amount"]
        auth_code = order["authority"]
        rec_name = order["recipient_name"]

        if not cust_id.startswith("tg_"):
            database.mark_order_reminder_sent(order_id)
            continue

        raw_chat_id = cust_id.replace("tg_", "")
        if not raw_chat_id.isdigit():
            database.mark_order_reminder_sent(order_id)
            continue

        product = database.get_product_by_id(prod_id, store_id=store_id)
        if product is None or product["stock"] < qty:
            database.mark_order_reminder_sent(order_id)
            continue

        greeting_name = rec_name if rec_name != "" else "دوست عزیز"
        payment_link = build_zarinpal_start_url(auth_code, is_sandbox=is_sandbox)

        reminder_text = (
            f"سلام {greeting_name}!\n"
            f"سفارش شماره #{order_id} شما در «{store['store_name']}» ({qty} عدد {product['name']}) هنوز در انتظار پرداخت است.\n\n"
            f"مبلغ قابل پرداخت: {amount:,} تومان\n"
            "برای اینکه موجودی محصول برایتان رزرو بماند، می‌توانید از طریق لینک زیر خرید خود را تکمیل کنید:\n"
            f"{payment_link}"
        )

        is_sent = telegram_bot.send_telegram_message(int(raw_chat_id), reminder_text, bot_token=bot_token)
        if is_sent:
            database.mark_order_reminder_sent(order_id)
            database.save_chat_message(cust_id, "assistant", reminder_text, store_id=store_id)
            sent_total = sent_total + 1

    return sent_total


def check_and_send_abandoned_reminders(target_store_id=None):
    stores = database.get_all_stores_internal()
    total_sent = 0

    for store in stores:
        if store["is_active"] != 1:
            continue
        if target_store_id is not None and store["id"] != target_store_id:
            continue

        total_sent = total_sent + process_store_abandoned_orders(store)

    return total_sent


def start_reminder_background_loop(check_interval_seconds=30):
    print("Multi-tenant abandoned cart reminder worker started...")
    while True:
        try:
            count = check_and_send_abandoned_reminders()
            if count > 0:
                print(f"Sent {count} abandoned cart reminder message(s).")
        except Exception as exc:
            print("Abandoned cart worker error:", str(exc))

        time.sleep(check_interval_seconds)