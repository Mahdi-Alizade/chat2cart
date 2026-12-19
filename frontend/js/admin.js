let dashboardData = null;
let currentAnalytics = null;
let chartDays = 14;
let chartMetric = "revenue";
let chartMode = "bar";

function esc(val) {
    if (val === null || val === undefined) return "";
    return String(val)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function fmtNum(n) {
    return Number(n || 0).toLocaleString("en-US");
}

function fmtShortAxis(val, metric) {
    const n = Number(val || 0);
    if (metric === "orders_count") return String(Math.round(n));
    if (n >= 1000000) return (n / 1000000).toFixed(n % 1000000 === 0 ? 0 : 1) + "M";
    if (n >= 1000) return Math.round(n / 1000) + "K";
    return String(Math.round(n));
}

function switchAuthTab(mode) {
    document.getElementById("authError").innerText = "";
    const isLogin = mode === "login";
    document.getElementById("loginTabBtn").classList.toggle("active", isLogin);
    document.getElementById("registerTabBtn").classList.toggle("active", !isLogin);
    document.getElementById("loginFormBox").classList.toggle("hidden", !isLogin);
    document.getElementById("registerFormBox").classList.toggle("hidden", isLogin);
}

async function submitLogin() {
    const email = document.getElementById("loginEmail").value.trim();
    const password = document.getElementById("loginPassword").value;
    document.getElementById("authError").innerText = "";

    const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password })
    });
    const data = await res.json();
    if (!res.ok) {
        document.getElementById("authError").innerText = data.detail || "ورود ناموفق بود.";
        return;
    }
    await loadDashboard();
}

async function submitRegister() {
    const payload = {
        store_name: document.getElementById("regStoreName").value.trim(),
        slug: document.getElementById("regSlug").value.trim(),
        owner_name: document.getElementById("regOwnerName").value.trim(),
        email: document.getElementById("regEmail").value.trim(),
        password: document.getElementById("regPassword").value
    };
    document.getElementById("authError").innerText = "";

    const res = await fetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (!res.ok) {
        document.getElementById("authError").innerText = data.detail || "ثبت‌نام ناموفق بود.";
        return;
    }
    await loadDashboard();
}

async function logoutSeller() {
    await fetch("/api/auth/logout", { method: "POST" });
    dashboardData = null;
    currentAnalytics = null;
    document.getElementById("dashboardSection").classList.add("hidden");
    document.getElementById("topbarActions").classList.add("hidden");
    document.getElementById("authSection").classList.remove("hidden");
}

function switchTab(tabId, btnEl) {
    const allIds = ["analytics", "orders", "products", "discounts", "reviews", "chats", "settings"];
    allIds.forEach(function (id) {
        document.getElementById("tab_" + id).classList.toggle("hidden", id !== tabId);
    });
    document.querySelectorAll(".nav-tab").forEach(function (el) {
        el.classList.remove("active");
    });
    if (btnEl) btnEl.classList.add("active");
}

async function loadDashboard() {
    const res = await fetch("/api/admin/summary");
    if (!res.ok) {
        document.getElementById("authSection").classList.remove("hidden");
        document.getElementById("dashboardSection").classList.add("hidden");
        document.getElementById("topbarActions").classList.add("hidden");
        return;
    }
    dashboardData = await res.json();
    const st = dashboardData.store;
    const stats = dashboardData.stats;

    document.getElementById("authSection").classList.add("hidden");
    document.getElementById("dashboardSection").classList.remove("hidden");
    document.getElementById("topbarActions").classList.remove("hidden");

    document.getElementById("topbarStoreTitle").innerText = "مدیریت فروشگاه: " + st.store_name;
    document.getElementById("storefrontLink").href = "/store/" + encodeURIComponent(st.slug);

    // Badges
    const unshippedBadge = document.getElementById("unshippedBadge");
    if (stats.unshipped_paid_count > 0) {
        unshippedBadge.innerText = stats.unshipped_paid_count;
        unshippedBadge.classList.remove("hidden");
    } else {
        unshippedBadge.classList.add("hidden");
    }

    const lowStockBadge = document.getElementById("lowStockBadge");
    if (stats.low_stock_count > 0) {
        lowStockBadge.innerText = stats.low_stock_count;
        lowStockBadge.classList.remove("hidden");
    } else {
        lowStockBadge.classList.add("hidden");
    }

    const pendingReviewsBadge = document.getElementById("pendingReviewsBadge");
    if (stats.pending_reviews_count > 0) {
        pendingReviewsBadge.innerText = stats.pending_reviews_count;
        pendingReviewsBadge.classList.remove("hidden");
    } else {
        pendingReviewsBadge.classList.add("hidden");
    }

    // All-time order KPIs
    document.getElementById("allTimeRevenue").innerText = fmtNum(stats.total_revenue) + " تومان";
    document.getElementById("allTimePaidCount").innerText = stats.paid_orders_count + " سفارش";
    document.getElementById("allTimeUnshipped").innerText = stats.unshipped_paid_count + " سفارش";
    document.getElementById("allTimePending").innerText = stats.pending_orders_count + " سفارش";

    // Settings form populate
    document.getElementById("setStoreName").value = st.store_name || "";
    document.getElementById("setShippingFee").value = st.shipping_fee || 0;
    document.getElementById("setFreeThreshold").value = st.free_shipping_threshold || 0;
    document.getElementById("setAbandonedMins").value = st.abandoned_cart_minutes || 30;
    document.getElementById("setTgToken").value = st.telegram_bot_token || "";
    document.getElementById("setOwnerChatId").value = st.owner_telegram_chat_id || "";
    document.getElementById("setMerchantId").value = st.zarinpal_merchant_id || "";
    document.getElementById("setSandbox").value = st.zarinpal_sandbox ? "true" : "false";
    document.getElementById("setWelcomeMsg").value = st.welcome_message || "";

    renderOrdersTable();
    renderProductsTable();
    renderDiscountsTable();
    renderReviewsTable();
    renderChatThreads();

    if (chartDays === 14 && dashboardData.analytics) {
        currentAnalytics = dashboardData.analytics;
        renderAnalytics();
    } else {
        await loadAnalytics(chartDays);
    }
}

