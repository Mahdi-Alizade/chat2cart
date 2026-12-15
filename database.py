import os
import re
import sqlite3
import hashlib
import secrets
import datetime
import config

DB_FILE = getattr(config, "DB_PATH", "chat2cart.db")


def get_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def hash_password(password):
    salt = "chat2cart_v1_"
    return hashlib.sha256((salt + str(password)).encode("utf-8")).hexdigest()


def normalize_tracking_digits(raw_text):
    digit_map = {
        "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4",
        "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9",
        "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
        "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9"
    }
    res = str(raw_text or "").strip()
    for src, dst in digit_map.items():
        res = res.replace(src, dst)
    res = res.replace(" ", "").replace("-", "")
    return res


def normalize_mobile_lookup(raw_phone):
    cleaned = normalize_tracking_digits(raw_phone).replace("+", "")
    if cleaned.startswith("989") and len(cleaned) == 12:
        cleaned = "0" + cleaned[2:]
    return cleaned


def split_csv_options(raw_str):
    if not raw_str:
        return []
    parts = [p.strip() for p in str(raw_str).replace("،", ",").split(",")]
    return [p for p in parts if p != ""]


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS stores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_name TEXT NOT NULL,
            slug TEXT UNIQUE NOT NULL,
            owner_name TEXT DEFAULT '',
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            api_token TEXT UNIQUE NOT NULL,
            telegram_bot_token TEXT DEFAULT '',
            zarinpal_merchant_id TEXT DEFAULT '',
            zarinpal_sandbox INTEGER DEFAULT 1,
            abandoned_cart_minutes INTEGER DEFAULT 30,
            welcome_message TEXT DEFAULT '',
            shipping_fee INTEGER DEFAULT 0,
            free_shipping_threshold INTEGER DEFAULT 0,
            owner_telegram_chat_id TEXT DEFAULT '',
            is_active INTEGER DEFAULT 1,
            plan_type TEXT DEFAULT 'free',
            max_orders_limit INTEGER DEFAULT 100,
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id INTEGER NOT NULL DEFAULT 1,
            name TEXT NOT NULL,
            price INTEGER NOT NULL,
            stock INTEGER NOT NULL DEFAULT 0,
            description TEXT DEFAULT '',
            colors TEXT DEFAULT '',
            sizes TEXT DEFAULT '',
            image_url TEXT DEFAULT '',
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS cart_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id INTEGER NOT NULL DEFAULT 1,
            customer_id TEXT NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1,
            selected_color TEXT DEFAULT '',
            selected_size TEXT DEFAULT '',
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id INTEGER NOT NULL DEFAULT 1,
            customer_id TEXT NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1,
            selected_color TEXT DEFAULT '',
            selected_size TEXT DEFAULT '',
            total_amount INTEGER NOT NULL,
            shipping_cost INTEGER DEFAULT 0,
            discount_code TEXT DEFAULT '',
            discount_amount INTEGER DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'pending',
            fulfillment_status TEXT NOT NULL DEFAULT 'pending_payment',
            tracking_code TEXT DEFAULT '',
            shipped_at TEXT DEFAULT '',
            authority TEXT DEFAULT '',
            ref_id TEXT DEFAULT '',
            recipient_name TEXT DEFAULT '',
            phone_number TEXT DEFAULT '',
            province TEXT DEFAULT '',
            city TEXT DEFAULT '',
            shipping_address TEXT DEFAULT '',
            postal_code TEXT DEFAULT '',
            reminder_sent INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1,
            unit_price INTEGER NOT NULL,
            selected_color TEXT DEFAULT '',
            selected_size TEXT DEFAULT '',
            line_total INTEGER NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS checkout_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id INTEGER NOT NULL DEFAULT 1,
            customer_id TEXT NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1,
            step TEXT NOT NULL,
            selected_color TEXT DEFAULT '',
            selected_size TEXT DEFAULT '',
            recipient_name TEXT DEFAULT '',
            phone_number TEXT DEFAULT '',
            province TEXT DEFAULT '',
            city TEXT DEFAULT '',
            shipping_address TEXT DEFAULT '',
            postal_code TEXT DEFAULT '',
            updated_at TEXT NOT NULL,
            UNIQUE(store_id, customer_id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS discount_codes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id INTEGER NOT NULL DEFAULT 1,
            code TEXT NOT NULL,
            discount_type TEXT NOT NULL DEFAULT 'percent',
            discount_value INTEGER NOT NULL DEFAULT 0,
            max_uses INTEGER NOT NULL DEFAULT 0,
            used_count INTEGER NOT NULL DEFAULT 0,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            UNIQUE(store_id, code)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id INTEGER NOT NULL DEFAULT 1,
            customer_id TEXT NOT NULL,
            role TEXT NOT NULL,
            message_text TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    # Seed default store if none exists
    cur.execute("SELECT COUNT(*) AS cnt FROM stores")
    if cur.fetchone()["cnt"] == 0:
        now_iso = datetime.datetime.utcnow().isoformat()
        cur.execute("""
            INSERT INTO stores (
                id, store_name, slug, owner_name, email, password_hash, api_token,
                telegram_bot_token, zarinpal_merchant_id, zarinpal_sandbox,
                abandoned_cart_minutes, welcome_message, shipping_fee,
                free_shipping_threshold, is_active, plan_type, max_orders_limit, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            1,
            "فروشگاه نمونه Chat2Cart",
            "default",
            "مدیر فروشگاه",
            "admin@chat2cart.ir",
            hash_password("123456"),
            secrets.token_hex(20),
            getattr(config, "TELEGRAM_BOT_TOKEN", ""),
            getattr(config, "ZARINPAL_MERCHANT_ID", ""),
            1 if getattr(config, "ZARINPAL_SANDBOX", True) else 0,
            30,
            "",
            45000,
            1500000,
            1,
            "pro",
            1000,
            now_iso
        ))

    conn.commit()
    conn.close()


# --- Store & Auth Operations ---

def register_store(
    store_name,
    raw_slug,
    owner_name,
    email,
    password,
    telegram_bot_token="",
    zarinpal_merchant_id="",
    zarinpal_sandbox=1
):
    clean_name = str(store_name or "").strip()
    clean_slug = re.sub(r"[^a-z0-9\-]", "", str(raw_slug or "").strip().lower())
    clean_email = str(email or "").strip().lower()

    if len(clean_name) < 2:
        return False, "نام فروشگاه باید حداقل ۲ کاراکتر باشد."
    if len(clean_slug) < 3:
        return False, "نامک انگلیسی فروشگاه باید حداقل ۳ کاراکتر (حروف کوچک انگلیسی، عدد یا خط تیره) باشد."
    if "@" not in clean_email or len(clean_email) < 5:
        return False, "ایمیل وارد شده معتبر نیست."
    if len(str(password or "")) < 6:
        return False, "رمز عبور باید حداقل ۶ کاراکتر باشد."

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("SELECT id FROM stores WHERE slug = ? OR email = ?", (clean_slug, clean_email))
    if cur.fetchone() is not None:
        conn.close()
        return False, "این ایمیل یا نامک فروشگاه قبلاً ثبت شده است."

    now_iso = datetime.datetime.utcnow().isoformat()
    api_token = secrets.token_hex(20)

    cur.execute("""
        INSERT INTO stores (
            store_name, slug, owner_name, email, password_hash, api_token,
            telegram_bot_token, zarinpal_merchant_id, zarinpal_sandbox, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        clean_name,
        clean_slug,
        str(owner_name or "").strip(),
        clean_email,
        hash_password(password),
        api_token,
        str(telegram_bot_token or "").strip(),
        str(zarinpal_merchant_id or "").strip(),
        1 if zarinpal_sandbox else 0,
        now_iso
    ))
    new_id = cur.lastrowid
    conn.commit()
    conn.close()

    return True, {"id": new_id, "slug": clean_slug, "store_name": clean_name}


def authenticate_store(email, password):
    clean_email = str(email or "").strip().lower()
    pwd_hash = hash_password(password)
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM stores WHERE email = ? AND password_hash = ?",
        (clean_email, pwd_hash)
    )
    row = cur.fetchone()
    conn.close()
    return dict(row) if row is not None else None


