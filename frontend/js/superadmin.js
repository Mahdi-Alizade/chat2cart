let cachedStores = [];

function esc(val) {
    if (val === null || val === undefined) return "";
    return String(val)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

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

    document.getElementById("saTotalStores").innerText = (data.total_stores || 0) + " فروشگاه";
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
        const text = (
            (s.store_name || "") + " " +
            (s.slug || "") + " " +
            (s.email || "") + " " +
            (s.owner_name || "")
        ).toLowerCase();
        return text.includes(q);
    });

    if (filtered.length === 0) {
        tbody.innerHTML = "<tr><td colspan='7' class='empty-cell'>فروشگاهی با این جستجو یافت نشد.</td></tr>";
        return;
    }

    filtered.forEach(function (s) {
        const statusBadge = s.is_active
            ? "<span class='badge badge-active'>فعال</span>"
            : "<span class='badge badge-inactive'>مسدود / غیرفعال</span>";

        const slugEncoded = encodeURIComponent(s.slug || "");

        const tr = document.createElement("tr");
        tr.innerHTML =
            "<td>#" + s.id + "</td>" +
            "<td>" +
                "<strong>" + esc(s.store_name) + "</strong> " + statusBadge +
                "<span class='sub-info'>لینک: <a href='/store/" + slugEncoded + "' target='_blank'>/store/" + esc(s.slug) + "</a></span>" +
                "<span class='sub-info'>" + esc(s.owner_name || "-") + " | " + esc(s.email) + "</span>" +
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
                "<input type='number' class='limit-input' id='limit_" + s.id + "' value='" + (s.max_orders_limit || 100) + "'>" +
            "</td>" +
            "<td>" +
                "<button class='btn btn-green btn-sm' onclick='saveStorePlan(" + s.id + ")'>اعمال</button>" +
            "</td>";
        tbody.appendChild(tr);
    });
}

async function saveStorePlan(storeId) {
    const rawLimit = parseInt(document.getElementById("limit_" + storeId).value || "100", 10);
    const payload = {
        is_active: document.getElementById("active_" + storeId).value === "true",
        plan_type: document.getElementById("plan_" + storeId).value,
        max_orders_limit: isNaN(rawLimit) ? 100 : rawLimit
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