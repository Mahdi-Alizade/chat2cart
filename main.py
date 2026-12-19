import os
import secrets
from typing import Optional
from fastapi import FastAPI, HTTPException, Cookie, UploadFile, File
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import config
import database
import sales_agent
import zarinpal
import admin_panel
import super_admin_panel
import telegram_bot
import cart_reminder

app = FastAPI(title="Chat2Cart Multi-Tenant SaaS Platform")

os.makedirs("frontend/uploads", exist_ok=True)
app.mount("/static", StaticFiles(directory="frontend"), name="static")

SELLER_SESSION_TOKENS = {}
SUPER_ADMIN_TOKENS = {}


class ChatRequest(BaseModel):
    customer_id: str
    message: str
    store_slug: Optional[str] = "default"


class CartAddRequest(BaseModel):
    customer_id: str
    product_id: int
    quantity: int = 1
    selected_color: Optional[str] = ""
    selected_size: Optional[str] = ""


class OrderTrackRequest(BaseModel):
    order_id: str
    phone_number: str


class RegisterStoreRequest(BaseModel):
    store_name: str
    slug: str
    owner_name: Optional[str] = ""
    email: str
    password: str
    telegram_bot_token: Optional[str] = ""
    zarinpal_merchant_id: Optional[str] = ""
    zarinpal_sandbox: Optional[bool] = True


class LoginStoreRequest(BaseModel):
    email: str
    password: str


class SuperAdminLoginRequest(BaseModel):
    password: str


class SuperAdminStoreUpdateRequest(BaseModel):
    is_active: bool
    plan_type: str
    max_orders_limit: int


class StoreSettingsUpdateRequest(BaseModel):
    store_name: str
    telegram_bot_token: Optional[str] = ""
    zarinpal_merchant_id: Optional[str] = ""
    zarinpal_sandbox: bool = True
    abandoned_cart_minutes: int = 30
    welcome_message: Optional[str] = ""
    shipping_fee: int = 0
    free_shipping_threshold: int = 0
    owner_telegram_chat_id: Optional[str] = ""


class NewProductRequest(BaseModel):
    name: str
    price: int
    stock: int
    description: Optional[str] = ""
    colors: Optional[str] = ""
    sizes: Optional[str] = ""
    image_url: Optional[str] = ""


class UpdateStockRequest(BaseModel):
    stock: int


class NewDiscountRequest(BaseModel):
    code: str
    discount_type: str
    discount_value: int
    max_uses: int = 0


class FulfillmentUpdateRequest(BaseModel):
    fulfillment_status: str
    tracking_code: Optional[str] = ""


class VerifyOrderReviewRequest(BaseModel):
    order_id: str
    phone_number: str


class SubmitReviewRequest(BaseModel):
    order_id: str
    phone_number: str
    product_id: int
    rating: int
    comment: Optional[str] = ""
    customer_name: Optional[str] = ""


class ReviewModerationRequest(BaseModel):
    status: str
    seller_reply: Optional[str] = None


@app.on_event("startup")
def on_startup():
    database.init_db()


def get_authenticated_seller(session_token: Optional[str]):
    if not session_token or session_token not in SELLER_SESSION_TOKENS:
        raise HTTPException(status_code=401, detail="احراز هویت فروشنده انجام نشده است.")
    store_id = SELLER_SESSION_TOKENS[session_token]
    store = database.get_store_by_id(store_id)
    if store is None:
        raise HTTPException(status_code=401, detail="فروشگاه یافت نشد.")
    return store


def verify_super_admin(super_token: Optional[str]):
    if not super_token or super_token not in SUPER_ADMIN_TOKENS:
        raise HTTPException(status_code=401, detail="دسترسی سوپرادمین تایید نشد.")


# --- Storefront & Public Endpoints ---

@app.get("/", response_class=HTMLResponse)
def serve_home_storefront():
    index_path = os.path.join("frontend", "index.html")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="<h3>فایل frontend/index.html یافت نشد.</h3>", status_code=404)