/* ================= ANALYTICS ================= */

async function loadAnalytics(days) {
    chartDays = days;
    document.querySelectorAll("[data-days]").forEach(function (btn) {
        btn.classList.toggle("active", parseInt(btn.getAttribute("data-days"), 10) === days);
    });
    const res = await fetch("/api/admin/analytics?days=" + encodeURIComponent(days));
    if (!res.ok) return;
    currentAnalytics = await res.json();
    renderAnalytics();
}

function setChartMetric(metric) {
    chartMetric = metric;
    document.getElementById("metricRevenueBtn").classList.toggle("active", metric === "revenue");
    document.getElementById("metricOrdersBtn").classList.toggle("active", metric === "orders_count");
    renderDailyChart();
}

function setChartMode(mode) {
    chartMode = mode;
    document.getElementById("modeBarBtn").classList.toggle("active", mode === "bar");
    document.getElementById("modeLineBtn").classList.toggle("active", mode === "line");
    renderDailyChart();
}

function renderTrendText(elId, pct, prevLabel) {
    const el = document.getElementById(elId);
    el.classList.remove("trend-up", "trend-down", "trend-flat");
    if (pct > 0) {
        el.classList.add("trend-up");
        el.innerText = "▲ +" + pct + "% نسبت به " + prevLabel;
    } else if (pct < 0) {
        el.classList.add("trend-down");
        el.innerText = "▼ " + pct + "% نسبت به " + prevLabel;
    } else {
        el.classList.add("trend-flat");
        el.innerText = "ثابت نسبت به " + prevLabel;
    }
}

function renderAnalytics() {
    if (!currentAnalytics) return;
    const s = currentAnalytics.summary;

    document.getElementById("analyticsDateRange").innerText =
        "بازه " + currentAnalytics.days + " روزه: از " + currentAnalytics.start_date_jalali + " تا " + currentAnalytics.end_date_jalali;

    document.getElementById("anRevenue").innerText = fmtNum(s.total_revenue) + " تومان";
    renderTrendText("anRevenueTrend", s.growth_percent, "دوره قبل (" + fmtNum(s.prev_revenue) + " ت)");

    document.getElementById("anPaidOrders").innerText = s.paid_orders_count + " سفارش";
    renderTrendText("anOrdersTrend", s.orders_growth_percent, "دوره قبل (" + s.prev_orders_count + " سفارش)");

    document.getElementById("anAov").innerText = fmtNum(s.average_order_value) + " تومان";
    document.getElementById("anUnitsSold").innerText = "کل اقلام فروخته‌شده: " + fmtNum(s.total_units_sold) + " عدد";

    document.getElementById("anConversion").innerText = s.conversion_rate + "%";
    document.getElementById("anPendingCount").innerText =
        "در انتظار پرداخت: " + s.pending_orders_count + " از " + s.total_orders_in_period + " سفارش";

    if (s.best_day) {
        document.getElementById("anBestDayDate").innerText = s.best_day.jalali_date;
        document.getElementById("anBestDayRev").innerText =
            fmtNum(s.best_day.revenue) + " تومان (" + s.best_day.orders_count + " سفارش)";
    } else {
        document.getElementById("anBestDayDate").innerText = "-";
        document.getElementById("anBestDayRev").innerText = "هنوز فروش موفقی در این بازه ثبت نشده";
    }

    document.getElementById("anShippingNote").innerText = "جمع هزینه ارسال دریافتی: " + fmtNum(s.shipping_total) + " تومان";
    document.getElementById("anDiscountNote").innerText = "جمع تخفیف اعمال‌شده: " + fmtNum(s.discount_total) + " تومان";

    // Channel breakdown
    const ch = currentAnalytics.channel_breakdown;
    document.getElementById("chTgStats").innerText = fmtNum(ch.telegram.revenue) + " تومان (" + ch.telegram.share_percent + "%)";
    document.getElementById("chTgBar").style.width = ch.telegram.share_percent + "%";
    document.getElementById("chTgOrders").innerText = ch.telegram.orders_count + " سفارش موفق";

    document.getElementById("chWebStats").innerText = fmtNum(ch.web.revenue) + " تومان (" + ch.web.share_percent + "%)";
    document.getElementById("chWebBar").style.width = ch.web.share_percent + "%";
    document.getElementById("chWebOrders").innerText = ch.web.orders_count + " سفارش موفق";

    // Fulfillment breakdown
    const fb = currentAnalytics.fulfillment_breakdown;
    document.getElementById("fulfPreparing").innerText = fb.preparing || 0;
    document.getElementById("fulfShipped").innerText = fb.shipped || 0;
    document.getElementById("fulfDelivered").innerText = fb.delivered || 0;

    renderDailyChart();
    renderTopProducts();
}