def get_store_by_id(store_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM stores WHERE id = ?", (store_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row is not None else None


def get_store_by_slug(slug):
    clean_slug = str(slug or "").strip().lower()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM stores WHERE slug = ? AND is_active = 1", (clean_slug,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row is not None else None


def get_all_active_stores():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM stores WHERE is_active = 1 ORDER BY id ASC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def update_store_settings(
    store_id,
    store_name,
    telegram_bot_token="",
    zarinpal_merchant_id="",
    zarinpal_sandbox=True,
    abandoned_cart_minutes=30,
    welcome_message="",
    shipping_fee=0,
    free_shipping_threshold=0,
    owner_telegram_chat_id=""
):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        UPDATE stores
        SET store_name = ?,
            telegram_bot_token = ?,
            zarinpal_merchant_id = ?,
            zarinpal_sandbox = ?,
            abandoned_cart_minutes = ?,
            welcome_message = ?,
            shipping_fee = ?,
            free_shipping_threshold = ?,
            owner_telegram_chat_id = ?
        WHERE id = ?
    """, (
        str(store_name or "").strip(),
        str(telegram_bot_token or "").strip(),
        str(zarinpal_merchant_id or "").strip(),
        1 if zarinpal_sandbox else 0,
        max(5, int(abandoned_cart_minutes or 30)),
        str(welcome_message or "").strip(),
        max(0, int(shipping_fee or 0)),
        max(0, int(free_shipping_threshold or 0)),
        str(owner_telegram_chat_id or "").strip(),
        store_id
    ))
    updated = cur.rowcount > 0
    conn.commit()
    conn.close()
    return updated


def check_store_can_accept_order(store_id):
    store = get_store_by_id(store_id)
    if store is None or not store["is_active"]:
        return False, "این فروشگاه در حال حاضر غیرفعال است."

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) AS cnt FROM orders WHERE store_id = ?", (store_id,))
    total_orders = cur.fetchone()["cnt"]
    conn.close()

    limit = store.get("max_orders_limit", 100) or 100
    if total_orders >= limit:
        return False, "سقف ثبت سفارش پلن فعلی این فروشگاه تکمیل شده است."
    return True, ""


def calculate_shipping_cost(store, items_amount):
    if store is None:
        return 0
    fee = max(0, int(store.get("shipping_fee", 0) or 0))
    threshold = max(0, int(store.get("free_shipping_threshold", 0) or 0))
    if fee == 0:
        return 0
    if threshold > 0 and items_amount >= threshold:
        return 0
    return fee


# --- Products Operations ---

def enrich_product_row(row):
    item = dict(row)
    item["color_list"] = split_csv_options(item.get("colors", ""))
    item["size_list"] = split_csv_options(item.get("sizes", ""))
    return item


def get_all_products(store_id=1):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM products WHERE store_id = ? ORDER BY id DESC", (store_id,))
    rows = [enrich_product_row(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_product_by_id(product_id, store_id=1):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM products WHERE id = ? AND store_id = ?", (product_id, store_id))
    row = cur.fetchone()
    conn.close()
    return enrich_product_row(row) if row is not None else None


def add_product(name, price, stock, description="", colors="", sizes="", store_id=1, image_url=""):
    conn = get_connection()
    cur = conn.cursor()
    now_iso = datetime.datetime.utcnow().isoformat()
    cur.execute("""
        INSERT INTO products (store_id, name, price, stock, description, colors, sizes, image_url, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (store_id, name, int(price), int(stock), description, colors, sizes, image_url, now_iso))
    new_id = cur.lastrowid
    conn.commit()
    conn.close()
    return new_id


def update_product_stock(product_id, new_stock, store_id=1):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE products SET stock = ? WHERE id = ? AND store_id = ?",
        (int(new_stock), product_id, store_id)
    )
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok


