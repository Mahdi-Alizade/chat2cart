import datetime
import database


def build_dashboard_summary(store):
    store_id = store["id"]
    products = database.get_all_products(store_id=store_id)
    orders = database.get_all_orders(store_id=store_id)
    discounts = database.get_store_discount_codes(store_id=store_id)

    now_utc = datetime.datetime.utcnow()
    today_str = now_utc.strftime("%Y-%m-%d")

    last_7_days_map = {}
    day_labels_ordered = []
    for offset in range(6, -1, -1):
        d_str = (now_utc - datetime.timedelta(days=offset)).strftime("%Y-%m-%d")
        day_labels_ordered.append(d_str)
        last_7_days_map[d_str] = {
            "date": d_str,
            "revenue": 0,
            "orders_count": 0
        }

    total_revenue = 0
    today_revenue = 0
    today_orders_count = 0
    paid_count = 0
    total_discounts_granted = 0
    telegram_revenue = 0
    web_revenue = 0

    product_sales_map = {}
    enriched_orders = []

    for ord_item in orders:
        prod_info = database.get_product_by_id(ord_item["product_id"], store_id=store_id)
        prod_title = prod_info["name"] if prod_info is not None else "محصول حذف‌شده"
        created_date = str(ord_item["created_at"] or "")[:10]

        if ord_item["status"] == "paid":
            amount = ord_item["total_amount"]
            disc_amt = ord_item["discount_amount"]
            total_revenue = total_revenue + amount
            total_discounts_granted = total_discounts_granted + disc_amt
            paid_count = paid_count + 1

            if created_date == today_str:
                today_revenue = today_revenue + amount
                today_orders_count = today_orders_count + 1

            if created_date in last_7_days_map:
                last_7_days_map[created_date]["revenue"] = last_7_days_map[created_date]["revenue"] + amount
                last_7_days_map[created_date]["orders_count"] = last_7_days_map[created_date]["orders_count"] + 1

            if str(ord_item["customer_id"]).startswith("tg_"):
                telegram_revenue = telegram_revenue + amount
            else:
                web_revenue = web_revenue + amount

            if prod_title not in product_sales_map:
                product_sales_map[prod_title] = {
                    "product_name": prod_title,
                    "units_sold": 0,
                    "revenue": 0
                }
            product_sales_map[prod_title]["units_sold"] = product_sales_map[prod_title]["units_sold"] + ord_item["quantity"]
            product_sales_map[prod_title]["revenue"] = product_sales_map[prod_title]["revenue"] + amount

        enriched_orders.append({
            "id": ord_item["id"],
            "customer_id": ord_item["customer_id"],
            "product_name": prod_title,
            "quantity": ord_item["quantity"],
            "selected_color": ord_item["selected_color"],
            "selected_size": ord_item["selected_size"],
            "total_amount": ord_item["total_amount"],
            "shipping_cost": ord_item["shipping_cost"],
            "discount_code": ord_item["discount_code"],
            "discount_amount": ord_item["discount_amount"],
            "status": ord_item["status"],
            "fulfillment_status": ord_item["fulfillment_status"],
            "tracking_code": ord_item["tracking_code"],
            "shipped_at": ord_item["shipped_at"],
            "ref_id": ord_item["ref_id"],
            "recipient_name": ord_item["recipient_name"],
            "phone_number": ord_item["phone_number"],
            "province": ord_item["province"],
            "city": ord_item["city"],
            "shipping_address": ord_item["shipping_address"],
            "postal_code": ord_item["postal_code"],
            "created_at": ord_item["created_at"],
            "reminder_sent": ord_item["reminder_sent"]
        })

    avg_order_value = int(total_revenue / paid_count) if paid_count > 0 else 0
    conversion_rate = round((paid_count / len(orders)) * 100, 1) if len(orders) > 0 else 0.0

    top_products = sorted(
        list(product_sales_map.values()),
        key=lambda x: x["revenue"],
        reverse=True
    )[:5]

    daily_sales = [last_7_days_map[d] for d in day_labels_ordered]

    return {
        "store": {
            "id": store["id"],
            "slug": store["slug"],
            "store_name": store["store_name"],
            "owner_name": store["owner_name"],
            "email": store["email"],
            "telegram_bot_token": store["telegram_bot_token"],
            "owner_telegram_chat_id": store.get("owner_telegram_chat_id", ""),
            "zarinpal_merchant_id": store["zarinpal_merchant_id"],
            "zarinpal_sandbox": store["zarinpal_sandbox"],
            "abandoned_cart_minutes": store["abandoned_cart_minutes"],
            "welcome_message": store["welcome_message"],
            "plan_type": store["plan_type"],
            "max_orders_limit": store["max_orders_limit"],
            "shipping_fee": store["shipping_fee"],
            "free_shipping_threshold": store["free_shipping_threshold"]
        },
        "stats": {
            "total_revenue": total_revenue,
            "today_revenue": today_revenue,
            "today_orders_count": today_orders_count,
            "avg_order_value": avg_order_value,
            "conversion_rate": conversion_rate,
            "total_discounts_granted": total_discounts_granted,
            "telegram_revenue": telegram_revenue,
            "web_revenue": web_revenue,
            "paid_orders_count": paid_count,
            "total_orders_count": len(orders),
            "total_products": len(products)
        },
        "analytics": {
            "daily_sales": daily_sales,
            "top_products": top_products
        },
        "discounts": discounts,
        "products": products,
        "orders": enriched_orders
    }


