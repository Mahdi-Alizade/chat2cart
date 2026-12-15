import os
import uuid
import secrets
from fastapi import FastAPI, Header, UploadFile, File
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import uvicorn
import config
import database
import sales_agent
import zarinpal
import telegram_bot
import admin_panel
import super_admin
import cart_reminder

app = FastAPI(title="Chat2Cart Multi-Tenant SaaS API")

UPLOAD_DIR = os.path.join("frontend", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory="frontend"), name="static")

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024


class ChatMessageRequest(BaseModel):
    customer_id: str
    text: str
    store_slug: str = "default"


class SuperAdminLoginRequest(BaseModel):
    password: str


class StorePlanUpdateRequest(BaseModel):
    is_active: bool
    plan_type: str
    max_orders_limit: int


class SellerRegisterRequest(BaseModel):
    store_name: str
    slug: str
    owner_name: str = ""
    email: str
    password: str
    telegram_bot_token: str = ""
    zarinpal_merchant_id: str = ""


class SellerLoginRequest(BaseModel):
    email: str
    password: str


class StoreSettingsRequest(BaseModel):
    store_name: str
    telegram_bot_token: str = ""
    owner_telegram_chat_id: str = ""
    zarinpal_merchant_id: str = ""
    zarinpal_sandbox: bool = True
    abandoned_cart_minutes: int = 30
    welcome_message: str = ""
    shipping_fee: int = 0
    free_shipping_threshold: int = 0


class OrderFulfillmentRequest(BaseModel):
    fulfillment_status: str
    tracking_code: str = ""


class DiscountCreateRequest(BaseModel):
    code: str
    discount_type: str
    discount_value: int
    max_uses: int = 0


class DiscountValidateRequest(BaseModel):
    store_slug: str = "default"
    code: str
    subtotal_amount: int


class NewProductRequest(BaseModel):
    name: str
    price: int
    stock: int
    colors: str = ""
    sizes: str = ""
    description: str = ""
    image_url: str = ""


class UpdateProductImageRequest(BaseModel):
    image_url: str = ""


class UpdateStockRequest(BaseModel):
    stock: int


class WebCheckoutRequest(BaseModel):
    store_slug: str = "default"
    product_id: int
    quantity: int
    selected_color: str = ""
    selected_size: str = ""
    recipient_name: str
    phone_number: str
    province: str
    city: str
    shipping_address: str
    postal_code: str
    discount_code: str = ""


def verify_super_admin_key(raw_key):
    expected = config.get_live_admin_password()
    provided = str(raw_key or "")
    if expected == "" or provided == "":
        return False
    return secrets.compare_digest(provided, expected)


def build_receipt_html(title, message, order_id="", ref_id="", store_slug="default", is_success=True):
    badge_color = "#16a34a" if is_success else "#dc2626"

    extra_rows = ""
    if order_id != "":
        extra_rows = extra_rows + f"<p><strong>شماره سفارش:</strong> {order_id}</p>"
    if ref_id != "":
        extra_rows = extra_rows + f"<p><strong>کد پیگیری بانکی:</strong> {ref_id}</p>"

    back_href = f"/s/{store_slug}" if store_slug and store_slug != "default" else "/"

    return f"""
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
            a.back-btn {{
                display: inline-block;
                margin-top: 16px;
                padding: 10px 18px;
                background: #2563eb;
                color: #ffffff;
                text-decoration: none;
                border-radius: 8px;
                font-size: 13px;
                font-weight: bold;
            }}
        </style>
    </head>
    <body>
        <div class="card">
            <div class="status-dot">{title}</div>
            <p>{message}</p>
            {extra_rows}
            <a href="{back_href}" class="back-btn">بازگشت به فروشگاه</a>
        </div>
    </body>
    </html>
    """


@app.on_event("startup")
def startup_event():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    database.init_db()


@app.get("/")
def serve_storefront_home():
    return FileResponse("frontend/index.html")


@app.get("/s/{store_slug}")
def serve_tenant_storefront(store_slug: str):
    return FileResponse("frontend/index.html")


