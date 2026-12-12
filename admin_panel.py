import config
import database


def check_admin_password(provided_password):
    expected = config.get_live_admin_password()
    if expected == "":
        return False
    if provided_password == expected:
        return True
    return False


def build_dashboard_summary():
    products = database.get_all_products()
    orders = database.get_all_orders()

    total_revenue = 0
    paid_count = 0
    enriched_orders = []

    for ord_item in orders:
        if ord_item["status"] == "paid":
            total_revenue = total_revenue + ord_item["total_amount"]
            paid_count = paid_count + 1

        prod_info = database.get_product_by_id(ord_item["product_id"])
        prod_title = "محصول حذف‌شده"
        if prod_info is not None:
            prod_title = prod_info["name"]

        row_obj = {}
        row_obj["id"] = ord_item["id"]
        row_obj["customer_id"] = ord_item["customer_id"]
        row_obj["product_name"] = prod_title
        row_obj["quantity"] = ord_item["quantity"]
        row_obj["selected_color"] = ord_item["selected_color"]
        row_obj["selected_size"] = ord_item["selected_size"]
        row_obj["total_amount"] = ord_item["total_amount"]
        row_obj["status"] = ord_item["status"]
        row_obj["ref_id"] = ord_item["ref_id"]
        row_obj["recipient_name"] = ord_item["recipient_name"]
        row_obj["phone_number"] = ord_item["phone_number"]
        row_obj["province"] = ord_item["province"]
        row_obj["city"] = ord_item["city"]
        row_obj["shipping_address"] = ord_item["shipping_address"]
        row_obj["postal_code"] = ord_item["postal_code"]
        row_obj["reminder_sent"] = ord_item["reminder_sent"]
        enriched_orders.append(row_obj)

    stats = {}
    stats["total_revenue"] = total_revenue
    stats["paid_orders_count"] = paid_count
    stats["total_orders_count"] = len(orders)
    stats["total_products"] = len(products)

    result = {}
    result["stats"] = stats
    result["products"] = products
    result["orders"] = enriched_orders
    return result


