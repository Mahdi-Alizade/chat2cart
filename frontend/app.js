let allProducts = [];
let selectedProduct = null;
let selectedColor = "";
let selectedSize = "";

function normalizeDigits(rawText) {
    const map = {
        "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4",
        "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9",
        "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
        "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9"
    };
    let result = String(rawText || "");
    for (const key in map) {
        result = result.split(key).join(map[key]);
    }
    return result;
}

function getWebCustomerId() {
    let cid = localStorage.getItem("c2c_web_customer_id");
    if (!cid) {
        cid = "web_" + Math.floor(100000 + Math.random() * 900000);
        localStorage.setItem("c2c_web_customer_id", cid);
    }
    return cid;
}

async function fetchProducts() {
    const grid = document.getElementById("productsGrid");
    try {
        const res = await fetch("/products");
        const data = await res.json();
        allProducts = data.items || [];
        renderProducts(allProducts);
    } catch (err) {
        grid.innerHTML = "<p class='feedback-error'>خطا در دریافت لیست محصولات از سرور.</p>";
    }
}

function renderProducts(items) {
    const grid = document.getElementById("productsGrid");
    grid.innerHTML = "";

    if (items.length === 0) {
        grid.innerHTML = "<p class='muted-text'>محصولی مطابق جستجوی شما یافت نشد.</p>";
        return;
    }

    items.forEach(function (prod) {
        const card = document.createElement("article");
        card.className = "product-card";

        const inStock = prod.stock > 0;
        const badgeClass = inStock ? "stock-badge in-stock" : "stock-badge out-stock";
        const badgeLabel = inStock ? "موجود (" + prod.stock + " عدد)" : "ناموجود";

        const colorsLabel = prod.colors ? "رنگ‌ها: " + prod.colors : "تک‌رنگ";
        const sizesLabel = prod.sizes ? "سایزها: " + prod.sizes : "تک‌سایز";

        card.innerHTML =
            "<div>" +
                "<span class='" + badgeClass + "'>" + badgeLabel + "</span>" +
                "<h3 class='product-title'>" + prod.name + "</h3>" +
                "<p class='product-desc'>" + (prod.description || "بدون توضیحات تکمیلی") + "</p>" +
                "<div class='meta-pills'>" +
                    "<span class='pill'>" + colorsLabel + "</span>" +
                    "<span class='pill'>" + sizesLabel + "</span>" +
                "</div>" +
            "</div>" +
            "<div class='card-footer'>" +
                "<span class='price-tag'>" + Number(prod.price).toLocaleString() + " تومان</span>" +
                "<button type='button' class='btn-primary buy-trigger' data-id='" + prod.id + "'" + (inStock ? "" : " disabled") + ">" +
                    (inStock ? "انتخاب و خرید" : "اتمام موجودی") +
                "</button>" +
            "</div>";

        grid.appendChild(card);
    });

    const buyButtons = grid.querySelectorAll(".buy-trigger");
    buyButtons.forEach(function (btn) {
        btn.addEventListener("click", function () {
            const prodId = parseInt(btn.getAttribute("data-id"), 10);
            openCheckoutModal(prodId);
        });
    });
}

function openCheckoutModal(productId) {
    const found = allProducts.find(function (p) {
        return p.id === productId;
    });
    if (!found) {
        return;
    }

    selectedProduct = found;
    selectedColor = "";
    selectedSize = "";

    document.getElementById("modalProductTitle").textContent = "سفارش: " + found.name;
    document.getElementById("stockHint").textContent = "(حداکثر موجودی: " + found.stock + " عدد)";
    document.getElementById("checkoutFeedback").innerHTML = "";

    const qtyInput = document.getElementById("orderQty");
    qtyInput.value = 1;
    qtyInput.max = found.stock;

    renderOptionChips("colorOptions", found.color_list || [], "تک‌رنگ", function (val) {
        selectedColor = val;
    });

    renderOptionChips("sizeOptions", found.size_list || [], "تک‌سایز", function (val) {
        selectedSize = val;
    });

    updateTotalPrice();
    document.getElementById("checkoutModal").classList.add("open");
}