function renderDailyChart() {
    const wrap = document.getElementById("dailyChartWrap");
    if (!currentAnalytics || !currentAnalytics.daily_series || currentAnalytics.daily_series.length === 0) {
        wrap.innerHTML = "<div class='chart-empty'>داده‌ای برای نمایش نمودار موجود نیست.</div>";
        return;
    }

    const series = currentAnalytics.daily_series;
    const maxRaw = Math.max.apply(null, series.map(function (d) { return Number(d[chartMetric] || 0); }));

    if (maxRaw <= 0) {
        wrap.innerHTML = "<div class='chart-empty'>در این بازه زمانی هنوز سفارش پرداخت‌شده‌ای ثبت نشده است.<br>به محض ثبت پرداخت موفق، روند فروش روزانه در این نمودار نمایش داده می‌شود.</div>";
        return;
    }

    const svgHeight = 255;
    const padLeft = 58;
    const padRight = 18;
    const padTop = 20;
    const padBottom = 38;
    const innerH = svgHeight - padTop - padBottom;

    const minSvgW = 700;
    const slotWidth = series.length > 30 ? 22 : Math.max(26, Math.floor((minSvgW - padLeft - padRight) / series.length));
    const svgWidth = Math.max(minSvgW, padLeft + padRight + series.length * slotWidth);
    const innerW = svgWidth - padLeft - padRight;

    const maxVal = chartMetric === "orders_count"
        ? Math.max(4, Math.ceil(maxRaw / 2) * 2)
        : Math.ceil(maxRaw * 1.15);

    const ticks = 4;
    let svgParts = [];
    svgParts.push("<svg id='salesSvg' width='" + svgWidth + "' height='" + svgHeight + "' viewBox='0 0 " + svgWidth + " " + svgHeight + "' style='display:block;min-width:100%;'>");

    svgParts.push("<defs><linearGradient id='barGrad' x1='0' y1='0' x2='0' y2='1'><stop offset='0%' stop-color='#2563eb'/><stop offset='100%' stop-color='#10b981'/></linearGradient>");
    svgParts.push("<linearGradient id='areaGrad' x1='0' y1='0' x2='0' y2='1'><stop offset='0%' stop-color='rgba(37,99,235,0.28)'/><stop offset='100%' stop-color='rgba(37,99,235,0.02)'/></linearGradient></defs>");

    // Gridlines & Y labels
    for (let t = 0; t <= ticks; t++) {
        const ratio = t / ticks;
        const y = padTop + innerH - ratio * innerH;
        const tickVal = maxVal * ratio;
        svgParts.push("<line x1='" + padLeft + "' y1='" + y + "' x2='" + (svgWidth - padRight) + "' y2='" + y + "' stroke='#e2e8f0' stroke-width='1' stroke-dasharray='" + (t === 0 ? "0" : "4,3") + "'/>");
        svgParts.push("<text x='" + (padLeft - 8) + "' y='" + (y + 4) + "' text-anchor='end' fill='#64748b' font-size='10.5'>" + fmtShortAxis(tickVal, chartMetric) + "</text>");
    }

    const stepX = innerW / series.length;
    const labelEvery = series.length <= 15 ? 1 : (series.length <= 32 ? 3 : 7);

    if (chartMode === "bar") {
        const barW = Math.max(6, Math.min(28, stepX * 0.62));
        series.forEach(function (d, idx) {
            const val = Number(d[chartMetric] || 0);
            const h = val > 0 ? Math.max(3, (val / maxVal) * innerH) : 0;
            const cx = padLeft + idx * stepX + stepX / 2;
            const x = cx - barW / 2;
            const y = padTop + innerH - h;

            if (h > 0) {
                svgParts.push("<rect x='" + x + "' y='" + y + "' width='" + barW + "' height='" + h + "' rx='4' fill='url(#barGrad)' opacity='0.92'/>");
            }
            svgParts.push("<rect class='chart-hit' data-idx='" + idx + "' x='" + (padLeft + idx * stepX) + "' y='" + padTop + "' width='" + stepX + "' height='" + innerH + "' fill='transparent' style='cursor:pointer;'/>");

            if (idx % labelEvery === 0 || idx === series.length - 1) {
                svgParts.push("<text x='" + cx + "' y='" + (svgHeight - 14) + "' text-anchor='middle' fill='#475569' font-size='10'>" + esc(d.short_label) + "</text>");
            }
        });
    } else {
        let linePts = [];
        series.forEach(function (d, idx) {
            const val = Number(d[chartMetric] || 0);
            const cx = padLeft + idx * stepX + stepX / 2;
            const cy = padTop + innerH - (val / maxVal) * innerH;
            linePts.push({ x: cx, y: cy, d: d, idx: idx });
        });

        const polyStr = linePts.map(function (p) { return p.x + "," + p.y; }).join(" ");
        const areaStr =
            linePts[0].x + "," + (padTop + innerH) + " " +
            polyStr + " " +
            linePts[linePts.length - 1].x + "," + (padTop + innerH);

        svgParts.push("<polygon points='" + areaStr + "' fill='url(#areaGrad)'/>");
        svgParts.push("<polyline points='" + polyStr + "' fill='none' stroke='#2563eb' stroke-width='2.5' stroke-linejoin='round' stroke-linecap='round'/>");

        linePts.forEach(function (p) {
            const val = Number(p.d[chartMetric] || 0);
            const r = val > 0 ? 4 : 2.3;
            const fill = val > 0 ? "#10b981" : "#94a3b8";
            svgParts.push("<circle cx='" + p.x + "' cy='" + p.y + "' r='" + r + "' fill='" + fill + "' stroke='#ffffff' stroke-width='1.5'/>");
            svgParts.push("<rect class='chart-hit' data-idx='" + p.idx + "' x='" + (padLeft + p.idx * stepX) + "' y='" + padTop + "' width='" + stepX + "' height='" + innerH + "' fill='transparent' style='cursor:pointer;'/>");

            if (p.idx % labelEvery === 0 || p.idx === series.length - 1) {
                svgParts.push("<text x='" + p.x + "' y='" + (svgHeight - 14) + "' text-anchor='middle' fill='#475569' font-size='10'>" + esc(p.d.short_label) + "</text>");
            }
        });
    }

    svgParts.push("</svg>");
    wrap.innerHTML = svgParts.join("");

    // Wire hover tooltip
    const stage = document.getElementById("chartStage");
    const tooltip = document.getElementById("chartTooltip");
    wrap.querySelectorAll(".chart-hit").forEach(function (hit) {
        hit.addEventListener("mouseenter", function (ev) {
            const idx = parseInt(hit.getAttribute("data-idx"), 10);
            const item = series[idx];
            hit.setAttribute("fill", "rgba(37,99,235,0.08)");
            tooltip.innerHTML =
                "<strong>تاریخ: " + esc(item.jalali_date) + "</strong><br>" +
                "فروش: <strong>" + fmtNum(item.revenue) + " تومان</strong><br>" +
                "سفارش موفق: <strong>" + item.orders_count + "</strong><br>" +
                "تعداد کالا: <strong>" + item.units_sold + " عدد</strong>" +
                (item.pending_count > 0 ? "<br><span style='color:#fde68a;'>پرداخت‌نشده: " + item.pending_count + "</span>" : "");
            tooltip.style.display = "block";
            positionTooltip(ev, stage, tooltip);
        });
        hit.addEventListener("mousemove", function (ev) {
            positionTooltip(ev, stage, tooltip);
        });
        hit.addEventListener("mouseleave", function () {
            hit.setAttribute("fill", "transparent");
            tooltip.style.display = "none";
        });
    });
}

