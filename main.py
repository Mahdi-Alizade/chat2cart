from fastapi import FastAPI, Header
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
import uvicorn
import config
import database
import sales_agent
import zarinpal
import telegram_bot
import admin_panel
import cart_reminder

app = FastAPI(title="Chat2Cart Core API")


class ChatMessageRequest(BaseModel):
    customer_id: str
    text: str


class AdminLoginRequest(BaseModel):
    password: str


class NewProductRequest(BaseModel):
    name: str
    price: int
    stock: int
    colors: str = ""
    sizes: str = ""
    description: str = ""


class UpdateStockRequest(BaseModel):
    stock: int


def build_receipt_html(title, message, order_id="", ref_id="", is_success=True):
    badge_color = "#16a34a"
    if not is_success:
        badge_color = "#dc2626"

    extra_rows = ""
    if order_id != "":
        extra_rows = extra_rows + f"<p><strong>شماره سفارش:</strong> {order_id}</p>"
    if ref_id != "":
        extra_rows = extra_rows + f"<p><strong>کد پیگیری بانکی:</strong> {ref_id}</p>"

    html_content = f"""
    <!DOCTYPE html>
    <html lang="fa" dir="rtl">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{title}</title>
        <style>
            body {{
                font-family: Tahoma, sans-serif;
                background-color: #f3f4f6;
                display: flex;
                justify-content: center;
                align-items: center;
                height: 100vh;
                margin: 0;
            }}
            .card {{
                background: #ffffff;
                padding: 32px;
                border-radius: 12px;
                box-shadow: 0 4px 16px rgba(0,0,0,0.08);
                max-width: 420px;
                width: 90%;
                text-align: center;
            }}
            .status-dot {{
                display: inline-block;
                padding: 8px 18px;
                border-radius: 20px;
                background-color: {badge_color};
                color: #ffffff;
                font-weight: bold;
                margin-bottom: 16px;
            }}
            p {{
                color: #374151;
                line-height: 1.8;
            }}
        </style>
    </head>
    <body>
        <div class="card">
            <div class="status-dot">{title}</div>
            <p>{message}</p>
            {extra_rows}
            <p style="margin-top: 20px; font-size: 13px; color: #6b7280;">می‌توانید این صفحه را ببندید و به گفتگو در ربات برگردید.</p>
        </div>
    </body>
    </html>
    """
    return html_content


@app.on_event("startup")
def startup_event():
    database.init_db()
    missing = config.check_missing_secrets()
    if len(missing) > 0:
        print("Warning: some env keys are not set yet:", missing)


@app.get("/")
def health_check():
    res = {}
    res["service"] = "chat2cart"
    res["status"] = "running"
    res["env"] = config.APP_ENV
    res["zarinpal_sandbox"] = config.ZARINPAL_SANDBOX
    return res


@app.get("/dashboard", response_class=HTMLResponse)
def seller_dashboard_page():
    page_html = admin_panel.render_dashboard_html()
    return HTMLResponse(content=page_html, status_code=200)


@app.post("/admin/login")
def admin_login(payload: AdminLoginRequest):
    is_valid = admin_panel.check_admin_password(payload.password)
    if is_valid:
        return {"ok": True}
    return JSONResponse(status_code=401, content={"ok": False, "message": "رمز عبور نامعتبر است"})


@app.get("/admin/summary")
def admin_summary(x_admin_password: str = Header(default="")):
    if not admin_panel.check_admin_password(x_admin_password):
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    summary_data = admin_panel.build_dashboard_summary()
    summary_data["ok"] = True
    return summary_data


@app.post("/admin/run-reminders")
def admin_run_reminders(x_admin_password: str = Header(default="")):
    if not admin_panel.check_admin_password(x_admin_password):
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    sent_count = cart_reminder.check_and_send_abandoned_reminders()
    return {"ok": True, "sent_count": sent_count}


@app.post("/admin/products")
def admin_create_product(payload: NewProductRequest, x_admin_password: str = Header(default="")):
    if not admin_panel.check_admin_password(x_admin_password):
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    clean_name = payload.name.strip()
    if clean_name == "" or payload.price <= 0 or payload.stock < 0:
        return JSONResponse(status_code=400, content={"ok": False, "message": "اطلاعات محصول نامعتبر است"})

    created_id = database.add_product(
        name=clean_name,
        price=payload.price,
        stock=payload.stock,
        description=payload.description.strip(),
        colors=payload.colors.strip(),
        sizes=payload.sizes.strip()
    )
    return {"ok": True, "product_id": created_id}


