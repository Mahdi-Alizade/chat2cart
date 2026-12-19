(function () {
    const RATING_LABELS = {
        1: "۱ - ضعیف",
        2: "۲ - متوسط",
        3: "۳ - خوب",
        4: "۴ - خیلی خوب",
        5: "۵ - عالی"
    };

    const state = {
        productId: null,
        productName: "",
        verifiedOrderId: "",
        verifiedPhone: "",
        selectedRating: 5,
        reviewableItems: []
    };

    function rvEsc(val) {
        if (val === null || val === undefined) return "";
        return String(val)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function detectStoreSlug() {
        const match = window.location.pathname.match(/^\/store\/([^\/?#]+)/);
        return match ? decodeURIComponent(match[1]) : "default";
    }

    function buildStarsHtml(rating) {
        const r = Math.max(0, Math.min(5, Math.round(Number(rating || 0))));
        return "<span class='c2c-rv-stars-gold'>" + "★".repeat(r) + "</span>" +
               "<span class='c2c-rv-stars-muted'>" + "★".repeat(5 - r) + "</span>";
    }

    function ensureModal() {
        let overlay = document.getElementById("c2cReviewsOverlay");
        if (overlay) return overlay;

        overlay = document.createElement("div");
        overlay.id = "c2cReviewsOverlay";
        overlay.className = "c2c-rv-overlay hidden";
        overlay.innerHTML =
            "<div class='c2c-rv-modal' role='dialog' aria-modal='true'>" +
                "<div class='c2c-rv-header'>" +
                    "<h3 id='c2cRvTitle'>نظرات و امتیازدهی مشتریان</h3>" +
                    "<button class='c2c-rv-close' id='c2cRvCloseBtn' aria-label='بستن'>×</button>" +
                "</div>" +
                "<div class='c2c-rv-body'>" +
                    "<div class='c2c-rv-tabs' id='c2cRvTabs'>" +
                        "<button class='c2c-rv-tab active' id='c2cRvTabList'>نظرات خریداران</button>" +
                        "<button class='c2c-rv-tab' id='c2cRvTabWrite'>ثبت نظر خرید جدید</button>" +
                    "</div>" +
                    "<div id='c2cRvListPane'></div>" +
                    "<div id='c2cRvWritePane' class='hidden'></div>" +
                "</div>" +
            "</div>";

        document.body.appendChild(overlay);

        overlay.addEventListener("click", function (ev) {
            if (ev.target === overlay) closeModal();
        });
        document.getElementById("c2cRvCloseBtn").addEventListener("click", closeModal);
        document.getElementById("c2cRvTabList").addEventListener("click", function () {
            switchPane("list");
        });
        document.getElementById("c2cRvTabWrite").addEventListener("click", function () {
            switchPane("write");
            renderWriteStepVerify();
        });
        document.addEventListener("keydown", function (ev) {
            if (ev.key === "Escape") closeModal();
        });

        return overlay;
    }

    function closeModal() {
        const overlay = document.getElementById("c2cReviewsOverlay");
        if (overlay) overlay.classList.add("hidden");
    }

    function switchPane(mode) {
        const isList = mode === "list";
        document.getElementById("c2cRvTabList").classList.toggle("active", isList);
        document.getElementById("c2cRvTabWrite").classList.toggle("active", !isList);
        document.getElementById("c2cRvListPane").classList.toggle("hidden", !isList);
        document.getElementById("c2cRvWritePane").classList.toggle("hidden", isList);
    }

    async function fetchJsonSafe(url, opts) {
        const res = await fetch(url, opts);
        let data = {};
        try {
            data = await res.json();
        } catch (_) {}
        return { ok: res.ok, data: data };
    }

    async function loadProductReviews(productId, productName) {
        state.productId = productId;
        state.productName = productName || "";

        const overlay = ensureModal();
        overlay.classList.remove("hidden");
        document.getElementById("c2cRvTabs").classList.remove("hidden");
        document.getElementById("c2cRvTitle").innerText = "نظرات: " + (productName || ("محصول #" + productId));
        switchPane("list");

        const pane = document.getElementById("c2cRvListPane");
        pane.innerHTML = "<div class='c2c-rv-empty'>در حال دریافت نظرات...</div>";

        const slug = encodeURIComponent(detectStoreSlug());
        const { ok, data } = await fetchJsonSafe("/api/store/" + slug + "/products/" + encodeURIComponent(productId) + "/reviews");
        if (!ok) {
            pane.innerHTML = "<div class='c2c-rv-msg c2c-rv-msg-err'>" + rvEsc(data.detail || "خطا در بارگذاری نظرات.") + "</div>";
            return;
        }

        const count = Number(data.review_count || 0);
        const avg = Number(data.avg_rating || 0);
        const dist = data.distribution || {};

        let distHtml = "";
        for (let star = 5; star >= 1; star--) {
            const c = Number(dist[star] || dist[String(star)] || 0);
            const pct = count > 0 ? Math.round((c / count) * 100) : 0;
            distHtml +=
                "<div class='c2c-rv-dist-row'>" +
                    "<span style='width:28px;'>" + star + " ★</span>" +
                    "<div class='c2c-rv-dist-track'><div class='c2c-rv-dist-fill' style='width:" + pct + "%;'></div></div>" +
                    "<span style='width:26px;text-align:left;'>" + c + "</span>" +
                "</div>";
        }

        let cardsHtml = "";
        if (!data.reviews || data.reviews.length === 0) {
            cardsHtml = "<div class='c2c-rv-empty'>هنوز نظری برای این محصول تایید نشده است. اگر خریدار این کالا هستید، اولین نظر را ثبت کنید.</div>";
        } else {
            data.reviews.forEach(function (rv) {
                const replyHtml = rv.seller_reply
                    ? "<div class='c2c-rv-reply'><strong>پاسخ فروشگاه:</strong><br>" + rvEsc(rv.seller_reply) + "</div>"
                    : "";
                cardsHtml +=
                    "<div class='c2c-rv-card'>" +
                        "<div class='c2c-rv-card-top'>" +
                            "<div><strong>" + rvEsc(rv.customer_name) + "</strong><span class='c2c-rv-buyer-badge'>خریدار تاییدشده</span></div>" +
                            "<span class='c2c-rv-date'>" + rvEsc(rv.created_at_jalali || "") + "</span>" +
                        "</div>" +
                        "<div>" + buildStarsHtml(rv.rating) + " <span style='font-size:11.5px;color:#64748b;'>(" + rv.rating + " از ۵)</span></div>" +
                        (rv.comment ? "<p class='c2c-rv-text'>" + rvEsc(rv.comment) + "</p>" : "") +
                        replyHtml +
                    "</div>";
            });
        }

        pane.innerHTML =
            "<div class='c2c-rv-summary'>" +
                "<div>" +
                    "<div class='c2c-rv-score-big'>" + (count > 0 ? avg.toFixed(1) : "—") + "</div>" +
                    "<div style='text-align:center;'>" + buildStarsHtml(avg) + "</div>" +
                    "<div class='c2c-rv-count'>" + count + " نظر تاییدشده</div>" +
                "</div>" +
                "<div>" + distHtml + "</div>" +
            "</div>" +
            cardsHtml;
    }

    function renderWriteStepVerify(errorMsg) {
        const pane = document.getElementById("c2cRvWritePane");
        pane.innerHTML =
            (errorMsg ? "<div class='c2c-rv-msg c2c-rv-msg-err'>" + rvEsc(errorMsg) + "</div>" : "") +
            "<p style='font-size:12.5px;color:#475569;margin-top:0;'>برای ثبت نظر تاییدشده، شماره سفارش پرداخت‌شده و شماره موبایل گیرنده را وارد کنید.</p>" +
            "<div class='c2c-rv-field'>" +
                "<label>شماره سفارش</label>" +
                "<input type='text' id='c2cRvOrderId' value='" + rvEsc(state.verifiedOrderId) + "' placeholder='مثلاً: 12'>" +
            "</div>" +
            "<div class='c2c-rv-field'>" +
                "<label>شماره موبایل ثبت‌شده روی سفارش</label>" +
                "<input type='text' id='c2cRvPhone' dir='ltr' value='" + rvEsc(state.verifiedPhone) + "' placeholder='09123456789'>" +
            "</div>" +
            "<button class='c2c-rv-btn' id='c2cRvVerifyBtn'>بررسی سفارش و ادامه</button>";

        document.getElementById("c2cRvVerifyBtn").addEventListener("click", handleVerifyOrder);
    }

    async function handleVerifyOrder() {
        const orderId = document.getElementById("c2cRvOrderId").value.trim();
        const phone = document.getElementById("c2cRvPhone").value.trim();
        if (!orderId || !phone) {
            renderWriteStepVerify("لطفاً شماره سفارش و شماره موبایل را کامل وارد کنید.");
            return;
        }

        const slug = encodeURIComponent(detectStoreSlug());
        const { ok, data } = await fetchJsonSafe("/api/store/" + slug + "/reviews/verify-order", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ order_id: orderId, phone_number: phone })
        });
        if (!ok) {
            renderWriteStepVerify(data.detail || "سفارش معتبر یافت نشد.");
            return;
        }

        state.verifiedOrderId = String(data.order_id);
        state.verifiedPhone = phone;
        state.reviewableItems = data.items || [];
        renderWriteStepForm(data.customer_name || "", "");
    }

    function renderWriteStepForm(defaultName, errorMsg) {
        const pane = document.getElementById("c2cRvWritePane");
        const available = state.reviewableItems.filter(function (it) { return !it.already_reviewed; });

        if (available.length === 0) {
            pane.innerHTML =
                "<div class='c2c-rv-msg c2c-rv-msg-ok'>برای تمام محصولات سفارش #" + rvEsc(state.verifiedOrderId) + " قبلاً نظر ثبت شده است. سپاس از همراهی شما!</div>" +
                "<button class='c2c-rv-btn c2c-rv-btn-soft' id='c2cRvBackVerifyBtn'>بررسی یک سفارش دیگر</button>";
            document.getElementById("c2cRvBackVerifyBtn").addEventListener("click", function () {
                renderWriteStepVerify();
            });
            return;
        }

        let optionsHtml = "";
        available.forEach(function (it) {
            const selected = (state.productId && Number(state.productId) === Number(it.product_id)) ? "selected" : "";
            optionsHtml += "<option value='" + it.product_id + "' " + selected + ">" + rvEsc(it.product_name) + "</option>";
        });

        state.selectedRating = 5;

        let starsHtml = "";
        for (let i = 1; i <= 5; i++) {
            starsHtml += "<button type='button' class='c2c-rv-star-btn active' data-star='" + i + "'>★</button>";
        }

        pane.innerHTML =
            (errorMsg ? "<div class='c2c-rv-msg c2c-rv-msg-err'>" + rvEsc(errorMsg) + "</div>" : "") +
            "<div class='c2c-rv-msg c2c-rv-msg-ok'>سفارش #" + rvEsc(state.verifiedOrderId) + " تایید شد.</div>" +
            "<div class='c2c-rv-field'>" +
                "<label>انتخاب کالا از سفارش شما</label>" +
                "<select id='c2cRvProdSelect'>" + optionsHtml + "</select>" +
            "</div>" +
            "<div class='c2c-rv-field'>" +
                "<label>امتیاز شما: <span id='c2cRvRatingLabel'>" + RATING_LABELS[5] + "</span></label>" +
                "<div class='c2c-rv-star-picker' id='c2cRvStarPicker'>" + starsHtml + "</div>" +
            "</div>" +
            "<div class='c2c-rv-field'>" +
                "<label>نام نمایشی کنار نظر (اختیاری)</label>" +
                "<input type='text' id='c2cRvCustomerName' value='" + rvEsc(defaultName) + "' placeholder='مثلاً: مهدی ع.'>" +
            "</div>" +
            "<div class='c2c-rv-field'>" +
                "<label>متن نظر (کیفیت، بسته‌بندی، سایزبندی و...)</label>" +
                "<textarea id='c2cRvComment' placeholder='تجربه خرید خود را بنویسید...'></textarea>" +
            "</div>" +
            "<button class='c2c-rv-btn c2c-rv-btn-green' id='c2cRvSubmitBtn'>ثبت نظر و امتیاز</button>" +
            "<button class='c2c-rv-btn c2c-rv-btn-soft' id='c2cRvChangeOrderBtn'>تغییر شماره سفارش</button>";

        const picker = document.getElementById("c2cRvStarPicker");
        const label = document.getElementById("c2cRvRatingLabel");
        picker.querySelectorAll(".c2c-rv-star-btn").forEach(function (btn) {
            btn.addEventListener("click", function () {
                const val = parseInt(btn.getAttribute("data-star"), 10);
                state.selectedRating = val;
                label.innerText = RATING_LABELS[val];
                picker.querySelectorAll(".c2c-rv-star-btn").forEach(function (b) {
                    b.classList.toggle("active", parseInt(b.getAttribute("data-star"), 10) <= val);
                });
            });
        });

        document.getElementById("c2cRvSubmitBtn").addEventListener("click", handleSubmitReview);
        document.getElementById("c2cRvChangeOrderBtn").addEventListener("click", function () {
            renderWriteStepVerify();
        });
    }

    async function handleSubmitReview() {
        const productId = parseInt(document.getElementById("c2cRvProdSelect").value, 10);
        const customerName = document.getElementById("c2cRvCustomerName").value.trim();
        const comment = document.getElementById("c2cRvComment").value.trim();

        const slug = encodeURIComponent(detectStoreSlug());
        const { ok, data } = await fetchJsonSafe("/api/store/" + slug + "/reviews", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                order_id: state.verifiedOrderId,
                phone_number: state.verifiedPhone,
                product_id: productId,
                rating: state.selectedRating,
                customer_name: customerName,
                comment: comment
            })
        });

        if (!ok) {
            renderWriteStepForm(customerName, data.detail || "ثبت نظر ناموفق بود.");
            return;
        }

        const pane = document.getElementById("c2cRvWritePane");
        pane.innerHTML =
            "<div class='c2c-rv-msg c2c-rv-msg-ok'>" + rvEsc(data.message || "نظر شما ثبت شد و در انتظار تایید فروشنده است.") + "</div>" +
            "<button class='c2c-rv-btn' id='c2cRvDoneBtn'>بازگشت به فروشگاه</button>";
        document.getElementById("c2cRvDoneBtn").addEventListener("click", closeModal);
    }

    function openWriteReviewModal(preselectedProductId) {
        state.productId = preselectedProductId || null;
        const overlay = ensureModal();
        overlay.classList.remove("hidden");
        document.getElementById("c2cRvTitle").innerText = "ثبت نظر و امتیاز خرید";
        document.getElementById("c2cRvTabs").classList.toggle("hidden", !preselectedProductId);
        switchPane("write");
        renderWriteStepVerify();
    }

    function renderBadgeButtonHtml(productId, productName, avgRating, reviewCount) {
        const cnt = Number(reviewCount || 0);
        const avg = Number(avgRating || 0);
        const label = cnt > 0 ? ("★ " + avg.toFixed(1) + " (" + cnt + " نظر)") : "☆ ثبت / مشاهده نظرات";
        return "<button type='button' class='c2c-rv-card-trigger' " +
               "data-rv-pid='" + productId + "' data-rv-pname='" + rvEsc(productName) + "' " +
               "onclick='window.Chat2CartReviews.openProductReviews(Number(this.dataset.rvPid), this.dataset.rvPname)'>" +
               label + "</button>";
    }

    window.Chat2CartReviews = {
        openProductReviews: loadProductReviews,
        openWriteReviewModal: openWriteReviewModal,
        renderBadgeButtonHtml: renderBadgeButtonHtml
    };
})();