@app.get("/health")
def health_check():
    return {
        "service": "chat2cart-saas",
        "status": "running",
        "env": config.APP_ENV
    }


# --- Super Admin Endpoints ---

@app.get("/super-admin", response_class=HTMLResponse)
def super_admin_portal_page():
    return HTMLResponse(content=super_admin.render_super_admin_html(), status_code=200)


@app.post("/super-admin/login")
def super_admin_login(payload: SuperAdminLoginRequest):
    if not verify_super_admin_key(payload.password):
        return JSONResponse(status_code=401, content={"ok": False, "message": "رمز عبور سوپرادمین اشتباه است."})
    return {"ok": True}


@app.get("/super-admin/overview")
def super_admin_overview(x_super_admin_key: str = Header(default="")):
    if not verify_super_admin_key(x_super_admin_key):
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    overview_data = database.get_super_admin_overview()
    overview_data["ok"] = True
    return overview_data


@app.put("/super-admin/stores/{store_id}")
def super_admin_update_store(
    store_id: int,
    payload: StorePlanUpdateRequest,
    x_super_admin_key: str = Header(default="")
):
    if not verify_super_admin_key(x_super_admin_key):
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    ok, msg = database.update_store_plan_and_status(
        store_id=store_id,
        is_active=payload.is_active,
        plan_type=payload.plan_type,
        max_orders_limit=payload.max_orders_limit
    )
    if not ok:
        return JSONResponse(status_code=400, content={"ok": False, "message": msg})

    return {"ok": True, "message": msg}


# --- Public Storefront Endpoints ---

@app.get("/api/stores")
def list_public_stores():
    stores = database.get_all_active_stores()
    return {
        "count": len(stores),
        "stores": stores
    }


@app.get("/api/store-info")
def get_public_store_info(store: str = "default"):
    st = database.get_store_by_slug(store)
    if st is None:
        return JSONResponse(status_code=404, content={"ok": False, "message": "فروشگاه مورد نظر یافت نشد یا غیرفعال است."})

    return {
        "ok": True,
        "store": {
            "id": st["id"],
            "slug": st["slug"],
            "store_name": st["store_name"],
            "owner_name": st["owner_name"],
            "welcome_message": st["welcome_message"],
            "shipping_fee": st["shipping_fee"],
            "free_shipping_threshold": st["free_shipping_threshold"]
        }
    }


@app.post("/api/validate-discount")
def public_validate_discount(payload: DiscountValidateRequest):
    store = database.get_store_by_slug(payload.store_slug)
    if store is None:
        return JSONResponse(status_code=404, content={"ok": False, "message": "فروشگاه یافت نشد."})

    res = database.validate_discount_code(store["id"], payload.code, payload.subtotal_amount)
    if not res.get("ok"):
        return JSONResponse(status_code=400, content=res)

    return res


# --- Seller Dashboard Endpoints ---

@app.get("/dashboard", response_class=HTMLResponse)
def seller_dashboard_page():
    return HTMLResponse(content=admin_panel.render_dashboard_html(), status_code=200)


@app.post("/admin/register")
def seller_register(payload: SellerRegisterRequest):
    ok, result = database.register_store(
        store_name=payload.store_name,
        raw_slug=payload.slug,
        owner_name=payload.owner_name,
        email=payload.email,
        password=payload.password,
        telegram_bot_token=payload.telegram_bot_token,
        zarinpal_merchant_id=payload.zarinpal_merchant_id,
        zarinpal_sandbox=1
    )
    if not ok:
        return JSONResponse(status_code=400, content={"ok": False, "message": result})

    return {
        "ok": True,
        "token": result["api_token"],
        "slug": result["slug"],
        "store_name": result["store_name"]
    }