def delete_product(product_id, store_id=1):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM products WHERE id = ? AND store_id = ?", (product_id, store_id))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok


# --- Multi-Item Shopping Cart Operations ---

def add_item_to_cart(store_id, customer_id, product_id, quantity=1, selected_color="", selected_size=""):
    qty = int(quantity or 0)
    if qty <= 0:
        return False, "تعداد کالا باید حداقل ۱ عدد باشد."

    product = get_product_by_id(product_id, store_id=store_id)
    if product is None:
        return False, "محصول مورد نظر در فروشگاه یافت نشد."
    if product["stock"] <= 0:
        return False, f"متاسفانه موجودی «{product['name']}» به اتمام رسیده است."

    clean_color = str(selected_color or "").strip()
    clean_size = str(selected_size or "").strip()

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT id, quantity FROM cart_items
        WHERE store_id = ? AND customer_id = ? AND product_id = ?
          AND selected_color = ? AND selected_size = ?
    """, (store_id, str(customer_id), product_id, clean_color, clean_size))
    existing = cur.fetchone()

    existing_qty = existing["quantity"] if existing is not None else 0
    new_total_qty = existing_qty + qty

    if new_total_qty > product["stock"]:
        conn.close()
        return False, f"موجودی انبار برای «{product['name']}» فقط {product['stock']} عدد است."

    if existing is not None:
        cur.execute("UPDATE cart_items SET quantity = ? WHERE id = ?", (new_total_qty, existing["id"]))
        cart_item_id = existing["id"]
    else:
        now_iso = datetime.datetime.utcnow().isoformat()
        cur.execute("""
            INSERT INTO cart_items (store_id, customer_id, product_id, quantity, selected_color, selected_size, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (store_id, str(customer_id), product_id, qty, clean_color, clean_size, now_iso))
        cart_item_id = cur.lastrowid

    conn.commit()
    conn.close()
    return True, cart_item_id


