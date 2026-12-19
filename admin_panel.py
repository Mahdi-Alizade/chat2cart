import os
import database

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ADMIN_HTML_PATH = os.path.join(BASE_DIR, "frontend", "admin.html")


def build_dashboard_summary(store_id=1, analytics_days=14):
    store = database.get_store_by_id(store_id)
    if store is None:
        return {}

    products = database.get_all_products(store_id=store_id)
    orders = database.get_all_orders(store_id=store_id)
    discounts = database.get_store_discount_codes(store_id=store_id)
    reviews = database.get_store_reviews_admin(store_id=store_id)
    chat_threads = database.get_store_chat_threads(store_id=store_id)
    analytics = database.get_store_sales_analytics(store_id=store_id, days=analytics_days)

    paid_orders = [o for o in orders if o["status"] == "paid"]
    pending_orders = [o for o in orders if o["status"] != "paid"]
    total_revenue = sum(int(o["total_amount"] or 0) for o in paid_orders)
    low_stock_count = sum(1 for p in products if int(p["stock"] or 0) <= 5)
    unshipped_paid_count = sum(1 for o in paid_orders if o.get("fulfillment_status") == "preparing")
    pending_reviews_count = sum(1 for r in reviews if r.get("status") == "pending")

    safe_store = {
        "id": store["id"],
        "store_name": store["store_name"],
        "slug": store["slug"],
        "owner_name": store.get("owner_name", ""),
        "email": store.get("email", ""),
        "telegram_bot_token": store.get("telegram_bot_token", ""),
        "zarinpal_merchant_id": store.get("zarinpal_merchant_id", ""),
        "zarinpal_sandbox": bool(store.get("zarinpal_sandbox", 1)),
        "abandoned_cart_minutes": store.get("abandoned_cart_minutes", 30),
        "welcome_message": store.get("welcome_message", ""),
        "shipping_fee": store.get("shipping_fee", 0),
        "free_shipping_threshold": store.get("free_shipping_threshold", 0),
        "owner_telegram_chat_id": store.get("owner_telegram_chat_id", ""),
        "plan_type": store.get("plan_type", "free"),
        "max_orders_limit": store.get("max_orders_limit", 100)
    }

    return {
        "store": safe_store,
        "stats": {
            "total_revenue": total_revenue,
            "paid_orders_count": len(paid_orders),
            "pending_orders_count": len(pending_orders),
            "products_count": len(products),
            "low_stock_count": low_stock_count,
            "unshipped_paid_count": unshipped_paid_count,
            "pending_reviews_count": pending_reviews_count
        },
        "products": products,
        "orders": orders,
        "discounts": discounts,
        "reviews": reviews,
        "chat_threads": chat_threads,
        "analytics": analytics
    }


def get_admin_html():
    if os.path.exists(ADMIN_HTML_PATH):
        with open(ADMIN_HTML_PATH, "r", encoding="utf-8") as f:
            return f.read()
    return "<h3 dir='rtl' style='font-family:Tahoma;text-align:center;margin-top:50px;'>فایل frontend/admin.html یافت نشد.</h3>"