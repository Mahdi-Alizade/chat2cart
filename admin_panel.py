import database


def build_dashboard_summary(store_id=1):
    store = database.get_store_by_id(store_id)
    products = database.get_all_products(store_id=store_id)
    orders = database.get_all_orders(store_id=store_id)
    discounts = database.get_store_discount_codes(store_id=store_id)
    chat_threads = database.get_store_chat_threads(store_id=store_id)

    product_names = {}
    low_stock_count = 0
    for p in products:
        product_names[p["id"]] = p["name"]
        if p["stock"] <= 3:
            low_stock_count = low_stock_count + 1

    total_revenue = 0
    total_discount_given = 0
    total_shipping_collected = 0
    paid_orders_count = 0
    pending_orders_count = 0
    preparing_orders_count = 0
    shipped_orders_count = 0

    enriched_orders = []
    for ord_item in orders:
        if ord_item["status"] == "paid":
            total_revenue = total_revenue + ord_item["total_amount"]
            total_discount_given = total_discount_given + ord_item["discount_amount"]
            total_shipping_collected = total_shipping_collected + ord_item["shipping_cost"]
            paid_orders_count = paid_orders_count + 1
            if ord_item["fulfillment_status"] == "preparing":
                preparing_orders_count = preparing_orders_count + 1
            elif ord_item["fulfillment_status"] == "shipped":
                shipped_orders_count = shipped_orders_count + 1
        else:
            pending_orders_count = pending_orders_count + 1

        prod_title = product_names.get(ord_item["product_id"], "محصول حذف‌شده")
        items_list = ord_item.get("items") or []
        summary_label = ord_item.get("items_summary") or prod_title

        enriched_orders.append({
            "id": ord_item["id"],
            "customer_id": ord_item["customer_id"],
            "product_name": prod_title,
            "items_summary": summary_label,
            "items": items_list,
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

    return {
        "store": {
            "id": store["id"],
            "slug": store["slug"],
            "store_name": store["store_name"],
            "owner_name": store["owner_name"],
            "email": store["email"],
            "api_token": store["api_token"],
            "telegram_bot_token": store["telegram_bot_token"],
            "zarinpal_merchant_id": store["zarinpal_merchant_id"],
            "zarinpal_sandbox": bool(store["zarinpal_sandbox"]),
            "abandoned_cart_minutes": store["abandoned_cart_minutes"],
            "welcome_message": store["welcome_message"],
            "shipping_fee": store["shipping_fee"],
            "free_shipping_threshold": store["free_shipping_threshold"],
            "owner_telegram_chat_id": store["owner_telegram_chat_id"],
            "plan_type": store["plan_type"],
            "max_orders_limit": store["max_orders_limit"]
        },
        "stats": {
            "total_revenue": total_revenue,
            "total_discount_given": total_discount_given,
            "total_shipping_collected": total_shipping_collected,
            "paid_orders": paid_orders_count,
            "pending_orders": pending_orders_count,
            "preparing_orders": preparing_orders_count,
            "shipped_orders": shipped_orders_count,
            "total_products": len(products),
            "low_stock_products": low_stock_count
        },
        "products": products,
        "orders": enriched_orders,
        "discounts": discounts,
        "chat_threads": chat_threads
    }


def get_admin_html():
    return """<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>پنل مدیریت فروشگاه | Chat2Cart</title>
    <style>
        * { box-sizing: border-box; font-family: Tahoma, "Segoe UI", sans-serif; }
        body { margin: 0; background-color: #f1f5f9; color: #1e293b; }
        .topbar {
            background: linear-gradient(135deg, #0f172a, #1e293b);
            color: #ffffff;
            padding: 16px 28px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
        }
        .topbar h1 { margin: 0; font-size: 19px; }
        .topbar-actions { display: flex; gap: 10px; align-items: center; }
        .topbar a, .topbar button {
            color: #f8fafc;
            text-decoration: none;
            background: rgba(255,255,255,0.12);
            padding: 8px 14px;
            border-radius: 8px;
            font-size: 13px;
            border: none;
            cursor: pointer;
        }
        .container { max-width: 1320px; margin: 24px auto; padding: 0 20px 50px; }

        .auth-wrapper {
            max-width: 460px;
            margin: 50px auto;
            background: #ffffff;
            padding: 28px;
            border-radius: 14px;
            box-shadow: 0 10px 25px rgba(0,0,0,0.06);
        }
        .auth-tabs { display: flex; gap: 8px; margin-bottom: 20px; }
        .auth-tab {
            flex: 1;
            padding: 10px;
            border: 1px solid #cbd5e1;
            background: #f8fafc;
            border-radius: 8px;
            cursor: pointer;
            font-weight: bold;
            color: #475569;
        }
        .auth-tab.active { background: #2563eb; color: #ffffff; border-color: #2563eb; }

        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
            gap: 14px;
            margin-bottom: 24px;
        }
        .stat-card {
            background: #ffffff;
            border-radius: 12px;
            padding: 16px 18px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.04);
            border-right: 4px solid #3b82f6;
        }
        .stat-card.green { border-right-color: #10b981; }
        .stat-card.orange { border-right-color: #f59e0b; }
        .stat-card.purple { border-right-color: #8b5cf6; }
        .stat-title { font-size: 12px; color: #64748b; margin-bottom: 6px; }
        .stat-value { font-size: 20px; font-weight: bold; color: #0f172a; }

        .card {
            background: #ffffff;
            border-radius: 12px;
            padding: 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.04);
            margin-bottom: 24px;
        }
        .card-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 16px;
            border-bottom: 1px solid #e2e8f0;
            padding-bottom: 12px;
        }
        .card-header h2 { margin: 0; font-size: 16px; color: #0f172a; }

        .form-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
            gap: 12px;
        }
        .form-group { display: flex; flex-direction: column; margin-bottom: 10px; }
        .form-group label { font-size: 12px; color: #475569; margin-bottom: 5px; font-weight: bold; }
        input, select, textarea {
            padding: 9px 11px;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            font-size: 13px;
            background: #ffffff;
        }
        .btn {
            background: #2563eb;
            color: #ffffff;
            border: none;
            padding: 10px 16px;
            border-radius: 8px;
            cursor: pointer;
            font-size: 13px;
            font-weight: bold;
        }
        .btn:hover { background: #1d4ed8; }
        .btn-green { background: #059669; }
        .btn-green:hover { background: #047857; }
        .btn-red { background: #dc2626; }
        .btn-red:hover { background: #b91c1c; }
        .btn-outline { background: #f8fafc; color: #334155; border: 1px solid #cbd5e1; }
        .btn-outline:hover { background: #e2e8f0; }

        table { width: 100%; border-collapse: collapse; font-size: 13px; }
        th, td { text-align: right; padding: 11px 10px; border-bottom: 1px solid #e2e8f0; vertical-align: top; }
        th { background: #f8fafc; color: #475569; font-weight: bold; }
        .sub-info { display: block; font-size: 11.5px; color: #64748b; margin-top: 3px; line-height: 1.6; }

        .badge {
            display: inline-block;
            padding: 3px 9px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: bold;
        }
        .badge-paid { background: #dcfce7; color: #166534; }
        .badge-pending { background: #fef3c7; color: #92400e; }
        .badge-preparing { background: #e0e7ff; color: #3730a3; }
        .badge-shipped { background: #dbeafe; color: #1e40af; }
        .badge-delivered { background: #d1fae5; color: #065f46; }

        .chat-layout { display: grid; grid-template-columns: 280px 1fr; gap: 16px; }
        @media (max-width: 820px) { .chat-layout { grid-template-columns: 1fr; } }
        .thread-list { border: 1px solid #e2e8f0; border-radius: 10px; max-height: 360px; overflow-y: auto; }
        .thread-item { padding: 11px 12px; border-bottom: 1px solid #f1f5f9; cursor: pointer; }
        .thread-item:hover, .thread-item.active { background: #eff6ff; }
        .chat-viewer {
            border: 1px solid #e2e8f0;
            border-radius: 10px;
            padding: 14px;
            background: #f8fafc;
            max-height: 360px;
            overflow-y: auto;
            display: flex;
            flex-direction: column;
            gap: 8px;
        }
        .msg-bubble { max-width: 82%; padding: 9px 12px; border-radius: 10px; font-size: 12.5px; line-height: 1.6; white-space: pre-wrap; }
        .msg-user { align-self: flex-start; background: #ffffff; border: 1px solid #cbd5e1; }
        .msg-bot { align-self: flex-end; background: #dbeafe; color: #1e3a8a; }

        .hidden { display: none !important; }
    </style>
</head>
<body>

<div class="topbar">
    <h1 id="topStoreTitle">پنل مدیریت فروشنده | Chat2Cart</h1>
    <div class="topbar-actions" id="topActions" style="display:none;">
        <a id="storeFrontLink" href="/" target="_blank">مشاهده فروشگاه من</a>
        <button onclick="logoutSeller()">خروج از حساب</button>
    </div>
</div>

<div id="authSection" class="auth-wrapper">
    <div class="auth-tabs">
        <button id="tabLoginBtn" class="auth-tab active" onclick="switchAuthTab('login')">ورود فروشنده</button>
        <button id="tabRegBtn" class="auth-tab" onclick="switchAuthTab('register')">ساخت فروشگاه جدید</button>
    </div>

    <div id="loginBox">
        <div class="form-group">
            <label>ایمیل مدیریت</label>
            <input type="email" id="loginEmail" placeholder="admin@chat2cart.ir">
        </div>
        <div class="form-group">
            <label>رمز عبور</label>
            <input type="password" id="loginPassword" placeholder="رمز عبور">
        </div>
        <button class="btn" style="width:100%;margin-top:8px;" onclick="submitLogin()">ورود به داشبورد</button>
    </div>

    <div id="registerBox" class="hidden">
        <div class="form-group">
            <label>نام فروشگاه</label>
            <input type="text" id="regStoreName" placeholder="مثلاً: بوتیک آراد">
        </div>
        <div class="form-group">
            <label>نامک انگلیسی لینک فروشگاه (Slug)</label>
            <input type="text" id="regSlug" placeholder="مثلاً: arad-shop">
        </div>
        <div class="form-group">
            <label>نام مدیر فروشگاه</label>
            <input type="text" id="regOwnerName" placeholder="نام و نام خانوادگی">
        </div>
        <div class="form-group">
            <label>ایمیل</label>
            <input type="email" id="regEmail" placeholder="seller@example.com">
        </div>
        <div class="form-group">
            <label>رمز عبور (حداقل ۶ کاراکتر)</label>
            <input type="password" id="regPassword" placeholder="******">
        </div>
        <button class="btn btn-green" style="width:100%;margin-top:8px;" onclick="submitRegister()">ثبت‌نام و افتتاح فروشگاه</button>
    </div>
    <p id="authError" style="color:#dc2626;font-size:12.5px;margin-top:12px;text-align:center;"></p>
</div>

<div id="dashboardSection" class="container hidden">
    <div class="stats-grid">
        <div class="stat-card green">
            <div class="stat-title">فروش کل تاییدشده</div>
            <div class="stat-value" id="statRevenue">0 تومان</div>
        </div>
        <div class="stat-card">
            <div class="stat-title">سفارش‌های پرداخت‌شده</div>
            <div class="stat-value" id="statPaidOrders">0</div>
        </div>
        <div class="stat-card orange">
            <div class="stat-title">آماده ارسال / ارسال‌شده</div>
            <div class="stat-value" id="statFulfillment">0 / 0</div>
        </div>
        <div class="stat-card purple">
            <div class="stat-title">تعداد محصولات (کم‌موجودی)</div>
            <div class="stat-value" id="statProducts">0</div>
        </div>
    </div>

    <!-- Orders Management -->
    <div class="card">
        <div class="card-header">
            <h2>مدیریت سفارش‌ها (تک‌محصولی و سبد خرید چندمحصولی)</h2>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
                <input type="text" id="orderSearchInput" placeholder="جستجوی نام گیرنده، موبایل، کد سفارش یا کالا..." oninput="renderOrdersTable()" style="min-width:250px;">
                <select id="orderStatusFilter" onchange="renderOrdersTable()">
                    <option value="all">همه وضعیت‌ها</option>
                    <option value="paid">فقط پرداخت‌شده</option>
                    <option value="pending">در انتظار پرداخت</option>
                    <option value="preparing">در حال آماده‌سازی</option>
                    <option value="shipped">ارسال‌شده</option>
                </select>
                <button class="btn btn-outline" onclick="exportOrdersCsv()">خروجی اکسل (CSV)</button>
            </div>
        </div>
        <div style="overflow-x:auto;">
            <table>
                <thead>
                    <tr>
                        <th>سفارش</th>
                        <th>اقلام سفارش (سبد خرید)</th>
                        <th>گیرنده</th>
                        <th>آدرس و کد پستی</th>
                        <th>مبلغ کل</th>
                        <th>وضعیت مالی</th>
                        <th>ارسال و کد رهگیری</th>
                    </tr>
                </thead>
                <tbody id="ordersTableBody"></tbody>
            </table>
        </div>
    </div>

    <!-- Products Management -->
    <div class="card">
        <div class="card-header">
            <h2>مدیریت محصولات و موجودی انبار</h2>
        </div>
        <div class="form-grid" style="background:#f8fafc;padding:14px;border-radius:10px;margin-bottom:16px;">
            <div class="form-group">
                <label>نام محصول</label>
                <input type="text" id="prodName" placeholder="مثلاً: کفش رانینگ مشکی">
            </div>
            <div class="form-group">
                <label>قیمت (تومان)</label>
                <input type="number" id="prodPrice" placeholder="850000">
            </div>
            <div class="form-group">
                <label>موجودی انبار</label>
                <input type="number" id="prodStock" placeholder="10">
            </div>
            <div class="form-group">
                <label>رنگ‌ها (با ویرگول جدا کنید)</label>
                <input type="text" id="prodColors" placeholder="مشکی, سفید, سرمه‌ای">
            </div>
            <div class="form-group">
                <label>سایزها (با ویرگول جدا کنید)</label>
                <input type="text" id="prodSizes" placeholder="41, 42, 43, 44">
            </div>
            <div class="form-group">
                <label>توضیحات کوتاه</label>
                <input type="text" id="prodDesc" placeholder="زیره طبی سبک و مقاوم">
            </div>
            <div class="form-group">
                <label>تصویر محصول (اختیاری)</label>
                <input type="file" id="prodImageFile" accept="image/*">
            </div>
            <div class="form-group" style="justify-content:flex-end;">
                <button class="btn btn-green" onclick="addNewProduct()">افزودن محصول جدید</button>
            </div>
        </div>

        <div style="overflow-x:auto;">
            <table>
                <thead>
                    <tr>
                        <th>کد</th>
                        <th>تصویر</th>
                        <th>نام محصول</th>
                        <th>قیمت (تومان)</th>
                        <th>رنگ‌ها و سایزها</th>
                        <th>موجودی فعلی</th>
                        <th>عملیات</th>
                    </tr>
                </thead>
                <tbody id="productsTableBody"></tbody>
            </table>
        </div>
    </div>

    <!-- Discount Codes -->
    <div class="card">
        <div class="card-header">
            <h2>کدهای تخفیف فروشگاه</h2>
        </div>
        <div class="form-grid" style="margin-bottom:14px;">
            <div class="form-group">
                <label>کد تخفیف (انگلیسی)</label>
                <input type="text" id="discCode" placeholder="OFF20">
            </div>
            <div class="form-group">
                <label>نوع تخفیف</label>
                <select id="discType">
                    <option value="percent">درصدی (%)</option>
                    <option value="fixed">مبلغ ثابت (تومان)</option>
                </select>
            </div>
            <div class="form-group">
                <label>مقدار تخفیف</label>
                <input type="number" id="discValue" placeholder="20">
            </div>
            <div class="form-group">
                <label>سقف تعداد استفاده (0 = نامحدود)</label>
                <input type="number" id="discMaxUses" value="0">
            </div>
            <div class="form-group" style="justify-content:flex-end;">
                <button class="btn" onclick="createDiscount()">ساخت کد تخفیف</button>
            </div>
        </div>
        <table>
            <thead>
                <tr>
                    <th>کد</th>
                    <th>نوع و مقدار</th>
                    <th>تعداد استفاده</th>
                    <th>وضعیت</th>
                    <th>عملیات</th>
                </tr>
            </thead>
            <tbody id="discountsTableBody"></tbody>
        </table>
    </div>

    <!-- Customer Chat Logs -->
    <div class="card">
        <div class="card-header">
            <h2>تاریخچه گفت‌وگوهای مشتریان با هوش مصنوعی</h2>
        </div>
        <div class="chat-layout">
            <div class="thread-list" id="chatThreadsList"></div>
            <div class="chat-viewer" id="chatMessagesViewer">
                <div style="color:#64748b;font-size:13px;text-align:center;margin-top:40px;">یک مشتری را از لیست سمت راست انتخاب کنید.</div>
            </div>
        </div>
    </div>

    <!-- Store Settings -->
    <div class="card">
        <div class="card-header">
            <h2>تنظیمات درگاه زرین‌پال، ربات تلگرام و ارسال پستی</h2>
            <div style="display:flex;gap:8px;">
                <button class="btn btn-outline" onclick="sendTestTelegramAlert()">ارسال پیام تست اعلان تلگرام</button>
                <button class="btn btn-outline" onclick="triggerAbandonedReminders()">ارسال یادآور سبد رهاشده</button>
            </div>
        </div>
        <div class="form-grid">
            <div class="form-group">
                <label>نام فروشگاه</label>
                <input type="text" id="setStoreName">
            </div>
            <div class="form-group">
                <label>توکن ربات تلگرام (BotFather)</label>
                <input type="text" id="setTgToken" placeholder="123456:ABC-DEF...">
            </div>
            <div class="form-group">
                <label>شناسه عددی چت تلگرام مدیر (برای اعلان فوری سفارش)</label>
                <input type="text" id="setOwnerChatId" placeholder="دستور /myid را در ربات بزنید">
            </div>
            <div class="form-group">
                <label>مرچنت کد زرین‌پال (۳۶ کاراکتری)</label>
                <input type="text" id="setMerchantId" placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx">
            </div>
            <div class="form-group">
                <label>حالت درگاه زرین‌پال</label>
                <select id="setSandbox">
                    <option value="true">تست (Sandbox)</option>
                    <option value="false">عملیاتی واقعی (Production)</option>
                </select>
            </div>
            <div class="form-group">
                <label>هزینه ارسال پستی (تومان)</label>
                <input type="number" id="setShippingFee" value="0">
            </div>
            <div class="form-group">
                <label>سقف خرید برای ارسال رایگان (تومان - 0 = غیرفعال)</label>
                <input type="number" id="setFreeThreshold" value="0">
            </div>
            <div class="form-group">
                <label>زمان یادآوری سبد رهاشده (دقیقه)</label>
                <input type="number" id="setAbandonedMins" value="30">
            </div>
        </div>
        <div class="form-group">
            <label>پیام خوش‌آمدگویی سفارشی ربات (اختیاری - از {name} و {store} می‌توانید استفاده کنید)</label>
            <textarea id="setWelcomeMsg" rows="2"></textarea>
        </div>
        <button class="btn btn-green" onclick="saveStoreSettings()">ذخیره تنظیمات فروشگاه</button>
    </div>
</div>

<script>
    let cachedDashboardData = null;

    function switchAuthTab(mode) {
        document.getElementById("authError").innerText = "";
        if (mode === "login") {
            document.getElementById("loginBox").classList.remove("hidden");
            document.getElementById("registerBox").classList.add("hidden");
            document.getElementById("tabLoginBtn").classList.add("active");
            document.getElementById("tabRegBtn").classList.remove("active");
        } else {
            document.getElementById("loginBox").classList.add("hidden");
            document.getElementById("registerBox").classList.remove("hidden");
            document.getElementById("tabLoginBtn").classList.remove("active");
            document.getElementById("tabRegBtn").classList.add("active");
        }
    }

    async function submitLogin() {
        const email = document.getElementById("loginEmail").value.trim();
        const password = document.getElementById("loginPassword").value;
        const res = await fetch("/api/auth/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email, password })
        });
        const data = await res.json();
        if (!res.ok) {
            document.getElementById("authError").innerText = data.detail || "خطا در ورود";
            return;
        }
        loadDashboard();
    }

    async function submitRegister() {
        const payload = {
            store_name: document.getElementById("regStoreName").value.trim(),
            slug: document.getElementById("regSlug").value.trim(),
            owner_name: document.getElementById("regOwnerName").value.trim(),
            email: document.getElementById("regEmail").value.trim(),
            password: document.getElementById("regPassword").value
        };
        const res = await fetch("/api/auth/register", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (!res.ok) {
            document.getElementById("authError").innerText = data.detail || "خطا در ثبت‌نام";
            return;
        }
        loadDashboard();
    }

    async function logoutSeller() {
        await fetch("/api/auth/logout", { method: "POST" });
        location.reload();
    }

    async function loadDashboard() {
        const res = await fetch("/api/admin/summary");
        if (!res.ok) {
            document.getElementById("authSection").classList.remove("hidden");
            document.getElementById("dashboardSection").classList.add("hidden");
            return;
        }
        const data = await res.json();
        cachedDashboardData = data;

        document.getElementById("authSection").classList.add("hidden");
        document.getElementById("dashboardSection").classList.remove("hidden");
        document.getElementById("topActions").style.display = "flex";

        const st = data.store;
        document.getElementById("topStoreTitle").innerText = "پنل مدیریت «" + st.store_name + "»";
        document.getElementById("storeFrontLink").href = "/store/" + st.slug;

        document.getElementById("statRevenue").innerText = Number(data.stats.total_revenue).toLocaleString() + " تومان";
        document.getElementById("statPaidOrders").innerText = data.stats.paid_orders + " سفارش";
        document.getElementById("statFulfillment").innerText = data.stats.preparing_orders + " آماده / " + data.stats.shipped_orders + " ارسالی";
        document.getElementById("statProducts").innerText = data.stats.total_products + " کالا (" + data.stats.low_stock_products + " کم‌موجودی)";

        document.getElementById("setStoreName").value = st.store_name || "";
        document.getElementById("setTgToken").value = st.telegram_bot_token || "";
        document.getElementById("setOwnerChatId").value = st.owner_telegram_chat_id || "";
        document.getElementById("setMerchantId").value = st.zarinpal_merchant_id || "";
        document.getElementById("setSandbox").value = st.zarinpal_sandbox ? "true" : "false";
        document.getElementById("setShippingFee").value = st.shipping_fee || 0;
        document.getElementById("setFreeThreshold").value = st.free_shipping_threshold || 0;
        document.getElementById("setAbandonedMins").value = st.abandoned_cart_minutes || 30;
        document.getElementById("setWelcomeMsg").value = st.welcome_message || "";

        renderOrdersTable();
        renderProductsTable();
        renderDiscountsTable();
        renderChatThreads();
    }

    function renderOrdersTable() {
        if (!cachedDashboardData) return;
        const tbody = document.getElementById("ordersTableBody");
        tbody.innerHTML = "";

        const query = (document.getElementById("orderSearchInput").value || "").trim().toLowerCase();
        const statusFilter = document.getElementById("orderStatusFilter").value;

        const filtered = cachedDashboardData.orders.filter(function (o) {
            if (statusFilter === "paid" && o.status !== "paid") return false;
            if (statusFilter === "pending" && o.status === "paid") return false;
            if (statusFilter === "preparing" && o.fulfillment_status !== "preparing") return false;
            if (statusFilter === "shipped" && o.fulfillment_status !== "shipped") return false;

            if (query !== "") {
                const haystack = (
                    "#" + o.id + " " +
                    (o.recipient_name || "") + " " +
                    (o.phone_number || "") + " " +
                    (o.items_summary || "") + " " +
                    (o.product_name || "") + " " +
                    (o.city || "")
                ).toLowerCase();
                if (!haystack.includes(query)) return false;
            }
            return true;
        });

        if (filtered.length === 0) {
            tbody.innerHTML = "<tr><td colspan='7' style='text-align:center;color:#64748b;'>سفارشی مطابق فیلتر یافت نشد.</td></tr>";
            return;
        }

        filtered.forEach(function (o) {
            let itemsCellHtml = "";
            if (o.items && o.items.length > 1) {
                const lines = o.items.map(function (it, idx) {
                    return (idx + 1) + ". <strong>" + it.product_name + "</strong> (" + it.quantity + " عدد | رنگ: " + (it.selected_color || "-") + " | سایز: " + (it.selected_size || "-") + ")";
                });
                itemsCellHtml = "<span class='badge badge-shipped' style='margin-bottom:4px;'>سبد چندمحصولی (" + o.items.length + " ردیف)</span>" +
                    "<span class='sub-info'>" + lines.join("<br>") + "</span>";
            } else {
                itemsCellHtml = "<strong>" + o.product_name + "</strong>" +
                    "<span class='sub-info'>تعداد: " + o.quantity + " | رنگ: " + (o.selected_color || "-") + " | سایز: " + (o.selected_size || "-") + "</span>";
            }

            let badgeHtml = o.status === "paid"
                ? "<span class='badge badge-paid'>پرداخت موفق</span><span class='sub-info'>پیگیری: " + (o.ref_id || "-") + "</span>"
                : "<span class='badge badge-pending'>در انتظار پرداخت</span>";

            let discountSub = "";
            if (o.discount_code && o.discount_amount > 0) {
                discountSub += "<span class='sub-info'>تخفیف (" + o.discount_code + "): " + Number(o.discount_amount).toLocaleString() + "-</span>";
            }
            if (o.shipping_cost > 0) {
                discountSub += "<span class='sub-info'>ارسال: " + Number(o.shipping_cost).toLocaleString() + " تومان</span>";
            }

            let fulfillmentHtml = "<span class='sub-info'>پس از پرداخت فعال می‌شود</span>";
            if (o.status === "paid") {
                const fMap = {
                    "preparing": "<span class='badge badge-preparing'>در حال آماده‌سازی</span>",
                    "shipped": "<span class='badge badge-shipped'>ارسال‌شده با پست</span>",
                    "delivered": "<span class='badge badge-delivered'>تحویل‌شده</span>"
                };
                fulfillmentHtml = (fMap[o.fulfillment_status] || "") +
                    "<div style='margin-top:6px;display:flex;flex-direction:column;gap:5px;'>" +
                    "<input type='text' id='track_" + o.id + "' value='" + (o.tracking_code || "") + "' placeholder='کد رهگیری پستی' style='padding:5px 7px;font-size:12px;'>" +
                    "<div style='display:flex;gap:4px;'>" +
                    "<button class='btn' style='padding:5px 8px;font-size:11px;' onclick='saveFulfillment(" + o.id + ", \"shipped\")'>ثبت ارسال</button>" +
                    "<button class='btn btn-green' style='padding:5px 8px;font-size:11px;' onclick='saveFulfillment(" + o.id + ", \"delivered\")'>تحویل شد</button>" +
                    "</div></div>";
            }

            const tr = document.createElement("tr");
            tr.innerHTML =
                "<td>#" + o.id + "<span class='sub-info'>" + o.customer_id + "</span></td>" +
                "<td>" + itemsCellHtml + "</td>" +
                "<td><strong>" + (o.recipient_name || "-") + "</strong><span class='sub-info'>" + (o.phone_number || "-") + "</span></td>" +
                "<td><strong>استان " + (o.province || "-") + " - شهر " + (o.city || "-") + "</strong>" +
                    "<span class='sub-info'>" + (o.shipping_address || "-") + "</span>" +
                    "<span class='sub-info'>کد پستی: " + (o.postal_code || "-") + "</span>" +
                "</td>" +
                "<td><strong>" + Number(o.total_amount).toLocaleString() + " تومان</strong>" + discountSub + "</td>" +
                "<td>" + badgeHtml + "</td>" +
                "<td>" + fulfillmentHtml + "</td>";
            tbody.appendChild(tr);
        });
    }

    async function saveFulfillment(orderId, statusVal) {
        const trackInput = document.getElementById("track_" + orderId);
        const trackingCode = trackInput ? trackInput.value.trim() : "";
        const res = await fetch("/api/admin/orders/" + orderId + "/fulfillment", {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ fulfillment_status: statusVal, tracking_code: trackingCode })
        });
        const data = await res.json();
        if (!res.ok) {
            alert(data.detail || "خطا در ثبت وضعیت ارسال");
            return;
        }
        loadDashboard();
    }

    function renderProductsTable() {
        if (!cachedDashboardData) return;
        const tbody = document.getElementById("productsTableBody");
        tbody.innerHTML = "";

        cachedDashboardData.products.forEach(function (p) {
            const imgHtml = p.image_url
                ? "<img src='" + p.image_url + "' style='width:46px;height:46px;object-fit:cover;border-radius:8px;border:1px solid #e2e8f0;'>"
                : "<span class='sub-info'>بدون تصویر</span>";

            const tr = document.createElement("tr");
            tr.innerHTML =
                "<td>#" + p.id + "</td>" +
                "<td>" + imgHtml + "</td>" +
                "<td><strong>" + p.name + "</strong><span class='sub-info'>" + (p.description || "") + "</span></td>" +
                "<td>" + Number(p.price).toLocaleString() + "</td>" +
                "<td><span class='sub-info'>رنگ: " + (p.colors || "-") + "</span><span class='sub-info'>سایز: " + (p.sizes || "-") + "</span></td>" +
                "<td><input type='number' id='stock_" + p.id + "' value='" + p.stock + "' style='width:72px;padding:5px;'></td>" +
                "<td style='display:flex;gap:6px;'>" +
                    "<button class='btn' style='padding:6px 10px;font-size:12px;' onclick='updateProductStock(" + p.id + ")'>ذخیره موجودی</button>" +
                    "<button class='btn btn-red' style='padding:6px 10px;font-size:12px;' onclick='deleteProductItem(" + p.id + ")'>حذف</button>" +
                "</td>";
            tbody.appendChild(tr);
        });
    }

    async function addNewProduct() {
        let uploadedImageUrl = "";
        const fileInput = document.getElementById("prodImageFile");
        if (fileInput.files && fileInput.files.length > 0) {
            const formData = new FormData();
            formData.append("file", fileInput.files[0]);
            const upRes = await fetch("/api/admin/products/upload-image", { method: "POST", body: formData });
            const upData = await upRes.json();
            if (!upRes.ok) {
                alert(upData.detail || "خطا در آپلود تصویر");
                return;
            }
            uploadedImageUrl = upData.image_url;
        }

        const payload = {
            name: document.getElementById("prodName").value.trim(),
            price: parseInt(document.getElementById("prodPrice").value || "0", 10),
            stock: parseInt(document.getElementById("prodStock").value || "0", 10),
            colors: document.getElementById("prodColors").value.trim(),
            sizes: document.getElementById("prodSizes").value.trim(),
            description: document.getElementById("prodDesc").value.trim(),
            image_url: uploadedImageUrl
        };

        const res = await fetch("/api/admin/products", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (!res.ok) {
            alert(data.detail || "خطا در ثبت محصول");
            return;
        }
        document.getElementById("prodName").value = "";
        document.getElementById("prodPrice").value = "";
        document.getElementById("prodStock").value = "";
        document.getElementById("prodColors").value = "";
        document.getElementById("prodSizes").value = "";
        document.getElementById("prodDesc").value = "";
        fileInput.value = "";
        loadDashboard();
    }

    async function updateProductStock(productId) {
        const stockVal = parseInt(document.getElementById("stock_" + productId).value || "0", 10);
        const res = await fetch("/api/admin/products/" + productId + "/stock", {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ stock: stockVal })
        });
        if (res.ok) loadDashboard();
    }

    async function deleteProductItem(productId) {
        if (!confirm("این محصول حذف شود؟")) return;
        const res = await fetch("/api/admin/products/" + productId, { method: "DELETE" });
        if (res.ok) loadDashboard();
    }

    function renderDiscountsTable() {
        if (!cachedDashboardData) return;
        const tbody = document.getElementById("discountsTableBody");
        tbody.innerHTML = "";

        cachedDashboardData.discounts.forEach(function (d) {
            const valLabel = d.discount_type === "percent"
                ? d.discount_value + " درصد"
                : Number(d.discount_value).toLocaleString() + " تومان";
            const statusBadge = d.is_active
                ? "<span class='badge badge-paid'>فعال</span>"
                : "<span class='badge badge-pending'>غیرفعال</span>";

            const tr = document.createElement("tr");
            tr.innerHTML =
                "<td><strong>" + d.code + "</strong></td>" +
                "<td>" + valLabel + "</td>" +
                "<td>" + d.used_count + " / " + (d.max_uses > 0 ? d.max_uses : "نامحدود") + "</td>" +
                "<td>" + statusBadge + "</td>" +
                "<td style='display:flex;gap:6px;'>" +
                    "<button class='btn btn-outline' style='padding:5px 9px;font-size:12px;' onclick='toggleDiscount(" + d.id + ")'>تغییر وضعیت</button>" +
                    "<button class='btn btn-red' style='padding:5px 9px;font-size:12px;' onclick='deleteDiscount(" + d.id + ")'>حذف</button>" +
                "</td>";
            tbody.appendChild(tr);
        });
    }

    async function createDiscount() {
        const payload = {
            code: document.getElementById("discCode").value.trim(),
            discount_type: document.getElementById("discType").value,
            discount_value: parseInt(document.getElementById("discValue").value || "0", 10),
            max_uses: parseInt(document.getElementById("discMaxUses").value || "0", 10)
        };
        const res = await fetch("/api/admin/discounts", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (!res.ok) {
            alert(data.detail || "خطا در ساخت کد تخفیف");
            return;
        }
        document.getElementById("discCode").value = "";
        document.getElementById("discValue").value = "";
        loadDashboard();
    }

    async function toggleDiscount(id) {
        const res = await fetch("/api/admin/discounts/" + id + "/toggle", { method: "PATCH" });
        if (res.ok) loadDashboard();
    }

    async function deleteDiscount(id) {
        const res = await fetch("/api/admin/discounts/" + id, { method: "DELETE" });
        if (res.ok) loadDashboard();
    }

    function renderChatThreads() {
        if (!cachedDashboardData) return;
        const container = document.getElementById("chatThreadsList");
        container.innerHTML = "";

        if (cachedDashboardData.chat_threads.length === 0) {
            container.innerHTML = "<div style='padding:16px;font-size:12.5px;color:#64748b;'>هنوز گفت‌وگویی ثبت نشده است.</div>";
            return;
        }

        cachedDashboardData.chat_threads.forEach(function (t) {
            const div = document.createElement("div");
            div.className = "thread-item";
            div.innerHTML =
                "<div style='display:flex;justify-content:space-between;font-size:12px;'>" +
                    "<strong>" + t.customer_id + "</strong>" +
                    "<span class='badge badge-shipped'>" + t.channel + "</span>" +
                "</div>" +
                "<div class='sub-info'>" + (t.last_message || "").slice(0, 65) + "</div>";
            div.onclick = function () { loadChatMessages(t.customer_id); };
            container.appendChild(div);
        });
    }

    async function loadChatMessages(customerId) {
        const viewer = document.getElementById("chatMessagesViewer");
        viewer.innerHTML = "<div style='text-align:center;color:#64748b;'>در حال بارگذاری...</div>";
        const res = await fetch("/api/admin/chats/" + encodeURIComponent(customerId));
        if (!res.ok) return;
        const data = await res.json();

        viewer.innerHTML = "";
        data.messages.forEach(function (m) {
            const bubble = document.createElement("div");
            bubble.className = "msg-bubble " + (m.role === "user" ? "msg-user" : "msg-bot");
            bubble.innerText = m.message_text;
            viewer.appendChild(bubble);
        });
        viewer.scrollTop = viewer.scrollHeight;
    }

    async function saveStoreSettings() {
        const payload = {
            store_name: document.getElementById("setStoreName").value.trim(),
            telegram_bot_token: document.getElementById("setTgToken").value.trim(),
            owner_telegram_chat_id: document.getElementById("setOwnerChatId").value.trim(),
            zarinpal_merchant_id: document.getElementById("setMerchantId").value.trim(),
            zarinpal_sandbox: document.getElementById("setSandbox").value === "true",
            shipping_fee: parseInt(document.getElementById("setShippingFee").value || "0", 10),
            free_shipping_threshold: parseInt(document.getElementById("setFreeThreshold").value || "0", 10),
            abandoned_cart_minutes: parseInt(document.getElementById("setAbandonedMins").value || "30", 10),
            welcome_message: document.getElementById("setWelcomeMsg").value.trim()
        };
        const res = await fetch("/api/admin/settings", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            alert("تنظیمات با موفقیت ذخیره شد.");
            loadDashboard();
        }
    }

    async function sendTestTelegramAlert() {
        const res = await fetch("/api/admin/test-telegram-alert", { method: "POST" });
        const data = await res.json();
        if (!res.ok) {
            alert(data.detail || "خطا در ارسال پیام تست");
            return;
        }
        alert("پیام تست به تلگرام مدیر ارسال شد.");
    }

    async function triggerAbandonedReminders() {
        const res = await fetch("/api/admin/run-abandoned-reminders", { method: "POST" });
        const data = await res.json();
        if (res.ok) {
            alert("تعداد " + data.sent_count + " پیام یادآوری سبد خرید رهاشده ارسال شد.");
        }
    }

    function exportOrdersCsv() {
        if (!cachedDashboardData || !cachedDashboardData.orders.length) {
            alert("سفارشی برای خروجی گرفتن وجود ندارد.");
            return;
        }
        const rows = [
            ["شماره سفارش", "مشتری", "اقلام سفارش", "تعداد کل", "گیرنده", "موبایل", "استان", "شهر", "آدرس", "کد پستی", "مبلغ کل", "وضعیت مالی", "کد پیگیری بانکی", "کد رهگیری پستی"]
        ];
        cachedDashboardData.orders.forEach(function (o) {
            rows.push([
                o.id,
                o.customer_id,
                (o.items_summary || o.product_name).replace(/,/g, " "),
                o.quantity,
                o.recipient_name,
                o.phone_number,
                o.province,
                o.city,
                (o.shipping_address || "").replace(/,/g, " "),
                o.postal_code,
                o.total_amount,
                o.status,
                o.ref_id,
                o.tracking_code
            ]);
        });
        const csvContent = "\uFEFF" + rows.map(function (r) { return r.join(","); }).join("\n");
        const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = "orders_export.csv";
        link.click();
    }

    loadDashboard();
</script>
</body>
</html>
"""