def get_customer_cart(store_id, customer_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT c.id, c.store_id, c.customer_id, c.product_id, c.quantity,
               c.selected_color, c.selected_size, c.created_at,
               p.name AS product_name, p.price AS unit_price, p.stock AS current_stock, p.image_url
        FROM cart_items c
        JOIN products p ON p.id = c.product_id
        WHERE c.store_id = ? AND c.customer_id = ?
        ORDER BY c.id ASC
    """, (store_id, str(customer_id)))
    rows = cur.fetchall()
    conn.close()

    items = []
    for r in rows:
        d = dict(r)
        d["line_total"] = d["unit_price"] * d["quantity"]
        items.append(d)
    return items


def remove_cart_item(store_id, customer_id, cart_item_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM cart_items WHERE id = ? AND store_id = ? AND customer_id = ?",
        (cart_item_id, store_id, str(customer_id))
    )
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok


def clear_customer_cart(store_id, customer_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM cart_items WHERE store_id = ? AND customer_id = ?",
        (store_id, str(customer_id))
    )
    conn.commit()
    conn.close()


# --- Checkout Session Operations ---

def start_checkout_session(customer_id, product_id, quantity=1, initial_step="ask_color", store_id=1):
    conn = get_connection()
    cur = conn.cursor()
    now_iso = datetime.datetime.utcnow().isoformat()
    cur.execute("DELETE FROM checkout_sessions WHERE store_id = ? AND customer_id = ?", (store_id, str(customer_id)))
    cur.execute("""
        INSERT INTO checkout_sessions (
            store_id, customer_id, product_id, quantity, step, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?)
    """, (store_id, str(customer_id), int(product_id), int(quantity), initial_step, now_iso))
    conn.commit()
    conn.close()


def get_checkout_session(customer_id, store_id=1):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM checkout_sessions WHERE store_id = ? AND customer_id = ?",
        (store_id, str(customer_id))
    )
    row = cur.fetchone()
    conn.close()
    return dict(row) if row is not None else None


def update_checkout_step(customer_id, next_step, field_name, field_value, store_id=1):
    allowed_fields = {
        "selected_color", "selected_size", "quantity",
        "recipient_name", "phone_number", "province",
        "city", "shipping_address", "postal_code"
    }
    if field_name not in allowed_fields:
        return False

    conn = get_connection()
    cur = conn.cursor()
    now_iso = datetime.datetime.utcnow().isoformat()
    sql = f"UPDATE checkout_sessions SET step = ?, {field_name} = ?, updated_at = ? WHERE store_id = ? AND customer_id = ?"
    cur.execute(sql, (next_step, field_value, now_iso, store_id, str(customer_id)))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok


def clear_checkout_session(customer_id, store_id=1):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM checkout_sessions WHERE store_id = ? AND customer_id = ?", (store_id, str(customer_id)))
    conn.commit()
    conn.close()


# --- Orders & Order Items Operations ---

def create_order_from_cart(
    customer_id,
    cart_items,
    total_amount,
    recipient_name,
    phone_number,
    province,
    city,
    shipping_address,
    postal_code,
    store_id=1,
    discount_code="",
    discount_amount=0,
    shipping_cost=0
):
    first_item = cart_items[0]
    total_units = sum(it["quantity"] for it in cart_items)

    conn = get_connection()
    cur = conn.cursor()
    now_iso = datetime.datetime.utcnow().isoformat()

    cur.execute("""
        INSERT INTO orders (
            store_id, customer_id, product_id, quantity, selected_color, selected_size,
            total_amount, shipping_cost, discount_code, discount_amount,
            status, fulfillment_status, recipient_name, phone_number,
            province, city, shipping_address, postal_code, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', 'pending_payment', ?, ?, ?, ?, ?, ?, ?)
    """, (
        store_id,
        str(customer_id),
        first_item["product_id"],
        total_units,
        first_item.get("selected_color", ""),
        first_item.get("selected_size", ""),
        int(total_amount),
        int(shipping_cost),
        str(discount_code or ""),
        int(discount_amount),
        recipient_name,
        phone_number,
        province,
        city,
        shipping_address,
        postal_code,
        now_iso
    ))
    order_id = cur.lastrowid

    for it in cart_items:
        cur.execute("""
            INSERT INTO order_items (
                order_id, product_id, product_name, quantity, unit_price,
                selected_color, selected_size, line_total
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            order_id,
            it["product_id"],
            it["product_name"],
            it["quantity"],
            it["unit_price"],
            it.get("selected_color", ""),
            it.get("selected_size", ""),
            it["line_total"]
        ))

    if discount_code:
        cur.execute(
            "UPDATE discount_codes SET used_count = used_count + 1 WHERE store_id = ? AND code = ?",
            (store_id, discount_code)
        )

    conn.commit()
    conn.close()
    return order_id


def get_order_items(order_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM order_items WHERE order_id = ? ORDER BY id ASC", (order_id,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def enrich_order_with_items(order_dict):
    items = get_order_items(order_dict["id"])
    order_dict["items"] = items
    if len(items) > 0:
        parts = [f"{it['product_name']} ({it['quantity']})" for it in items]
        order_dict["items_summary"] = " + ".join(parts)
    else:
        order_dict["items_summary"] = ""
    return order_dict


def get_order_by_id(order_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
    row = cur.fetchone()
    conn.close()
    if row is None:
        return None
    return enrich_order_with_items(dict(row))


def get_order_by_authority(authority):
    if not authority:
        return None
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM orders WHERE authority = ?", (authority,))
    row = cur.fetchone()
    conn.close()
    if row is None:
        return None
    return enrich_order_with_items(dict(row))


def set_order_authority(order_id, authority):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE orders SET authority = ? WHERE id = ?", (authority, order_id))
    conn.commit()
    conn.close()


def mark_order_paid_and_reduce_stock(order_id, ref_id):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
    order_row = cur.fetchone()
    if order_row is None:
        conn.close()
        return False

    if order_row["status"] == "paid":
        conn.close()
        return True

    cur.execute("""
        UPDATE orders
        SET status = 'paid',
            fulfillment_status = 'preparing',
            ref_id = ?
        WHERE id = ?
    """, (str(ref_id), order_id))

    cur.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,))
    items = cur.fetchall()

    if len(items) > 0:
        for it in items:
            cur.execute(
                "UPDATE products SET stock = MAX(0, stock - ?) WHERE id = ?",
                (it["quantity"], it["product_id"])
            )
    else:
        cur.execute(
            "UPDATE products SET stock = MAX(0, stock - ?) WHERE id = ?",
            (order_row["quantity"], order_row["product_id"])
        )

    conn.commit()
    conn.close()
    return True


def get_all_orders(store_id=1):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM orders WHERE store_id = ? ORDER BY id DESC", (store_id,))
    rows = [enrich_order_with_items(dict(r)) for r in cur.fetchall()]
    conn.close()
    return rows


def update_order_fulfillment(order_id, store_id, fulfillment_status, tracking_code=""):
    valid_statuses = {"preparing", "shipped", "delivered"}
    if fulfillment_status not in valid_statuses:
        return False, "وضعیت ارسال نامعتبر است."

    clean_tracking = normalize_tracking_digits(tracking_code)
    if fulfillment_status == "shipped" and len(clean_tracking) < 5:
        return False, "برای ثبت وضعیت ارسال‌شده، وارد کردن کد رهگیری پستی الزامی است."

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM orders WHERE id = ? AND store_id = ?", (order_id, store_id))
    row = cur.fetchone()
    if row is None:
        conn.close()
        return False, "سفارش یافت نشد."

    if row["status"] != "paid":
        conn.close()
        return False, "تنها سفارش‌های پرداخت‌شده قابل ارسال هستند."

    shipped_at = datetime.datetime.utcnow().isoformat() if fulfillment_status == "shipped" else row["shipped_at"]
    final_tracking = clean_tracking if clean_tracking != "" else row["tracking_code"]

    cur.execute("""
        UPDATE orders
        SET fulfillment_status = ?,
            tracking_code = ?,
            shipped_at = ?
        WHERE id = ? AND store_id = ?
    """, (fulfillment_status, final_tracking, shipped_at, order_id, store_id))
    conn.commit()
    conn.close()

    return True, get_order_by_id(order_id)


def lookup_order_by_id_and_phone(store_id, order_id, raw_phone):
    clean_phone = normalize_mobile_lookup(raw_phone)
    if len(clean_phone) != 11 or not clean_phone.startswith("09"):
        return None

    order = get_order_by_id(order_id)
    if order is None or order["store_id"] != store_id:
        return None

    stored_phone = normalize_mobile_lookup(order.get("phone_number", ""))
    if stored_phone != clean_phone:
        return None

    items = order.get("items") or []
    if len(items) == 0:
        prod = get_product_by_id(order["product_id"], store_id=store_id)
        prod_name = prod["name"] if prod is not None else "محصول"
        items = [{
            "product_name": prod_name,
            "quantity": order["quantity"],
            "selected_color": order.get("selected_color", ""),
            "selected_size": order.get("selected_size", ""),
            "line_total": order["total_amount"]
        }]

    raw_name = str(order.get("recipient_name", "")).strip()
    masked_name = raw_name if len(raw_name) <= 4 else (raw_name[:3] + "***" + raw_name[-2:])

    return {
        "id": order["id"],
        "status": order["status"],
        "fulfillment_status": order["fulfillment_status"],
        "tracking_code": order["tracking_code"],
        "shipped_at": order["shipped_at"],
        "total_amount": order["total_amount"],
        "shipping_cost": order["shipping_cost"],
        "discount_amount": order["discount_amount"],
        "ref_id": order["ref_id"],
        "recipient_name": masked_name,
        "province": order["province"],
        "city": order["city"],
        "items": items
    }


# --- Discount Codes Operations ---

def create_discount_code(store_id, raw_code, discount_type, discount_value, max_uses=0):
    clean_code = str(raw_code or "").strip().upper()
    if len(clean_code) < 3:
        return False, "کد تخفیف باید حداقل ۳ کاراکتر باشد."
    if discount_type not in ("percent", "fixed"):
        return False, "نوع تخفیف نامعتبر است."
    val = int(discount_value or 0)
    if val <= 0:
        return False, "مقدار تخفیف باید بیشتر از صفر باشد."
    if discount_type == "percent" and val > 95:
        return False, "تخفیف درصدی نمی‌تواند بیشتر از ۹۵٪ باشد."

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM discount_codes WHERE store_id = ? AND code = ?", (store_id, clean_code))
    if cur.fetchone() is not None:
        conn.close()
        return False, "این کد تخفیف قبلاً ثبت شده است."

    now_iso = datetime.datetime.utcnow().isoformat()
    cur.execute("""
        INSERT INTO discount_codes (store_id, code, discount_type, discount_value, max_uses, used_count, is_active, created_at)
        VALUES (?, ?, ?, ?, ?, 0, 1, ?)
    """, (store_id, clean_code, discount_type, val, max(0, int(max_uses or 0)), now_iso))
    new_id = cur.lastrowid
    conn.commit()
    conn.close()
    return True, new_id


def get_store_discount_codes(store_id=1):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM discount_codes WHERE store_id = ? ORDER BY id DESC", (store_id,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def validate_discount_code(store_id, raw_code, subtotal_amount):
    clean_code = str(raw_code or "").strip().upper()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT * FROM discount_codes WHERE store_id = ? AND code = ? AND is_active = 1",
        (store_id, clean_code)
    )
    row = cur.fetchone()
    conn.close()

    if row is None:
        return {"ok": False, "message": "کد تخفیف وارد شده معتبر یا فعال نیست."}

    d = dict(row)
    if d["max_uses"] > 0 and d["used_count"] >= d["max_uses"]:
        return {"ok": False, "message": "سقف استفاده از این کد تخفیف به پایان رسیده است."}

    if d["discount_type"] == "percent":
        disc_amount = int((subtotal_amount * d["discount_value"]) / 100)
    else:
        disc_amount = min(subtotal_amount, d["discount_value"])

    final_amount = max(1000, subtotal_amount - disc_amount)
    return {
        "ok": True,
        "code": d["code"],
        "discount_amount": disc_amount,
        "final_amount": final_amount
    }