@app.post("/admin/login")
def seller_login(payload: SellerLoginRequest):
    store = database.authenticate_store(payload.email, payload.password)
    if store is None:
        return JSONResponse(status_code=401, content={"ok": False, "message": "ایمیل یا رمز عبور نادرست است."})

    if store["is_active"] != 1:
        return JSONResponse(status_code=403, content={"ok": False, "message": "حساب این فروشگاه توسط مدیریت پلتفرم مسدود شده است."})

    return {
        "ok": True,
        "token": store["api_token"],
        "slug": store["slug"],
        "store_name": store["store_name"]
    }


@app.get("/admin/summary")
def admin_summary(x_store_token: str = Header(default="")):
    store = database.get_store_by_token(x_store_token)
    if store is None:
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    summary_data = admin_panel.build_dashboard_summary(store)
    summary_data["ok"] = True
    return summary_data


@app.get("/admin/chats")
def admin_list_chats(x_store_token: str = Header(default="")):
    store = database.get_store_by_token(x_store_token)
    if store is None:
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    threads = database.get_store_chat_threads(store["id"], limit=60)
    return {
        "ok": True,
        "threads": threads
    }


@app.get("/admin/chats/{customer_id}")
def admin_get_chat_messages(customer_id: str, x_store_token: str = Header(default="")):
    store = database.get_store_by_token(x_store_token)
    if store is None:
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    messages = database.get_full_chat_thread(store["id"], customer_id, limit=150)
    return {
        "ok": True,
        "customer_id": customer_id,
        "messages": messages
    }


@app.post("/admin/upload-image")
async def admin_upload_product_image(
    file: UploadFile = File(...),
    x_store_token: str = Header(default="")
):
    store = database.get_store_by_token(x_store_token)
    if store is None:
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    original_name = str(file.filename or "")
    _, ext = os.path.splitext(original_name.lower())
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        return JSONResponse(
            status_code=400,
            content={"ok": False, "message": "فرمت فایل مجاز نیست. فقط تصاویر JPG، PNG، WEBP یا GIF مجاز هستند."}
        )

    content_bytes = await file.read()
    if len(content_bytes) == 0:
        return JSONResponse(status_code=400, content={"ok": False, "message": "فایل انتخاب‌شده خالی است."})

    if len(content_bytes) > MAX_IMAGE_BYTES:
        return JSONResponse(status_code=400, content={"ok": False, "message": "حجم تصویر نباید بیشتر از ۵ مگابایت باشد."})

    safe_filename = f"store_{store['id']}_{uuid.uuid4().hex[:16]}{ext}"
    save_path = os.path.join(UPLOAD_DIR, safe_filename)
    with open(save_path, "wb") as out_file:
        out_file.write(content_bytes)

    return {
        "ok": True,
        "image_url": f"/static/uploads/{safe_filename}"
    }


@app.put("/admin/settings")
def admin_update_settings(payload: StoreSettingsRequest, x_store_token: str = Header(default="")):
    store = database.get_store_by_token(x_store_token)
    if store is None:
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    updated = database.update_store_settings(
        store_id=store["id"],
        store_name=payload.store_name,
        telegram_bot_token=payload.telegram_bot_token,
        zarinpal_merchant_id=payload.zarinpal_merchant_id,
        zarinpal_sandbox=payload.zarinpal_sandbox,
        abandoned_cart_minutes=payload.abandoned_cart_minutes,
        welcome_message=payload.welcome_message,
        shipping_fee=payload.shipping_fee,
        free_shipping_threshold=payload.free_shipping_threshold,
        owner_telegram_chat_id=payload.owner_telegram_chat_id
    )
    if not updated:
        return JSONResponse(status_code=400, content={"ok": False, "message": "اطلاعات تنظیمات نامعتبر است."})

    return {"ok": True}