function positionTooltip(ev, stage, tooltip) {
    const rect = stage.getBoundingClientRect();
    let left = ev.clientX - rect.left + stage.scrollLeft + 12;
    let top = ev.clientY - rect.top - 10;
    const maxLeft = stage.scrollWidth - 175;
    if (left > maxLeft) left = Math.max(8, left - 185);
    if (top < 6) top = 6;
    tooltip.style.left = left + "px";
    tooltip.style.top = top + "px";
}

function renderTopProducts() {
    const barsBox = document.getElementById("topProductsBars");
    const tbody = document.getElementById("topProductsTableBody");
    const list = (currentAnalytics && currentAnalytics.top_products) ? currentAnalytics.top_products : [];

    barsBox.innerHTML = "";
    tbody.innerHTML = "";

    if (list.length === 0) {
        tbody.innerHTML = "<tr><td colspan='7' style='text-align:center;color:#64748b;padding:24px;'>در این بازه زمانی هنوز کالایی به فروش نرسیده است.</td></tr>";
        return;
    }

    list.slice(0, 5).forEach(function (p, idx) {
        const div = document.createElement("div");
        div.className = "progress-item";
        div.innerHTML =
            "<div class='progress-label-row'>" +
                "<span><strong>" + (idx + 1) + ". " + esc(p.product_name) + "</strong> (" + p.units_sold + " عدد)</span>" +
                "<span><strong>" + fmtNum(p.revenue) + " تومان</strong> — " + p.share_percent + "%</span>" +
            "</div>" +
            "<div class='progress-track'><div class='progress-fill' style='width:" + Math.max(2, p.share_percent) + "%;'></div></div>";
        barsBox.appendChild(div);
    });

    list.forEach(function (p, idx) {
        const rank = idx + 1;
        const rankCls = rank <= 3 ? ("rank-" + rank) : "";
        let stockBadge = "";
        if (p.is_deleted) {
            stockBadge = "<span class='badge badge-slate'>حذف‌شده</span>";
        } else if (p.current_stock <= 0) {
            stockBadge = "<span class='badge badge-red'>ناموجود (0)</span>";
        } else if (p.current_stock <= 5) {
            stockBadge = "<span class='badge badge-amber'>رو به اتمام (" + p.current_stock + ")</span>";
        } else {
            stockBadge = "<span class='badge badge-green'>" + p.current_stock + " عدد</span>";
        }

        const tr = document.createElement("tr");
        tr.innerHTML =
            "<td><span class='rank-circle " + rankCls + "'>" + rank + "</span></td>" +
            "<td><strong>" + esc(p.product_name) + "</strong></td>" +
            "<td>" + p.units_sold + " عدد</td>" +
            "<td>" + p.order_count + " سفارش</td>" +
            "<td><strong>" + fmtNum(p.revenue) + " تومان</strong></td>" +
            "<td>" + p.share_percent + "%</td>" +
            "<td>" + stockBadge + "</td>";
        tbody.appendChild(tr);
    });
}