def toggle_discount_code(code_id, store_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE discount_codes SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END WHERE id = ? AND store_id = ?",
        (code_id, store_id)
    )
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok


def delete_discount_code(code_id, store_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM discount_codes WHERE id = ? AND store_id = ?", (code_id, store_id))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok


# --- Chat Logs & Abandoned Cart Reminders ---

def save_chat_message(customer_id, role, message_text, store_id=1):
    conn = get_connection()
    cur = conn.cursor()
    now_iso = datetime.datetime.utcnow().isoformat()
    cur.execute("""
        INSERT INTO chat_messages (store_id, customer_id, role, message_text, created_at)
        VALUES (?, ?, ?, ?, ?)
    """, (store_id, str(customer_id), role, str(message_text), now_iso))
    conn.commit()
    conn.close()


def get_recent_chat_history(customer_id, limit=8, store_id=1):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT role, message_text FROM chat_messages
        WHERE store_id = ? AND customer_id = ?
        ORDER BY id DESC LIMIT ?
    """, (store_id, str(customer_id), limit))
    rows = cur.fetchall()
    conn.close()

    history = []
    for r in reversed(rows):
        history.append({"role": r["role"], "content": r["message_text"]})
    return history


def get_store_chat_threads(store_id=1):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT customer_id, MAX(id) AS last_id
        FROM chat_messages
        WHERE store_id = ?
        GROUP BY customer_id
        ORDER BY last_id DESC
        LIMIT 50
    """, (store_id,))
    thread_rows = cur.fetchall()

    threads = []
    for tr in thread_rows:
        cur.execute("SELECT message_text, created_at FROM chat_messages WHERE id = ?", (tr["last_id"],))
        msg_row = cur.fetchone()
        cid = tr["customer_id"]
        channel = "تلگرام" if str(cid).startswith("tg_") else "وب‌سایت"
        threads.append({
            "customer_id": cid,
            "channel": channel,
            "last_message": msg_row["message_text"] if msg_row else "",
            "updated_at": msg_row["created_at"] if msg_row else ""
        })
    conn.close()
    return threads