@app.put("/admin/orders/{order_id}/fulfillment")
def admin_update_order_fulfillment(
    order_id: int,
    payload: OrderFulfillmentRequest,
    x_store_token: str = Header(default="")
):
    store = database.get_store_by_token(x_store_token)
    if store is None:
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    ok, result = database.update_order_fulfillment(
        order_id=order_id,
        store_id=store["id"],
        fulfillment_status=payload.fulfillment_status,
        tracking_code=payload.tracking_code
    )
    if not ok:
        return JSONResponse(status_code=400, content={"ok": False, "message": result})

    updated_order = result
    telegram_notified = False
    cust_id = updated_order["customer_id"]
    bot_token = store["telegram_bot_token"]

    if cust_id.startswith("tg_") and bot_token:
        raw_chat_id = cust_id.replace("tg_", "")
        if raw_chat_id.isdigit():
            store_title = store["store_name"]
            rec_name = updated_order["recipient_name"] or "مشتری گرامی"
            f_status = updated_order["fulfillment_status"]
            t_code = updated_order["tracking_code"]

            msg_text = ""
            if f_status == "preparing":
                msg_text = (
                    f"{rec_name} عزیز،\n"
                    f"سفارش #{order_id} شما در فروشگاه «{store_title}» در مرحله آماده‌سازی و بسته‌بندی قرار گرفت."
                )
            elif f_status == "shipped":
                msg_text = (
                    f"{rec_name} عزیز،\n"
                    f"سفارش #{order_id} شما از فروشگاه «{store_title}» تحویل اداره پست شد!\n\n"
                    f"کد رهگیری مرسوله پستی:\n{t_code}\n\n"
                    "برای پیگیری لحظه‌ای وضعیت مرسوله خود به سامانه رهگیری شرکت پست مراجعه کنید:\n"
                    "https://tracking.post.ir"
                )
            elif f_status == "delivered":
                msg_text = (
                    f"{rec_name} عزیز،\n"
                    f"سفارش #{order_id} شما از فروشگاه «{store_title}» با موفقیت تحویل داده شد. از خرید شما سپاسگزاریم!"
                )

            if msg_text != "":
                telegram_notified = telegram_bot.send_telegram_message(
                    int(raw_chat_id),
                    msg_text,
                    bot_token=bot_token
                )

    return {
        "ok": True,
        "telegram_notified": telegram_notified,
        "order": updated_order
    }


@app.post("/admin/discounts")
def admin_create_discount(payload: DiscountCreateRequest, x_store_token: str = Header(default="")):
    store = database.get_store_by_token(x_store_token)
    if store is None:
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    ok, result = database.create_discount_code(
        store_id=store["id"],
        raw_code=payload.code,
        discount_type=payload.discount_type,
        discount_value=payload.discount_value,
        max_uses=payload.max_uses
    )
    if not ok:
        return JSONResponse(status_code=400, content={"ok": False, "message": result})

    return {"ok": True, "discount_id": result}


@app.put("/admin/discounts/{code_id}/toggle")
def admin_toggle_discount(code_id: int, x_store_token: str = Header(default="")):
    store = database.get_store_by_token(x_store_token)
    if store is None:
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    toggled = database.toggle_discount_code(code_id, store["id"])
    if not toggled:
        return JSONResponse(status_code=404, content={"ok": False, "message": "کد تخفیف یافت نشد."})

    return {"ok": True}


@app.delete("/admin/discounts/{code_id}")
def admin_delete_discount(code_id: int, x_store_token: str = Header(default="")):
    store = database.get_store_by_token(x_store_token)
    if store is None:
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    deleted = database.delete_discount_code(code_id, store["id"])
    if not deleted:
        return JSONResponse(status_code=404, content={"ok": False, "message": "کد تخفیف یافت نشد."})

    return {"ok": True}


@app.post("/admin/run-reminders")
def admin_run_reminders(x_store_token: str = Header(default="")):
    store = database.get_store_by_token(x_store_token)
    if store is None:
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    sent_count = cart_reminder.check_and_send_abandoned_reminders(target_store_id=store["id"])
    return {"ok": True, "sent_count": sent_count}


@app.post("/admin/products")
def admin_create_product(payload: NewProductRequest, x_store_token: str = Header(default="")):
    store = database.get_store_by_token(x_store_token)
    if store is None:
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
        sizes=payload.sizes.strip(),
        store_id=store["id"],
        image_url=payload.image_url.strip()
    )
    return {"ok": True, "product_id": created_id}