function downloadCsv(filename, headers, rows) {
    const lines = [headers.join(",")];
    rows.forEach(function (r) {
        const escaped = r.map(function (cell) {
            const s = String(cell === null || cell === undefined ? "" : cell).replace(/"/g, '""');
            return '"' + s + '"';
        });
        lines.push(escaped.join(","));
    });
    const csvContent = "\uFEFF" + lines.join("\n");
    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = filename;
    link.click();
}

function exportDailyCsv() {
    if (!currentAnalytics) return;
    const rows = currentAnalytics.daily_series.map(function (d) {
        return [d.jalali_date, d.date, d.revenue, d.orders_count, d.units_sold, d.pending_count];
    });
    downloadCsv(
        "daily_sales_" + currentAnalytics.days + "d.csv",
        ["تاریخ شمسی", "تاریخ میلادی", "فروش نهایی (تومان)", "سفارش موفق", "تعداد کالا", "سفارش پرداخت نشده"],
        rows
    );
}

function exportTopProductsCsv() {
    if (!currentAnalytics) return;
    const rows = currentAnalytics.top_products.map(function (p, idx) {
        return [idx + 1, p.product_name, p.units_sold, p.order_count, p.revenue, p.share_percent + "%", p.current_stock];
    });
    downloadCsv(
        "top_products_" + currentAnalytics.days + "d.csv",
        ["رتبه", "نام کالا", "تعداد فروش", "تعداد سفارش", "فروش کالا (تومان)", "سهم فروش", "موجودی فعلی"],
        rows
    );
}

/* ================= ORDERS ================= */

function renderOrdersTable() {
    const tbody = document.getElementById("ordersTableBody");
    tbody.innerHTML = "";
    const filterVal = document.getElementById("orderStatusFilter").value;
    const allOrders = (dashboardData && dashboardData.orders) ? dashboardData.orders : [];

    const orders = allOrders.filter(function (o) {
        if (filterVal === "paid") return o.status === "paid";
        if (filterVal === "pending") return o.status !== "paid";
        if (filterVal === "preparing") return o.status === "paid" && o.fulfillment_status === "preparing";
        return true;
    });

    if (orders.length === 0) {
        tbody.innerHTML = "<tr><td colspan='6' style='text-align:center;color:#64748b;padding:24px;'>سفارشی با این فیلتر یافت نشد.</td></tr>";
        return;
    }

    orders.forEach(function (o) {
        const channel = String(o.customer_id || "").startsWith("tg_") ? "تلگرام" : "وب‌سایت";
        const itemsText = o.items_summary || ("کالا #" + o.product_id + " (" + o.quantity + ")");
        const payBadge = o.status === "paid"
            ? "<span class='badge badge-green'>پرداخت موفق</span><span class='sub-info'>پیگیری: " + esc(o.ref_id || "-") + "</span>"
            : "<span class='badge badge-amber'>در انتظار پرداخت</span>";

        let fulfCell = "<span class='badge badge-slate'>پس از پرداخت فعال می‌شود</span>";
        if (o.status === "paid") {
            fulfCell =
                "<div style='display:flex;flex-direction:column;gap:5px;min-width:190px;'>" +
                    "<select id='fulf_status_" + o.id + "'>" +
                        "<option value='preparing' " + (o.fulfillment_status === "preparing" ? "selected" : "") + ">در حال آماده‌سازی</option>" +
                        "<option value='shipped' " + (o.fulfillment_status === "shipped" ? "selected" : "") + ">ارسال‌شده با پست</option>" +
                        "<option value='delivered' " + (o.fulfillment_status === "delivered" ? "selected" : "") + ">تحویل داده شده</option>" +
                    "</select>" +
                    "<input type='text' id='track_code_" + o.id + "' value='" + esc(o.tracking_code || "") + "' placeholder='کد رهگیری ۲۴ رقمی پست'>" +
                    "<button class='btn btn-sm' onclick='saveOrderFulfillment(" + o.id + ")'>ثبت وضعیت ارسال</button>" +
                "</div>";
        }

        const tr = document.createElement("tr");
        tr.innerHTML =
            "<td><strong>#" + o.id + "</strong><span class='sub-info'>" + channel + "</span></td>" +
            "<td>" + esc(itemsText) + "</td>" +
            "<td><strong>" + esc(o.recipient_name || "-") + "</strong>" +
                "<span class='sub-info'>" + esc(o.phone_number || "-") + "</span>" +
                "<span class='sub-info'>" + esc(o.province || "") + " - " + esc(o.city || "") + " | " + esc(o.shipping_address || "") + "</span>" +
                "<span class='sub-info'>کدپستی: " + esc(o.postal_code || "-") + "</span>" +
            "</td>" +
            "<td><strong>" + fmtNum(o.total_amount) + " تومان</strong>" +
                (o.discount_amount > 0 ? "<span class='sub-info'>تخفیف: " + fmtNum(o.discount_amount) + " (" + esc(o.discount_code) + ")</span>" : "") +
                (o.shipping_cost > 0 ? "<span class='sub-info'>ارسال: " + fmtNum(o.shipping_cost) + "</span>" : "") +
            "</td>" +
            "<td>" + payBadge + "</td>" +
            "<td>" + fulfCell + "</td>";
        tbody.appendChild(tr);
    });
}

async function saveOrderFulfillment(orderId) {
    const status = document.getElementById("fulf_status_" + orderId).value;
    const tracking = document.getElementById("track_code_" + orderId).value.trim();
    const res = await fetch("/api/admin/orders/" + orderId + "/fulfillment", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ fulfillment_status: status, tracking_code: tracking })
    });
    const data = await res.json();
    if (!res.ok) {
        alert(data.detail || "خطا در ثبت وضعیت ارسال");
        return;
    }
    alert("وضعیت ارسال سفارش #" + orderId + " با موفقیت ذخیره شد.");
    await loadDashboard();
}