@app.get("/store/{store_slug}", response_class=HTMLResponse)
def serve_specific_storefront(store_slug: str):
    store = database.get_store_by_slug(store_slug)
    if store is None:
        return HTMLResponse(
            content="<h3 dir='rtl' style='font-family:Tahoma;text-align:center;margin-top:50px;'>فروشگاه مورد نظر یافت نشد یا غیرفعال است.</h3>",
            status_code=404
        )
    index_path = os.path.join("frontend", "index.html")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(content="<h3>فایل frontend/index.html یافت نشد.</h3>", status_code=404)


@app.get("/api/stores")
def list_public_stores():
    return {"stores": database.get_all_active_stores()}


@app.get("/api/store/{store_slug}/info")
def get_store_public_info(store_slug: str):
    store = database.get_store_by_slug(store_slug)
    if store is None:
        raise HTTPException(status_code=404, detail="فروشگاه یافت نشد")

    products = database.get_all_products(store_id=store["id"])
    return {
        "store": {
            "id": store["id"],
            "slug": store["slug"],
            "store_name": store["store_name"],
            "owner_name": store["owner_name"],
            "welcome_message": store["welcome_message"],
            "shipping_fee": store["shipping_fee"],
            "free_shipping_threshold": store["free_shipping_threshold"]
        },
        "products": products
    }


@app.post("/api/store/{store_slug}/track-order")
def track_store_order(store_slug: str, req: OrderTrackRequest):
    store = database.get_store_by_slug(store_slug)
    if store is None:
        raise HTTPException(status_code=404, detail="فروشگاه یافت نشد")

    clean_id_str = database.normalize_tracking_digits(req.order_id).replace("#", "")
    if not clean_id_str.isdigit():
        raise HTTPException(status_code=400, detail="لطفاً شماره سفارش را فقط به صورت عدد وارد کنید.")

    order_info = database.lookup_order_by_id_and_phone(
        store_id=store["id"],
        order_id=int(clean_id_str),
        raw_phone=req.phone_number
    )
    if order_info is None:
        raise HTTPException(
            status_code=404,
            detail="سفارشی با این شماره سفارش و شماره موبایل در این فروشگاه یافت نشد."
        )

    return {"ok": True, "order": order_info}


@app.get("/api/store/{store_slug}/products/{product_id}/reviews")
def get_public_product_reviews(store_slug: str, product_id: int):
    store = database.get_store_by_slug(store_slug)
    if store is None:
        raise HTTPException(status_code=404, detail="فروشگاه یافت نشد")

    product = database.get_product_by_id(product_id, store_id=store["id"])
    if product is None:
        raise HTTPException(status_code=404, detail="محصول یافت نشد")

    return database.get_approved_product_reviews(store_id=store["id"], product_id=product_id)


@app.post("/api/store/{store_slug}/reviews/verify-order")
def verify_order_for_review(store_slug: str, req: VerifyOrderReviewRequest):
    store = database.get_store_by_slug(store_slug)
    if store is None:
        raise HTTPException(status_code=404, detail="فروشگاه یافت نشد")

    clean_id_str = database.normalize_tracking_digits(req.order_id).replace("#", "")
    if not clean_id_str.isdigit():
        raise HTTPException(status_code=400, detail="لطفاً شماره سفارش را فقط به صورت عدد وارد کنید.")

    ok, result = database.get_order_reviewable_items(
        store_id=store["id"],
        order_id=int(clean_id_str),
        raw_phone=req.phone_number
    )
    if not ok:
        raise HTTPException(status_code=400, detail=str(result))

    return {"ok": True, **result}


@app.post("/api/store/{store_slug}/reviews")
def submit_public_review(store_slug: str, req: SubmitReviewRequest):
    store = database.get_store_by_slug(store_slug)
    if store is None:
        raise HTTPException(status_code=404, detail="فروشگاه یافت نشد")

    clean_id_str = database.normalize_tracking_digits(req.order_id).replace("#", "")
    if not clean_id_str.isdigit():
        raise HTTPException(status_code=400, detail="لطفاً شماره سفارش را فقط به صورت عدد وارد کنید.")

    ok, result = database.submit_product_review(
        store_id=store["id"],
        order_id=int(clean_id_str),
        raw_phone=req.phone_number,
        product_id=req.product_id,
        rating=req.rating,
        comment=req.comment or "",
        customer_name=req.customer_name or ""
    )
    if not ok:
        raise HTTPException(status_code=400, detail=str(result))

    return {"ok": True, **result}