@app.put("/admin/products/{product_id}/stock")
def admin_update_stock(product_id: int, payload: UpdateStockRequest, x_admin_password: str = Header(default="")):
    if not admin_panel.check_admin_password(x_admin_password):
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    if payload.stock < 0:
        return JSONResponse(status_code=400, content={"ok": False, "message": "موجودی نمی‌تواند منفی باشد"})

    updated = database.update_product_stock(product_id, payload.stock)
    if updated:
        return {"ok": True}
    return JSONResponse(status_code=404, content={"ok": False, "message": "محصول یافت نشد"})


@app.delete("/admin/products/{product_id}")
def admin_delete_product(product_id: int, x_admin_password: str = Header(default="")):
    if not admin_panel.check_admin_password(x_admin_password):
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    deleted = database.delete_product(product_id)
    if deleted:
        return {"ok": True}
    return JSONResponse(status_code=404, content={"ok": False, "message": "محصول یافت نشد"})


@app.get("/products")
def list_store_products():
    items = database.get_all_products()
    response_data = {}
    response_data["count"] = len(items)
    response_data["items"] = items
    return response_data


@app.get("/orders")
def list_store_orders():
    orders = database.get_all_orders()
    response_data = {}
    response_data["count"] = len(orders)
    response_data["orders"] = orders
    return response_data


@app.post("/test-chat")
def test_customer_chat(payload: ChatMessageRequest):
    user_id = payload.customer_id
    msg = payload.text

    reply_text = sales_agent.process_customer_message(user_id, msg)

    result = {}
    result["customer_id"] = user_id
    result["reply"] = reply_text
    return result


@app.get("/payment/callback", response_class=HTMLResponse)
def zarinpal_callback(Authority: str = "", Status: str = ""):
    if Authority == "":
        page = build_receipt_html("خطا در تراکنش", "کد پیگیری تراکنش ارسال نشده است.", is_success=False)
        return HTMLResponse(content=page, status_code=400)

    order = database.get_order_by_authority(Authority)
    if order is None:
        page = build_receipt_html("سفارش یافت نشد", "سفارشی با این کد پیگیری در سیستم ثبت نشده است.", is_success=False)
        return HTMLResponse(content=page, status_code=404)

    if Status != "OK":
        page = build_receipt_html(
            "پرداخت ناموفق",
            "پرداخت توسط کاربر لغو شد یا از سمت بانک تکمیل نگردید.",
            order_id=str(order["id"]),
            is_success=False
        )
        return HTMLResponse(content=page, status_code=200)

    verify_res = zarinpal.verify_payment(order["total_amount"], Authority)
    if verify_res.get("ok") is True:
        ref_id = str(verify_res.get("ref_id", ""))
        already_paid = (order["status"] == "paid")
        database.mark_order_paid_and_reduce_stock(order["id"], ref_id)

        cust_id = order["customer_id"]
        if not already_paid and cust_id.startswith("tg_"):
            raw_chat_id = cust_id.replace("tg_", "")
            if raw_chat_id.isdigit():
                rec_name = order["recipient_name"]
                tg_notice = (
                    f"پرداخت سفارش #{order['id']} با موفقیت انجام شد!\n"
                    f"گیرنده: {rec_name}\n"
                    f"مبلغ پرداختی: {order['total_amount']:,} تومان\n"
                    f"کد پیگیری بانکی: {ref_id}\n"
                    "سفارش شما در صف ارسال پستی قرار گرفت."
                )
                telegram_bot.send_telegram_message(int(raw_chat_id), tg_notice)

        page = build_receipt_html(
            "پرداخت موفق",
            "پرداخت شما با موفقیت تایید شد و موجودی انبار به‌روزرسانی گردید.",
            order_id=str(order["id"]),
            ref_id=ref_id,
            is_success=True
        )
        return HTMLResponse(content=page, status_code=200)

    page = build_receipt_html(
        "خطا در تایید پرداخت",
        "تایید تراکنش از سمت درگاه زرین‌پال انجام نشد.",
        order_id=str(order["id"]),
        is_success=False
    )
    return HTMLResponse(content=page, status_code=200)


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=config.APP_PORT, reload=True)