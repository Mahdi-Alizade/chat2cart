import database


def build_dashboard_summary(store_id=1, analytics_days=14):
    store = database.get_store_by_id(store_id)
    if store is None:
        return {}

    products = database.get_all_products(store_id=store_id)
    orders = database.get_all_orders(store_id=store_id)
    discounts = database.get_store_discount_codes(store_id=store_id)
    chat_threads = database.get_store_chat_threads(store_id=store_id)
    analytics = database.get_store_sales_analytics(store_id=store_id, days=analytics_days)

    paid_orders = [o for o in orders if o["status"] == "paid"]
    pending_orders = [o for o in orders if o["status"] != "paid"]
    total_revenue = sum(int(o["total_amount"] or 0) for o in paid_orders)
    low_stock_count = sum(1 for p in products if int(p["stock"] or 0) <= 5)
    unshipped_paid_count = sum(1 for o in paid_orders if o.get("fulfillment_status") == "preparing")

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
            "unshipped_paid_count": unshipped_paid_count
        },
        "products": products,
        "orders": orders,
        "discounts": discounts,
        "chat_threads": chat_threads,
        "analytics": analytics
    }


def get_admin_html():
    return r"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>پنل مدیریت فروشگاه | Chat2Cart</title>
    <style>
        * { box-sizing: border-box; font-family: Tahoma, "Segoe UI", sans-serif; }
        body { margin: 0; background: #f1f5f9; color: #0f172a; }

        .topbar {
            background: linear-gradient(135deg, #0f172a, #1e293b);
            color: #ffffff;
            padding: 15px 26px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
            position: sticky;
            top: 0;
            z-index: 40;
            box-shadow: 0 4px 12px rgba(0,0,0,0.08);
        }
        .topbar h1 { margin: 0; font-size: 17.5px; }
        .top-actions { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
        .top-btn {
            background: rgba(255,255,255,0.12);
            color: #ffffff;
            border: 1px solid rgba(255,255,255,0.2);
            padding: 7px 13px;
            border-radius: 8px;
            text-decoration: none;
            font-size: 12.5px;
            cursor: pointer;
        }
        .top-btn:hover { background: rgba(255,255,255,0.22); }
        .top-btn.danger { background: rgba(239,68,68,0.25); border-color: rgba(239,68,68,0.45); }

        .container { max-width: 1320px; margin: 22px auto; padding: 0 18px 60px; }
        .hidden { display: none !important; }

        /* Auth Box */
        .auth-wrapper {
            max-width: 460px;
            margin: 56px auto;
            background: #ffffff;
            border-radius: 14px;
            padding: 26px;
            box-shadow: 0 12px 28px rgba(0,0,0,0.07);
        }
        .auth-tabs { display: flex; gap: 8px; margin-bottom: 18px; }
        .auth-tab {
            flex: 1;
            padding: 10px;
            border: 1px solid #cbd5e1;
            background: #f8fafc;
            border-radius: 9px;
            cursor: pointer;
            font-weight: bold;
            font-size: 13px;
            color: #475569;
        }
        .auth-tab.active { background: #2563eb; color: #ffffff; border-color: #2563eb; }

        .form-group { display: flex; flex-direction: column; margin-bottom: 12px; }
        .form-group label { font-size: 12px; font-weight: bold; color: #475569; margin-bottom: 5px; }
        input, select, textarea {
            padding: 9px 11px;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            font-size: 13px;
            background: #ffffff;
        }
        textarea { min-height: 75px; resize: vertical; }
        .form-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
            gap: 12px;
        }

        .btn {
            background: #2563eb;
            color: #ffffff;
            border: none;
            padding: 9px 15px;
            border-radius: 8px;
            font-size: 13px;
            font-weight: bold;
            cursor: pointer;
        }
        .btn:hover { background: #1d4ed8; }
        .btn-green { background: #059669; }
        .btn-green:hover { background: #047857; }
        .btn-red { background: #dc2626; }
        .btn-red:hover { background: #b91c1c; }
        .btn-outline {
            background: #ffffff;
            color: #334155;
            border: 1px solid #cbd5e1;
        }
        .btn-outline:hover { background: #f8fafc; }
        .btn-sm { padding: 6px 10px; font-size: 12px; border-radius: 7px; }

        /* Navigation Tabs */
        .nav-tabs {
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
            margin-bottom: 20px;
            background: #ffffff;
            padding: 8px;
            border-radius: 12px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.04);
        }
        .nav-tab {
            padding: 9px 15px;
            border: none;
            background: transparent;
            border-radius: 8px;
            cursor: pointer;
            font-size: 13px;
            font-weight: bold;
            color: #475569;
        }
        .nav-tab.active { background: #0f172a; color: #ffffff; }
        .tab-badge {
            background: #ef4444;
            color: #ffffff;
            border-radius: 999px;
            padding: 1px 6px;
            font-size: 11px;
            margin-right: 4px;
        }

        /* KPI Stats */
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
            gap: 14px;
            margin-bottom: 18px;
        }
        .stat-card {
            background: #ffffff;
            border-radius: 12px;
            padding: 16px 18px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.04);
            border-right: 4px solid #2563eb;
        }
        .stat-card.green { border-right-color: #10b981; }
        .stat-card.amber { border-right-color: #f59e0b; }
        .stat-card.purple { border-right-color: #8b5cf6; }
        .stat-card.slate { border-right-color: #475569; }
        .stat-title { font-size: 12px; color: #64748b; margin-bottom: 6px; }
        .stat-value { font-size: 20px; font-weight: bold; color: #0f172a; }
        .stat-trend { font-size: 11.5px; margin-top: 6px; font-weight: bold; }
        .trend-up { color: #059669; }
        .trend-down { color: #dc2626; }
        .trend-flat { color: #64748b; }

        /* Cards & Toolbar */
        .card {
            background: #ffffff;
            border-radius: 12px;
            padding: 18px 20px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.04);
            margin-bottom: 18px;
        }
        .card-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
            border-bottom: 1px solid #e2e8f0;
            padding-bottom: 12px;
            margin-bottom: 14px;
        }
        .card-header h2 { margin: 0; font-size: 15.5px; color: #0f172a; }
        .toolbar-row { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }

        .pill-btn {
            background: #f1f5f9;
            color: #334155;
            border: 1px solid #e2e8f0;
            padding: 6px 11px;
            border-radius: 8px;
            font-size: 12px;
            font-weight: bold;
            cursor: pointer;
        }
        .pill-btn.active { background: #2563eb; color: #ffffff; border-color: #2563eb; }

        /* Analytics Layout */
        .analytics-split {
            display: grid;
            grid-template-columns: 1.55fr 1fr;
            gap: 18px;
            align-items: start;
        }
        @media (max-width: 980px) {
            .analytics-split { grid-template-columns: 1fr; }
        }

        .chart-stage {
            position: relative;
            width: 100%;
            min-height: 270px;
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: 10px;
            padding: 10px 6px 4px;
            overflow-x: auto;
        }
        .chart-tooltip {
            position: absolute;
            pointer-events: none;
            background: #0f172a;
            color: #f8fafc;
            padding: 8px 11px;
            border-radius: 8px;
            font-size: 11.5px;
            line-height: 1.65;
            box-shadow: 0 8px 20px rgba(0,0,0,0.2);
            z-index: 25;
            min-width: 155px;
            display: none;
            direction: rtl;
            text-align: right;
        }
        .chart-empty {
            height: 240px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #64748b;
            font-size: 13px;
            text-align: center;
            padding: 20px;
        }

        /* Progress Bars */
        .progress-item { margin-bottom: 13px; }
        .progress-label-row {
            display: flex;
            justify-content: space-between;
            font-size: 12.5px;
            margin-bottom: 5px;
            gap: 8px;
        }
        .progress-track {
            width: 100%;
            height: 10px;
            background: #e2e8f0;
            border-radius: 999px;
            overflow: hidden;
        }
        .progress-fill {
            height: 100%;
            border-radius: 999px;
            background: linear-gradient(90deg, #2563eb, #10b981);
            transition: width 0.35s ease;
        }
        .progress-fill.blue { background: #2563eb; }
        .progress-fill.green { background: #10b981; }
        .progress-fill.amber { background: #f59e0b; }

        /* Tables */
        table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
        th, td { text-align: right; padding: 10px 9px; border-bottom: 1px solid #e2e8f0; vertical-align: middle; }
        th { background: #f8fafc; color: #475569; font-weight: bold; white-space: nowrap; }
        .sub-info { display: block; font-size: 11px; color: #64748b; margin-top: 2px; }

        .badge {
            display: inline-block;
            padding: 3px 8px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: bold;
        }
        .badge-green { background: #dcfce7; color: #166534; }
        .badge-amber { background: #fef3c7; color: #92400e; }
        .badge-blue { background: #dbeafe; color: #1e40af; }
        .badge-red { background: #fee2e2; color: #991b1b; }
        .badge-slate { background: #e2e8f0; color: #334155; }

        .rank-circle {
            display: inline-flex;
            width: 24px;
            height: 24px;
            border-radius: 999px;
            align-items: center;
            justify-content: center;
            font-size: 11.5px;
            font-weight: bold;
            background: #e2e8f0;
            color: #0f172a;
        }
        .rank-1 { background: #fef08a; color: #854d0e; }
        .rank-2 { background: #e2e8f0; color: #334155; }
        .rank-3 { background: #fed7aa; color: #9a3412; }

        /* Chat Viewer */
        .chat-layout { display: grid; grid-template-columns: 310px 1fr; gap: 14px; min-height: 460px; }
        @media (max-width: 820px) { .chat-layout { grid-template-columns: 1fr; } }
        .thread-list {
            border: 1px solid #e2e8f0;
            border-radius: 10px;
            overflow-y: auto;
            max-height: 500px;
            background: #f8fafc;
        }
        .thread-item {
            padding: 11px 12px;
            border-bottom: 1px solid #e2e8f0;
            cursor: pointer;
        }
        .thread-item:hover, .thread-item.active { background: #eff6ff; }
        .chat-view {
            border: 1px solid #e2e8f0;
            border-radius: 10px;
            padding: 14px;
            background: #f8fafc;
            display: flex;
            flex-direction: column;
            gap: 9px;
            max-height: 500px;
            overflow-y: auto;
        }
        .msg-bubble {
            max-width: 82%;
            padding: 9px 12px;
            border-radius: 10px;
            font-size: 12.5px;
            line-height: 1.6;
            white-space: pre-wrap;
        }
        .msg-user { align-self: flex-end; background: #2563eb; color: #ffffff; }
        .msg-assistant { align-self: flex-start; background: #ffffff; border: 1px solid #e2e8f0; color: #0f172a; }
        .prod-thumb { width: 42px; height: 42px; border-radius: 7px; object-fit: cover; border: 1px solid #e2e8f0; }
    </style>
</head>
<body>

<div class="topbar">
    <h1 id="topbarStoreTitle">پنل مدیریت فروشگاه | Chat2Cart</h1>
    <div class="top-actions hidden" id="topbarActions">
        <a id="storefrontLink" href="/" target="_blank" class="top-btn">مشاهده فروشگاه ↗</a>
        <a href="/superadmin" class="top-btn">پنل سوپرادمین</a>
        <button class="top-btn danger" onclick="logoutSeller()">خروج</button>
    </div>
</div>

<!-- Authentication Section -->
<div id="authSection" class="auth-wrapper">
    <div class="auth-tabs">
        <button class="auth-tab active" id="loginTabBtn" onclick="switchAuthTab('login')">ورود فروشنده</button>
        <button class="auth-tab" id="registerTabBtn" onclick="switchAuthTab('register')">ساخت فروشگاه جدید</button>
    </div>

    <div id="loginFormBox">
        <div class="form-group">
            <label>ایمیل فروشگاه</label>
            <input type="email" id="loginEmail" placeholder="admin@chat2cart.ir">
        </div>
        <div class="form-group">
            <label>رمز عبور</label>
            <input type="password" id="loginPassword" placeholder="رمز عبور" onkeydown="if(event.key==='Enter') submitLogin()">
        </div>
        <button class="btn" style="width:100%;" onclick="submitLogin()">ورود به داشبورد</button>
    </div>

    <div id="registerFormBox" class="hidden">
        <div class="form-group">
            <label>نام فروشگاه</label>
            <input type="text" id="regStoreName" placeholder="مثلاً: بوتیک ماهور">
        </div>
        <div class="form-group">
            <label>نامک انگلیسی لینک فروشگاه (slug)</label>
            <input type="text" id="regSlug" placeholder="مثلاً: mahoor-shop">
        </div>
        <div class="form-group">
            <label>نام مالک / فروشنده</label>
            <input type="text" id="regOwnerName" placeholder="نام و نام خانوادگی">
        </div>
        <div class="form-group">
            <label>ایمیل ورود</label>
            <input type="email" id="regEmail" placeholder="shop@example.com">
        </div>
        <div class="form-group">
            <label>رمز عبور (حداقل ۶ کاراکتر)</label>
            <input type="password" id="regPassword" placeholder="رمز عبور دلخواه">
        </div>
        <button class="btn btn-green" style="width:100%;" onclick="submitRegister()">ثبت‌نام و ایجاد فروشگاه</button>
    </div>

    <p id="authError" style="color:#dc2626;font-size:12.5px;text-align:center;margin-top:12px;"></p>
</div>

<!-- Dashboard Section -->
<div id="dashboardSection" class="container hidden">

    <div class="nav-tabs">
        <button class="nav-tab active" data-tab="analytics" onclick="switchTab('analytics', this)">تحلیل و گزارش فروش</button>
        <button class="nav-tab" data-tab="orders" onclick="switchTab('orders', this)">
            سفارش‌ها و ارسال
            <span class="tab-badge hidden" id="unshippedBadge">0</span>
        </button>
        <button class="nav-tab" data-tab="products" onclick="switchTab('products', this)">
            مدیریت محصولات
            <span class="tab-badge hidden" id="lowStockBadge">0</span>
        </button>
        <button class="nav-tab" data-tab="discounts" onclick="switchTab('discounts', this)">کدهای تخفیف</button>
        <button class="nav-tab" data-tab="chats" onclick="switchTab('chats', this)">گفتگوهای مشتریان</button>
        <button class="nav-tab" data-tab="settings" onclick="switchTab('settings', this)">تنظیمات و اتصال</button>
    </div>

    <!-- TAB 1: ANALYTICS & SALES REPORT -->
    <div id="tab_analytics">
        <div class="card" style="padding:14px 18px;">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;">
                <div>
                    <strong style="font-size:15px;">گزارش تحلیلی فروش فروشگاه</strong>
                    <span class="sub-info" id="analyticsDateRange">در حال محاسبه بازه زمانی...</span>
                </div>
                <div class="toolbar-row">
                    <button class="pill-btn" data-days="7" onclick="loadAnalytics(7)">۷ روز گذشته</button>
                    <button class="pill-btn active" data-days="14" onclick="loadAnalytics(14)">۱۴ روز گذشته</button>
                    <button class="pill-btn" data-days="30" onclick="loadAnalytics(30)">۳۰ روز گذشته</button>
                    <button class="pill-btn" data-days="90" onclick="loadAnalytics(90)">۹۰ روز گذشته</button>
                    <button class="btn btn-outline btn-sm" onclick="exportDailyCsv()">خروجی CSV روزانه</button>
                    <button class="btn btn-outline btn-sm" onclick="exportTopProductsCsv()">خروجی CSV کالاها</button>
                </div>
            </div>
        </div>

        <div class="stats-grid">
            <div class="stat-card green">
                <div class="stat-title">درآمد نهایی دوره انتخابی</div>
                <div class="stat-value" id="anRevenue">0 تومان</div>
                <div class="stat-trend trend-flat" id="anRevenueTrend">بدون تغییر نسبت به دوره قبل</div>
            </div>
            <div class="stat-card">
                <div class="stat-title">سفارش‌های پرداخت‌شده</div>
                <div class="stat-value" id="anPaidOrders">0 سفارش</div>
                <div class="stat-trend trend-flat" id="anOrdersTrend">بدون تغییر نسبت به دوره قبل</div>
            </div>
            <div class="stat-card purple">
                <div class="stat-title">میانگین ارزش هر سفارش (AOV)</div>
                <div class="stat-value" id="anAov">0 تومان</div>
                <div class="stat-trend trend-flat" id="anUnitsSold">کل اقلام فروخته‌شده: 0 عدد</div>
            </div>
            <div class="stat-card amber">
                <div class="stat-title">نرخ تبدیل سفارش به پرداخت</div>
                <div class="stat-value" id="anConversion">0%</div>
                <div class="stat-trend trend-flat" id="anPendingCount">در انتظار پرداخت: 0 سفارش</div>
            </div>
            <div class="stat-card slate">
                <div class="stat-title">بهترین روز فروش دوره</div>
                <div class="stat-value" id="anBestDayDate" style="font-size:17px;">-</div>
                <div class="stat-trend trend-flat" id="anBestDayRev">هنوز فروش موفقی ثبت نشده</div>
            </div>
        </div>

        <div class="analytics-split">
            <div class="card">
                <div class="card-header">
                    <h2>نمودار روند فروش روزانه</h2>
                    <div class="toolbar-row">
                        <button class="pill-btn active" id="metricRevenueBtn" onclick="setChartMetric('revenue')">مبلغ (تومان)</button>
                        <button class="pill-btn" id="metricOrdersBtn" onclick="setChartMetric('orders_count')">تعداد سفارش</button>
                        <span style="color:#cbd5e1;">|</span>
                        <button class="pill-btn active" id="modeBarBtn" onclick="setChartMode('bar')">میله‌ای</button>
                        <button class="pill-btn" id="modeLineBtn" onclick="setChartMode('line')">خطی</button>
                    </div>
                </div>
                <div class="chart-stage" id="chartStage" dir="ltr">
                    <div class="chart-tooltip" id="chartTooltip"></div>
                    <div id="dailyChartWrap"></div>
                </div>
                <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;margin-top:10px;font-size:12px;color:#64748b;">
                    <span id="anShippingNote">جمع هزینه ارسال دریافتی: 0 تومان</span>
                    <span id="anDiscountNote">جمع تخفیف اعمال‌شده: 0 تومان</span>
                </div>
            </div>

            <div>
                <div class="card">
                    <div class="card-header">
                        <h2>سهم کانال‌های فروش</h2>
                    </div>
                    <div class="progress-item">
                        <div class="progress-label-row">
                            <strong>ربات تلگرام</strong>
                            <span id="chTgStats">0 تومان (0%)</span>
                        </div>
                        <div class="progress-track">
                            <div class="progress-fill blue" id="chTgBar" style="width:0%;"></div>
                        </div>
                        <span class="sub-info" id="chTgOrders">0 سفارش موفق</span>
                    </div>
                    <div class="progress-item" style="margin-bottom:4px;">
                        <div class="progress-label-row">
                            <strong>فروشگاه وب‌سایت</strong>
                            <span id="chWebStats">0 تومان (0%)</span>
                        </div>
                        <div class="progress-track">
                            <div class="progress-fill green" id="chWebBar" style="width:0%;"></div>
                        </div>
                        <span class="sub-info" id="chWebOrders">0 سفارش موفق</span>
                    </div>
                </div>

                <div class="card">
                    <div class="card-header">
                        <h2>وضعیت ارسال سفارش‌های دوره</h2>
                    </div>
                    <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px;text-align:center;">
                        <div style="background:#eef2ff;padding:12px 6px;border-radius:9px;">
                            <div style="font-size:18px;font-weight:bold;color:#3730a3;" id="fulfPreparing">0</div>
                            <div style="font-size:11.5px;color:#475569;margin-top:3px;">آماده‌سازی</div>
                        </div>
                        <div style="background:#dbeafe;padding:12px 6px;border-radius:9px;">
                            <div style="font-size:18px;font-weight:bold;color:#1e40af;" id="fulfShipped">0</div>
                            <div style="font-size:11.5px;color:#475569;margin-top:3px;">ارسال‌شده</div>
                        </div>
                        <div style="background:#dcfce7;padding:12px 6px;border-radius:9px;">
                            <div style="font-size:18px;font-weight:bold;color:#166534;" id="fulfDelivered">0</div>
                            <div style="font-size:11.5px;color:#475569;margin-top:3px;">تحویل‌شده</div>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <div class="card">
            <div class="card-header">
                <h2>پرفروش‌ترین کالاها در بازه انتخابی</h2>
                <span class="sub-info" style="margin:0;">مرتب‌شده بر اساس بیشترین مبلغ فروش کالا (تومان)</span>
            </div>
            <div id="topProductsBars" style="margin-bottom:16px;"></div>
            <div style="overflow-x:auto;">
                <table>
                    <thead>
                        <tr>
                            <th>رتبه</th>
                            <th>نام محصول</th>
                            <th>تعداد فروش</th>
                            <th>تعداد سفارش</th>
                            <th>فروش کالا</th>
                            <th>سهم از فروش</th>
                            <th>موجودی فعلی</th>
                        </tr>
                    </thead>
                    <tbody id="topProductsTableBody"></tbody>
                </table>
            </div>
        </div>
    </div>

    <!-- TAB 2: ORDERS & FULFILLMENT -->
    <div id="tab_orders" class="hidden">
        <div class="stats-grid">
            <div class="stat-card green">
                <div class="stat-title">کل فروش موفق از ابتدا</div>
                <div class="stat-value" id="allTimeRevenue">0 تومان</div>
            </div>
            <div class="stat-card">
                <div class="stat-title">کل سفارش‌های پرداخت‌شده</div>
                <div class="stat-value" id="allTimePaidCount">0</div>
            </div>
            <div class="stat-card amber">
                <div class="stat-title">در انتظار ارسال</div>
                <div class="stat-value" id="allTimeUnshipped">0</div>
            </div>
            <div class="stat-card slate">
                <div class="stat-title">پرداخت‌نشده / رهاشده</div>
                <div class="stat-value" id="allTimePending">0</div>
            </div>
        </div>

        <div class="card">
            <div class="card-header">
                <h2>لیست سفارش‌ها و ثبت کد رهگیری پست</h2>
                <div class="toolbar-row">
                    <select id="orderStatusFilter" onchange="renderOrdersTable()">
                        <option value="all">همه سفارش‌ها</option>
                        <option value="paid">فقط پرداخت‌شده</option>
                        <option value="pending">فقط در انتظار پرداخت</option>
                        <option value="preparing">فقط در صف ارسال</option>
                    </select>
                    <button class="btn btn-outline btn-sm" onclick="runAbandonedReminders()">ارسال یادآوری سبدهای رهاشده</button>
                </div>
            </div>
            <div style="overflow-x:auto;">
                <table>
                    <thead>
                        <tr>
                            <th>سفارش</th>
                            <th>اقلام سبد خرید</th>
                            <th>گیرنده و آدرس</th>
                            <th>مبلغ کل</th>
                            <th>پرداخت</th>
                            <th>وضعیت و کد رهگیری پست</th>
                        </tr>
                    </thead>
                    <tbody id="ordersTableBody"></tbody>
                </table>
            </div>
        </div>
    </div>

    <!-- TAB 3: PRODUCTS -->
    <div id="tab_products" class="hidden">
        <div class="card">
            <div class="card-header">
                <h2>افزودن محصول جدید</h2>
            </div>
            <div class="form-grid">
                <div class="form-group">
                    <label>نام محصول</label>
                    <input type="text" id="prodName" placeholder="مثلاً: هودی دورس ضخیم">
                </div>
                <div class="form-group">
                    <label>قیمت (تومان)</label>
                    <input type="number" id="prodPrice" placeholder="850000">
                </div>
                <div class="form-group">
                    <label>موجودی انبار</label>
                    <input type="number" id="prodStock" placeholder="15">
                </div>
                <div class="form-group">
                    <label>رنگ‌ها (با کاما جدا کنید)</label>
                    <input type="text" id="prodColors" placeholder="مشکی, طوسی, کرم">
                </div>
                <div class="form-group">
                    <label>سایزها (با کاما جدا کنید)</label>
                    <input type="text" id="prodSizes" placeholder="M, L, XL">
                </div>
                <div class="form-group">
                    <label>آپلود تصویر محصول</label>
                    <input type="file" id="prodImageFile" accept="image/*" onchange="uploadProductImage()">
                    <input type="hidden" id="prodImageUrl">
                    <span class="sub-info" id="prodImageStatus"></span>
                </div>
            </div>
            <div class="form-group">
                <label>توضیحات کوتاه محصول</label>
                <textarea id="prodDesc" placeholder="جنس، راهنمای سایز یا نکات نگهداری..."></textarea>
            </div>
            <button class="btn btn-green" onclick="submitNewProduct()">ثبت محصول در فروشگاه</button>
        </div>

        <div class="card">
            <div class="card-header">
                <h2>لیست محصولات و مدیریت موجودی</h2>
            </div>
            <div style="overflow-x:auto;">
                <table>
                    <thead>
                        <tr>
                            <th>تصویر</th>
                            <th>نام و ویژگی‌ها</th>
                            <th>قیمت (تومان)</th>
                            <th>موجودی فعلی</th>
                            <th>عملیات</th>
                        </tr>
                    </thead>
                    <tbody id="productsTableBody"></tbody>
                </table>
            </div>
        </div>
    </div>

    <!-- TAB 4: DISCOUNTS -->
    <div id="tab_discounts" class="hidden">
        <div class="card">
            <div class="card-header">
                <h2>ساخت کد تخفیف جدید</h2>
            </div>
            <div class="form-grid">
                <div class="form-group">
                    <label>کد تخفیف (حروف انگلیسی)</label>
                    <input type="text" id="discCode" placeholder="مثلاً: YALDA20">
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
                    <input type="number" id="discValue" placeholder="20 یا 100000">
                </div>
                <div class="form-group">
                    <label>سقف تعداد استفاده (۰ = نامحدود)</label>
                    <input type="number" id="discMaxUses" value="0">
                </div>
            </div>
            <button class="btn btn-green" onclick="submitNewDiscount()">ایجاد کد تخفیف</button>
        </div>

        <div class="card">
            <div class="card-header">
                <h2>کدهای تخفیف ثبت‌شده</h2>
            </div>
            <div style="overflow-x:auto;">
                <table>
                    <thead>
                        <tr>
                            <th>کد</th>
                            <th>مقدار</th>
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

    <!-- TAB 5: CHATS CRM -->
    <div id="tab_chats" class="hidden">
        <div class="card">
            <div class="card-header">
                <h2>تاریخچه گفتگوهای مشتریان با دستیار فروش</h2>
            </div>
            <div class="chat-layout">
                <div class="thread-list" id="chatThreadList"></div>
                <div class="chat-view" id="chatThreadView">
                    <div style="text-align:center;color:#64748b;margin-top:80px;font-size:13px;">برای مشاهده جزئیات گفتگو، یکی از مشتریان را از لیست انتخاب کنید.</div>
                </div>
            </div>
        </div>
    </div>

    <!-- TAB 6: SETTINGS -->
    <div id="tab_settings" class="hidden">
        <div class="card">
            <div class="card-header">
                <h2>تنظیمات فروشگاه، ارسال پستی، درگاه زرین‌پال و تلگرام</h2>
            </div>
            <div class="form-grid">
                <div class="form-group">
                    <label>نام نمایشی فروشگاه</label>
                    <input type="text" id="setStoreName">
                </div>
                <div class="form-group">
                    <label>هزینه ارسال پستی (تومان)</label>
                    <input type="number" id="setShippingFee">
                </div>
                <div class="form-group">
                    <label>سقف ارسال رایگان (۰ = غیرفعال)</label>
                    <input type="number" id="setFreeThreshold">
                </div>
                <div class="form-group">
                    <label>زمان یادآوری سبد رهاشده (دقیقه)</label>
                    <input type="number" id="setAbandonedMins" min="5">
                </div>
                <div class="form-group">
                    <label>توکن ربات تلگرام فروشگاه</label>
                    <input type="text" id="setTgToken" dir="ltr" placeholder="123456:ABC-DEF...">
                </div>
                <div class="form-group">
                    <label>شناسه عددی تلگرام مدیر (Chat ID برای اعلان)</label>
                    <input type="text" id="setOwnerChatId" dir="ltr" placeholder="123456789">
                </div>
                <div class="form-group">
                    <label>مرچنت‌کد زرین‌پال (۳۶ کاراکتر)</label>
                    <input type="text" id="setMerchantId" dir="ltr" placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx">
                </div>
                <div class="form-group">
                    <label>حالت درگاه پرداخت</label>
                    <select id="setSandbox">
                        <option value="true">آزمایشی (Sandbox)</option>
                        <option value="false">واقعی (Production)</option>
                    </select>
                </div>
            </div>
            <div class="form-group">
                <label>پیام خوش‌آمدگویی ربات و سایت (قابل استفاده از {store} و {name})</label>
                <textarea id="setWelcomeMsg" placeholder="سلام {name}! به {store} خوش آمدید..."></textarea>
            </div>
            <div class="toolbar-row">
                <button class="btn btn-green" onclick="saveStoreSettings()">ذخیره تنظیمات فروشگاه</button>
                <button class="btn btn-outline" onclick="testTelegramAlert()">تست ارسال اعلان به تلگرام مدیر</button>
            </div>
        </div>
    </div>
</div>

<script>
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
        const allIds = ["analytics", "orders", "products", "discounts", "chats", "settings"];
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

        // Nice rounded max tick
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
                // Transparent hit zone for easy hover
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

        // Visual progress bars for Top 5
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
</script>
</body>
</html>
"""