async function runAbandonedReminders() {
    const res = await fetch("/api/admin/run-abandoned-reminders", { method: "POST" });
    const data = await res.json();
    if (!res.ok) {
        alert(data.detail || "خطا در اجرای یادآوری‌ها");
        return;
    }
    alert("تعداد " + (data.sent_count || 0) + " پیام یادآوری سبد خرید رهاشده ارسال شد.");
}

/* ================= PRODUCTS ================= */

async function uploadProductImage() {
    const fileInput = document.getElementById("prodImageFile");
    const statusEl = document.getElementById("prodImageStatus");
    if (!fileInput.files || fileInput.files.length === 0) return;

    statusEl.innerText = "در حال آپلود تصویر...";
    const formData = new FormData();
    formData.append("file", fileInput.files[0]);

    const res = await fetch("/api/admin/products/upload-image", {
        method: "POST",
        body: formData
    });
    const data = await res.json();
    if (!res.ok) {
        statusEl.innerText = data.detail || "خطا در آپلود";
        return;
    }
    document.getElementById("prodImageUrl").value = data.image_url;
    statusEl.innerText = "تصویر با موفقیت آپلود شد.";
}

async function submitNewProduct() {
    const payload = {
        name: document.getElementById("prodName").value.trim(),
        price: parseInt(document.getElementById("prodPrice").value || "0", 10),
        stock: parseInt(document.getElementById("prodStock").value || "0", 10),
        colors: document.getElementById("prodColors").value.trim(),
        sizes: document.getElementById("prodSizes").value.trim(),
        description: document.getElementById("prodDesc").value.trim(),
        image_url: document.getElementById("prodImageUrl").value.trim()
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
    document.getElementById("prodImageUrl").value = "";
    document.getElementById("prodImageStatus").innerText = "";
    await loadDashboard();
}

function renderProductsTable() {
    const tbody = document.getElementById("productsTableBody");
    tbody.innerHTML = "";
    const products = (dashboardData && dashboardData.products) ? dashboardData.products : [];

    if (products.length === 0) {
        tbody.innerHTML = "<tr><td colspan='5' style='text-align:center;color:#64748b;padding:24px;'>هنوز محصولی اضافه نشده است.</td></tr>";
        return;
    }

    products.forEach(function (p) {
        const imgHtml = p.image_url
            ? "<img class='prod-thumb' src='" + esc(p.image_url) + "' alt=''>"
            : "<span class='badge badge-slate'>بدون عکس</span>";

        const tr = document.createElement("tr");
        tr.innerHTML =
            "<td>" + imgHtml + "</td>" +
            "<td><strong>" + esc(p.name) + "</strong>" +
                (p.colors ? "<span class='sub-info'>رنگ: " + esc(p.colors) + "</span>" : "") +
                (p.sizes ? "<span class='sub-info'>سایز: " + esc(p.sizes) + "</span>" : "") +
                (p.review_count > 0
                    ? "<span class='rating-pill'>★ " + p.avg_rating + " (" + p.review_count + " نظر)</span>"
                    : "") +
            "</td>" +
            "<td><strong>" + fmtNum(p.price) + "</strong></td>" +
            "<td>" +
                "<div style='display:flex;gap:6px;align-items:center;'>" +
                    "<input type='number' id='stk_" + p.id + "' value='" + p.stock + "' style='width:74px;'>" +
                    "<button class='btn btn-sm' onclick='saveProductStock(" + p.id + ")'>ذخیره</button>" +
                "</div>" +
            "</td>" +
            "<td><button class='btn btn-red btn-sm' onclick='deleteProductRow(" + p.id + ")'>حذف</button></td>";
        tbody.appendChild(tr);
    });
}

async function saveProductStock(productId) {
    const stock = parseInt(document.getElementById("stk_" + productId).value || "0", 10);
    const res = await fetch("/api/admin/products/" + productId + "/stock", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ stock })
    });
    if (!res.ok) {
        alert("خطا در به‌روزرسانی موجودی");
        return;
    }
    await loadDashboard();
}