function renderOptionChips(containerId, list, fallbackLabel, onSelect) {
    const container = document.getElementById(containerId);
    container.innerHTML = "";

    if (list.length === 0) {
        onSelect(fallbackLabel);
        const span = document.createElement("span");
        span.className = "pill";
        span.textContent = fallbackLabel;
        container.appendChild(span);
        return;
    }

    list.forEach(function (itemText, index) {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "chip-btn" + (index === 0 ? " active" : "");
        chip.textContent = itemText;

        if (index === 0) {
            onSelect(itemText);
        }

        chip.addEventListener("click", function () {
            const siblings = container.querySelectorAll(".chip-btn");
            siblings.forEach(function (s) {
                s.classList.remove("active");
            });
            chip.classList.add("active");
            onSelect(itemText);
        });

        container.appendChild(chip);
    });
}

function updateTotalPrice() {
    if (!selectedProduct) {
        return;
    }
    const rawQty = normalizeDigits(document.getElementById("orderQty").value);
    let qty = parseInt(rawQty, 10);
    if (isNaN(qty) || qty < 1) {
        qty = 1;
    }
    const total = selectedProduct.price * qty;
    document.getElementById("totalPriceDisplay").textContent = total.toLocaleString() + " تومان";
}

function closeCheckoutModal() {
    document.getElementById("checkoutModal").classList.remove("open");
}

async function handleCheckoutSubmit(event) {
    event.preventDefault();
    if (!selectedProduct) {
        return;
    }

    const feedback = document.getElementById("checkoutFeedback");
    const submitBtn = document.getElementById("submitOrderBtn");
    feedback.innerHTML = "";

    const qty = parseInt(normalizeDigits(document.getElementById("orderQty").value), 10);
    const payload = {
        product_id: selectedProduct.id,
        quantity: isNaN(qty) ? 1 : qty,
        selected_color: selectedColor,
        selected_size: selectedSize,
        recipient_name: document.getElementById("recName").value.trim(),
        phone_number: normalizeDigits(document.getElementById("recPhone").value.trim()),
        province: document.getElementById("recProvince").value.trim(),
        city: document.getElementById("recCity").value.trim(),
        shipping_address: document.getElementById("recAddress").value.trim(),
        postal_code: normalizeDigits(document.getElementById("recPostal").value.trim())
    };

    submitBtn.disabled = true;
    submitBtn.textContent = "در حال ثبت سفارش و اتصال به درگاه...";

    try {
        const res = await fetch("/api/web-checkout", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const data = await res.json();

        if (!res.ok || !data.ok) {
            feedback.innerHTML = "<div class='feedback-error'>" + (data.message || "خطا در ثبت سفارش") + "</div>";
            submitBtn.disabled = false;
            submitBtn.textContent = "ثبت سفارش و انتقال به درگاه پرداخت";
            return;
        }

        feedback.innerHTML =
            "<div class='feedback-success'>" +
                "سفارش شما با شماره <strong>#" + data.order_id + "</strong> ثبت شد.<br>" +
                "در حال انتقال به درگاه پرداخت... " +
                "<a href='" + data.payment_url + "' style='text-decoration: underline; font-weight: bold;'>ورود مستقیم به پرداخت</a>" +
            "</div>";

        window.location.href = data.payment_url;
    } catch (err) {
        feedback.innerHTML = "<div class='feedback-error'>خطا در ارتباط با سرور.</div>";
        submitBtn.disabled = false;
        submitBtn.textContent = "ثبت سفارش و انتقال به درگاه پرداخت";
    }
}

async function handleTrackOrder(event) {
    event.preventDefault();
    const resultBox = document.getElementById("trackResult");
    const rawOrderId = normalizeDigits(document.getElementById("trackOrderId").value.trim()).replace("#", "");
    const rawPhone = normalizeDigits(document.getElementById("trackPhone").value.trim());

    resultBox.style.display = "block";
    resultBox.innerHTML = "در حال بررسی...";

    try {
        const query = "/api/track-order?order_id=" + encodeURIComponent(rawOrderId) + "&phone=" + encodeURIComponent(rawPhone);
        const res = await fetch(query);
        const data = await res.json();

        if (!res.ok || !data.ok) {
            resultBox.innerHTML = "<span class='feedback-error'>" + (data.message || "سفارشی یافت نشد.") + "</span>";
            return;
        }

        const ord = data.order;
        const statusText = ord.status === "paid" ? "پرداخت شده ✅" : "در انتظار پرداخت ⏳";
        let extraHtml = "";

        if (ord.status === "paid" && ord.ref_id) {
            extraHtml = "<br><strong>کد پیگیری بانکی:</strong> " + ord.ref_id;
        } else if (ord.payment_url) {
            extraHtml = "<br><a href='" + ord.payment_url + "' class='btn-primary' style='display:inline-block; margin-top:8px;'>تکمیل پرداخت آنلاین</a>";
        }

        resultBox.innerHTML =
            "<strong>سفارش #" + ord.id + "</strong> — وضعیت: <strong>" + statusText + "</strong><br>" +
            "محصول: " + ord.product_name + " (" + ord.quantity + " عدد | رنگ: " + (ord.selected_color || "-") + " | سایز: " + (ord.selected_size || "-") + ")<br>" +
            "مبلغ کل: " + Number(ord.total_amount).toLocaleString() + " تومان" +
            extraHtml;
    } catch (err) {
        resultBox.innerHTML = "<span class='feedback-error'>خطا در برقراری ارتباط با سرور.</span>";
    }
}

function toggleChatDrawer(forceOpen) {
    const drawer = document.getElementById("chatDrawer");
    if (forceOpen === true) {
        drawer.classList.add("open");
    } else if (forceOpen === false) {
        drawer.classList.remove("open");
    } else {
        drawer.classList.toggle("open");
    }
}

async function handleChatSubmit(event) {
    event.preventDefault();
    const inputEl = document.getElementById("chatInput");
    const messagesBox = document.getElementById("chatMessages");
    const text = inputEl.value.trim();
    if (!text) {
        return;
    }

    const userDiv = document.createElement("div");
    userDiv.className = "msg-user";
    userDiv.textContent = text;
    messagesBox.appendChild(userDiv);
    inputEl.value = "";
    messagesBox.scrollTop = messagesBox.scrollHeight;

    try {
        const res = await fetch("/test-chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                customer_id: getWebCustomerId(),
                text: text
            })
        });
        const data = await res.json();

        const botDiv = document.createElement("div");
        botDiv.className = "msg-bot";
        botDiv.textContent = data.reply || "پاسخی دریافت نشد.";
        messagesBox.appendChild(botDiv);
        messagesBox.scrollTop = messagesBox.scrollHeight;
    } catch (err) {
        const errDiv = document.createElement("div");
        errDiv.className = "msg-bot";
        errDiv.textContent = "خطا در ارتباط با دستیار فروش.";
        messagesBox.appendChild(errDiv);
    }
}