@app.put("/admin/products/{product_id}/image")
def admin_update_product_image(
    product_id: int,
    payload: UpdateProductImageRequest,
    x_store_token: str = Header(default="")
):
    store = database.get_store_by_token(x_store_token)
    if store is None:
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    updated = database.update_product_image(product_id, payload.image_url.strip(), store_id=store["id"])
    if updated:
        return {"ok": True}
    return JSONResponse(status_code=404, content={"ok": False, "message": "محصول یافت نشد"})


@app.put("/admin/products/{product_id}/stock")
def admin_update_stock(product_id: int, payload: UpdateStockRequest, x_store_token: str = Header(default="")):
    store = database.get_store_by_token(x_store_token)
    if store is None:
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    if payload.stock < 0:
        return JSONResponse(status_code=400, content={"ok": False, "message": "موجودی نمی‌تواند منفی باشد"})

    updated = database.update_product_stock(product_id, payload.stock, store_id=store["id"])
    if updated:
        return {"ok": True}
    return JSONResponse(status_code=404, content={"ok": False, "message": "محصول یافت نشد"})


@app.delete("/admin/products/{product_id}")
def admin_delete_product(product_id: int, x_store_token: str = Header(default="")):
    store = database.get_store_by_token(x_store_token)
    if store is None:
        return JSONResponse(status_code=401, content={"ok": False, "message": "دسترسی غیرمجاز"})

    deleted = database.delete_product(product_id, store_id=store["id"])
    if deleted:
        return {"ok": True}
    return JSONResponse(status_code=404, content={"ok": False, "message": "محصول یافت نشد"})


@app.get("/products")
def list_store_products(store: str = "default"):
    st = database.get_store_by_slug(store)
    if st is None:
        return JSONResponse(status_code=404, content={"count": 0, "items": []})

    items = database.get_all_products(store_id=st["id"])
    return {
        "count": len(items),
        "store_name": st["store_name"],
        "items": items
    }