@app.post("/api/chat")
def handle_web_chat(req: ChatRequest):
    store = database.get_store_by_slug(req.store_slug or "default")
    if store is None:
        raise HTTPException(status_code=404, detail="فروشگاه مورد نظر یافت نشد.")

    reply = sales_agent.process_customer_message(
        customer_id=req.customer_id,
        user_message=req.message,
        store_id=store["id"]
    )
    cart_items = database.get_customer_cart(store["id"], req.customer_id)
    return {
        "reply": reply,
        "cart_count": len(cart_items),
        "cart_units": sum(i["quantity"] for i in cart_items)
    }


# --- Multi-Item Cart API Endpoints ---

@app.get("/api/store/{store_slug}/cart/{customer_id}")
def get_store_customer_cart(store_slug: str, customer_id: str):
    store = database.get_store_by_slug(store_slug)
    if store is None:
        raise HTTPException(status_code=404, detail="فروشگاه یافت نشد")

    items = database.get_customer_cart(store["id"], customer_id)
    subtotal = sum(i["line_total"] for i in items)
    total_units = sum(i["quantity"] for i in items)
    shipping_cost = database.calculate_shipping_cost(store, subtotal) if len(items) > 0 else 0

    return {
        "items": items,
        "subtotal": subtotal,
        "total_units": total_units,
        "shipping_cost": shipping_cost,
        "estimated_total": subtotal + shipping_cost
    }


@app.post("/api/store/{store_slug}/cart/add")
def add_to_store_customer_cart(store_slug: str, req: CartAddRequest):
    store = database.get_store_by_slug(store_slug)
    if store is None:
        raise HTTPException(status_code=404, detail="فروشگاه یافت نشد")

    ok, result = database.add_item_to_cart(
        store_id=store["id"],
        customer_id=req.customer_id,
        product_id=req.product_id,
        quantity=req.quantity,
        selected_color=req.selected_color or "",
        selected_size=req.selected_size or ""
    )
    if not ok:
        raise HTTPException(status_code=400, detail=str(result))

    items = database.get_customer_cart(store["id"], req.customer_id)
    subtotal = sum(i["line_total"] for i in items)
    total_units = sum(i["quantity"] for i in items)
    return {
        "ok": True,
        "items": items,
        "subtotal": subtotal,
        "total_units": total_units
    }


@app.delete("/api/store/{store_slug}/cart/{customer_id}/item/{cart_item_id}")
def remove_from_store_customer_cart(store_slug: str, customer_id: str, cart_item_id: int):
    store = database.get_store_by_slug(store_slug)
    if store is None:
        raise HTTPException(status_code=404, detail="فروشگاه یافت نشد")

    removed = database.remove_cart_item(store["id"], customer_id, cart_item_id)
    if not removed:
        raise HTTPException(status_code=404, detail="آیتم سبد خرید یافت نشد")

    items = database.get_customer_cart(store["id"], customer_id)
    subtotal = sum(i["line_total"] for i in items)
    total_units = sum(i["quantity"] for i in items)
    return {
        "ok": True,
        "items": items,
        "subtotal": subtotal,
        "total_units": total_units
    }


@app.delete("/api/store/{store_slug}/cart/{customer_id}")
def clear_store_customer_cart(store_slug: str, customer_id: str):
    store = database.get_store_by_slug(store_slug)
    if store is None:
        raise HTTPException(status_code=404, detail="فروشگاه یافت نشد")

    database.clear_customer_cart(store["id"], customer_id)
    database.clear_checkout_session(customer_id, store_id=store["id"])
    return {"ok": True, "items": [], "subtotal": 0, "total_units": 0}


# --- Zarinpal Payment Gateway & Callback ---

