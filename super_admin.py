def render_super_admin_html():
    html_page = r"""
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>پنل سوپرادمین پلتفرم | Chat2Cart SaaS</title>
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
            max-width: 420px;
        }
        .auth-card h2 {
            margin: 0 0 8px 0;
            text-align: center;
            color: #0f172a;
        }
        .auth-sub {
            text-align: center;
            font-size: 13px;
            color: #64748b;
            margin: 0 0 18px 0;
        }
        .container {
            max-width: 1320px;
            margin: 0 auto;
            padding: 24px 16px;
        }
        .topbar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            background: #0f172a;
            color: #ffffff;
            padding: 18px 24px;
            border-radius: 12px;
            margin-bottom: 24px;
        }
        .topbar h1 {
            font-size: 19px;
            margin: 0;
        }
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
            gap: 14px;
            margin-bottom: 24px;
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
            font-size: 21px;
            font-weight: bold;
            color: #0f172a;
        }
        .stat-sub {
            font-size: 12px;
            color: #2563eb;
            margin-top: 4px;
        }
        .panel {
            background: #ffffff;
            padding: 24px;
            border-radius: 12px;
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
        }
        .panel h2 {
            margin-top: 0;
            font-size: 16px;
            border-bottom: 1px solid #e2e8f0;
            padding-bottom: 12px;
            margin-bottom: 18px;
        }
        input, select {
            width: 100%;
            padding: 9px 11px;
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
        button, a.nav-btn {
            padding: 9px 14px;
            border: none;
            border-radius: 8px;
            font-family: Tahoma, sans-serif;
            font-size: 12px;
            cursor: pointer;
            font-weight: bold;
            text-decoration: none;
            display: inline-block;
        }
        .btn-primary {
            background-color: #2563eb;
            color: #ffffff;
        }
        .btn-success {
            background-color: #16a34a;
            color: #ffffff;
        }
        .btn-danger {
            background-color: #dc2626;
            color: #ffffff;
        }
        .btn-secondary {
            background-color: #e2e8f0;
            color: #1e293b;
        }
        .btn-glass {
            background-color: rgba(255, 255, 255, 0.14);
            color: #ffffff;
            border: 1px solid rgba(255, 255, 255, 0.25);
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
            vertical-align: middle;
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
        .badge-active {
            background-color: #dcfce7;
            color: #166534;
        }
        .badge-suspended {
            background-color: #fee2e2;
            color: #991b1b;
        }
        .sub-info {
            display: block;
            color: #64748b;
            font-size: 12px;
        }
        .plan-controls {
            display: flex;
            gap: 6px;
            align-items: center;
            min-width: 210px;
        }
        .limit-input {
            width: 75px;
            padding: 7px;
        }
        .error-text {
            color: #dc2626;
            font-size: 13px;
            margin-top: 10px;
            text-align: center;
        }
    </style>
</head>
<body>

<div id="superAuthBox" class="auth-wrapper">
    <div class="auth-card">
        <h2>مدیریت کل پلتفرم Chat2Cart</h2>
        <p class="auth-sub">رمز عبور مدیر کل سیستم (ADMIN_PASSWORD داخل فایل .env) را وارد کنید</p>
        <input type="password" id="superAdminPwd" class="ltr-input" placeholder="••••••••" style="margin-bottom: 12px;">
        <button class="btn-primary" style="width: 100%; padding: 11px; font-size: 13px;" onclick="loginSuperAdmin()">ورود به پنل سوپرادمین</button>
        <div id="superAuthErr" class="error-text"></div>
    </div>
</div>

<div id="superDashboardBox" class="container" style="display: none;">
    <div class="topbar">
        <div>
            <h1>پنل سوپرادمین و مدیریت اشتراک فروشگاه‌ها</h1>
            <span style="font-size: 12px; color: #94a3b8;">کنترل دسترسی فروشندگان، سهمیه سفارش و مانیتورینگ تراکنش‌های کل پلتفرم</span>
        </div>
        <div style="display: flex; gap: 8px; flex-wrap: wrap;">
            <a href="/dashboard" class="nav-btn btn-glass">پنل فروشندگان</a>
            <a href="/" class="nav-btn btn-glass">ویترین پلتفرم</a>
            <button class="btn-secondary" onclick="loadPlatformOverview()">به‌روزرسانی</button>
            <button class="btn-danger" onclick="logoutSuperAdmin()">خروج</button>
        </div>
    </div>

    <div class="stats-grid">
        <div class="stat-box">
            <div class="stat-label">کل فروشگاه‌های ثبت‌شده</div>
            <div class="stat-value" id="saTotalStores">0</div>
            <div class="stat-sub" id="saActiveBreakdown">0 فعال | 0 مسدود</div>
        </div>
        <div class="stat-box">
            <div class="stat-label">مجموع تراکنش‌های کل پلتفرم (GMV)</div>
            <div class="stat-value" id="saPlatformRevenue">0 تومان</div>
            <div class="stat-sub">فروش موفق تجمیعی تمام فروشگاه‌ها</div>
        </div>
        <div class="stat-box">
            <div class="stat-label">سفارش‌های کل پلتفرم</div>
            <div class="stat-value" id="saPlatformOrders">0</div>
            <div class="stat-sub" id="saPaidOrdersSub">0 سفارش پرداخت‌شده</div>
        </div>
        <div class="stat-box">
            <div class="stat-label">کل محصولات فعال در سیستم</div>
            <div class="stat-value" id="saPlatformProducts">0</div>
            <div class="stat-sub">در تمام فروشگاه‌های زیرمجموعه</div>
        </div>
    </div>

    <div class="panel">
        <h2>مدیریت فروشگاه‌ها، پلن اشتراک و محدودیت سفارش</h2>
        <div class="table-wrap">
            <table>
                <thead>
                    <tr>
                        <th>کد</th>
                        <th>نام فروشگاه و مالک</th>
                        <th>ایمیل و وضعیت ربات</th>
                        <th>عملکرد فروش</th>
                        <th>پلن و سقف سفارش (0 = نامحدود)</th>
                        <th>وضعیت فروشگاه</th>
                        <th>عملیات</th>
                    </tr>
                </thead>
                <tbody id="storesTableBody"></tbody>
            </table>
        </div>
    </div>
</div>

<script>
    function getSuperKey() {
        return sessionStorage.getItem("c2c_super_admin_key") || "";
    }

    async function loginSuperAdmin() {
        const errDiv = document.getElementById("superAuthErr");
        errDiv.textContent = "";
        const pwd = document.getElementById("superAdminPwd").value;

        if (!pwd) {
            errDiv.textContent = "لطفا رمز عبور سوپرادمین را وارد کنید.";
            return;
        }

        try {
            const res = await fetch("/super-admin/login", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ password: pwd })
            });
            const data = await res.json();

            if (res.ok && data.ok) {
                sessionStorage.setItem("c2c_super_admin_key", pwd);
                showSuperDashboard();
            } else {
                errDiv.textContent = data.message || "رمز عبور اشتباه است.";
            }
        } catch (err) {
            errDiv.textContent = "خطا در ارتباط با سرور.";
        }
    }

    function showSuperDashboard() {
        document.getElementById("superAuthBox").style.display = "none";
        document.getElementById("superDashboardBox").style.display = "block";
        loadPlatformOverview();
    }

    function logoutSuperAdmin() {
        sessionStorage.removeItem("c2c_super_admin_key");
        document.getElementById("superDashboardBox").style.display = "none";
        document.getElementById("superAuthBox").style.display = "flex";
    }

    function applyPlanPreset(storeId) {
        const planSelect = document.getElementById("planSelect_" + storeId);
        const limitInput = document.getElementById("limitInput_" + storeId);
        const val = planSelect.value;

        if (val === "free") {
            limitInput.value = 50;
        } else if (val === "pro") {
            limitInput.value = 500;
        } else if (val === "enterprise") {
            limitInput.value = 0;
        }
    }

    async function loadPlatformOverview() {
        const key = getSuperKey();
        if (!key) {
            logoutSuperAdmin();
            return;
        }

        const res = await fetch("/super-admin/overview", {
            headers: { "X-Super-Admin-Key": key }
        });

        if (res.status === 401) {
            logoutSuperAdmin();
            return;
        }

        const data = await res.json();
        const st = data.stats;

        document.getElementById("saTotalStores").textContent = st.total_stores + " فروشگاه";
        document.getElementById("saActiveBreakdown").textContent = st.active_stores + " فعال | " + st.suspended_stores + " مسدود";
        document.getElementById("saPlatformRevenue").textContent = Number(st.platform_revenue).toLocaleString() + " تومان";
        document.getElementById("saPlatformOrders").textContent = st.platform_total_orders + " سفارش";
        document.getElementById("saPaidOrdersSub").textContent = st.platform_paid_orders + " سفارش پرداخت‌شده";
        document.getElementById("saPlatformProducts").textContent = st.platform_products + " محصول";

        renderStoresTable(data.stores || []);
    }

    function renderStoresTable(stores) {
        const tbody = document.getElementById("storesTableBody");
        tbody.innerHTML = "";

        stores.forEach(function (s) {
            const storeUrl = s.slug === "default" ? "/" : "/s/" + s.slug;
            const botStatus = s.has_telegram_bot ? "ربات تلگرام متصل ✅" : "بدون ربات";
            const statusBadge = s.is_active === 1
                ? "<span class='badge badge-active'>فعال</span>"
                : "<span class='badge badge-suspended'>مسدود شده</span>";
            const toggleLabel = s.is_active === 1 ? "مسدود کردن" : "فعال‌سازی";
            const toggleClass = s.is_active === 1 ? "btn-danger" : "btn-success";

            const tr = document.createElement("tr");
            tr.innerHTML =
                "<td>#" + s.id + "</td>" +
                "<td>" +
                    "<a href='" + storeUrl + "' target='_blank' style='color:#2563eb; font-weight:bold;'>" + s.store_name + "</a>" +
                    "<span class='sub-info'>مالک: " + (s.owner_name || "-") + " | نامک: " + s.slug + "</span>" +
                "</td>" +
                "<td>" +
                    "<span style='direction:ltr; display:inline-block;'>" + s.email + "</span>" +
                    "<span class='sub-info'>" + botStatus + "</span>" +
                "</td>" +
                "<td>" +
                    "<strong>" + Number(s.revenue).toLocaleString() + " تومان</strong>" +
                    "<span class='sub-info'>" + s.paid_orders_count + " پرداختی از " + s.orders_count + " سفارش | " + s.products_count + " محصول</span>" +
                "</td>" +
                "<td>" +
                    "<div class='plan-controls'>" +
                        "<select id='planSelect_" + s.id + "' onchange='applyPlanPreset(" + s.id + ")'>" +
                            "<option value='free'" + (s.plan_type === "free" ? " selected" : "") + ">پلن رایگان</option>" +
                            "<option value='pro'" + (s.plan_type === "pro" ? " selected" : "") + ">پلن حرفه‌ای</option>" +
                            "<option value='enterprise'" + (s.plan_type === "enterprise" ? " selected" : "") + ">پلن سازمانی</option>" +
                        "</select>" +
                        "<input type='number' class='limit-input' id='limitInput_" + s.id + "' min='0' value='" + s.max_orders_limit + "'>" +
                    "</div>" +
                "</td>" +
                "<td>" + statusBadge + "</td>" +
                "<td style='display:flex; gap:6px; flex-wrap:wrap;'>" +
                    "<button class='btn-primary' onclick='saveStoreSubscription(" + s.id + ", " + s.is_active + ")'>ذخیره پلن</button>" +
                    "<button class='" + toggleClass + "' onclick='toggleStoreStatus(" + s.id + ", " + s.is_active + ")'>" + toggleLabel + "</button>" +
                "</td>";
            tbody.appendChild(tr);
        });
    }

    async function saveStoreSubscription(storeId, currentActiveInt) {
        const key = getSuperKey();
        const planVal = document.getElementById("planSelect_" + storeId).value;
        const limitVal = parseInt(document.getElementById("limitInput_" + storeId).value, 10) || 0;

        const res = await fetch("/super-admin/stores/" + storeId, {
            method: "PUT",
            headers: {
                "Content-Type": "application/json",
                "X-Super-Admin-Key": key
            },
            body: JSON.stringify({
                is_active: currentActiveInt === 1,
                plan_type: planVal,
                max_orders_limit: limitVal
            })
        });

        if (res.ok) {
            alert("پلن و سهمیه سفارش فروشگاه به‌روزرسانی شد.");
            loadPlatformOverview();
        }
    }

    async function toggleStoreStatus(storeId, currentActiveInt) {
        const key = getSuperKey();
        const nextActive = currentActiveInt !== 1;
        const planVal = document.getElementById("planSelect_" + storeId).value;
        const limitVal = parseInt(document.getElementById("limitInput_" + storeId).value, 10) || 0;

        const res = await fetch("/super-admin/stores/" + storeId, {
            method: "PUT",
            headers: {
                "Content-Type": "application/json",
                "X-Super-Admin-Key": key
            },
            body: JSON.stringify({
                is_active: nextActive,
                plan_type: planVal,
                max_orders_limit: limitVal
            })
        });

        if (res.ok) {
            loadPlatformOverview();
        }
    }

    window.addEventListener("DOMContentLoaded", function () {
        if (getSuperKey() !== "") {
            showSuperDashboard();
        }
    });
</script>

</body>
</html>
"""
    return html_page