def get_full_chat_thread(store_id, customer_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT role, message_text, created_at
        FROM chat_messages
        WHERE store_id = ? AND customer_id = ?
        ORDER BY id ASC
    """, (store_id, str(customer_id)))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_abandoned_pending_orders(store_id, minutes_threshold):
    cutoff = (datetime.datetime.utcnow() - datetime.timedelta(minutes=minutes_threshold)).isoformat()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT * FROM orders
        WHERE store_id = ?
          AND status = 'pending'
          AND reminder_sent = 0
          AND created_at <= ?
        ORDER BY id ASC
    """, (store_id, cutoff))
    rows = [enrich_order_with_items(dict(r)) for r in cur.fetchall()]
    conn.close()
    return rows


def mark_order_reminder_sent(order_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE orders SET reminder_sent = 1 WHERE id = ?", (order_id,))
    conn.commit()
    conn.close()


# --- Super Admin Operations ---

def get_super_admin_overview():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM stores ORDER BY id ASC")
    stores = [dict(r) for r in cur.fetchall()]

    total_gmv = 0
    total_paid_orders = 0

    for st in stores:
        cur.execute(
            "SELECT COUNT(*) AS cnt, COALESCE(SUM(total_amount), 0) AS rev FROM orders WHERE store_id = ? AND status = 'paid'",
            (st["id"],)
        )
        agg = cur.fetchone()
        st["paid_orders_count"] = agg["cnt"]
        st["store_revenue"] = agg["rev"]
        total_gmv += agg["rev"]
        total_paid_orders += agg["cnt"]

    conn.close()
    return {
        "total_stores": len(stores),
        "total_gmv": total_gmv,
        "total_paid_orders": total_paid_orders,
        "stores": stores
    }


def update_store_plan_and_status(store_id, is_active, plan_type, max_orders_limit):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        UPDATE stores
        SET is_active = ?, plan_type = ?, max_orders_limit = ?
        WHERE id = ?
    """, (1 if is_active else 0, str(plan_type), max(1, int(max_orders_limit)), store_id))
    ok = cur.rowcount > 0
    conn.commit()
    conn.close()
    return ok, "" if ok else "فروشگاه یافت نشد."