@app.get("/pay/sandbox/{authority}", response_class=HTMLResponse)
def sandbox_gateway_page(authority: str):
    order = database.get_order_by_authority(authority)
    if order is None:
        return HTMLResponse(
            content="<h3 dir='rtl' style='font-family:Tahoma;text-align:center;margin-top:40px;'>تراکنش یافت نشد.</h3>",
            status_code=404
        )

    store = database.get_store_by_id(order["store_id"])
    store_name = store["store_name"] if store is not None else "فروشگاه آنلاین"
    items = order.get("items") or database.get_order_items(order["id"])

    items_html = ""
    for idx, it in enumerate(items, start=1):
        meta = []
        if it.get("selected_color"):
            meta.append(f"رنگ: {it['selected_color']}")
        if it.get("selected_size"):
            meta.append(f"سایز: {it['selected_size']}")
        meta_str = f" ({' | '.join(meta)})" if meta else ""
        items_html += (
            f"<div style='padding:4px 0;border-bottom:1px dashed #e2e8f0;'>"
            f"{idx}. {it['product_name']}{meta_str} — {it['quantity']} عدد ({it['line_total']:,} تومان)"
            f"</div>"
        )

    if items_html == "":
        items_html = f"<div>سفارش #{order['id']} ({order['quantity']} عدد)</div>"

    success_url = f"/payment/callback?Authority={authority}&Status=OK"
    cancel_url = f"/payment/callback?Authority={authority}&Status=NOK"

    html = f"""
    <!DOCTYPE html>
    <html lang="fa" dir="rtl">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>درگاه پرداخت آزمایشی زرین‌پال</title>
        <style>
            body {{ font-family: Tahoma, sans-serif; background: #f1f5f9; display: flex; justify-content: center; align-items: center; min-height: 100vh; margin: 0; padding: 16px; }}
            .card {{ background: #fff; border-radius: 14px; padding: 26px; max-width: 460px; width: 100%; box-shadow: 0 10px 25px rgba(0,0,0,0.08); }}
            h2 {{ margin-top: 0; color: #0f172a; font-size: 18px; text-align: center; }}
            .badge {{ background: #fef3c7; color: #92400e; padding: 4px 10px; border-radius: 999px; font-size: 12px; display: inline-block; margin-bottom: 12px; }}
            .box {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px; margin: 14px 0; font-size: 13px; color: #334155; line-height: 1.7; }}
            .amount {{ font-size: 20px; font-weight: bold; color: #059669; text-align: center; margin: 14px 0; }}
            .btns {{ display: flex; gap: 10px; margin-top: 18px; }}
            a {{ flex: 1; text-align: center; padding: 12px; border-radius: 9px; text-decoration: none; font-weight: bold; font-size: 14px; }}
            .ok {{ background: #10b981; color: #fff; }}
            .nok {{ background: #ef4444; color: #fff; }}
        </style>
    </head>
    <body>
        <div class="card">
            <div style="text-align:center;"><span class="badge">محیط تست (Sandbox) زرین‌پال</span></div>
            <h2>پرداخت اینترنتی — {store_name}</h2>
            <div class="box">
                <div><strong>شماره سفارش:</strong> #{order['id']}</div>
                <div><strong>گیرنده:</strong> {order['recipient_name'] or '-'} ({order['phone_number'] or '-'})</div>
                <div style="margin-top:8px;"><strong>اقلام سبد خرید:</strong></div>
                {items_html}
            </div>
            <div class="amount">مبلغ قابل پرداخت: {order['total_amount']:,} تومان</div>
            <div class="btns">
                <a class="ok" href="{success_url}">پرداخت موفق</a>
                <a class="nok" href="{cancel_url}">انصراف از پرداخت</a>
            </div>
        </div>
    </body>
    </html>
    """
    return HTMLResponse(content=html)