def render_dashboard_html():
    html_page = """
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>پنل مدیریت فروشگاه | Chat2Cart</title>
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
        }
        .login-wrapper {
            display: flex;
            justify-content: center;
            align-items: center;
            height: 100vh;
            padding: 16px;
        }
        .login-card {
            background: #ffffff;
            padding: 32px;
            border-radius: 12px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.08);
            width: 100%;
            max-width: 380px;
            text-align: center;
        }
        .login-card h2 {
            margin-top: 0;
            color: #0f172a;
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
            font-size: 20px;
            margin: 0;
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
            font-size: 17px;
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
        input {
            width: 100%;
            padding: 10px 12px;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            font-family: Tahoma, sans-serif;
            font-size: 13px;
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
    </style>
</head>
<body>

<div id="loginBox" class="login-wrapper">
    <div class="login-card">
        <h2>ورود به پنل فروشنده</h2>
        <p style="font-size: 13px; color: #64748b;">رمز عبور مدیریت (تنظیم‌شده در فایل .env) را وارد کنید</p>
        <input type="password" id="passwordInput" placeholder="رمز عبور مدیر...">
        <button class="btn-primary" style="width: 100%; margin-top: 12px;" onclick="loginAdmin()">ورود به داشبورد</button>
        <div id="loginError" class="error-text"></div>
    </div>
</div>

<div id="dashboardBox" class="container" style="display: none;">
    <div class="topbar">
        <h1>داشبورد مدیریت فروشگاه هوشمند</h1>
        <div style="display: flex; gap: 8px; flex-wrap: wrap;">
            <button class="btn-warning" onclick="triggerAbandonedReminders()">ارسال یادآوری سبدهای رهاشده</button>
            <button class="btn-secondary" onclick="loadDashboardData()">به‌روزرسانی اطلاعات</button>
            <button class="btn-danger" onclick="logoutAdmin()">خروج</button>
        </div>
    </div>

    <div class="stats-grid">
        <div class="stat-box">
            <div class="stat-label">مجموع فروش موفق</div>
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
        <h2>افزودن محصول جدید به کاتالوگ فروشنده</h2>
        <div class="form-grid">
            <input type="text" id="prodName" placeholder="نام محصول (مثلا: کفش کتانی)">
            <input type="number" id="prodPrice" placeholder="قیمت به تومان (مثلا: 1250000)">
            <input type="number" id="prodStock" placeholder="تعداد موجودی (مثلا: 10)">
            <input type="text" id="prodColors" placeholder="رنگ‌های موجود (با کاما: مشکی, سفید)">
            <input type="text" id="prodSizes" placeholder="سایزهای موجود (با کاما: M, L, XL)">
            <input type="text" id="prodDesc" placeholder="توضیحات کوتاه (جنس، مدل...)">
        </div>
        <button class="btn-primary" onclick="createNewProduct()">ثبت محصول در سیستم</button>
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
    function getSavedPassword() {
        return sessionStorage.getItem("c2c_admin_pass") || "";
    }

    async function loginAdmin() {
        const pwdField = document.getElementById("passwordInput");
        const errDiv = document.getElementById("loginError");
        const pwd = pwdField.value.trim();
        errDiv.textContent = "";

        if (pwd === "") {
            errDiv.textContent = "لطفا رمز عبور را وارد کنید.";
            return;
        }

        try {
            const response = await fetch("/admin/login", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ password: pwd })
            });

            if (response.ok) {
                sessionStorage.setItem("c2c_admin_pass", pwd);
                document.getElementById("loginBox").style.display = "none";
                document.getElementById("dashboardBox").style.display = "block";
                loadDashboardData();
            } else {
                errDiv.textContent = "رمز عبور اشتباه است.";
            }
        } catch (err) {
            errDiv.textContent = "خطا در ارتباط با سرور.";
        }
    }

    function logoutAdmin() {
        sessionStorage.removeItem("c2c_admin_pass");
        document.getElementById("dashboardBox").style.display = "none";
        document.getElementById("loginBox").style.display = "flex";
    }

    async function triggerAbandonedReminders() {
        const pwd = getSavedPassword();
        const response = await fetch("/admin/run-reminders", {
            method: "POST",
            headers: { "X-Admin-Password": pwd }
        });

        if (response.ok) {
            const resData = await response.json();
            alert("تعداد پیام یادآوری ارسال‌شده: " + resData.sent_count);
            loadDashboardData();
        }
    }

    async function loadDashboardData() {
        const pwd = getSavedPassword();
        if (pwd === "") {
            logoutAdmin();
            return;
        }

        const response = await fetch("/admin/summary", {
            headers: { "X-Admin-Password": pwd }
        });

        if (response.status === 401) {
            logoutAdmin();
            return;
        }

        const data = await response.json();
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

            const colorText = o.selected_color || "-";
            const sizeText = o.selected_size || "-";
            const recName = o.recipient_name || "-";
            const recPhone = o.phone_number || "-";
            const provText = o.province || "-";
            const cityText = o.city || "-";
            const recAddr = o.shipping_address || "-";
            const recPostal = o.postal_code || "-";

            const tr = document.createElement("tr");
            tr.innerHTML =
                "<td>#" + o.id + "<span class='sub-info'>" + o.customer_id + "</span></td>" +
                "<td><strong>" + o.product_name + "</strong>" +
                    "<span class='sub-info'>تعداد: " + o.quantity + " | رنگ: " + colorText + " | سایز: " + sizeText + "</span>" +
                "</td>" +
                "<td><strong>" + recName + "</strong><span class='sub-info'>" + recPhone + "</span></td>" +
                "<td><strong>استان " + provText + " - شهر " + cityText + "</strong>" +
                    "<span class='sub-info'>" + recAddr + "</span>" +
                    "<span class='sub-info'>کد پستی: " + recPostal + "</span>" +
                "</td>" +
                "<td>" + Number(o.total_amount).toLocaleString() + "</td>" +
                "<td>" + badgeHtml + "</td>" +
                "<td>" + (o.ref_id || "-") + "</td>";
            tbody.appendChild(tr);
        }
    }

    async function createNewProduct() {
        const pwd = getSavedPassword();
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
                "X-Admin-Password": pwd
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
            msgBox.textContent = "محصول جدید با موفقیت ثبت شد.";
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
        const pwd = getSavedPassword();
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
                "X-Admin-Password": pwd
            },
            body: JSON.stringify({ stock: newStock })
        });

        if (response.ok) {
            loadDashboardData();
        }
    }

    async function deleteProduct(productId) {
        const pwd = getSavedPassword();
        const confirmed = confirm("آیا از حذف این محصول مطمئن هستید؟");
        if (!confirmed) {
            return;
        }

        const response = await fetch("/admin/products/" + productId, {
            method: "DELETE",
            headers: { "X-Admin-Password": pwd }
        });

        if (response.ok) {
            loadDashboardData();
        }
    }

    window.addEventListener("DOMContentLoaded", function () {
        if (getSavedPassword() !== "") {
            document.getElementById("loginBox").style.display = "none";
            document.getElementById("dashboardBox").style.display = "block";
            loadDashboardData();
        }
    });
</script>

</body>
</html>
"""
    return html_page