import time
import config
import database
import telegram_bot


def build_zarinpal_start_url(authority_code):
    is_sandbox = config.get_live_zarinpal_sandbox()
    if is_sandbox:
        base_pay = "https://sandbox.zarinpal.com/pg/StartPay/"
    else:
        base_pay = "https://payment.zarinpal.com/pg/StartPay/"

    full_link = base_pay + authority_code
    return full_link


def check_and_send_abandoned_reminders():
    wait_minutes = config.get_live_abandoned_cart_minutes()
    abandoned_orders = database.get_abandoned_orders(wait_minutes)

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

        product = database.get_product_by_id(prod_id)
        if product is None:
            database.mark_order_reminder_sent(order_id)
            continue

        if product["stock"] < qty:
            database.mark_order_reminder_sent(order_id)
            continue

        greeting_name = "دوست عزیز"
        if rec_name != "":
            greeting_name = rec_name

        payment_link = build_zarinpal_start_url(auth_code)

        reminder_text = (
            f"سلام {greeting_name}!\n"
            f"سفارش شماره #{order_id} شما ({qty} عدد {product['name']}) هنوز در انتظار پرداخت است.\n\n"
            f"مبلغ قابل پرداخت: {amount:,} تومان\n"
            "برای اینکه موجودی محصول برایتان رزرو بماند، می‌توانید از طریق لینک زیر خرید خود را تکمیل کنید:\n"
            f"{payment_link}"
        )

        is_sent = telegram_bot.send_telegram_message(int(raw_chat_id), reminder_text)
        if is_sent:
            database.mark_order_reminder_sent(order_id)
            database.save_chat_message(cust_id, "assistant", reminder_text)
            sent_total = sent_total + 1

    return sent_total


def start_reminder_background_loop(check_interval_seconds=30):
    print("Abandoned cart reminder background worker started...")
    while True:
        try:
            count = check_and_send_abandoned_reminders()
            if count > 0:
                print(f"Sent {count} abandoned cart reminder message(s).")
        except Exception as exc:
            print("Abandoned cart worker error:", str(exc))

        time.sleep(check_interval_seconds)