@app.get("/payment/callback", response_class=HTMLResponse)
def payment_callback(Authority: str = "", Status: str = ""):
    order = database.get_order_by_authority(Authority)
    if order is None:
        return HTMLResponse(
            content="<h3 dir='rtl' style='font-family:Tahoma;text-align:center;margin-top:50px;'>سفارش مرتبط با این تراکنش یافت نشد.</h3>",
            status_code=404
        )

    store = database.get_store_by_id(order["store_id"])
    merchant_id = store["zarinpal_merchant_id"] if store is not None else ""
    is_sandbox = bool(store["zarinpal_sandbox"]) if store is not None else True
    store_name = store["store_name"] if store is not None else "فروشگاه"

    if Status != "OK":
        return HTMLResponse(
            content=f"""
            <div dir="rtl" style="font-family:Tahoma;max-width:460px;margin:60px auto;background:#fff1f2;border:1px solid #fecdd3;padding:24px;border-radius:12px;text-align:center;">
                <h3 style="color:#be123c;margin-top:0;">پرداخت ناموفق یا لغو شد</h3>
                <p style="color:#475569;font-size:14px;">سفارش #{order['id']} در «{store_name}» هنوز پرداخت نشده است.</p>
            </div>
            """
        )

    verify_res = zarinpal.verify_payment(
        amount_toman=order["total_amount"],
        authority=Authority,
        merchant_id=merchant_id,
        is_sandbox=is_sandbox
    )

    if verify_res.get("ok") is True:
        ref_id = verify_res.get("ref_id", "")
        database.mark_order_paid_and_reduce_stock(order["id"], ref_id)
        updated_order = database.get_order_by_id(order["id"])

        items = updated_order.get("items") or []
        items_text_lines = []
        for idx, it in enumerate(items, start=1):
            meta = []
            if it.get("selected_color"):
                meta.append(f"رنگ: {it['selected_color']}")
            if it.get("selected_size"):
                meta.append(f"سایز: {it['selected_size']}")
            meta_str = f" ({' | '.join(meta)})" if meta else ""
            items_text_lines.append(f"{idx}. {it['product_name']}{meta_str} × {it['quantity']} عدد")

        items_summary_block = "\n".join(items_text_lines) if items_text_lines else f"سفارش #{order['id']}"

        if str(order["customer_id"]).startswith("tg_") and store is not None:
            raw_chat_id = str(order["customer_id"]).replace("tg_", "", 1)
            receipt_msg = (
                f"پرداخت شما در «{store_name}» با موفقیت تایید شد!\n\n"
                f"شماره سفارش: #{order['id']}\n"
                f"کد پیگیری تراکنش: {ref_id}\n"
                f"مبلغ پرداختی: {order['total_amount']:,} تومان\n\n"
                f"اقلام سفارش:\n{items_summary_block}\n\n"
                "سفارش شما در صف آماده‌سازی و ارسال قرار گرفت."
            )
            telegram_bot.send_telegram_message(
                raw_chat_id,
                receipt_msg,
                bot_token=store["telegram_bot_token"]
            )

        if store is not None:
            telegram_bot.send_seller_order_alert(store, updated_order, event_type="paid")

        return HTMLResponse(
            content=f"""
            <div dir="rtl" style="font-family:Tahoma;max-width:480px;margin:60px auto;background:#ecfdf5;border:1px solid #a7f3d0;padding:26px;border-radius:14px;text-align:center;">
                <h2 style="color:#047857;margin-top:0;">پرداخت با موفقیت انجام شد!</h2>
                <p style="color:#334155;font-size:14px;">فروشگاه: <strong>{store_name}</strong></p>
                <p style="color:#334155;font-size:14px;">شماره سفارش: <strong>#{order['id']}</strong></p>
                <p style="color:#334155;font-size:14px;">کد پیگیری بانکی: <strong>{ref_id}</strong></p>
                <p style="color:#065f46;font-size:15px;font-weight:bold;">مبلغ پرداختی: {order['total_amount']:,} تومان</p>
                <div style="background:#ffffff;border-radius:10px;padding:12px;margin-top:14px;text-align:right;font-size:13px;color:#334155;white-space:pre-line;">{items_summary_block}</div>
            </div>
            """
        )

    return HTMLResponse(
        content=f"""
        <div dir="rtl" style="font-family:Tahoma;max-width:460px;margin:60px auto;background:#fff1f2;border:1px solid #fecdd3;padding:24px;border-radius:12px;text-align:center;">
            <h3 style="color:#be123c;margin-top:0;">خطا در تایید تراکنش</h3>
            <p style="color:#475569;font-size:14px;">{verify_res.get('error', 'تایید تراکنش ناموفق بود.')}</p>
        </div>
        """,
        status_code=400
    )


# --- Seller Authentication & Dashboard ---

@app.get("/admin", response_class=HTMLResponse)
def seller_dashboard_page():
    return HTMLResponse(content=admin_panel.get_admin_html())