@app.post("/api/web-checkout")
def web_store_checkout(payload: WebCheckoutRequest):
    store = database.get_store_by_slug(payload.store_slug)
    if store is None:
        return JSONResponse(status_code=404, content={"ok": False, "message": "فروشگاه مورد نظر یافت نشد یا غیرفعال است."})

    can_order, quota_reason = database.check_store_can_accept_order(store["id"])
    if not can_order:
        return JSONResponse(status_code=403, content={"ok": False, "message": quota_reason})

    product = database.get_product_by_id(payload.product_id, store_id=store["id"])
    if product is None:
        return JSONResponse(status_code=404, content={"ok": False, "message": "محصول انتخابی در این فروشگاه یافت نشد."})

    if payload.quantity < 1 or payload.quantity > product["stock"]:
        return JSONResponse(
            status_code=400,
            content={"ok": False, "message": f"تعداد درخواستی باید بین 1 تا {product['stock']} باشد."}
        )

    rec_name = payload.recipient_name.strip()
    if len(rec_name) < 3:
        return JSONResponse(status_code=400, content={"ok": False, "message": "نام و نام خانوادگی گیرنده را کامل وارد کنید."})

    valid_phone = sales_agent.validate_mobile_number(payload.phone_number)
    if valid_phone == "":
        return JSONResponse(status_code=400, content={"ok": False, "message": "شماره تلفن همراه معتبر نیست (۱۱ رقم با شروع 09)."})

    province = payload.province.strip()
    city = payload.city.strip()
    address = payload.shipping_address.strip()
    if len(province) < 2 or len(city) < 2 or len(address) < 6:
        return JSONResponse(status_code=400, content={"ok": False, "message": "استان، شهر و آدرس پستی را دقیق وارد کنید."})

    valid_postal = sales_agent.validate_postal_code(payload.postal_code)
    if valid_postal == "":
        return JSONResponse(status_code=400, content={"ok": False, "message": "کد پستی باید دقیقاً ۱۰ رقم عددی باشد."})

    subtotal_price = product["price"] * payload.quantity
    applied_code = ""
    applied_discount = 0
    net_items_price = subtotal_price

    raw_disc_code = str(payload.discount_code or "").strip()
    if raw_disc_code != "":
        disc_res = database.validate_discount_code(store["id"], raw_disc_code, subtotal_price)
        if not disc_res.get("ok"):
            return JSONResponse(status_code=400, content={"ok": False, "message": disc_res.get("message", "کد تخفیف نامعتبر است.")})
        applied_code = disc_res["code"]
        applied_discount = disc_res["discount_amount"]
        net_items_price = disc_res["final_amount"]

    shipping_cost = database.calculate_shipping_cost(store, net_items_price)
    final_price = net_items_price + shipping_cost

    customer_key = f"web_{valid_phone}"

    order_id = database.create_order(
        customer_id=customer_key,
        product_id=product["id"],
        quantity=payload.quantity,
        total_amount=final_price,
        selected_color=payload.selected_color.strip(),
        selected_size=payload.selected_size.strip(),
        recipient_name=rec_name,
        phone_number=valid_phone,
        province=province,
        city=city,
        shipping_address=address,
        postal_code=valid_postal,
        store_id=store["id"],
        discount_code=applied_code,
        discount_amount=applied_discount,
        shipping_cost=shipping_cost
    )

    callback_url = f"{config.BASE_URL}/payment/callback"
    desc = f"{store['store_name']} - سفارش وب #{order_id} - {product['name']}"
    pay_res = zarinpal.create_payment_link(
        amount_toman=final_price,
        description=desc,
        callback_url=callback_url,
        merchant_id=store["zarinpal_merchant_id"],
        is_sandbox=bool(store["zarinpal_sandbox"])
    )

    if pay_res.get("ok") is True:
        auth_code = pay_res.get("authority", "")
        pay_link = pay_res.get("payment_url", "")
        database.set_order_authority(order_id, auth_code)

        created_order = database.get_order_by_id(order_id)
        telegram_bot.send_seller_order_alert(store, created_order, event_type="created")

        return {
            "ok": True,
            "order_id": order_id,
            "shipping_cost": shipping_cost,
            "total_amount": final_price,
            "payment_url": pay_link
        }

    return JSONResponse(
        status_code=502,
        content={"ok": False, "message": f"سفارش #{order_id} ثبت شد اما خطا در درگاه رخ داد: {pay_res.get('error', '')}"}
    )


@app.get("/api/track-order")
def track_web_order(order_id: str = "", phone: str = ""):
    clean_id = sales_agent.normalize_digits(order_id).strip()
    if not clean_id.isdigit():
        return JSONResponse(status_code=400, content={"ok": False, "message": "شماره سفارش معتبر نیست."})

    valid_phone = sales_agent.validate_mobile_number(phone)
    if valid_phone == "":
        return JSONResponse(status_code=400, content={"ok": False, "message": "شماره موبایل معتبر نیست."})

    order = database.get_order_by_id(int(clean_id))
    if order is None or order["phone_number"] != valid_phone:
        return JSONResponse(status_code=404, content={"ok": False, "message": "سفارشی با این مشخصات یافت نشد."})

    store = database.get_store_by_id(order["store_id"])
    is_sandbox = bool(store["zarinpal_sandbox"]) if store is not None else True

    product = database.get_product_by_id(order["product_id"])
    prod_name = product["name"] if product is not None else "محصول"

    pay_url = ""
    if order["status"] == "pending" and order["authority"] != "":
        pay_url = cart_reminder.build_zarinpal_start_url(order["authority"], is_sandbox=is_sandbox)

    return {
        "ok": True,
        "order": {
            "id": order["id"],
            "store_name": store["store_name"] if store is not None else "فروشگاه",
            "product_name": prod_name,
            "quantity": order["quantity"],
            "selected_color": order["selected_color"],
            "selected_size": order["selected_size"],
            "shipping_cost": order["shipping_cost"],
            "total_amount": order["total_amount"],
            "discount_code": order["discount_code"],
            "discount_amount": order["discount_amount"],
            "status": order["status"],
            "fulfillment_status": order["fulfillment_status"],
            "tracking_code": order["tracking_code"],
            "ref_id": order["ref_id"],
            "payment_url": pay_url
        }
    }


