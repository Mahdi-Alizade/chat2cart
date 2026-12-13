import database


def build_dashboard_summary(store):
    store_id = store["id"]
    products = database.get_all_products(store_id=store_id)
    orders = database.get_all_orders(store_id=store_id)

    total_revenue = 0
    paid_count = 0
    enriched_orders = []

    for ord_item in orders:
        if ord_item["status"] == "paid":
            total_revenue = total_revenue + ord_item["total_amount"]
            paid_count = paid_count + 1

        prod_info = database.get_product_by_id(ord_item["product_id"], store_id=store_id)
        prod_title = prod_info["name"] if prod_info is not None else "محصول حذف‌شده"

        enriched_orders.append({
            "id": ord_item["id"],
            "customer_id": ord_item["customer_id"],
            "product_name": prod_title,
            "quantity": ord_item["quantity"],
            "selected_color": ord_item["selected_color"],
            "selected_size": ord_item["selected_size"],
            "total_amount": ord_item["total_amount"],
            "status": ord_item["status"],
            "ref_id": ord_item["ref_id"],
            "recipient_name": ord_item["recipient_name"],
            "phone_number": ord_item["phone_number"],
            "province": ord_item["province"],
            "city": ord_item["city"],
            "shipping_address": ord_item["shipping_address"],
            "postal_code": ord_item["postal_code"],
            "reminder_sent": ord_item["reminder_sent"]
        })

    return {
        "store": {
            "id": store["id"],
            "slug": store["slug"],
            "store_name": store["store_name"],
            "owner_name": store["owner_name"],
            "email": store["email"],
            "telegram_bot_token": store["telegram_bot_token"],
            "zarinpal_merchant_id": store["zarinpal_merchant_id"],
            "zarinpal_sandbox": store["zarinpal_sandbox"],
            "abandoned_cart_minutes": store["abandoned_cart_minutes"]
        },
        "stats": {
            "total_revenue": total_revenue,
            "paid_orders_count": paid_count,
            "total_orders_count": len(orders),
            "total_products": len(products)
        },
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
            max-width: 1260px;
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
            margin-bottom: 24px;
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
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 16px;
            margin-bottom: 24px;
        }
        .stat-box {
            background: #ffffff;
            padding: 20px;
            border-radius: 12px;
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
        }
        .stat-label {
            font-size: 13px;
            color: #64748b;
            margin-bottom: 8px;
        }
        .stat-value {
            font-size: 22px;
            font-weight: bold;
            color: #0f172a;
        }
        .panel {
            background: #ffffff;
            padding: 24px;
            border-radius: 12px;
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
            margin-bottom: 24px;
        }
        .panel h2 {
            margin-top: 0;
            font-size: 16px;
            border-bottom: 1px solid #e2e8f0;
            padding-bottom: 12px;
            margin-bottom: 18px;
        }
        .form-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
            gap: 12px;
            margin-bottom: 16px;
        }
        input, select {
            width: 100%;
            padding: 10px 12px;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            font-family: Tahoma, sans-serif;
            font-size: 13px;
            background: #ffffff;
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
        .badge {
            display: inline-block;
            padding: 4px 10px;
            border-radius: 16px;
            font-size: 12px;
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
        .stock-control {
            display: flex;
            gap: 6px;
            align-items: center;
        }
        .stock-input {
            width: 70px;
            padding: 6px;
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
            <a id="storeFrontLink" href="/" target="_blank" class="store-link-pill">مشاهده صفحه اختصاصی فروشگاه</a>
        </div>
        <div style="display: flex; gap: 8px; flex-wrap: wrap;">
            <button class="btn-warning" onclick="triggerAbandonedReminders()">ارسال یادآوری سبدهای رهاشده</button>
            <button class="btn-secondary" onclick="loadDashboardData()">به‌روزرسانی</button>
            <button class="btn-danger" onclick="logoutSeller()">خروج</button>
        </div>
    </div>

    <div class="stats-grid">
        <div class="stat-box">
            <div class="stat-label">مجموع فروش موفق فروشگاه</div>
            <div class="stat-value" id="statRevenue">0 تومان</div>
        </div>
        <div class="stat-box">
            <div class="stat-label">سفارش‌های پرداخت‌شده</div>
            <div class="stat-value" id="statPaidOrders">0</div>
        </div>
        <div class="stat-box">
            <div class="stat-label">کل سفارش‌های ثبت‌شده</div>
            <div class="stat-value" id="statTotalOrders">0</div>
        </div>
        <div class="stat-box">
            <div class="stat-label">تنوع محصولات انبار</div>
            <div class="stat-value" id="statProducts">0</div>
        </div>
    </div>

    <div class="panel">
        <h2>تنظیمات اختصاصی فروشگاه (ربات تلگرام و درگاه زرین‌پال)</h2>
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
        <button class="btn-primary" onclick="saveStoreSettings()">ذخیره تنظیمات اتصال</button>
        <div id="settingsMsg" style="margin-top: 10px; font-size: 13px;"></div>
    </div>

    <div class="panel">
        <h2>افزودن محصول جدید به این فروشگاه</h2>
        <div class="form-grid">
            <input type="text" id="prodName" placeholder="نام محصول (مثلا: کفش کتانی)">
            <input type="number" id="prodPrice" placeholder="قیمت به تومان (مثلا: 1250000)">
            <input type="number" id="prodStock" placeholder="تعداد موجودی (مثلا: 10)">
            <input type="text" id="prodColors" placeholder="رنگ‌های موجود (با کاما: مشکی, سفید)">
            <input type="text" id="prodSizes" placeholder="سایزهای موجود (با کاما: M, L, XL)">
            <input type="text" id="prodDesc" placeholder="توضیحات کوتاه (جنس، مدل...)">
        </div>
        <button class="btn-primary" onclick="createNewProduct()">ثبت محصول در فروشگاه</button>
        <div id="productMsg" style="margin-top: 10px; font-size: 13px;"></div>
    </div>

    <div class="panel">
        <h2>مدیریت محصولات، رنگ‌بندی و موجودی انبار</h2>
        <div class="table-wrap">
            <table>
                <thead>
                    <tr>
                        <th>کد</th>
                        <th>نام محصول</th>
                        <th>قیمت (تومان)</th>
                        <th>رنگ‌های موجود</th>
                        <th>سایزهای موجود</th>
                        <th>توضیحات</th>
                        <th>موجودی انبار</th>
                        <th>عملیات</th>
                    </tr>
                </thead>
                <tbody id="productsTableBody"></tbody>
            </table>
        </div>
    </div>

    <div class="panel">
        <h2>سفارش‌ها و مشخصات ارسال مشتریان</h2>
        <div class="table-wrap">
            <table>
                <thead>
                    <tr>
                        <th>شماره</th>
                        <th>محصول، رنگ و سایز</th>
                        <th>گیرنده و تماس</th>
                        <th>استان، شهر و آدرس پستی</th>
                        <th>مبلغ کل (تومان)</th>
                        <th>وضعیت پرداخت</th>
                        <th>کد پیگیری</th>
                    </tr>
                </thead>
                <tbody id="ordersTableBody"></tbody>
            </table>
        </div>
    </div>
</div>

<script>
    function getStoreToken() {
        return sessionStorage.getItem("c2c_store_token") || "";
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

    async function saveStoreSettings() {
        const token = getStoreToken();
        const msgBox = document.getElementById("settingsMsg");
        msgBox.textContent = "";

        const payload = {
            store_name: document.getElementById("setStoreName").value.trim(),
            telegram_bot_token: document.getElementById("setTgToken").value.trim(),
            zarinpal_merchant_id: document.getElementById("setMerchantId").value.trim(),
            zarinpal_sandbox: document.getElementById("setSandboxMode").value === "1",
            abandoned_cart_minutes: parseInt(document.getElementById("setAbandonedMinutes").value, 10) || 30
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
            msgBox.textContent = "تنظیمات فروشگاه ذخیره شد. ربات تلگرام تا ۱۰ ثانیه آینده به‌صورت خودکار متصل می‌شود.";
            loadDashboardData();
        } else {
            msgBox.style.color = "#dc2626";
            msgBox.textContent = data.message || "خطا در ذخیره تنظیمات.";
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

        document.getElementById("topbarStoreName").textContent = "داشبورد مدیریت: " + st.store_name;
        const storeUrl = "/s/" + st.slug;
        const linkEl = document.getElementById("storeFrontLink");
        linkEl.href = storeUrl;
        linkEl.textContent = "لینک فروشگاه اختصاصی شما: " + window.location.origin + storeUrl;

        document.getElementById("setStoreName").value = st.store_name;
        document.getElementById("setTgToken").value = st.telegram_bot_token || "";
        document.getElementById("setMerchantId").value = st.zarinpal_merchant_id || "";
        document.getElementById("setSandboxMode").value = st.zarinpal_sandbox === 1 ? "1" : "0";
        document.getElementById("setAbandonedMinutes").value = st.abandoned_cart_minutes || 30;

        document.getElementById("statRevenue").textContent = Number(data.stats.total_revenue).toLocaleString() + " تومان";
        document.getElementById("statPaidOrders").textContent = data.stats.paid_orders_count;
        document.getElementById("statTotalOrders").textContent = data.stats.total_orders_count;
        document.getElementById("statProducts").textContent = data.stats.total_products;

        renderProductsTable(data.products);
        renderOrdersTable(data.orders);
    }

    function renderProductsTable(products) {
        const tbody = document.getElementById("productsTableBody");
        tbody.innerHTML = "";

        for (let i = 0; i < products.length; i++) {
            const p = products[i];
            const tr = document.createElement("tr");
            tr.innerHTML =
                "<td>" + p.id + "</td>" +
                "<td><strong>" + p.name + "</strong></td>" +
                "<td>" + Number(p.price).toLocaleString() + "</td>" +
                "<td>" + (p.colors || "-") + "</td>" +
                "<td>" + (p.sizes || "-") + "</td>" +
                "<td>" + (p.description || "-") + "</td>" +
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
                badgeHtml = "<span class='badge badge-paid'>پرداخت شده</span>";
            } else if (o.reminder_sent === 1) {
                badgeHtml = badgeHtml + "<span class='sub-info'>یادآوری تلگرام ارسال شد</span>";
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
                "<td>" + Number(o.total_amount).toLocaleString() + "</td>" +
                "<td>" + badgeHtml + "</td>" +
                "<td>" + (o.ref_id || "-") + "</td>";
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
        const msgBox = document.getElementById("productMsg");

        if (nameVal === "" || isNaN(priceVal) || priceVal <= 0 || isNaN(stockVal) || stockVal < 0) {
            msgBox.style.color = "#dc2626";
            msgBox.textContent = "لطفا نام، قیمت معتبر و تعداد موجودی محصول را وارد کنید.";
            return;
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
                description: descVal
            })
        });

        if (response.ok) {
            msgBox.style.color = "#16a34a";
            msgBox.textContent = "محصول جدید به کاتالوگ فروشگاه شما اضافه شد.";
            document.getElementById("prodName").value = "";
            document.getElementById("prodPrice").value = "";
            document.getElementById("prodStock").value = "";
            document.getElementById("prodColors").value = "";
            document.getElementById("prodSizes").value = "";
            document.getElementById("prodDesc").value = "";
            loadDashboardData();
        } else {
            msgBox.style.color = "#dc2626";
            msgBox.textContent = "خطا در ثبت محصول.";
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