@app.post("/api/auth/register")
def api_register_store(req: RegisterStoreRequest):
    ok, result = database.register_store(
        store_name=req.store_name,
        raw_slug=req.slug,
        owner_name=req.owner_name or "",
        email=req.email,
        password=req.password,
        telegram_bot_token=req.telegram_bot_token or "",
        zarinpal_merchant_id=req.zarinpal_merchant_id or "",
        zarinpal_sandbox=1 if req.zarinpal_sandbox else 0
    )
    if not ok:
        raise HTTPException(status_code=400, detail=str(result))

    token = secrets.token_hex(24)
    SELLER_SESSION_TOKENS[token] = result["id"]
    response = JSONResponse(content={"ok": True, "store_slug": result["slug"]})
    response.set_cookie(key="seller_session", value=token, httponly=True, samesite="lax")
    return response


@app.post("/api/auth/login")
def api_login_store(req: LoginStoreRequest):
    store = database.authenticate_store(req.email, req.password)
    if store is None:
        raise HTTPException(status_code=401, detail="ایمیل یا رمز عبور اشتباه است.")

    token = secrets.token_hex(24)
    SELLER_SESSION_TOKENS[token] = store["id"]
    response = JSONResponse(content={"ok": True, "store_slug": store["slug"]})
    response.set_cookie(key="seller_session", value=token, httponly=True, samesite="lax")
    return response


@app.post("/api/auth/logout")
def api_logout_store(seller_session: Optional[str] = Cookie(default=None)):
    if seller_session and seller_session in SELLER_SESSION_TOKENS:
        del SELLER_SESSION_TOKENS[seller_session]
    response = JSONResponse(content={"ok": True})
    response.delete_cookie("seller_session")
    return response


@app.get("/api/admin/summary")
def api_admin_summary(seller_session: Optional[str] = Cookie(default=None)):
    store = get_authenticated_seller(seller_session)
    return admin_panel.build_dashboard_summary(store_id=store["id"])


@app.get("/api/admin/analytics")
def api_admin_analytics(days: int = 14, seller_session: Optional[str] = Cookie(default=None)):
    store = get_authenticated_seller(seller_session)
    safe_days = max(1, min(365, int(days or 14)))
    return database.get_store_sales_analytics(store_id=store["id"], days=safe_days)


@app.post("/api/admin/settings")
def api_admin_update_settings(req: StoreSettingsUpdateRequest, seller_session: Optional[str] = Cookie(default=None)):
    store = get_authenticated_seller(seller_session)
    ok = database.update_store_settings(
        store_id=store["id"],
        store_name=req.store_name,
        telegram_bot_token=req.telegram_bot_token or "",
        zarinpal_merchant_id=req.zarinpal_merchant_id or "",
        zarinpal_sandbox=req.zarinpal_sandbox,
        abandoned_cart_minutes=req.abandoned_cart_minutes,
        welcome_message=req.welcome_message or "",
        shipping_fee=req.shipping_fee,
        free_shipping_threshold=req.free_shipping_threshold,
        owner_telegram_chat_id=req.owner_telegram_chat_id or ""
    )
    if not ok:
        raise HTTPException(status_code=400, detail="به‌روزرسانی تنظیمات ناموفق بود.")
    return {"ok": True}


@app.post("/api/admin/test-telegram-alert")
def api_admin_test_telegram_alert(seller_session: Optional[str] = Cookie(default=None)):
    store = get_authenticated_seller(seller_session)
    bot_token = str(store.get("telegram_bot_token", "")).strip()
    chat_id = str(store.get("owner_telegram_chat_id", "")).strip()

    if bot_token == "" or "your_" in bot_token:
        raise HTTPException(status_code=400, detail="ابتدا توکن ربات تلگرام فروشگاه را در تنظیمات ثبت کنید.")
    if chat_id == "":
        raise HTTPException(status_code=400, detail="ابتدا شناسه عددی چت مدیر (Chat ID) را در تنظیمات ذخیره کنید.")

    sent = telegram_bot.send_telegram_message(
        chat_id,
        f"تست اتصال اعلان سفارش‌ها موفق بود!\nفروشگاه: {store['store_name']}\nاز این پس سفارش‌های جدید (تک‌محصولی و چندمحصولی) به صورت آنی به این حساب تلگرام ارسال می‌شوند.",
        bot_token=bot_token
    )
    if not sent:
        raise HTTPException(status_code=400, detail="ارسال پیام به تلگرام ناموفق بود. مطمئن شوید ربات را در تلگرام /start کرده‌اید.")
    return {"ok": True}