async function deleteProductRow(productId) {
    if (!confirm("این محصول حذف شود؟")) return;
    await fetch("/api/admin/products/" + productId, { method: "DELETE" });
    await loadDashboard();
}

/* ================= DISCOUNTS ================= */

async function submitNewDiscount() {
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
        alert(data.detail || "خطا در ثبت کد تخفیف");
        return;
    }
    document.getElementById("discCode").value = "";
    document.getElementById("discValue").value = "";
    await loadDashboard();
}

function renderDiscountsTable() {
    const tbody = document.getElementById("discountsTableBody");
    tbody.innerHTML = "";
    const list = (dashboardData && dashboardData.discounts) ? dashboardData.discounts : [];
    if (list.length === 0) {
        tbody.innerHTML = "<tr><td colspan='5' style='text-align:center;color:#64748b;padding:24px;'>کد تخفیفی ثبت نشده است.</td></tr>";
        return;
    }
    list.forEach(function (d) {
        const valLabel = d.discount_type === "percent" ? (d.discount_value + "%") : (fmtNum(d.discount_value) + " تومان");
        const useLabel = d.max_uses > 0 ? (d.used_count + " / " + d.max_uses) : (d.used_count + " / نامحدود");
        const statusBadge = d.is_active
            ? "<span class='badge badge-green'>فعال</span>"
            : "<span class='badge badge-red'>غیرفعال</span>";

        const tr = document.createElement("tr");
        tr.innerHTML =
            "<td><strong>" + esc(d.code) + "</strong></td>" +
            "<td>" + valLabel + "</td>" +
            "<td>" + useLabel + "</td>" +
            "<td>" + statusBadge + "</td>" +
            "<td style='display:flex;gap:6px;'>" +
                "<button class='btn btn-outline btn-sm' onclick='toggleDiscountRow(" + d.id + ")'>تغییر وضعیت</button>" +
                "<button class='btn btn-red btn-sm' onclick='deleteDiscountRow(" + d.id + ")'>حذف</button>" +
            "</td>";
        tbody.appendChild(tr);
    });
}

async function toggleDiscountRow(codeId) {
    await fetch("/api/admin/discounts/" + codeId + "/toggle", { method: "PATCH" });
    await loadDashboard();
}

async function deleteDiscountRow(codeId) {
    await fetch("/api/admin/discounts/" + codeId, { method: "DELETE" });
    await loadDashboard();
}

/* ================= REVIEWS ================= */

function renderStarsText(rating) {
    const r = Math.max(0, Math.min(5, parseInt(rating || 0, 10)));
    return "<span class='star-inline'>" + "★".repeat(r) + "</span>" +
           "<span class='star-inline star-muted'>" + "★".repeat(5 - r) + "</span>";
}

function renderReviewsTable() {
    const tbody = document.getElementById("reviewsTableBody");
    if (!tbody) return;
    tbody.innerHTML = "";

    const allReviews = (dashboardData && dashboardData.reviews) ? dashboardData.reviews : [];
    const approved = allReviews.filter(function (r) { return r.status === "approved"; });
    const pending = allReviews.filter(function (r) { return r.status === "pending"; });
    const avgScore = approved.length > 0
        ? (approved.reduce(function (acc, r) { return acc + Number(r.rating || 0); }, 0) / approved.length).toFixed(1)
        : "0";

    document.getElementById("revTotalCount").innerText = allReviews.length;
    document.getElementById("revPendingCount").innerText = pending.length;
    document.getElementById("revApprovedCount").innerText = approved.length;
    document.getElementById("revAvgRating").innerText = avgScore + " / 5";

    const filterVal = document.getElementById("reviewStatusFilter").value;
    const list = allReviews.filter(function (r) {
        return filterVal === "all" || r.status === filterVal;
    });

    if (list.length === 0) {
        tbody.innerHTML = "<tr><td colspan='6' style='text-align:center;color:#64748b;padding:24px;'>نظری در این وضعیت وجود ندارد.</td></tr>";
        return;
    }

    list.forEach(function (r) {
        let statusBadge = "<span class='badge badge-amber'>در انتظار تایید</span>";
        if (r.status === "approved") statusBadge = "<span class='badge badge-green'>تاییدشده</span>";
        if (r.status === "rejected") statusBadge = "<span class='badge badge-red'>ردشده</span>";

        const tr = document.createElement("tr");
        tr.innerHTML =
            "<td><strong>" + esc(r.product_name) + "</strong>" +
                "<span class='sub-info'>سفارش #" + r.order_id + " | " + esc(r.created_at_jalali || "") + "</span>" +
            "</td>" +
            "<td><strong>" + esc(r.customer_name) + "</strong>" +
                "<span class='sub-info' dir='ltr'>" + esc(r.phone_number || "") + "</span>" +
            "</td>" +
            "<td>" + renderStarsText(r.rating) + "<span class='sub-info'>" + r.rating + " از ۵</span></td>" +
            "<td style='min-width:250px;'>" +
                "<div class='review-comment'>" + esc(r.comment || "(بدون متن، فقط امتیاز)") + "</div>" +
                "<textarea class='review-reply-input' id='rev_reply_" + r.id + "' placeholder='پاسخ فروشگاه به این نظر...'>" + esc(r.seller_reply || "") + "</textarea>" +
            "</td>" +
            "<td>" + statusBadge + "</td>" +
            "<td>" +
                "<div class='review-actions'>" +
                    "<button class='btn btn-green btn-sm' onclick=\"moderateReview(" + r.id + ", 'approved')\">تایید</button>" +
                    "<button class='btn btn-outline btn-sm' onclick='saveReviewReply(" + r.id + ")'>ذخیره پاسخ</button>" +
                    "<button class='btn btn-outline btn-sm' onclick=\"moderateReview(" + r.id + ", 'rejected')\">رد</button>" +
                    "<button class='btn btn-red btn-sm' onclick='deleteReviewRow(" + r.id + ")'>حذف</button>" +
                "</div>" +
            "</td>";
        tbody.appendChild(tr);
    });
}