@app.post("/test-chat")
def test_customer_chat(payload: ChatMessageRequest):
    store = database.get_store_by_slug(payload.store_slug)
    store_id = store["id"] if store is not None else 1

    reply_text = sales_agent.process_customer_message(payload.customer_id, payload.text, store_id=store_id)
    return {
        "customer_id": payload.customer_id,
        "reply": reply_text
    }


@app.get("/payment/callback", response_class=HTMLResponse)
def zarinpal_callback(Authority: str = "", Status: str = ""):
    if Authority == "":
        page = build_receipt_html("خطا در تراکنش", "کد پیگیری تراکنش ارسال نشده است.", is_success=False)
        return HTMLResponse(content=page, status_code=400)

    order = database.get_order_by_authority(Authority)
    if order is None:
        page = build_receipt_html("سفارش یافت نشد", "سفارشی با این کد پیگیری در سیستم ثبت نشده است.", is_success=False)
        return HTMLResponse(content=page, status_code=404)

    store = database.get_store_by_id(order["store_id"])
    store_slug = store["slug"] if store is not None else "default"
    merchant_id = store["zarinpal_merchant_id"] if store is not None else ""
    is_sandbox = bool(store["zarinpal_sandbox"]) if store is not None else True
    bot_token = store["telegram_bot_token"] if store is not None else ""

    if Status != "OK":
        page = build_receipt_html(
            "پرداخت ناموفق",
            "پرداخت توسط کاربر لغو شد یا از سمت بانک تکمیل نگردید.",
            order_id=str(order["id"]),
            store_slug=store_slug,
            is_success=False
        )
        return HTMLResponse(content=page, status_code=200)

    verify_res = zarinpal.verify_payment(
        amount_toman=order["total_amount"],
        authority=Authority,
        merchant_id=merchant_id,
        is_sandbox=is_sandbox
    )
    if verify_res.get("ok") is True:
        ref_id = str(verify_res.get("ref_id", ""))
        already_paid = (order["status"] == "paid")
        database.mark_order_paid_and_reduce_stock(order["id"], ref_id)

        if not already_paid:
            updated_order = database.get_order_by_id(order["id"])
            telegram_bot.send_seller_order_alert(store, updated_order, event_type="paid")

        cust_id = order["customer_id"]
        if not already_paid and cust_id.startswith("tg_"):
            raw_chat_id = cust_id.replace("tg_", "")
            if raw_chat_id.isdigit():
                rec_name = order["recipient_name"]
                store_title = store["store_name"] if store is not None else "فروشگاه"
                tg_notice = (
                    f"پرداخت سفارش #{order['id']} در «{store_title}» با موفقیت انجام شد!\n"
                    f"گیرنده: {rec_name}\n"
                    f"مبلغ پرداختی: {order['total_amount']:,} تومان\n"
                    f"کد پیگیری بانکی: {ref_id}\n"
                    "سفارش شما در صف آماده‌سازی و ارسال پستی قرار گرفت."
                )
                telegram_bot.send_telegram_message(int(raw_chat_id), tg_notice, bot_token=bot_token)

        page = build_receipt_html(
            "پرداخت موفق",
            "پرداخت شما با موفقیت تایید شد و موجودی انبار به‌روزرسانی گردید.",
            order_id=str(order["id"]),
            ref_id=ref_id,
            store_slug=store_slug,
            is_success=True
        )
        return HTMLResponse(content=page, status_code=200)

    page = build_receipt_html(
        "خطا در تایید پرداخت",
        "تایید تراکنش از سمت درگاه زرین‌پال انجام نشد.",
        order_id=str(order["id"]),
        store_slug=store_slug,
        is_success=False
    )
    return HTMLResponse(content=page, status_code=200)


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=config.APP_PORT, reload=True)