@app.post("/api/admin/products")
def api_admin_add_product(req: NewProductRequest, seller_session: Optional[str] = Cookie(default=None)):
    store = get_authenticated_seller(seller_session)
    if len(req.name.strip()) < 2:
        raise HTTPException(status_code=400, detail="نام محصول باید حداقل ۲ کاراکتر باشد.")
    if req.price <= 0:
        raise HTTPException(status_code=400, detail="قیمت محصول باید بزرگ‌تر از صفر باشد.")
    if req.stock < 0:
        raise HTTPException(status_code=400, detail="موجودی نمی‌تواند منفی باشد.")

    new_id = database.add_product(
        name=req.name.strip(),
        price=req.price,
        stock=req.stock,
        description=(req.description or "").strip(),
        colors=(req.colors or "").strip(),
        sizes=(req.sizes or "").strip(),
        store_id=store["id"],
        image_url=(req.image_url or "").strip()
    )
    return {"ok": True, "id": new_id}


@app.post("/api/admin/products/upload-image")
async def api_admin_upload_product_image(
    file: UploadFile = File(...),
    seller_session: Optional[str] = Cookie(default=None)
):
    store = get_authenticated_seller(seller_session)
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
        raise HTTPException(status_code=400, detail="فرمت تصویر مجاز نیست (فقط jpg, png, webp).")

    filename = f"store_{store['id']}_{secrets.token_hex(8)}{ext}"
    save_path = os.path.join("frontend", "uploads", filename)
    content = await file.read()
    with open(save_path, "wb") as f:
        f.write(content)

    return {"ok": True, "image_url": f"/static/uploads/{filename}"}


@app.patch("/api/admin/products/{product_id}/stock")
def api_admin_update_stock(product_id: int, req: UpdateStockRequest, seller_session: Optional[str] = Cookie(default=None)):
    store = get_authenticated_seller(seller_session)
    if req.stock < 0:
        raise HTTPException(status_code=400, detail="موجودی نمی‌تواند منفی باشد.")
    updated = database.update_product_stock(product_id, req.stock, store_id=store["id"])
    if not updated:
        raise HTTPException(status_code=404, detail="محصول یافت نشد.")
    return {"ok": True}


@app.delete("/api/admin/products/{product_id}")
def api_admin_delete_product(product_id: int, seller_session: Optional[str] = Cookie(default=None)):
    store = get_authenticated_seller(seller_session)
    deleted = database.delete_product(product_id, store_id=store["id"])
    if not deleted:
        raise HTTPException(status_code=404, detail="محصول یافت نشد.")
    return {"ok": True}


@app.patch("/api/admin/orders/{order_id}/fulfillment")
def api_admin_update_fulfillment(order_id: int, req: FulfillmentUpdateRequest, seller_session: Optional[str] = Cookie(default=None)):
    store = get_authenticated_seller(seller_session)
    ok, result = database.update_order_fulfillment(
        order_id=order_id,
        store_id=store["id"],
        fulfillment_status=req.fulfillment_status,
        tracking_code=req.tracking_code or ""
    )
    if not ok:
        raise HTTPException(status_code=400, detail=str(result))

    updated_order = result
    if updated_order["fulfillment_status"] == "shipped" and str(updated_order["customer_id"]).startswith("tg_"):
        raw_chat_id = str(updated_order["customer_id"]).replace("tg_", "", 1)
        ship_msg = (
            f"بسته سفارش #{updated_order['id']} شما از «{store['store_name']}» تحویل پست شد!\n\n"
            f"کد رهگیری مرسوله پستی: {updated_order['tracking_code']}\n"
            "لینک سامانه رهگیری مرسولات پست:\n"
            "https://tracking.post.ir"
        )
        telegram_bot.send_telegram_message(raw_chat_id, ship_msg, bot_token=store["telegram_bot_token"])

    return {"ok": True}


@app.post("/api/admin/discounts")
def api_admin_create_discount(req: NewDiscountRequest, seller_session: Optional[str] = Cookie(default=None)):
    store = get_authenticated_seller(seller_session)
    ok, res = database.create_discount_code(
        store_id=store["id"],
        raw_code=req.code,
        discount_type=req.discount_type,
        discount_value=req.discount_value,
        max_uses=req.max_uses
    )
    if not ok:
        raise HTTPException(status_code=400, detail=str(res))
    return {"ok": True, "id": res}