document.addEventListener("DOMContentLoaded", function () {
    fetchProducts();

    document.getElementById("searchInput").addEventListener("input", function (e) {
        const term = e.target.value.trim().toLowerCase();
        const filtered = allProducts.filter(function (p) {
            return p.name.toLowerCase().includes(term) || (p.description && p.description.toLowerCase().includes(term));
        });
        renderProducts(filtered);
    });

    document.getElementById("closeModalBtn").addEventListener("click", closeCheckoutModal);
    document.getElementById("checkoutModal").addEventListener("click", function (e) {
        if (e.target.id === "checkoutModal") {
            closeCheckoutModal();
        }
    });

    document.getElementById("orderQty").addEventListener("input", updateTotalPrice);
    document.getElementById("checkoutForm").addEventListener("submit", handleCheckoutSubmit);
    document.getElementById("trackForm").addEventListener("submit", handleTrackOrder);

    document.getElementById("chatToggleBtn").addEventListener("click", function () {
        toggleChatDrawer();
    });
    document.getElementById("navChatBtn").addEventListener("click", function () {
        toggleChatDrawer(true);
    });
    document.getElementById("heroChatBtn").addEventListener("click", function () {
        toggleChatDrawer(true);
    });
    document.getElementById("chatCloseBtn").addEventListener("click", function () {
        toggleChatDrawer(false);
    });
    document.getElementById("chatForm").addEventListener("submit", handleChatSubmit);
});