async function moderateReview(reviewId, newStatus) {
    const replyEl = document.getElementById("rev_reply_" + reviewId);
    const replyText = replyEl ? replyEl.value.trim() : "";
    const res = await fetch("/api/admin/reviews/" + reviewId, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: newStatus, seller_reply: replyText })
    });
    const data = await res.json();
    if (!res.ok) {
        alert(data.detail || "خطا در به‌روزرسانی وضعیت نظر");
        return;
    }
    await loadDashboard();
}

async function saveReviewReply(reviewId) {
    const allReviews = (dashboardData && dashboardData.reviews) ? dashboardData.reviews : [];
    const current = allReviews.find(function (r) { return r.id === reviewId; });
    const status = current ? current.status : "approved";
    await moderateReview(reviewId, status);
}

async function deleteReviewRow(reviewId) {
    if (!confirm("این نظر به صورت کامل حذف شود؟")) return;
    const res = await fetch("/api/admin/reviews/" + reviewId, { method: "DELETE" });
    if (!res.ok) {
        alert("خطا در حذف نظر");
        return;
    }
    await loadDashboard();
}

/* ================= CHATS CRM ================= */

function renderChatThreads() {
    const listEl = document.getElementById("chatThreadList");
    listEl.innerHTML = "";
    const threads = (dashboardData && dashboardData.chat_threads) ? dashboardData.chat_threads : [];
    if (threads.length === 0) {
        listEl.innerHTML = "<div style='padding:20px;text-align:center;color:#64748b;font-size:12.5px;'>هنوز گفتگویی ثبت نشده است.</div>";
        return;
    }
    threads.forEach(function (th) {
        const div = document.createElement("div");
        div.className = "thread-item";
        div.innerHTML =
            "<strong>" + esc(th.customer_id) + "</strong> <span class='badge badge-blue'>" + esc(th.channel) + "</span>" +
            "<span class='sub-info'>" + esc((th.last_message || "").slice(0, 65)) + "</span>";
        div.onclick = function () {
            document.querySelectorAll(".thread-item").forEach(function (el) { el.classList.remove("active"); });
            div.classList.add("active");
            openChatThread(th.customer_id);
        };
        listEl.appendChild(div);
    });
}

async function openChatThread(customerId) {
    const view = document.getElementById("chatThreadView");
    view.innerHTML = "<div style='color:#64748b;font-size:12.5px;'>در حال بارگذاری گفتگو...</div>";
    const res = await fetch("/api/admin/chats/" + encodeURIComponent(customerId));
    if (!res.ok) return;
    const data = await res.json();
    view.innerHTML = "";
    (data.messages || []).forEach(function (m) {
        const div = document.createElement("div");
        div.className = "msg-bubble " + (m.role === "user" ? "msg-user" : "msg-assistant");
        div.innerText = m.message_text || "";
        view.appendChild(div);
    });
    view.scrollTop = view.scrollHeight;
}

/* ================= SETTINGS ================= */

async function saveStoreSettings() {
    const payload = {
        store_name: document.getElementById("setStoreName").value.trim(),
        shipping_fee: parseInt(document.getElementById("setShippingFee").value || "0", 10),
        free_shipping_threshold: parseInt(document.getElementById("setFreeThreshold").value || "0", 10),
        abandoned_cart_minutes: parseInt(document.getElementById("setAbandonedMins").value || "30", 10),
        telegram_bot_token: document.getElementById("setTgToken").value.trim(),
        owner_telegram_chat_id: document.getElementById("setOwnerChatId").value.trim(),
        zarinpal_merchant_id: document.getElementById("setMerchantId").value.trim(),
        zarinpal_sandbox: document.getElementById("setSandbox").value === "true",
        welcome_message: document.getElementById("setWelcomeMsg").value.trim()
    };
    const res = await fetch("/api/admin/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (!res.ok) {
        alert(data.detail || "خطا در ذخیره تنظیمات");
        return;
    }
    alert("تنظیمات فروشگاه ذخیره شد.");
    await loadDashboard();
}

async function testTelegramAlert() {
    const res = await fetch("/api/admin/test-telegram-alert", { method: "POST" });
    const data = await res.json();
    if (!res.ok) {
        alert(data.detail || "ارسال پیام تست ناموفق بود.");
        return;
    }
    alert("پیام تست با موفقیت به تلگرام مدیر ارسال شد.");
}

loadDashboard();