@app.patch("/api/admin/discounts/{code_id}/toggle")
def api_admin_toggle_discount(code_id: int, seller_session: Optional[str] = Cookie(default=None)):
    store = get_authenticated_seller(seller_session)
    ok = database.toggle_discount_code(code_id, store["id"])
    if not ok:
        raise HTTPException(status_code=404, detail="کد تخفیف یافت نشد.")
    return {"ok": True}


@app.delete("/api/admin/discounts/{code_id}")
def api_admin_delete_discount(code_id: int, seller_session: Optional[str] = Cookie(default=None)):
    store = get_authenticated_seller(seller_session)
    ok = database.delete_discount_code(code_id, store["id"])
    if not ok:
        raise HTTPException(status_code=404, detail="کد تخفیف یافت نشد.")
    return {"ok": True}


@app.get("/api/admin/chats/{customer_id}")
def api_admin_get_chat_thread(customer_id: str, seller_session: Optional[str] = Cookie(default=None)):
    store = get_authenticated_seller(seller_session)
    messages = database.get_full_chat_thread(store["id"], customer_id)
    return {"customer_id": customer_id, "messages": messages}


@app.post("/api/admin/run-abandoned-reminders")
def api_admin_run_abandoned_reminders(seller_session: Optional[str] = Cookie(default=None)):
    store = get_authenticated_seller(seller_session)
    sent_count = cart_reminder.check_and_send_abandoned_reminders(target_store_id=store["id"])
    return {"ok": True, "sent_count": sent_count}


@app.get("/api/admin/reviews")
def api_admin_list_reviews(status: str = "all", seller_session: Optional[str] = Cookie(default=None)):
    store = get_authenticated_seller(seller_session)
    return {"reviews": database.get_store_reviews_admin(store_id=store["id"], status_filter=status)}


@app.patch("/api/admin/reviews/{review_id}")
def api_admin_moderate_review(
    review_id: int,
    req: ReviewModerationRequest,
    seller_session: Optional[str] = Cookie(default=None)
):
    store = get_authenticated_seller(seller_session)
    ok, msg = database.update_review_moderation(
        review_id=review_id,
        store_id=store["id"],
        status=req.status,
        seller_reply=req.seller_reply
    )
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"ok": True}


@app.delete("/api/admin/reviews/{review_id}")
def api_admin_delete_review(review_id: int, seller_session: Optional[str] = Cookie(default=None)):
    store = get_authenticated_seller(seller_session)
    ok = database.delete_review(review_id=review_id, store_id=store["id"])
    if not ok:
        raise HTTPException(status_code=404, detail="نظر یافت نشد.")
    return {"ok": True}


# --- Super Admin Endpoints ---

@app.get("/superadmin", response_class=HTMLResponse)
def super_admin_page():
    return HTMLResponse(content=super_admin_panel.get_super_admin_html())


@app.post("/api/superadmin/login")
def api_super_admin_login(req: SuperAdminLoginRequest):
    expected_pwd = config.get_live_admin_password() or "admin1234"
    if req.password != expected_pwd:
        raise HTTPException(status_code=401, detail="رمز عبور سوپرادمین اشتباه است.")

    token = secrets.token_hex(24)
    SUPER_ADMIN_TOKENS[token] = True
    response = JSONResponse(content={"ok": True})
    response.set_cookie(key="super_token", value=token, httponly=True, samesite="lax")
    return response


@app.get("/api/superadmin/overview")
def api_super_admin_overview(super_token: Optional[str] = Cookie(default=None)):
    verify_super_admin(super_token)
    return database.get_super_admin_overview()


@app.patch("/api/superadmin/stores/{store_id}")
def api_super_admin_update_store(
    store_id: int,
    req: SuperAdminStoreUpdateRequest,
    super_token: Optional[str] = Cookie(default=None)
):
    verify_super_admin(super_token)
    ok, msg = database.update_store_plan_and_status(
        store_id=store_id,
        is_active=req.is_active,
        plan_type=req.plan_type,
        max_orders_limit=req.max_orders_limit
    )
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"ok": True}