def get_super_admin_html():
    return """<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>پنل مدیریت کل پلتفرم (Super Admin) | Chat2Cart</title>
    <style>
        * { box-sizing: border-box; font-family: Tahoma, "Segoe UI", sans-serif; }
        body { margin: 0; background-color: #f1f5f9; color: #0f172a; }
        .topbar {
            background: linear-gradient(135deg, #090d16, #1e293b);
            color: #ffffff;
            padding: 16px 28px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
        }
        .topbar h1 { margin: 0; font-size: 18px; }
        .topbar a {
            color: #f8fafc;
            text-decoration: none;
            background: rgba(255,255,255,0.12);
            padding: 8px 14px;
            border-radius: 8px;
            font-size: 13px;
        }
        .container { max-width: 1280px; margin: 24px auto; padding: 0 20px 50px; }

        .login-card {
            max-width: 400px;
            margin: 70px auto;
            background: #ffffff;
            padding: 28px;
            border-radius: 14px;
            box-shadow: 0 10px 25px rgba(0,0,0,0.07);
        }
        .login-card h2 { margin-top: 0; font-size: 17px; text-align: center; }
        .form-group { display: flex; flex-direction: column; margin-bottom: 14px; }
        .form-group label { font-size: 12px; color: #475569; margin-bottom: 6px; font-weight: bold; }
        input, select {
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

        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 16px;
            margin-bottom: 24px;
        }
        .stat-card {
            background: #ffffff;
            border-radius: 12px;
            padding: 18px 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.04);
            border-right: 4px solid #2563eb;
        }
        .stat-card.green { border-right-color: #10b981; }
        .stat-card.purple { border-right-color: #8b5cf6; }
        .stat-title { font-size: 12.5px; color: #64748b; margin-bottom: 6px; }
        .stat-value { font-size: 21px; font-weight: bold; color: #0f172a; }

        .card {
            background: #ffffff;
            border-radius: 12px;
            padding: 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.04);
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
        .card-header h2 { margin: 0; font-size: 16px; }
        table { width: 100%; border-collapse: collapse; font-size: 13px; }
        th, td { text-align: right; padding: 11px 10px; border-bottom: 1px solid #e2e8f0; vertical-align: middle; }
        th { background: #f8fafc; color: #475569; font-weight: bold; }
        .sub-info { display: block; font-size: 11.5px; color: #64748b; margin-top: 3px; }
        .badge {
            display: inline-block;
            padding: 3px 9px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: bold;
        }
        .badge-active { background: #dcfce7; color: #166534; }
        .badge-inactive { background: #fee2e2; color: #991b1b; }
        .hidden { display: none !important; }
    </style>
</head>
<body>

<div class="topbar">
    <h1>پنل سوپرادمین پلتفرم Chat2Cart</h1>
    <div style="display:flex;gap:10px;">
        <a href="/admin">پنل فروشندگان</a>
        <a href="/">صفحه فروشگاه</a>
    </div>
</div>

<div id="superLoginSection" class="login-card">
    <h2>ورود مدیر کل پلتفرم</h2>
    <div class="form-group">
        <label>رمز عبور سوپرادمین</label>
        <input type="password" id="superPassword" placeholder="رمز عبور مدیر کل" onkeydown="if(event.key==='Enter') submitSuperLogin()">
    </div>
    <button class="btn" style="width:100%;" onclick="submitSuperLogin()">ورود به پنل کل</button>
    <p id="superLoginError" style="color:#dc2626;font-size:12.5px;text-align:center;margin-top:12px;"></p>
</div>

<div id="superDashboardSection" class="container hidden">
    <div class="stats-grid">
        <div class="stat-card">
            <div class="stat-title">کل فروشگاه‌های ثبت‌شده</div>
            <div class="stat-value" id="saTotalStores">0</div>
        </div>
        <div class="stat-card green">
            <div class="stat-title">حجم کل تراکنش‌های موفق (GMV)</div>
            <div class="stat-value" id="saTotalGmv">0 تومان</div>
        </div>
        <div class="stat-card purple">
            <div class="stat-title">کل سفارش‌های پرداخت‌شده</div>
            <div class="stat-value" id="saTotalOrders">0</div>
        </div>
    </div>

    <div class="card">
        <div class="card-header">
            <h2>مدیریت فروشگاه‌ها، پلن اشتراک و سقف سفارش</h2>
            <input type="text" id="storeFilterInput" placeholder="جستجوی نام فروشگاه، ایمیل یا نامک..." oninput="renderStoresTable()" style="min-width:260px;">
        </div>
        <div style="overflow-x:auto;">
            <table>
                <thead>
                    <tr>
                        <th>شناسه</th>
                        <th>نام فروشگاه و مالک</th>
                        <th>آمار فروش</th>
                        <th>وضعیت فعالیت</th>
                        <th>نوع پلن</th>
                        <th>سقف تعداد سفارش</th>
                        <th>ذخیره تغییرات</th>
                    </tr>
                </thead>
                <tbody id="storesTableBody"></tbody>
            </table>
        </div>
    </div>
</div>

<script>
    let cachedStores = [];

    async function submitSuperLogin() {
        const pwd = document.getElementById("superPassword").value;
        document.getElementById("superLoginError").innerText = "";

        const res = await fetch("/api/superadmin/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ password: pwd })
        });
        const data = await res.json();
        if (!res.ok) {
            document.getElementById("superLoginError").innerText = data.detail || "رمز عبور اشتباه است.";
            return;
        }
        loadSuperOverview();
    }

    async function loadSuperOverview() {
        const res = await fetch("/api/superadmin/overview");
        if (!res.ok) {
            document.getElementById("superLoginSection").classList.remove("hidden");
            document.getElementById("superDashboardSection").classList.add("hidden");
            return;
        }
        const data = await res.json();
        cachedStores = data.stores || [];

        document.getElementById("superLoginSection").classList.add("hidden");
        document.getElementById("superDashboardSection").classList.remove("hidden");

        document.getElementById("saTotalStores").innerText = data.total_stores + " فروشگاه";
        document.getElementById("saTotalGmv").innerText = Number(data.total_gmv || 0).toLocaleString() + " تومان";
        document.getElementById("saTotalOrders").innerText = (data.total_paid_orders || 0) + " سفارش";

        renderStoresTable();
    }

    function renderStoresTable() {
        const tbody = document.getElementById("storesTableBody");
        tbody.innerHTML = "";
        const q = (document.getElementById("storeFilterInput").value || "").trim().toLowerCase();

        const filtered = cachedStores.filter(function (s) {
            if (!q) return true;
            const text = (s.store_name + " " + s.slug + " " + s.email + " " + (s.owner_name || "")).toLowerCase();
            return text.includes(q);
        });

        filtered.forEach(function (s) {
            const statusBadge = s.is_active
                ? "<span class='badge badge-active'>فعال</span>"
                : "<span class='badge badge-inactive'>مسدود / غیرفعال</span>";

            const tr = document.createElement("tr");
            tr.innerHTML =
                "<td>#" + s.id + "</td>" +
                "<td>" +
                    "<strong>" + s.store_name + "</strong> " + statusBadge +
                    "<span class='sub-info'>لینک: <a href='/store/" + s.slug + "' target='_blank'>/store/" + s.slug + "</a></span>" +
                    "<span class='sub-info'>" + (s.owner_name || "-") + " | " + s.email + "</span>" +
                "</td>" +
                "<td>" +
                    "<strong>" + Number(s.store_revenue || 0).toLocaleString() + " تومان</strong>" +
                    "<span class='sub-info'>" + (s.paid_orders_count || 0) + " سفارش موفق</span>" +
                "</td>" +
                "<td>" +
                    "<select id='active_" + s.id + "'>" +
                        "<option value='true' " + (s.is_active ? "selected" : "") + ">فعال</option>" +
                        "<option value='false' " + (!s.is_active ? "selected" : "") + ">غیرفعال</option>" +
                    "</select>" +
                "</td>" +
                "<td>" +
                    "<select id='plan_" + s.id + "'>" +
                        "<option value='free' " + (s.plan_type === "free" ? "selected" : "") + ">رایگان (Free)</option>" +
                        "<option value='pro' " + (s.plan_type === "pro" ? "selected" : "") + ">حرفه‌ای (Pro)</option>" +
                        "<option value='enterprise' " + (s.plan_type === "enterprise" ? "selected" : "") + ">سازمانی (Enterprise)</option>" +
                    "</select>" +
                "</td>" +
                "<td>" +
                    "<input type='number' id='limit_" + s.id + "' value='" + (s.max_orders_limit || 100) + "' style='width:95px;'>" +
                "</td>" +
                "<td>" +
                    "<button class='btn btn-green' style='padding:7px 12px;font-size:12px;' onclick='saveStorePlan(" + s.id + ")'>اعمال</button>" +
                "</td>";
            tbody.appendChild(tr);
        });
    }

    async function saveStorePlan(storeId) {
        const payload = {
            is_active: document.getElementById("active_" + storeId).value === "true",
            plan_type: document.getElementById("plan_" + storeId).value,
            max_orders_limit: parseInt(document.getElementById("limit_" + storeId).value || "100", 10)
        };
        const res = await fetch("/api/superadmin/stores/" + storeId, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (!res.ok) {
            alert(data.detail || "خطا در به‌روزرسانی فروشگاه");
            return;
        }
        alert("وضعیت و پلن فروشگاه #" + storeId + " ذخیره شد.");
        loadSuperOverview();
    }

    loadSuperOverview();
</script>
</body>
</html>
"""