def render_dashboard_html():
    html_page = r"""
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>پورتال فروشندگان | Chat2Cart SaaS</title>
    <style>
        * {
            box-sizing: border-box;
        }
        body {
            font-family: Tahoma, sans-serif;
            background-color: #f1f5f9;
            color: #1e293b;
            margin: 0;
            padding: 0;
            line-height: 1.7;
        }
        .auth-wrapper {
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 100vh;
            padding: 20px;
        }
        .auth-card {
            background: #ffffff;
            padding: 28px;
            border-radius: 14px;
            box-shadow: 0 6px 24px rgba(15, 23, 42, 0.08);
            width: 100%;
            max-width: 460px;
        }
        .auth-header {
            text-align: center;
            margin-bottom: 18px;
        }
        .auth-header h2 {
            margin: 0 0 6px 0;
            color: #0f172a;
        }
        .tabs {
            display: grid;
            grid-template-columns: 1fr 1fr;
            background: #f1f5f9;
            padding: 4px;
            border-radius: 10px;
            margin-bottom: 18px;
        }
        .tab-btn {
            background: transparent;
            color: #475569;
            padding: 9px;
            border-radius: 8px;
            font-weight: bold;
        }
        .tab-btn.active {
            background: #ffffff;
            color: #2563eb;
            box-shadow: 0 1px 4px rgba(0,0,0,0.08);
        }
        .field-group {
            margin-bottom: 12px;
        }
        .field-group label {
            display: block;
            font-size: 12px;
            font-weight: bold;
            margin-bottom: 4px;
            color: #334155;
        }
        .container {
            max-width: 1340px;
            margin: 0 auto;
            padding: 24px 16px;
        }
        .topbar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            background: #ffffff;
            padding: 16px 24px;
            border-radius: 12px;
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
            margin-bottom: 20px;
        }
        .topbar h1 {
            font-size: 19px;
            margin: 0;
        }
        .store-link-pill {
            display: inline-block;
            background: #eff6ff;
            color: #1d4ed8;
            border: 1px solid #bfdbfe;
            padding: 4px 10px;
            border-radius: 8px;
            font-size: 12px;
            margin-top: 6px;
            text-decoration: none;
            font-weight: bold;
        }
        .plan-pill {
            display: inline-block;
            background: #f0fdf4;
            color: #15803d;
            border: 1px solid #bbf7d0;
            padding: 4px 10px;
            border-radius: 8px;
            font-size: 12px;
            margin-top: 6px;
            margin-right: 6px;
            font-weight: bold;
        }
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 14px;
            margin-bottom: 20px;
        }
        .stat-box {
            background: #ffffff;
            padding: 18px;
            border-radius: 12px;
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
        }
        .stat-label {
            font-size: 12px;
            color: #64748b;
            margin-bottom: 6px;
        }
        .stat-value {
            font-size: 20px;
            font-weight: bold;
            color: #0f172a;
        }
        .stat-sub {
            font-size: 11px;
            color: #16a34a;
            margin-top: 4px;
        }
        .dash-nav-tabs {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            background: #ffffff;
            padding: 10px;
            border-radius: 12px;
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
            margin-bottom: 20px;
        }
        .dash-tab-btn {
            background: #f8fafc;
            color: #334155;
            border: 1px solid #e2e8f0;
            padding: 9px 16px;
            border-radius: 9px;
            font-weight: bold;
            font-size: 13px;
            cursor: pointer;
        }
        .dash-tab-btn.active {
            background: #2563eb;
            color: #ffffff;
            border-color: #2563eb;
        }
        .panel {
            background: #ffffff;
            padding: 24px;
            border-radius: 12px;
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
            margin-bottom: 24px;
        }
        .panel-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
            border-bottom: 1px solid #e2e8f0;
            padding-bottom: 12px;
            margin-bottom: 18px;
        }
        .panel-header h2 {
            margin: 0;
            font-size: 16px;
        }
        .panel h2 {
            margin-top: 0;
            font-size: 16px;
            border-bottom: 1px solid #e2e8f0;
            padding-bottom: 12px;
            margin-bottom: 18px;
        }
        .chat-history-layout {
            display: grid;
            grid-template-columns: 340px 1fr;
            gap: 18px;
            min-height: 460px;
        }
        @media (max-width: 860px) {
            .chat-history-layout {
                grid-template-columns: 1fr;
            }
        }
        .threads-sidebar {
            border: 1px solid #e2e8f0;
            border-radius: 10px;
            background: #f8fafc;
            display: flex;
            flex-direction: column;
            overflow: hidden;
        }
        .threads-search-box {
            padding: 10px;
            border-bottom: 1px solid #e2e8f0;
            background: #ffffff;
        }
        .threads-list {
            overflow-y: auto;
            max-height: 430px;
        }
        .thread-item {
            padding: 12px;
            border-bottom: 1px solid #e2e8f0;
            cursor: pointer;
            transition: background 0.15s;
        }
        .thread-item:hover {
            background: #eff6ff;
        }
        .thread-item.active {
            background: #dbeafe;
            border-right: 4px solid #2563eb;
        }
        .thread-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 6px;
            margin-bottom: 4px;
        }
        .thread-cid {
            font-weight: bold;
            font-size: 12px;
            direction: ltr;
            color: #0f172a;
        }
        .thread-preview {
            font-size: 12px;
            color: #475569;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .thread-meta {
            display: flex;
            justify-content: space-between;
            font-size: 11px;
            color: #64748b;
            margin-top: 4px;
        }
        .chat-viewer-pane {
            border: 1px solid #e2e8f0;
            border-radius: 10px;
            display: flex;
            flex-direction: column;
            background: #ffffff;
        }
        .chat-viewer-header {
            padding: 12px 16px;
            border-bottom: 1px solid #e2e8f0;
            background: #f8fafc;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .chat-viewer-messages {
            flex: 1;
            padding: 16px;
            overflow-y: auto;
            max-height: 410px;
            background: #f8fafc;
        }
        .hist-bubble {
            max-width: 78%;
            padding: 10px 14px;
            border-radius: 12px;
            margin-bottom: 10px;
            font-size: 13px;
            white-space: pre-line;
        }
        .hist-user {
            background: #2563eb;
            color: #ffffff;
            margin-right: auto;
        }
        .hist-bot {
            background: #ffffff;
            color: #1e293b;
            border: 1px solid #cbd5e1;
            margin-left: auto;
        }
        .hist-time {
            display: block;
            font-size: 10px;
            opacity: 0.75;
            margin-top: 4px;
            direction: ltr;
        }
        .analytics-grid {
            display: grid;
            grid-template-columns: 1.4fr 1fr;
            gap: 20px;
        }
        @media (max-width: 820px) {
            .analytics-grid {
                grid-template-columns: 1fr;
            }
        }
        .chart-card {
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: 10px;
            padding: 16px;
        }
        .chart-title {
            font-size: 13px;
            font-weight: bold;
            margin: 0 0 12px 0;
            color: #334155;
        }
        .bar-row {
            display: flex;
            align-items: center;
            gap: 10px;
            margin-bottom: 10px;
            font-size: 12px;
        }
        .bar-date {
            width: 82px;
            direction: ltr;
            text-align: left;
            color: #475569;
        }
        .bar-track {
            flex: 1;
            background: #e2e8f0;
            height: 12px;
            border-radius: 6px;
            overflow: hidden;
        }
        .bar-fill {
            background: #2563eb;
            height: 100%;
            border-radius: 6px;
            transition: width 0.3s ease;
        }
        .bar-val {
            width: 115px;
            text-align: left;
            font-weight: bold;
        }
        .channel-split {
            display: flex;
            justify-content: space-between;
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 8px;
            padding: 10px 12px;
            margin-bottom: 12px;
            font-size: 12px;
        }
        .form-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
            gap: 12px;
            margin-bottom: 16px;
        }
        input, select, textarea {
            width: 100%;
            padding: 10px 12px;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            font-family: Tahoma, sans-serif;
            font-size: 13px;
            background: #ffffff;
        }
        textarea {
            resize: vertical;
            min-height: 68px;
        }
        .ltr-input {
            direction: ltr;
            text-align: left;
        }
        button {
            padding: 10px 16px;
            border: none;
            border-radius: 8px;
            font-family: Tahoma, sans-serif;
            font-size: 13px;
            cursor: pointer;
            font-weight: bold;
        }
        .btn-primary {
            background-color: #2563eb;
            color: #ffffff;
        }
        .btn-primary:hover {
            background-color: #1d4ed8;
        }
        .btn-warning {
            background-color: #d97706;
            color: #ffffff;
        }
        .btn-success {
            background-color: #16a34a;
            color: #ffffff;
            padding: 6px 10px;
            font-size: 12px;
        }
        .btn-danger {
            background-color: #dc2626;
            color: #ffffff;
            padding: 6px 10px;
            font-size: 12px;
        }
        .btn-secondary {
            background-color: #e2e8f0;
            color: #1e293b;
        }
        .table-wrap {
            overflow-x: auto;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            font-size: 13px;
        }
        th, td {
            text-align: right;
            padding: 12px 10px;
            border-bottom: 1px solid #e2e8f0;
            vertical-align: top;
        }
        th {
            background-color: #f8fafc;
            color: #475569;
            white-space: nowrap;
        }
        .prod-thumb {
            width: 56px;
            height: 56px;
            object-fit: cover;
            border-radius: 8px;
            border: 1px solid #cbd5e1;
            display: block;
            background: #f8fafc;
        }
        .no-thumb {
            width: 56px;
            height: 56px;
            border-radius: 8px;
            border: 1px dashed #cbd5e1;
            background: #f8fafc;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 10px;
            color: #94a3b8;
            text-align: center;
        }
        .badge {
            display: inline-block;
            padding: 3px 9px;
            border-radius: 14px;
            font-size: 11px;
            font-weight: bold;
            white-space: nowrap;
        }
        .badge-paid {
            background-color: #dcfce7;
            color: #166534;
        }
        .badge-pending {
            background-color: #fef3c7;
            color: #92400e;
        }
        .badge-shipped {
            background-color: #dbeafe;
            color: #1e40af;
        }
        .badge-delivered {
            background-color: #f3e8ff;
            color: #6b21a8;
        }
        .badge-inactive {
            background-color: #fee2e2;
            color: #991b1b;
        }
        .stock-control {
            display: flex;
            gap: 6px;
            align-items: center;
        }
        .stock-input {
            width: 70px;
            padding: 6px;
        }
        .fulfill-box {
            display: flex;
            flex-direction: column;
            gap: 6px;
            min-width: 215px;
        }
        .fulfill-box select, .fulfill-box input {
            padding: 6px 8px;
            font-size: 12px;
        }
        .sub-info {
            display: block;
            color: #64748b;
            font-size: 12px;
            margin-top: 4px;
        }
        .error-text {
            color: #dc2626;
            font-size: 13px;
            margin-top: 10px;
        }
        .hint-box {
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            padding: 10px 12px;
            border-radius: 8px;
            font-size: 12px;
            color: #475569;
            margin-top: 14px;
        }
    </style>
</head>
<body>

<div id="authBox" class="auth-wrapper">
    <div class="auth-card">
        <div class="auth-header">
            <h2>پلتفرم فروشگاه‌ساز Chat2Cart</h2>
            <p style="font-size: 13px; color: #64748b; margin: 0;">فروشگاه مستقل خود را با ربات تلگرام و درگاه زرین‌پال بسازید</p>
        </div>

        <div class="tabs">
            <button type="button" id="tabLoginBtn" class="tab-btn active" onclick="switchAuthTab('login')">ورود فروشندگان</button>
            <button type="button" id="tabRegisterBtn" class="tab-btn" onclick="switchAuthTab('register')">ساخت فروشگاه جدید</button>
        </div>

        <div id="loginFormPane">
            <div class="field-group">
                <label>ایمیل فروشنده:</label>
                <input type="email" id="loginEmail" class="ltr-input" placeholder="seller@example.com">
            </div>
            <div class="field-group">
                <label>رمز عبور:</label>
                <input type="password" id="loginPassword" class="ltr-input" placeholder="••••••••">
            </div>
            <button class="btn-primary" style="width: 100%; margin-top: 6px;" onclick="loginSeller()">ورود به پنل فروشگاه</button>
            <div class="hint-box">
                حساب پیش‌فرض سیستم: <strong>admin@chat2cart.ir</strong> (با رمز <code>ADMIN_PASSWORD</code> داخل فایل <code>.env</code>)
            </div>
        </div>

        <div id="registerFormPane" style="display: none;">
            <div class="field-group">
                <label>نام فروشگاه (فارسی):</label>
                <input type="text" id="regStoreName" placeholder="مثلا: بوتیک پوشاک آوا">
            </div>
            <div class="field-group">
                <label>نامک انگلیسی آدرس فروشگاه (Slug):</label>
                <input type="text" id="regSlug" class="ltr-input" placeholder="ava-boutique">
            </div>
            <div class="field-group">
                <label>نام و نام خانوادگی مالک فروشگاه:</label>
                <input type="text" id="regOwnerName" placeholder="نام مدیر فروشگاه">
            </div>
            <div class="field-group">
                <label>ایمیل:</label>
                <input type="email" id="regEmail" class="ltr-input" placeholder="ava@example.com">
            </div>
            <div class="field-group">
                <label>رمز عبور (حداقل ۶ کاراکتر):</label>
                <input type="password" id="regPassword" class="ltr-input" placeholder="••••••••">
            </div>
            <div class="field-group">
                <label>توکن ربات تلگرام اختصاصی (اختیاری - قابل تنظیم در پنل):</label>
                <input type="text" id="regTgToken" class="ltr-input" placeholder="123456789:ABCdef...">
            </div>
            <div class="field-group">
                <label>مرچنت‌کد زرین‌پال اختصاصی (یا mock برای تست):</label>
                <input type="text" id="regMerchantId" class="ltr-input" placeholder="00000000-0000-0000-0000-000000000000">
            </div>
            <button class="btn-primary" style="width: 100%; margin-top: 6px;" onclick="registerSeller()">ثبت‌نام و ساخت فروشگاه</button>
        </div>

        <div id="authError" class="error-text"></div>
    </div>
</div>

<div id="dashboardBox" class="container" style="display: none;">
    <div class="topbar">
        <div>
            <h1 id="topbarStoreName">پنل مدیریت فروشگاه</h1>
            <div>
                <a id="storeFrontLink" href="/" target="_blank" class="store-link-pill">مشاهده صفحه اختصاصی فروشگاه</a>
                <span id="storePlanBadge" class="plan-pill">اشتراک فعال</span>
            </div>
        </div>
        <div style="display: flex; gap: 8px; flex-wrap: wrap;">
            <button class="btn-warning" onclick="triggerAbandonedReminders()">ارسال یادآوری سبدهای رهاشده</button>
            <button class="btn-secondary" onclick="loadDashboardData()">به‌روزرسانی</button>
            <button class="btn-danger" onclick="logoutSeller()">خروج</button>
        </div>
    </div>

    <div class="stats-grid">
        <div class="stat-box">
            <div class="stat-label">مجموع فروش موفق (با ارسال)</div>
            <div class="stat-value" id="statRevenue">0 تومان</div>
            <div class="stat-sub" id="statPaidRatio">0 سفارش پرداخت‌شده</div>
        </div>
        <div class="stat-box">
            <div class="stat-label">فروش امروز</div>
            <div class="stat-value" id="statTodayRevenue">0 تومان</div>
            <div class="stat-sub" id="statTodayCount">0 سفارش موفق امروز</div>
        </div>
        <div class="stat-box">
            <div class="stat-label">میانگین مبلغ سبد خرید</div>
            <div class="stat-value" id="statAvgOrder">0 تومان</div>
            <div class="stat-sub" id="statConversion">نرخ تبدیل پرداخت: 0%</div>
        </div>
        <div class="stat-box">
            <div class="stat-label">مجموع تخفیف‌های اعمال‌شده</div>
            <div class="stat-value" id="statDiscounts">0 تومان</div>
            <div class="stat-sub" id="statProducts">0 محصول فعال در انبار</div>
        </div>
    </div>

    <div class="dash-nav-tabs">
        <button type="button" id="navTab_orders" class="dash-tab-btn active" onclick="switchDashTab('orders')">سفارش‌ها و کد رهگیری پست</button>
        <button type="button" id="navTab_chats" class="dash-tab-btn" onclick="switchDashTab('chats')">تاریخچه چت مشتریان</button>
        <button type="button" id="navTab_products" class="dash-tab-btn" onclick="switchDashTab('products')">محصولات و انبار</button>
        <button type="button" id="navTab_analytics" class="dash-tab-btn" onclick="switchDashTab('analytics')">گزارش فروش و کدهای تخفیف</button>
        <button type="button" id="navTab_settings" class="dash-tab-btn" onclick="switchDashTab('settings')">تنظیمات فروشگاه و اعلان تلگرام</button>
    </div>

    <!-- تب ۱: سفارش‌ها -->
    <div id="pane_orders" class="dash-pane">
        <div class="panel">
            <h2>سفارش‌ها، وضعیت ارسال و ثبت کد رهگیری پست</h2>
            <div class="table-wrap">
                <table>
                    <thead>
                        <tr>
                            <th>شماره</th>
                            <th>محصول، رنگ و سایز</th>
                            <th>گیرنده و تماس</th>
                            <th>استان، شهر و آدرس پستی</th>
                            <th>مبلغ، ارسال و تخفیف</th>
                            <th>وضعیت مالی</th>
                            <th>عملیات ارسال و کد رهگیری پست</th>
                        </tr>
                    </thead>
                    <tbody id="ordersTableBody"></tbody>
                </table>
            </div>
        </div>
    </div>

    <!-- تب ۲: تاریخچه چت مشتریان -->
    <div id="pane_chats" class="dash-pane" style="display: none;">
        <div class="panel">
            <div class="panel-header">
                <h2>تاریخچه گفت‌وگوهای مشتریان با هوش مصنوعی فروشنده</h2>
                <button class="btn-secondary" onclick="loadChatThreads()">به‌روزرسانی لیست مکالمات</button>
            </div>
            <div class="chat-history-layout">
                <div class="threads-sidebar">
                    <div class="threads-search-box">
                        <input type="text" id="chatSearchInput" placeholder="جستجوی مشتری یا متن پیام..." oninput="filterChatThreads()">
                    </div>
                    <div id="chatThreadsList" class="threads-list"></div>
                </div>
                <div class="chat-viewer-pane">
                    <div class="chat-viewer-header">
                        <strong id="activeThreadTitle">یک مکالمه را از لیست انتخاب کنید</strong>
                        <span id="activeThreadBadge" class="sub-info" style="margin:0;"></span>
                    </div>
                    <div id="activeThreadMessages" class="chat-viewer-messages">
                        <p style="color:#64748b; text-align:center; margin-top:40px;">برای مشاهده ریز گفت‌وگوی مشتری و دستیار فروش، روی یکی از مشتریان کلیک کنید.</p>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <!-- تب ۳: محصولات و انبار -->
    <div id="pane_products" class="dash-pane" style="display: none;">
        <div class="panel">
            <h2>افزودن محصول جدید همراه با تصویر</h2>
            <div class="form-grid">
                <div>
                    <label class="sub-info">نام محصول:</label>
                    <input type="text" id="prodName" placeholder="مثلا: کفش کتانی سفید">
                </div>
                <div>
                    <label class="sub-info">قیمت (تومان):</label>
                    <input type="number" id="prodPrice" placeholder="مثلا: 1250000">
                </div>
                <div>
                    <label class="sub-info">تعداد موجودی:</label>
                    <input type="number" id="prodStock" placeholder="مثلا: 10">
                </div>
                <div>
                    <label class="sub-info">رنگ‌های موجود (با کاما):</label>
                    <input type="text" id="prodColors" placeholder="مشکی, سفید">
                </div>
                <div>
                    <label class="sub-info">سایزهای موجود (با کاما):</label>
                    <input type="text" id="prodSizes" placeholder="M, L, XL">
                </div>
                <div>
                    <label class="sub-info">تصویر محصول (JPG / PNG / WEBP):</label>
                    <input type="file" id="prodImageFile" accept="image/png, image/jpeg, image/webp, image/gif">
                </div>
            </div>
            <div style="margin-bottom: 14px;">
                <label class="sub-info">توضیحات کوتاه محصول:</label>
                <input type="text" id="prodDesc" placeholder="جنس، مدل، راهنمای سایز...">
            </div>
            <button class="btn-primary" id="createProdBtn" onclick="createNewProduct()">ثبت محصول در فروشگاه</button>
            <div id="productMsg" style="margin-top: 10px; font-size: 13px;"></div>
        </div>

        <div class="panel">
            <h2>مدیریت محصولات، تصاویر، رنگ‌بندی و موجودی انبار</h2>
            <div class="table-wrap">
                <table>
                    <thead>
                        <tr>
                            <th>کد</th>
                            <th>تصویر محصول</th>
                            <th>نام محصول</th>
                            <th>قیمت (تومان)</th>
                            <th>رنگ‌ها و سایزها</th>
                            <th>موجودی انبار</th>
                            <th>عملیات</th>
                        </tr>
                    </thead>
                    <tbody id="productsTableBody"></tbody>
                </table>
            </div>
        </div>
    </div>

    <!-- تب ۴: گزارش فروش و کدهای تخفیف -->
    <div id="pane_analytics" class="dash-pane" style="display: none;">
        <div class="panel">
            <div class="panel-header">
                <h2>گزارش‌گیری دقیق فروش و کانال‌های جذب مشتری</h2>
                <button class="btn-secondary" onclick="exportOrdersCsv()">دانلود گزارش اکسل سفارش‌ها (CSV)</button>
            </div>
            <div class="analytics-grid">
                <div class="chart-card">
                    <h3 class="chart-title">روند فروش ۷ روز اخیر (تومان)</h3>
                    <div id="dailySalesChart"></div>
                </div>
                <div class="chart-card">
                    <h3 class="chart-title">تفکیک کانال فروش و محصولات پرفروش</h3>
                    <div class="channel-split">
                        <span>فروش ربات تلگرام: <strong id="statTgRevenue">0 تومان</strong></span>
                        <span>فروش سایت: <strong id="statWebRevenue">0 تومان</strong></span>
                    </div>
                    <div class="table-wrap">
                        <table>
                            <thead>
                                <tr>
                                    <th>محصول پرفروش</th>
                                    <th>تعداد فروش</th>
                                    <th>درآمد (تومان)</th>
                                </tr>
                            </thead>
                            <tbody id="topProductsBody"></tbody>
                        </table>
                    </div>
                </div>
            </div>
        </div>

        <div class="panel">
            <h2>مدیریت کدهای تخفیف فروشگاه</h2>
            <div class="form-grid">
                <input type="text" id="discCode" class="ltr-input" placeholder="کد تخفیف (مثلا: OFF20)">
                <select id="discType">
                    <option value="percent">تخفیف درصدی (%)</option>
                    <option value="fixed">مبلغ ثابت (تومان)</option>
                </select>
                <input type="number" id="discValue" min="1" placeholder="مقدار (مثلا: 20 یا 50000)">
                <input type="number" id="discMaxUses" min="0" value="0" placeholder="سقف استفاده (0 = نامحدود)">
            </div>
            <button class="btn-primary" onclick="createDiscountCode()">ساخت کد تخفیف</button>
            <div id="discountMsg" style="margin-top: 10px; font-size: 13px;"></div>

            <div class="table-wrap" style="margin-top: 16px;">
                <table>
                    <thead>
                        <tr>
                            <th>کد تخفیف</th>
                            <th>نوع و مقدار</th>
                            <th>تعداد استفاده</th>
                            <th>وضعیت</th>
                            <th>عملیات</th>
                        </tr>
                    </thead>
                    <tbody id="discountsTableBody"></tbody>
                </table>
            </div>
        </div>
    </div>

    <!-- تب ۵: تنظیمات فروشگاه و اطلاع‌رسانی تلگرام فروشنده -->
    <div id="pane_settings" class="dash-pane" style="display: none;">
        <div class="panel">
            <h2>تنظیمات اختصاصی فروشگاه (اعلان آنی سفارش در تلگرام، ارسال پستی و درگاه)</h2>
            <div class="form-grid">
                <div>
                    <label class="sub-info">نام فروشگاه:</label>
                    <input type="text" id="setStoreName">
                </div>
                <div>
                    <label class="sub-info">توکن ربات تلگرام (از BotFather):</label>
                    <input type="text" id="setTgToken" class="ltr-input" placeholder="123456:ABC...">
                </div>
                <div>
                    <label class="sub-info">آیدی عددی تلگرام فروشنده (برای دریافت آنی سفارش جدید):</label>
                    <input type="text" id="setOwnerChatId" class="ltr-input" placeholder="مثلا: 123456789 (دستور /myid را به ربات بفرستید)">
                </div>
                <div>
                    <label class="sub-info">هزینه ارسال ثابت (تومان - 0 = ارسال رایگان):</label>
                    <input type="number" id="setShippingFee" min="0" value="0" placeholder="مثلا: 55000">
                </div>
                <div>
                    <label class="sub-info">سقف خرید برای ارسال رایگان (تومان - 0 = غیرفعال):</label>
                    <input type="number" id="setFreeShippingThreshold" min="0" value="0" placeholder="مثلا: 1000000">
                </div>
                <div>
                    <label class="sub-info">مرچنت‌کد زرین‌پال (یا mock برای تست):</label>
                    <input type="text" id="setMerchantId" class="ltr-input" placeholder="00000000-0000-0000-0000-000000000000">
                </div>
                <div>
                    <label class="sub-info">حالت درگاه پرداخت:</label>
                    <select id="setSandboxMode">
                        <option value="1">سندباکس (تست آزمایشی)</option>
                        <option value="0">عملیاتی (درگاه واقعی)</option>
                    </select>
                </div>
                <div>
                    <label class="sub-info">زمان انتظار یادآوری سبد رهاشده (دقیقه):</label>
                    <input type="number" id="setAbandonedMinutes" min="1" value="30">
                </div>
            </div>
            <div style="margin-bottom: 14px;">
                <label class="sub-info">پیام خوش‌آمدگویی اختصاصی (می‌توانید از {name} برای نام مشتری و {store} برای نام فروشگاه استفاده کنید):</label>
                <textarea id="setWelcomeMsg" placeholder="مثلا: سلام {name} عزیز! به فروشگاه {store} خوش آمدید."></textarea>
            </div>
            <button class="btn-primary" onclick="saveStoreSettings()">ذخیره تنظیمات فروشگاه و اعلان تلگرام</button>
            <div id="settingsMsg" style="margin-top: 10px; font-size: 13px;"></div>
        </div>
    </div>
</div>

<script>
    let cachedOrdersList = [];
    let allChatThreads = [];
    let selectedChatCustomerId = "";

    function getStoreToken() {
        return sessionStorage.getItem("c2c_store_token") || "";
    }

    function switchDashTab(tabKey) {
        const allKeys = ["orders", "chats", "products", "analytics", "settings"];
        allKeys.forEach(function (k) {
            const btn = document.getElementById("navTab_" + k);
            const pane = document.getElementById("pane_" + k);
            if (k === tabKey) {
                btn.classList.add("active");
                pane.style.display = "block";
            } else {
                btn.classList.remove("active");
                pane.style.display = "none";
            }
        });

        if (tabKey === "chats") {
            loadChatThreads();
        }
    }

    function switchAuthTab(tabName) {
        const errDiv = document.getElementById("authError");
        errDiv.textContent = "";

        if (tabName === "login") {
            document.getElementById("tabLoginBtn").classList.add("active");
            document.getElementById("tabRegisterBtn").classList.remove("active");
            document.getElementById("loginFormPane").style.display = "block";
            document.getElementById("registerFormPane").style.display = "none";
        } else {
            document.getElementById("tabRegisterBtn").classList.add("active");
            document.getElementById("tabLoginBtn").classList.remove("active");
            document.getElementById("registerFormPane").style.display = "block";
            document.getElementById("loginFormPane").style.display = "none";
        }
    }

    async function loginSeller() {
        const errDiv = document.getElementById("authError");
        errDiv.textContent = "";

        const emailVal = document.getElementById("loginEmail").value.trim();
        const pwdVal = document.getElementById("loginPassword").value;

        if (!emailVal || !pwdVal) {
            errDiv.textContent = "لطفا ایمیل و رمز عبور را وارد کنید.";
            return;
        }

        try {
            const response = await fetch("/admin/login", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ email: emailVal, password: pwdVal })
            });
            const data = await response.json();

            if (response.ok && data.ok) {
                sessionStorage.setItem("c2c_store_token", data.token);
                showDashboardView();
            } else {
                errDiv.textContent = data.message || "ایمیل یا رمز عبور اشتباه است.";
            }
        } catch (err) {
            errDiv.textContent = "خطا در ارتباط با سرور.";
        }
    }

    async function registerSeller() {
        const errDiv = document.getElementById("authError");
        errDiv.textContent = "";

        const payload = {
            store_name: document.getElementById("regStoreName").value.trim(),
            slug: document.getElementById("regSlug").value.trim(),
            owner_name: document.getElementById("regOwnerName").value.trim(),
            email: document.getElementById("regEmail").value.trim(),
            password: document.getElementById("regPassword").value,
            telegram_bot_token: document.getElementById("regTgToken").value.trim(),
            zarinpal_merchant_id: document.getElementById("regMerchantId").value.trim()
        };

        try {
            const response = await fetch("/admin/register", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });
            const data = await response.json();

            if (response.ok && data.ok) {
                sessionStorage.setItem("c2c_store_token", data.token);
                showDashboardView();
            } else {
                errDiv.textContent = data.message || "خطا در ثبت‌نام فروشگاه.";
            }
        } catch (err) {
            errDiv.textContent = "خطا در ارتباط با سرور.";
        }
    }

    function showDashboardView() {
        document.getElementById("authBox").style.display = "none";
        document.getElementById("dashboardBox").style.display = "block";
        loadDashboardData();
    }

    function logoutSeller() {
        sessionStorage.removeItem("c2c_store_token");
        document.getElementById("dashboardBox").style.display = "none";
        document.getElementById("authBox").style.display = "flex";
    }

    async function loadChatThreads() {
        const token = getStoreToken();
        if (!token) {
            return;
        }
        const listEl = document.getElementById("chatThreadsList");
        listEl.innerHTML = "<p style='padding:14px; font-size:12px; color:#64748b;'>در حال بارگذاری گفت‌وگوها...</p>";

        const res = await fetch("/admin/chats", {
            headers: { "X-Store-Token": token }
        });
        if (!res.ok) {
            listEl.innerHTML = "<p style='padding:14px; font-size:12px; color:#dc2626;'>خطا در دریافت مکالمات.</p>";
            return;
        }
        const data = await res.json();
        allChatThreads = data.threads || [];
        renderChatThreadsList(allChatThreads);
    }

    function filterChatThreads() {
        const q = document.getElementById("chatSearchInput").value.trim().toLowerCase();
        if (!q) {
            renderChatThreadsList(allChatThreads);
            return;
        }
        const filtered = allChatThreads.filter(function (t) {
            return String(t.customer_id || "").toLowerCase().includes(q) ||
                   String(t.last_message || "").toLowerCase().includes(q);
        });
        renderChatThreadsList(filtered);
    }

    function renderChatThreadsList(threads) {
        const listEl = document.getElementById("chatThreadsList");
        listEl.innerHTML = "";

        if (threads.length === 0) {
            listEl.innerHTML = "<p style='padding:14px; font-size:12px; color:#64748b;'>هنوز مکالمه‌ای ثبت نشده است.</p>";
            return;
        }

        threads.forEach(function (t) {
            const div = document.createElement("div");
            div.className = "thread-item" + (t.customer_id === selectedChatCustomerId ? " active" : "");
            div.onclick = function () {
                openChatThread(t.customer_id, t.channel, t.orders_count);
            };

            const orderTag = t.orders_count > 0
                ? "<span class='badge badge-paid'>" + t.orders_count + " سفارش</span>"
                : "<span class='badge badge-pending'>بدون سفارش</span>";

            div.innerHTML =
                "<div class='thread-top'>" +
                    "<span class='thread-cid'>" + t.customer_id + "</span>" +
                    orderTag +
                "</div>" +
                "<div class='thread-preview'>" + (t.last_message || "-") + "</div>" +
                "<div class='thread-meta'>" +
                    "<span>" + t.channel + " (" + t.message_count + " پیام)</span>" +
                    "<span style='direction:ltr;'>" + (t.last_time || "") + "</span>" +
                "</div>";
            listEl.appendChild(div);
        });
    }

    async function openChatThread(customerId, channelLabel, ordersCount) {
        selectedChatCustomerId = customerId;
        renderChatThreadsList(allChatThreads);

        const titleEl = document.getElementById("activeThreadTitle");
        const badgeEl = document.getElementById("activeThreadBadge");
        const msgBox = document.getElementById("activeThreadMessages");

        titleEl.textContent = "گفت‌وگو با مشتری: " + customerId;
        badgeEl.textContent = channelLabel + " | تعداد سفارش‌های این مشتری: " + ordersCount;
        msgBox.innerHTML = "<p style='color:#64748b; text-align:center;'>در حال دریافت پیام‌ها...</p>";

        const token = getStoreToken();
        const res = await fetch("/admin/chats/" + encodeURIComponent(customerId), {
            headers: { "X-Store-Token": token }
        });
        if (!res.ok) {
            msgBox.innerHTML = "<p style='color:#dc2626;'>خطا در بارگذاری پیام‌ها.</p>";
            return;
        }
        const data = await res.json();
        const messages = data.messages || [];
        msgBox.innerHTML = "";

        messages.forEach(function (m) {
            const bubble = document.createElement("div");
            const isUser = m.role === "user";
            bubble.className = "hist-bubble " + (isUser ? "hist-user" : "hist-bot");
            const senderTag = isUser ? "مشتری:" : "هوش مصنوعی فروشنده:";
            bubble.innerHTML =
                "<strong style='font-size:11px; display:block; margin-bottom:3px;'>" + senderTag + "</strong>" +
                m.message_text +
                (m.created_at ? "<span class='hist-time'>" + m.created_at + "</span>" : "");
            msgBox.appendChild(bubble);
        });

        msgBox.scrollTop = msgBox.scrollHeight;
    }

    async function uploadImageFile(fileObj) {
        const token = getStoreToken();
        const formData = new FormData();
        formData.append("file", fileObj);

        const response = await fetch("/admin/upload-image", {
            method: "POST",
            headers: { "X-Store-Token": token },
            body: formData
        });
        const data = await response.json();
        if (!response.ok || !data.ok) {
            throw new Error(data.message || "خطا در آپلود تصویر محصول.");
        }
        return data.image_url;
    }

    async function changeExistingProductImage(productId, inputEl) {
        if (!inputEl.files || inputEl.files.length === 0) {
            return;
        }
        const token = getStoreToken();
        try {
            const uploadedUrl = await uploadImageFile(inputEl.files[0]);
            const res = await fetch("/admin/products/" + productId + "/image", {
                method: "PUT",
                headers: {
                    "Content-Type": "application/json",
                    "X-Store-Token": token
                },
                body: JSON.stringify({ image_url: uploadedUrl })
            });
            if (res.ok) {
                loadDashboardData();
            } else {
                alert("خطا در ذخیره تصویر جدید محصول.");
            }
        } catch (err) {
            alert(err.message || "خطا در آپلود تصویر.");
        }
    }

    async function saveStoreSettings() {
        const token = getStoreToken();
        const msgBox = document.getElementById("settingsMsg");
        msgBox.textContent = "";

        const payload = {
            store_name: document.getElementById("setStoreName").value.trim(),
            shipping_fee: parseInt(document.getElementById("setShippingFee").value, 10) || 0,
            free_shipping_threshold: parseInt(document.getElementById("setFreeShippingThreshold").value, 10) || 0,
            telegram_bot_token: document.getElementById("setTgToken").value.trim(),
            owner_telegram_chat_id: document.getElementById("setOwnerChatId").value.trim(),
            zarinpal_merchant_id: document.getElementById("setMerchantId").value.trim(),
            zarinpal_sandbox: document.getElementById("setSandboxMode").value === "1",
            abandoned_cart_minutes: parseInt(document.getElementById("setAbandonedMinutes").value, 10) || 30,
            welcome_message: document.getElementById("setWelcomeMsg").value.trim()
        };

        const response = await fetch("/admin/settings", {
            method: "PUT",
            headers: {
                "Content-Type": "application/json",
                "X-Store-Token": token
            },
            body: JSON.stringify(payload)
        });

        const data = await response.json();
        if (response.ok && data.ok) {
            msgBox.style.color = "#16a34a";
            msgBox.textContent = "تنظیمات فروشگاه و اعلان تلگرام فروشنده با موفقیت ذخیره شد.";
            loadDashboardData();
        } else {
            msgBox.style.color = "#dc2626";
            msgBox.textContent = data.message || "خطا در ذخیره تنظیمات.";
        }
    }

    async function updateOrderFulfillment(orderId) {
        const token = getStoreToken();
        const statusEl = document.getElementById("fulfillStatus_" + orderId);
        const trackingEl = document.getElementById("trackingInput_" + orderId);

        const payload = {
            fulfillment_status: statusEl.value,
            tracking_code: trackingEl.value.trim()
        };

        const response = await fetch("/admin/orders/" + orderId + "/fulfillment", {
            method: "PUT",
            headers: {
                "Content-Type": "application/json",
                "X-Store-Token": token
            },
            body: JSON.stringify(payload)
        });

        const data = await response.json();
        if (response.ok && data.ok) {
            let notice = "وضعیت ارسال سفارش #" + orderId + " ثبت شد.";
            if (data.telegram_notified) {
                notice = notice + "\nاطلاع‌رسانی و کد رهگیری پست در تلگرام برای مشتری ارسال شد.";
            }
            alert(notice);
            loadDashboardData();
        } else {
            alert(data.message || "خطا در ثبت وضعیت ارسال.");
        }
    }

    async function createDiscountCode() {
        const token = getStoreToken();
        const msgBox = document.getElementById("discountMsg");
        msgBox.textContent = "";

        const codeVal = document.getElementById("discCode").value.trim();
        const typeVal = document.getElementById("discType").value;
        const amountVal = parseInt(document.getElementById("discValue").value, 10);
        const maxUsesVal = parseInt(document.getElementById("discMaxUses").value, 10) || 0;

        if (!codeVal || isNaN(amountVal) || amountVal <= 0) {
            msgBox.style.color = "#dc2626";
            msgBox.textContent = "لطفا کد تخفیف و مقدار معتبر وارد کنید.";
            return;
        }

        const response = await fetch("/admin/discounts", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-Store-Token": token
            },
            body: JSON.stringify({
                code: codeVal,
                discount_type: typeVal,
                discount_value: amountVal,
                max_uses: maxUsesVal
            })
        });

        const data = await response.json();
        if (response.ok && data.ok) {
            msgBox.style.color = "#16a34a";
            msgBox.textContent = "کد تخفیف با موفقیت ساخته شد.";
            document.getElementById("discCode").value = "";
            document.getElementById("discValue").value = "";
            document.getElementById("discMaxUses").value = "0";
            loadDashboardData();
        } else {
            msgBox.style.color = "#dc2626";
            msgBox.textContent = data.message || "خطا در ساخت کد تخفیف.";
        }
    }

    async function toggleDiscount(codeId) {
        const token = getStoreToken();
        const response = await fetch("/admin/discounts/" + codeId + "/toggle", {
            method: "PUT",
            headers: { "X-Store-Token": token }
        });
        if (response.ok) {
            loadDashboardData();
        }
    }

    async function deleteDiscount(codeId) {
        const token = getStoreToken();
        if (!confirm("این کد تخفیف حذف شود؟")) {
            return;
        }
        const response = await fetch("/admin/discounts/" + codeId, {
            method: "DELETE",
            headers: { "X-Store-Token": token }
        });
        if (response.ok) {
            loadDashboardData();
        }
    }

    async function triggerAbandonedReminders() {
        const token = getStoreToken();
        const response = await fetch("/admin/run-reminders", {
            method: "POST",
            headers: { "X-Store-Token": token }
        });

        if (response.ok) {
            const resData = await response.json();
            alert("تعداد پیام یادآوری ارسال‌شده برای مشتریان این فروشگاه: " + resData.sent_count);
            loadDashboardData();
        }
    }

    function exportOrdersCsv() {
        if (!cachedOrdersList || cachedOrdersList.length === 0) {
            alert("سفارشی برای دانلود وجود ندارد.");
            return;
        }

        const headers = [
            "شماره سفارش", "محصول", "تعداد", "رنگ", "سایز", "هزینه ارسال", "مبلغ کل پرداختی",
            "کد تخفیف", "مبلغ تخفیف", "وضعیت مالی", "وضعیت ارسال", "کد رهگیری پست",
            "کد پیگیری بانکی", "گیرنده", "موبایل", "استان", "شهر", "آدرس", "کد پستی", "تاریخ ثبت"
        ];

        const fulfillLabels = {
            pending_payment: "در انتظار پرداخت",
            preparing: "در حال آماده‌سازی",
            shipped: "ارسال‌شده",
            delivered: "تحویل‌شده"
        };

        const rows = [headers.join(",")];
        cachedOrdersList.forEach(function (o) {
            const statusLabel = o.status === "paid" ? "پرداخت شده" : "در انتظار پرداخت";
            const fLabel = fulfillLabels[o.fulfillment_status] || o.fulfillment_status;
            const cols = [
                o.id,
                '"' + String(o.product_name || "").replace(/"/g, '""') + '"',
                o.quantity,
                '"' + String(o.selected_color || "-") + '"',
                '"' + String(o.selected_size || "-") + '"',
                o.shipping_cost || 0,
                o.total_amount,
                '"' + String(o.discount_code || "-") + '"',
                o.discount_amount || 0,
                '"' + statusLabel + '"',
                '"' + fLabel + '"',
                '"' + String(o.tracking_code || "-") + '"',
                '"' + String(o.ref_id || "-") + '"',
                '"' + String(o.recipient_name || "").replace(/"/g, '""') + '"',
                '"' + String(o.phone_number || "") + '"',
                '"' + String(o.province || "") + '"',
                '"' + String(o.city || "") + '"',
                '"' + String(o.shipping_address || "").replace(/"/g, '""') + '"',
                '"' + String(o.postal_code || "") + '"',
                '"' + String(o.created_at || "") + '"'
            ];
            rows.push(cols.join(","));
        });

        const csvContent = "\uFEFF" + rows.join("\n");
        const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);
        link.download = "chat2cart_orders_report.csv";
        link.click();
    }

    async function loadDashboardData() {
        const token = getStoreToken();
        if (!token) {
            logoutSeller();
            return;
        }

        const response = await fetch("/admin/summary", {
            headers: { "X-Store-Token": token }
        });

        if (response.status === 401) {
            logoutSeller();
            return;
        }

        const data = await response.json();
        const st = data.store;
        const stats = data.stats;
        cachedOrdersList = data.orders || [];

        document.getElementById("topbarStoreName").textContent = "داشبورد مدیریت: " + st.store_name;
        const storeUrl = "/s/" + st.slug;
        const linkEl = document.getElementById("storeFrontLink");
        linkEl.href = storeUrl;
        linkEl.textContent = "لینک فروشگاه اختصاصی شما: " + window.location.origin + storeUrl;

        const planNames = { free: "پلن رایگان", pro: "پلن حرفه‌ای", enterprise: "پلن سازمانی" };
        const planTitle = planNames[st.plan_type] || "پلن اشتراک";
        const quotaText = st.max_orders_limit > 0
            ? stats.total_orders_count + " از " + st.max_orders_limit + " سفارش مجاز"
            : "سفارش نامحدود";
        document.getElementById("storePlanBadge").textContent = planTitle + " (" + quotaText + ")";

        document.getElementById("setStoreName").value = st.store_name;
        document.getElementById("setShippingFee").value = st.shipping_fee || 0;
        document.getElementById("setFreeShippingThreshold").value = st.free_shipping_threshold || 0;
        document.getElementById("setTgToken").value = st.telegram_bot_token || "";
        document.getElementById("setOwnerChatId").value = st.owner_telegram_chat_id || "";
        document.getElementById("setMerchantId").value = st.zarinpal_merchant_id || "";
        document.getElementById("setSandboxMode").value = st.zarinpal_sandbox === 1 ? "1" : "0";
        document.getElementById("setAbandonedMinutes").value = st.abandoned_cart_minutes || 30;
        document.getElementById("setWelcomeMsg").value = st.welcome_message || "";

        document.getElementById("statRevenue").textContent = Number(stats.total_revenue).toLocaleString() + " تومان";
        document.getElementById("statPaidRatio").textContent = stats.paid_orders_count + " پرداخت‌شده از " + stats.total_orders_count + " سفارش";
        document.getElementById("statTodayRevenue").textContent = Number(stats.today_revenue).toLocaleString() + " تومان";
        document.getElementById("statTodayCount").textContent = stats.today_orders_count + " سفارش موفق امروز";
        document.getElementById("statAvgOrder").textContent = Number(stats.avg_order_value).toLocaleString() + " تومان";
        document.getElementById("statConversion").textContent = "نرخ تبدیل پرداخت: " + stats.conversion_rate + "%";
        document.getElementById("statDiscounts").textContent = Number(stats.total_discounts_granted).toLocaleString() + " تومان";
        document.getElementById("statProducts").textContent = stats.total_products + " محصول ثبت‌شده";

        document.getElementById("statTgRevenue").textContent = Number(stats.telegram_revenue).toLocaleString() + " تومان";
        document.getElementById("statWebRevenue").textContent = Number(stats.web_revenue).toLocaleString() + " تومان";

        renderDailySalesChart(data.analytics.daily_sales || []);
        renderTopProductsTable(data.analytics.top_products || []);
        renderDiscountsTable(data.discounts || []);
        renderProductsTable(data.products || []);
        renderOrdersTable(cachedOrdersList);
    }

    function renderDailySalesChart(dailyList) {
        const container = document.getElementById("dailySalesChart");
        container.innerHTML = "";

        let maxRev = 0;
        dailyList.forEach(function (d) {
            if (d.revenue > maxRev) {
                maxRev = d.revenue;
            }
        });

        dailyList.forEach(function (item) {
            const pct = maxRev > 0 ? Math.round((item.revenue / maxRev) * 100) : 0;
            const row = document.createElement("div");
            row.className = "bar-row";
            row.innerHTML =
                "<span class='bar-date'>" + item.date + "</span>" +
                "<div class='bar-track'><div class='bar-fill' style='width: " + pct + "%;'></div></div>" +
                "<span class='bar-val'>" + Number(item.revenue).toLocaleString() + " ت</span>";
            container.appendChild(row);
        });
    }

    function renderTopProductsTable(topList) {
        const tbody = document.getElementById("topProductsBody");
        tbody.innerHTML = "";

        if (topList.length === 0) {
            tbody.innerHTML = "<tr><td colspan='3' style='color:#64748b;'>هنوز فروش موفقی ثبت نشده است.</td></tr>";
            return;
        }

        topList.forEach(function (tp) {
            const tr = document.createElement("tr");
            tr.innerHTML =
                "<td><strong>" + tp.product_name + "</strong></td>" +
                "<td>" + tp.units_sold + " عدد</td>" +
                "<td>" + Number(tp.revenue).toLocaleString() + "</td>";
            tbody.appendChild(tr);
        });
    }

    function renderDiscountsTable(discounts) {
        const tbody = document.getElementById("discountsTableBody");
        tbody.innerHTML = "";

        if (discounts.length === 0) {
            tbody.innerHTML = "<tr><td colspan='5' style='color:#64748b;'>هیچ کد تخفیفی ساخته نشده است.</td></tr>";
            return;
        }

        discounts.forEach(function (d) {
            const valLabel = d.discount_type === "percent"
                ? d.discount_value + " درصد"
                : Number(d.discount_value).toLocaleString() + " تومان";
            const usageLabel = d.max_uses > 0
                ? d.used_count + " از " + d.max_uses
                : d.used_count + " (نامحدود)";
            const statusBadge = d.is_active === 1
                ? "<span class='badge badge-paid'>فعال</span>"
                : "<span class='badge badge-inactive'>غیرفعال</span>";

            const tr = document.createElement("tr");
            tr.innerHTML =
                "<td><strong style='direction:ltr; display:inline-block;'>" + d.code + "</strong></td>" +
                "<td>" + valLabel + "</td>" +
                "<td>" + usageLabel + "</td>" +
                "<td>" + statusBadge + "</td>" +
                "<td style='display:flex; gap:6px;'>" +
                    "<button class='btn-secondary' style='padding:6px 10px; font-size:12px;' onclick='toggleDiscount(" + d.id + ")'>تغییر وضعیت</button>" +
                    "<button class='btn-danger' onclick='deleteDiscount(" + d.id + ")'>حذف</button>" +
                "</td>";
            tbody.appendChild(tr);
        });
    }

    function renderProductsTable(products) {
        const tbody = document.getElementById("productsTableBody");
        tbody.innerHTML = "";

        for (let i = 0; i < products.length; i++) {
            const p = products[i];
            const thumbHtml = p.image_url
                ? "<img src='" + p.image_url + "' alt='" + p.name + "' class='prod-thumb'>"
                : "<div class='no-thumb'>بدون عکس</div>";

            const tr = document.createElement("tr");
            tr.innerHTML =
                "<td>" + p.id + "</td>" +
                "<td>" +
                    thumbHtml +
                    "<label class='sub-info' style='cursor:pointer; color:#2563eb; font-weight:bold;'>" +
                        "تغییر عکس" +
                        "<input type='file' accept='image/*' style='display:none;' onchange='changeExistingProductImage(" + p.id + ", this)'>" +
                    "</label>" +
                "</td>" +
                "<td><strong>" + p.name + "</strong><span class='sub-info'>" + (p.description || "-") + "</span></td>" +
                "<td>" + Number(p.price).toLocaleString() + "</td>" +
                "<td>رنگ: " + (p.colors || "-") + "<span class='sub-info'>سایز: " + (p.sizes || "-") + "</span></td>" +
                "<td>" +
                    "<div class='stock-control'>" +
                        "<input class='stock-input' type='number' id='stockInput_" + p.id + "' value='" + p.stock + "'>" +
                        "<button class='btn-success' onclick='updateStock(" + p.id + ")'>ثبت</button>" +
                    "</div>" +
                "</td>" +
                "<td><button class='btn-danger' onclick='deleteProduct(" + p.id + ")'>حذف</button></td>";
            tbody.appendChild(tr);
        }
    }

    function renderOrdersTable(orders) {
        const tbody = document.getElementById("ordersTableBody");
        tbody.innerHTML = "";

        for (let i = 0; i < orders.length; i++) {
            const o = orders[i];
            let badgeHtml = "<span class='badge badge-pending'>در انتظار پرداخت</span>";
            if (o.status === "paid") {
                badgeHtml = "<span class='badge badge-paid'>پرداخت شده</span>" +
                    "<span class='sub-info'>پیگیری بانک: " + (o.ref_id || "-") + "</span>";
            } else if (o.reminder_sent === 1) {
                badgeHtml = badgeHtml + "<span class='sub-info'>یادآوری تلگرام ارسال شد</span>";
            }

            const shippingLabel = o.shipping_cost > 0
                ? "ارسال: " + Number(o.shipping_cost).toLocaleString() + " ت"
                : "ارسال: رایگان";

            let discountSub = "<span class='sub-info'>" + shippingLabel + "</span>";
            if (o.discount_code && o.discount_amount > 0) {
                discountSub = discountSub + "<span class='sub-info' style='color:#16a34a;'>کد " + o.discount_code + " (" + Number(o.discount_amount).toLocaleString() + "-)</span>";
            }

            let fulfillmentHtml = "<span class='sub-info'>پس از پرداخت فعال می‌شود</span>";
            if (o.status === "paid") {
                let statusPill = "<span class='badge badge-pending'>در حال آماده‌سازی</span>";
                if (o.fulfillment_status === "shipped") {
                    statusPill = "<span class='badge badge-shipped'>ارسال‌شده با پست</span>";
                } else if (o.fulfillment_status === "delivered") {
                    statusPill = "<span class='badge badge-delivered'>تحویل‌شده به مشتری</span>";
                }

                fulfillmentHtml =
                    "<div class='fulfill-box'>" +
                        statusPill +
                        "<select id='fulfillStatus_" + o.id + "'>" +
                            "<option value='preparing'" + (o.fulfillment_status === "preparing" ? " selected" : "") + ">در حال آماده‌سازی</option>" +
                            "<option value='shipped'" + (o.fulfillment_status === "shipped" ? " selected" : "") + ">ارسال‌شده (پست)</option>" +
                            "<option value='delivered'" + (o.fulfillment_status === "delivered" ? " selected" : "") + ">تحویل‌شده به مشتری</option>" +
                        "</select>" +
                        "<input type='text' id='trackingInput_" + o.id + "' class='ltr-input' placeholder='کد رهگیری ۲۴ رقمی پست' value='" + (o.tracking_code || "") + "'>" +
                        "<button class='btn-primary' style='padding:6px 10px; font-size:12px;' onclick='updateOrderFulfillment(" + o.id + ")'>ثبت وضعیت و ارسال به مشتری</button>" +
                    "</div>";
            }

            const tr = document.createElement("tr");
            tr.innerHTML =
                "<td>#" + o.id + "<span class='sub-info'>" + o.customer_id + "</span></td>" +
                "<td><strong>" + o.product_name + "</strong>" +
                    "<span class='sub-info'>تعداد: " + o.quantity + " | رنگ: " + (o.selected_color || "-") + " | سایز: " + (o.selected_size || "-") + "</span>" +
                "</td>" +
                "<td><strong>" + (o.recipient_name || "-") + "</strong><span class='sub-info'>" + (o.phone_number || "-") + "</span></td>" +
                "<td><strong>استان " + (o.province || "-") + " - شهر " + (o.city || "-") + "</strong>" +
                    "<span class='sub-info'>" + (o.shipping_address || "-") + "</span>" +
                    "<span class='sub-info'>کد پستی: " + (o.postal_code || "-") + "</span>" +
                "</td>" +
                "<td><strong>" + Number(o.total_amount).toLocaleString() + " تومان</strong>" + discountSub + "</td>" +
                "<td>" + badgeHtml + "</td>" +
                "<td>" + fulfillmentHtml + "</td>";
            tbody.appendChild(tr);
        }
    }

    async function createNewProduct() {
        const token = getStoreToken();
        const nameVal = document.getElementById("prodName").value.trim();
        const priceVal = parseInt(document.getElementById("prodPrice").value, 10);
        const stockVal = parseInt(document.getElementById("prodStock").value, 10);
        const colorsVal = document.getElementById("prodColors").value.trim();
        const sizesVal = document.getElementById("prodSizes").value.trim();
        const descVal = document.getElementById("prodDesc").value.trim();
        const imageInput = document.getElementById("prodImageFile");
        const msgBox = document.getElementById("productMsg");
        const submitBtn = document.getElementById("createProdBtn");

        if (nameVal === "" || isNaN(priceVal) || priceVal <= 0 || isNaN(stockVal) || stockVal < 0) {
            msgBox.style.color = "#dc2626";
            msgBox.textContent = "لطفا نام، قیمت معتبر و تعداد موجودی محصول را وارد کنید.";
            return;
        }

        submitBtn.disabled = true;
        msgBox.style.color = "#2563eb";
        msgBox.textContent = "در حال ثبت محصول...";

        try {
            let uploadedImageUrl = "";
            if (imageInput.files && imageInput.files.length > 0) {
                msgBox.textContent = "در حال آپلود تصویر محصول...";
                uploadedImageUrl = await uploadImageFile(imageInput.files[0]);
            }

            const response = await fetch("/admin/products", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-Store-Token": token
                },
                body: JSON.stringify({
                    name: nameVal,
                    price: priceVal,
                    stock: stockVal,
                    colors: colorsVal,
                    sizes: sizesVal,
                    description: descVal,
                    image_url: uploadedImageUrl
                })
            });

            if (response.ok) {
                msgBox.style.color = "#16a34a";
                msgBox.textContent = "محصول جدید همراه با تصویر در کاتالوگ فروشگاه ثبت شد.";
                document.getElementById("prodName").value = "";
                document.getElementById("prodPrice").value = "";
                document.getElementById("prodStock").value = "";
                document.getElementById("prodColors").value = "";
                document.getElementById("prodSizes").value = "";
                document.getElementById("prodDesc").value = "";
                imageInput.value = "";
                loadDashboardData();
            } else {
                msgBox.style.color = "#dc2626";
                msgBox.textContent = "خطا در ثبت محصول.";
            }
        } catch (err) {
            msgBox.style.color = "#dc2626";
            msgBox.textContent = err.message || "خطا در آپلود یا ثبت محصول.";
        } finally {
            submitBtn.disabled = false;
        }
    }

    async function updateStock(productId) {
        const token = getStoreToken();
        const inputEl = document.getElementById("stockInput_" + productId);
        const newStock = parseInt(inputEl.value, 10);

        if (isNaN(newStock) || newStock < 0) {
            alert("مقدار موجودی معتبر نیست.");
            return;
        }

        const response = await fetch("/admin/products/" + productId + "/stock", {
            method: "PUT",
            headers: {
                "Content-Type": "application/json",
                "X-Store-Token": token
            },
            body: JSON.stringify({ stock: newStock })
        });

        if (response.ok) {
            loadDashboardData();
        }
    }

    async function deleteProduct(productId) {
        const token = getStoreToken();
        const confirmed = confirm("آیا از حذف این محصول مطمئن هستید؟");
        if (!confirmed) {
            return;
        }

        const response = await fetch("/admin/products/" + productId, {
            method: "DELETE",
            headers: { "X-Store-Token": token }
        });

        if (response.ok) {
            loadDashboardData();
        }
    }

    window.addEventListener("DOMContentLoaded", function () {
        if (getStoreToken() !== "") {
            showDashboardView();
        }
    });
</script>

</body>
</html>
"""
    return html_page