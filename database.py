import os
import re
import hmac
import sqlite3
import hashlib
import secrets
import datetime
import config

DB_FILE = getattr(config, "DB_PATH", "chat2cart.db")
PBKDF2_ITERATIONS = 310_000


def _utc_now():
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def _utc_now_iso():
    return _utc_now().isoformat()


def get_connection():
    conn = sqlite3.connect(DB_FILE, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _legacy_hash_password(password):
    salt = "chat2cart_v1_"
    return hashlib.sha256((salt + str(password)).encode("utf-8")).hexdigest()


def hash_password(password):
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        str(password).encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password, stored_hash):
    """
    Returns (is_valid, needs_rehash).
    Transparently supports legacy SHA-256 hashes and upgrades them on login.
    """
    if not stored_hash:
        return False, False

    stored_str = str(stored_hash)
    if stored_str.startswith("pbkdf2_sha256$"):
        parts = stored_str.split("$")
        if len(parts) != 4:
            return False, False
        try:
            iters = int(parts[1])
            salt = bytes.fromhex(parts[2])
            expected_hex = parts[3]
        except ValueError:
            return False, False

        dk = hashlib.pbkdf2_hmac(
            "sha256",
            str(password).encode("utf-8"),
            salt,
            iters
        )
        is_ok = hmac.compare_digest(
            dk.hex().encode("utf-8"),
            expected_hex.encode("utf-8")
        )
        return is_ok, (is_ok and iters < PBKDF2_ITERATIONS)

    legacy_hex = _legacy_hash_password(password)
    is_ok = hmac.compare_digest(
        legacy_hex.encode("utf-8"),
        stored_str.encode("utf-8")
    )
    return is_ok, is_ok


def hash_session_token(raw_token):
    return hashlib.sha256(str(raw_token).encode("utf-8")).hexdigest()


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


def gregorian_to_jalali(gy, gm, gd):
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = (
        355666 + (365 * gy)
        + ((gy2 + 3) // 4)
        - ((gy2 + 99) // 100)
        + ((gy2 + 399) // 400)
        + gd + g_d_m[gm - 1]
    )
    jy = -1595 + (33 * (days // 12053))
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm = 1 + (days // 31)
        jd = 1 + (days % 31)
    else:
        jm = 7 + ((days - 186) // 30)
        jd = 1 + ((days - 186) % 30)
    return jy, jm, jd


def format_jalali_pair(date_obj):
    jy, jm, jd = gregorian_to_jalali(date_obj.year, date_obj.month, date_obj.day)
    return f"{jy:04d}/{jm:02d}/{jd:02d}", f"{jm:02d}/{jd:02d}"


def iso_to_jalali(iso_str):
    if not iso_str:
        return ""
    try:
        date_part = str(iso_str)[:10]
        parts = date_part.split("-")
        if len(parts) != 3:
            return ""
        d_obj = datetime.date(int(parts[0]), int(parts[1]), int(parts[2]))
        full_str, _ = format_jalali_pair(d_obj)
        return full_str
    except Exception:
        return ""


def init_db():
    conn = get_connection()
    try:
        try:
            conn.execute("PRAGMA journal_mode = WAL")
        except sqlite3.Error:
            pass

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
            CREATE TABLE IF NOT EXISTS auth_sessions (
                token_hash TEXT PRIMARY KEY,
                role TEXT NOT NULL,
                store_id INTEGER,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL
            )
        """)

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_auth_sessions_expires_at
            ON auth_sessions (expires_at)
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

        cur.execute("""
            CREATE TABLE IF NOT EXISTS product_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                store_id INTEGER NOT NULL DEFAULT 1,
                product_id INTEGER NOT NULL,
                order_id INTEGER NOT NULL,
                customer_name TEXT NOT NULL,
                phone_number TEXT NOT NULL,
                rating INTEGER NOT NULL CHECK(rating >= 1 AND rating <= 5),
                comment TEXT DEFAULT '',
                seller_reply TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                UNIQUE(order_id, product_id)
            )
        """)

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_reviews_store_product_status
            ON product_reviews (store_id, product_id, status)
        """)

        # Seed default store only on a fresh empty database
        cur.execute("SELECT COUNT(*) AS cnt FROM stores")
        if cur.fetchone()["cnt"] == 0:
            seed_pwd = os.getenv("DEFAULT_ADMIN_PASSWORD", "").strip()
            if not seed_pwd:
                seed_pwd = secrets.token_urlsafe(12)
                print(
                    f"[SECURITY] Default store seeded. Email: admin@chat2cart.ir | "
                    f"Temporary password: {seed_pwd} (set DEFAULT_ADMIN_PASSWORD in .env to customize)"
                )

            now_iso = _utc_now_iso()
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
                hash_password(seed_pwd),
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
    finally:
        conn.close()


# --- Persistent Auth Session Operations ---

def cleanup_expired_auth_sessions():
    now_iso = _utc_now_iso()
    conn = get_connection()
    try:
        conn.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (now_iso,))
        conn.commit()
    finally:
        conn.close()


def create_auth_session(role, store_id=None, ttl_hours=168):
    now_dt = _utc_now()
    expires_dt = now_dt + datetime.timedelta(hours=max(1, int(ttl_hours)))
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_session_token(raw_token)

    conn = get_connection()
    try:
        conn.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (now_dt.isoformat(),))
        conn.execute("""
            INSERT INTO auth_sessions (token_hash, role, store_id, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?)
        """, (token_hash, str(role), store_id, now_dt.isoformat(), expires_dt.isoformat()))
        conn.commit()
    finally:
        conn.close()

    return raw_token


def get_auth_session(raw_token, expected_role):
    if not raw_token:
        return None
    token_hash = hash_session_token(raw_token)
    now_iso = _utc_now_iso()

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM auth_sessions WHERE token_hash = ? AND role = ?",
            (token_hash, str(expected_role))
        )
        row = cur.fetchone()
        if row is None:
            return None
        if row["expires_at"] <= now_iso:
            conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (token_hash,))
            conn.commit()
            return None
        return dict(row)
    finally:
        conn.close()


def delete_auth_session(raw_token):
    if not raw_token:
        return
    token_hash = hash_session_token(raw_token)
    conn = get_connection()
    try:
        conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (token_hash,))
        conn.commit()
    finally:
        conn.close()


def revoke_store_sessions(store_id):
    conn = get_connection()
    try:
        conn.execute(
            "DELETE FROM auth_sessions WHERE role = 'seller' AND store_id = ?",
            (int(store_id),)
        )
        conn.commit()
    finally:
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

    now_iso = _utc_now_iso()
    api_token = secrets.token_hex(20)
    pwd_hash = hash_password(password)

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id FROM stores WHERE slug = ? OR email = ?", (clean_slug, clean_email))
        if cur.fetchone() is not None:
            return False, "این ایمیل یا نامک فروشگاه قبلاً ثبت شده است."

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
            pwd_hash,
            api_token,
            str(telegram_bot_token or "").strip(),
            str(zarinpal_merchant_id or "").strip(),
            1 if zarinpal_sandbox else 0,
            now_iso
        ))
        new_id = cur.lastrowid
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        return False, "این ایمیل یا نامک فروشگاه قبلاً ثبت شده است."
    finally:
        conn.close()

    return True, {"id": new_id, "slug": clean_slug, "store_name": clean_name}


def authenticate_store(email, password):
    clean_email = str(email or "").strip().lower()
    if not clean_email or not password:
        return None

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM stores WHERE email = ?", (clean_email,))
        row = cur.fetchone()
        if row is None:
            return None

        is_valid, needs_rehash = verify_password(password, row["password_hash"])
        if not is_valid:
            return None

        store_dict = dict(row)
        if needs_rehash:
            new_hash = hash_password(password)
            conn.execute(
                "UPDATE stores SET password_hash = ? WHERE id = ?",
                (new_hash, store_dict["id"])
            )
            conn.commit()
            store_dict["password_hash"] = new_hash

        return store_dict
    finally:
        conn.close()


def get_store_by_id(store_id):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM stores WHERE id = ?", (store_id,))
        row = cur.fetchone()
        return dict(row) if row is not None else None
    finally:
        conn.close()


def get_store_by_slug(slug):
    clean_slug = str(slug or "").strip().lower()
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM stores WHERE slug = ? AND is_active = 1", (clean_slug,))
        row = cur.fetchone()
        return dict(row) if row is not None else None
    finally:
        conn.close()


def get_all_active_stores():
    """
    Internal use only (e.g., telegram_bot / cart_reminder polling).
    Do NOT expose directly through public API routes; use get_public_stores().
    """
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM stores WHERE is_active = 1 ORDER BY id ASC")
        return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def get_public_stores():
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, store_name, slug, owner_name, welcome_message,
                   shipping_fee, free_shipping_threshold
            FROM stores
            WHERE is_active = 1
            ORDER BY id ASC
        """)
        return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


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
    try:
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
        return updated
    finally:
        conn.close()


def check_store_can_accept_order(store_id):
    store = get_store_by_id(store_id)
    if store is None or not store["is_active"]:
        return False, "این فروشگاه در حال حاضر غیرفعال است."

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) AS cnt FROM orders WHERE store_id = ?", (store_id,))
        total_orders = cur.fetchone()["cnt"]
    finally:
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

def enrich_product_row(row, rating_stats=None):
    item = dict(row)
    item["color_list"] = split_csv_options(item.get("colors", ""))
    item["size_list"] = split_csv_options(item.get("sizes", ""))
    if rating_stats is not None:
        item["avg_rating"] = rating_stats.get("avg_rating", 0.0)
        item["review_count"] = rating_stats.get("review_count", 0)
    else:
        item["avg_rating"] = 0.0
        item["review_count"] = 0
    return item


def get_all_products(store_id=1):
    stats_map = get_product_rating_stats_map(store_id=store_id)
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM products WHERE store_id = ? ORDER BY id DESC", (store_id,))
        return [enrich_product_row(r, stats_map.get(r["id"])) for r in cur.fetchall()]
    finally:
        conn.close()


def get_product_by_id(product_id, store_id=1):
    stats_map = get_product_rating_stats_map(store_id=store_id, product_id=product_id)
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM products WHERE id = ? AND store_id = ?", (product_id, store_id))
        row = cur.fetchone()
        return enrich_product_row(row, stats_map.get(product_id)) if row is not None else None
    finally:
        conn.close()


def add_product(name, price, stock, description="", colors="", sizes="", store_id=1, image_url=""):
    conn = get_connection()
    try:
        cur = conn.cursor()
        now_iso = _utc_now_iso()
        cur.execute("""
            INSERT INTO products (store_id, name, price, stock, description, colors, sizes, image_url, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (store_id, name, int(price), int(stock), description, colors, sizes, image_url, now_iso))
        new_id = cur.lastrowid
        conn.commit()
        return new_id
    finally:
        conn.close()


def update_product_stock(product_id, new_stock, store_id=1):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "UPDATE products SET stock = ? WHERE id = ? AND store_id = ?",
            (int(new_stock), product_id, store_id)
        )
        ok = cur.rowcount > 0
        conn.commit()
        return ok
    finally:
        conn.close()


def delete_product(product_id, store_id=1):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM products WHERE id = ? AND store_id = ?", (product_id, store_id))
        ok = cur.rowcount > 0
        conn.commit()
        return ok
    finally:
        conn.close()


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
    try:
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
            return False, f"موجودی انبار برای «{product['name']}» فقط {product['stock']} عدد است."

        if existing is not None:
            cur.execute("UPDATE cart_items SET quantity = ? WHERE id = ?", (new_total_qty, existing["id"]))
            cart_item_id = existing["id"]
        else:
            now_iso = _utc_now_iso()
            cur.execute("""
                INSERT INTO cart_items (store_id, customer_id, product_id, quantity, selected_color, selected_size, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (store_id, str(customer_id), product_id, qty, clean_color, clean_size, now_iso))
            cart_item_id = cur.lastrowid

        conn.commit()
        return True, cart_item_id
    finally:
        conn.close()


def get_customer_cart(store_id, customer_id):
    conn = get_connection()
    try:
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
    finally:
        conn.close()

    items = []
    for r in rows:
        d = dict(r)
        d["line_total"] = d["unit_price"] * d["quantity"]
        items.append(d)
    return items


def remove_cart_item(store_id, customer_id, cart_item_id):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "DELETE FROM cart_items WHERE id = ? AND store_id = ? AND customer_id = ?",
            (cart_item_id, store_id, str(customer_id))
        )
        ok = cur.rowcount > 0
        conn.commit()
        return ok
    finally:
        conn.close()


def clear_customer_cart(store_id, customer_id):
    conn = get_connection()
    try:
        conn.execute(
            "DELETE FROM cart_items WHERE store_id = ? AND customer_id = ?",
            (store_id, str(customer_id))
        )
        conn.commit()
    finally:
        conn.close()


# --- Checkout Session Operations ---

def start_checkout_session(customer_id, product_id, quantity=1, initial_step="ask_color", store_id=1):
    conn = get_connection()
    try:
        now_iso = _utc_now_iso()
        conn.execute("DELETE FROM checkout_sessions WHERE store_id = ? AND customer_id = ?", (store_id, str(customer_id)))
        conn.execute("""
            INSERT INTO checkout_sessions (
                store_id, customer_id, product_id, quantity, step, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
        """, (store_id, str(customer_id), int(product_id), int(quantity), initial_step, now_iso))
        conn.commit()
    finally:
        conn.close()


def get_checkout_session(customer_id, store_id=1):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM checkout_sessions WHERE store_id = ? AND customer_id = ?",
            (store_id, str(customer_id))
        )
        row = cur.fetchone()
        return dict(row) if row is not None else None
    finally:
        conn.close()


def update_checkout_step(customer_id, next_step, field_name, field_value, store_id=1):
    allowed_fields = {
        "selected_color", "selected_size", "quantity",
        "recipient_name", "phone_number", "province",
        "city", "shipping_address", "postal_code"
    }
    if field_name not in allowed_fields:
        return False

    conn = get_connection()
    try:
        cur = conn.cursor()
        now_iso = _utc_now_iso()
        sql = f"UPDATE checkout_sessions SET step = ?, {field_name} = ?, updated_at = ? WHERE store_id = ? AND customer_id = ?"
        cur.execute(sql, (next_step, field_value, now_iso, store_id, str(customer_id)))
        ok = cur.rowcount > 0
        conn.commit()
        return ok
    finally:
        conn.close()


def clear_checkout_session(customer_id, store_id=1):
    conn = get_connection()
    try:
        conn.execute("DELETE FROM checkout_sessions WHERE store_id = ? AND customer_id = ?", (store_id, str(customer_id)))
        conn.commit()
    finally:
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
    try:
        cur = conn.cursor()
        now_iso = _utc_now_iso()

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
            cur.execute("""
                UPDATE discount_codes
                SET used_count = used_count + 1
                WHERE store_id = ? AND code = ?
                  AND (max_uses = 0 OR used_count < max_uses)
            """, (store_id, discount_code))

        conn.commit()
        return order_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_order_items(order_id):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM order_items WHERE order_id = ? ORDER BY id ASC", (order_id,))
        return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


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
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM orders WHERE id = ?", (order_id,))
        row = cur.fetchone()
    finally:
        conn.close()

    if row is None:
        return None
    return enrich_order_with_items(dict(row))


def get_order_by_authority(authority):
    if not authority:
        return None
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM orders WHERE authority = ?", (authority,))
        row = cur.fetchone()
    finally:
        conn.close()

    if row is None:
        return None
    return enrich_order_with_items(dict(row))


def set_order_authority(order_id, authority):
    conn = get_connection()
    try:
        conn.execute("UPDATE orders SET authority = ? WHERE id = ?", (authority, order_id))
        conn.commit()
    finally:
        conn.close()


def mark_order_paid_and_reduce_stock(order_id, ref_id):
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.cursor()

        cur.execute("SELECT id, product_id, quantity, status FROM orders WHERE id = ?", (order_id,))
        order_row = cur.fetchone()
        if order_row is None:
            conn.rollback()
            return False

        if order_row["status"] == "paid":
            conn.rollback()
            return True

        cur.execute("""
            UPDATE orders
            SET status = 'paid',
                fulfillment_status = 'preparing',
                ref_id = ?
            WHERE id = ? AND status != 'paid'
        """, (str(ref_id), order_id))

        if cur.rowcount == 0:
            conn.rollback()
            return True

        cur.execute("SELECT product_id, quantity FROM order_items WHERE order_id = ?", (order_id,))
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
        return True
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_all_orders(store_id=1):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM orders WHERE store_id = ? ORDER BY id DESC", (store_id,))
        rows = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    return [enrich_order_with_items(r) for r in rows]


def update_order_fulfillment(order_id, store_id, fulfillment_status, tracking_code=""):
    valid_statuses = {"preparing", "shipped", "delivered"}
    if fulfillment_status not in valid_statuses:
        return False, "وضعیت ارسال نامعتبر است."

    clean_tracking = normalize_tracking_digits(tracking_code)
    if fulfillment_status == "shipped" and len(clean_tracking) < 5:
        return False, "برای ثبت وضعیت ارسال‌شده، وارد کردن کد رهگیری پستی الزامی است."

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM orders WHERE id = ? AND store_id = ?", (order_id, store_id))
        row = cur.fetchone()
        if row is None:
            return False, "سفارش یافت نشد."

        if row["status"] != "paid":
            return False, "تنها سفارش‌های پرداخت‌شده قابل ارسال هستند."

        shipped_at = _utc_now_iso() if fulfillment_status == "shipped" else row["shipped_at"]
        final_tracking = clean_tracking if clean_tracking != "" else row["tracking_code"]

        cur.execute("""
            UPDATE orders
            SET fulfillment_status = ?,
                tracking_code = ?,
                shipped_at = ?
            WHERE id = ? AND store_id = ?
        """, (fulfillment_status, final_tracking, shipped_at, order_id, store_id))
        conn.commit()
    finally:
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
    if not hmac.compare_digest(stored_phone.encode("utf-8"), clean_phone.encode("utf-8")):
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


# --- Sales Analytics & Reporting ---

def get_store_sales_analytics(store_id=1, days=14):
    safe_days = max(1, min(365, int(days or 14)))
    today = _utc_now().date()
    start_date = today - datetime.timedelta(days=safe_days - 1)
    prev_end = start_date - datetime.timedelta(days=1)
    prev_start = prev_end - datetime.timedelta(days=safe_days - 1)

    start_iso = start_date.isoformat()
    end_iso = today.isoformat()
    prev_start_iso = prev_start.isoformat()
    prev_end_iso = prev_end.isoformat()

    daily_map = {}
    for offset in range(safe_days):
        d = start_date + datetime.timedelta(days=offset)
        d_iso = d.isoformat()
        jalali_full, jalali_short = format_jalali_pair(d)
        daily_map[d_iso] = {
            "date": d_iso,
            "jalali_date": jalali_full,
            "short_label": jalali_short,
            "revenue": 0,
            "orders_count": 0,
            "units_sold": 0,
            "pending_count": 0
        }

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, name, stock, price FROM products WHERE store_id = ?", (store_id,))
        products_map = {r["id"]: dict(r) for r in cur.fetchall()}

        cur.execute("""
            SELECT id, customer_id, product_id, quantity, total_amount, shipping_cost,
                   discount_amount, status, fulfillment_status, substr(created_at, 1, 10) AS order_date
            FROM orders
            WHERE store_id = ?
              AND substr(created_at, 1, 10) >= ?
              AND substr(created_at, 1, 10) <= ?
        """, (store_id, prev_start_iso, end_iso))
        all_window_orders = [dict(r) for r in cur.fetchall()]

        cur.execute("""
            SELECT oi.order_id, oi.product_id, oi.product_name, oi.quantity, oi.line_total
            FROM order_items oi
            JOIN orders o ON o.id = oi.order_id
            WHERE o.store_id = ?
              AND o.status = 'paid'
              AND substr(o.created_at, 1, 10) >= ?
              AND substr(o.created_at, 1, 10) <= ?
        """, (store_id, start_iso, end_iso))
        item_rows = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    total_revenue = 0
    paid_orders_count = 0
    pending_orders_count = 0
    total_orders_in_period = 0
    shipping_total = 0
    discount_total = 0
    prev_revenue = 0
    prev_orders_count = 0

    channel_stats = {
        "telegram": {"revenue": 0, "orders_count": 0, "share_percent": 0.0},
        "web": {"revenue": 0, "orders_count": 0, "share_percent": 0.0}
    }
    fulfillment_stats = {
        "preparing": 0,
        "shipped": 0,
        "delivered": 0
    }

    current_paid_orders = {}

    for ord_row in all_window_orders:
        od = ord_row["order_date"]
        is_paid = ord_row["status"] == "paid"
        amt = int(ord_row["total_amount"] or 0)

        if prev_start_iso <= od <= prev_end_iso:
            if is_paid:
                prev_revenue += amt
                prev_orders_count += 1
            continue

        if od not in daily_map:
            continue

        total_orders_in_period += 1
        if is_paid:
            current_paid_orders[ord_row["id"]] = ord_row
            paid_orders_count += 1
            total_revenue += amt
            shipping_total += int(ord_row.get("shipping_cost") or 0)
            discount_total += int(ord_row.get("discount_amount") or 0)

            daily_map[od]["revenue"] += amt
            daily_map[od]["orders_count"] += 1

            ch_key = "telegram" if str(ord_row["customer_id"]).startswith("tg_") else "web"
            channel_stats[ch_key]["revenue"] += amt
            channel_stats[ch_key]["orders_count"] += 1

            fs = ord_row.get("fulfillment_status", "preparing")
            if fs in fulfillment_stats:
                fulfillment_stats[fs] += 1
            else:
                fulfillment_stats["preparing"] += 1
        else:
            pending_orders_count += 1
            daily_map[od]["pending_count"] += 1

    product_agg = {}
    orders_with_items = set()
    units_by_order = {}

    for it in item_rows:
        oid = it["order_id"]
        if oid not in current_paid_orders:
            continue
        orders_with_items.add(oid)
        pid = it["product_id"]
        qty = int(it["quantity"] or 0)
        line_rev = int(it["line_total"] or 0)
        units_by_order[oid] = units_by_order.get(oid, 0) + qty

        if pid not in product_agg:
            prod_meta = products_map.get(pid)
            product_agg[pid] = {
                "product_id": pid,
                "product_name": (prod_meta["name"] if prod_meta else it["product_name"]),
                "units_sold": 0,
                "order_ids": set(),
                "revenue": 0,
                "current_stock": (int(prod_meta["stock"]) if prod_meta else 0),
                "is_deleted": (prod_meta is None)
            }
        product_agg[pid]["units_sold"] += qty
        product_agg[pid]["order_ids"].add(oid)
        product_agg[pid]["revenue"] += line_rev

    for oid, ord_row in current_paid_orders.items():
        if oid in orders_with_items:
            continue
        pid = ord_row["product_id"]
        qty = int(ord_row["quantity"] or 0)
        approx_line_rev = max(
            0,
            int(ord_row["total_amount"] or 0)
            - int(ord_row.get("shipping_cost") or 0)
            + int(ord_row.get("discount_amount") or 0)
        )
        units_by_order[oid] = units_by_order.get(oid, 0) + qty

        if pid not in product_agg:
            prod_meta = products_map.get(pid)
            product_agg[pid] = {
                "product_id": pid,
                "product_name": (prod_meta["name"] if prod_meta else f"محصول #{pid}"),
                "units_sold": 0,
                "order_ids": set(),
                "revenue": 0,
                "current_stock": (int(prod_meta["stock"]) if prod_meta else 0),
                "is_deleted": (prod_meta is None)
            }
        product_agg[pid]["units_sold"] += qty
        product_agg[pid]["order_ids"].add(oid)
        product_agg[pid]["revenue"] += approx_line_rev

    total_units_sold = 0
    for oid, ord_row in current_paid_orders.items():
        units = units_by_order.get(oid, int(ord_row["quantity"] or 0))
        total_units_sold += units
        od = ord_row["order_date"]
        if od in daily_map:
            daily_map[od]["units_sold"] += units

    total_product_revenue = sum(p["revenue"] for p in product_agg.values())
    top_products = []
    for p in product_agg.values():
        share = round((p["revenue"] / total_product_revenue) * 100, 1) if total_product_revenue > 0 else 0.0
        top_products.append({
            "product_id": p["product_id"],
            "product_name": p["product_name"],
            "units_sold": p["units_sold"],
            "order_count": len(p["order_ids"]),
            "revenue": p["revenue"],
            "share_percent": share,
            "current_stock": p["current_stock"],
            "is_deleted": p["is_deleted"]
        })
    top_products.sort(key=lambda x: (x["revenue"], x["units_sold"]), reverse=True)

    if total_revenue > 0:
        channel_stats["telegram"]["share_percent"] = round((channel_stats["telegram"]["revenue"] / total_revenue) * 100, 1)
        channel_stats["web"]["share_percent"] = round((channel_stats["web"]["revenue"] / total_revenue) * 100, 1)

    if prev_revenue > 0:
        growth_percent = round(((total_revenue - prev_revenue) / prev_revenue) * 100, 1)
    elif total_revenue > 0:
        growth_percent = 100.0
    else:
        growth_percent = 0.0

    if prev_orders_count > 0:
        orders_growth_percent = round(((paid_orders_count - prev_orders_count) / prev_orders_count) * 100, 1)
    elif paid_orders_count > 0:
        orders_growth_percent = 100.0
    else:
        orders_growth_percent = 0.0

    conversion_rate = round((paid_orders_count / total_orders_in_period) * 100, 1) if total_orders_in_period > 0 else 0.0
    average_order_value = int(total_revenue / paid_orders_count) if paid_orders_count > 0 else 0

    daily_series = list(daily_map.values())
    best_day_row = max(daily_series, key=lambda x: (x["revenue"], x["orders_count"]), default=None)
    best_day = best_day_row if (best_day_row and best_day_row["revenue"] > 0) else None

    start_jalali, _ = format_jalali_pair(start_date)
    end_jalali, _ = format_jalali_pair(today)

    return {
        "days": safe_days,
        "start_date_jalali": start_jalali,
        "end_date_jalali": end_jalali,
        "summary": {
            "total_revenue": total_revenue,
            "prev_revenue": prev_revenue,
            "growth_percent": growth_percent,
            "paid_orders_count": paid_orders_count,
            "prev_orders_count": prev_orders_count,
            "orders_growth_percent": orders_growth_percent,
            "total_orders_in_period": total_orders_in_period,
            "pending_orders_count": pending_orders_count,
            "conversion_rate": conversion_rate,
            "total_units_sold": total_units_sold,
            "average_order_value": average_order_value,
            "shipping_total": shipping_total,
            "discount_total": discount_total,
            "best_day": best_day
        },
        "daily_series": daily_series,
        "top_products": top_products,
        "channel_breakdown": channel_stats,
        "fulfillment_breakdown": fulfillment_stats
    }


# --- Product Reviews & Ratings Operations ---

def get_product_rating_stats_map(store_id, product_id=None):
    conn = get_connection()
    try:
        cur = conn.cursor()
        if product_id is not None:
            cur.execute("""
                SELECT product_id, COUNT(*) AS cnt, AVG(rating) AS avg_rating
                FROM product_reviews
                WHERE store_id = ? AND product_id = ? AND status = 'approved'
                GROUP BY product_id
            """, (store_id, int(product_id)))
        else:
            cur.execute("""
                SELECT product_id, COUNT(*) AS cnt, AVG(rating) AS avg_rating
                FROM product_reviews
                WHERE store_id = ? AND status = 'approved'
                GROUP BY product_id
            """, (store_id,))
        rows = cur.fetchall()
    finally:
        conn.close()

    stats = {}
    for r in rows:
        stats[r["product_id"]] = {
            "avg_rating": round(float(r["avg_rating"] or 0.0), 1),
            "review_count": int(r["cnt"] or 0)
        }
    return stats


def get_order_reviewable_items(store_id, order_id, raw_phone):
    clean_phone = normalize_mobile_lookup(raw_phone)
    if len(clean_phone) != 11 or not clean_phone.startswith("09"):
        return False, "شماره موبایل وارد شده معتبر نیست (مثال: 09123456789)."

    order = get_order_by_id(order_id)
    if order is None or order["store_id"] != store_id:
        return False, "سفارشی با این مشخصات در این فروشگاه یافت نشد."

    stored_phone = normalize_mobile_lookup(order.get("phone_number", ""))
    if not hmac.compare_digest(stored_phone.encode("utf-8"), clean_phone.encode("utf-8")):
        return False, "شماره موبایل با اطلاعات ثبت‌شده روی این سفارش مطابقت ندارد."

    if order["status"] != "paid":
        return False, "ثبت نظر فقط برای سفارش‌های پرداخت‌شده امکان‌پذیر است."

    # اگر خواستید نظردهی را فقط به سفارش‌های تحویل‌شده محدود کنید، دو خط زیر را فعال کنید:
    # if order.get("fulfillment_status") != "delivered":
    #     return False, "ثبت نظر پس از تحویل نهایی مرسوله فعال می‌شود."

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT product_id, rating, status FROM product_reviews WHERE store_id = ? AND order_id = ?",
            (store_id, order_id)
        )
        existing_map = {r["product_id"]: dict(r) for r in cur.fetchall()}
    finally:
        conn.close()

    raw_items = order.get("items") or []
    seen_pids = set()
    items = []

    if len(raw_items) > 0:
        for it in raw_items:
            pid = int(it["product_id"])
            if pid in seen_pids:
                continue
            seen_pids.add(pid)
            ex = existing_map.get(pid)
            items.append({
                "product_id": pid,
                "product_name": it["product_name"],
                "already_reviewed": ex is not None,
                "existing_rating": ex["rating"] if ex else None,
                "existing_status": ex["status"] if ex else None
            })
    else:
        pid = int(order["product_id"])
        prod = get_product_by_id(pid, store_id=store_id)
        ex = existing_map.get(pid)
        items.append({
            "product_id": pid,
            "product_name": prod["name"] if prod is not None else f"محصول #{pid}",
            "already_reviewed": ex is not None,
            "existing_rating": ex["rating"] if ex else None,
            "existing_status": ex["status"] if ex else None
        })

    return True, {
        "order_id": order["id"],
        "customer_name": str(order.get("recipient_name") or "").strip(),
        "items": items
    }


def submit_product_review(store_id, order_id, raw_phone, product_id, rating, comment="", customer_name=""):
    try:
        safe_rating = int(rating)
    except (TypeError, ValueError):
        return False, "امتیاز باید عددی بین ۱ تا ۵ باشد."
    if safe_rating < 1 or safe_rating > 5:
        return False, "امتیاز باید بین ۱ تا ۵ ستاره باشد."

    try:
        safe_pid = int(product_id)
    except (TypeError, ValueError):
        return False, "شناسه محصول نامعتبر است."

    clean_comment = str(comment or "").strip()
    if len(clean_comment) > 1000:
        return False, "متن نظر نباید بیشتر از ۱۰۰۰ کاراکتر باشد."

    ok, data = get_order_reviewable_items(store_id=store_id, order_id=order_id, raw_phone=raw_phone)
    if not ok:
        return False, data

    matched = next((it for it in data["items"] if it["product_id"] == safe_pid), None)
    if matched is None:
        return False, "این محصول در اقلام سفارش تاییدشده شما وجود ندارد."
    if matched["already_reviewed"]:
        return False, "برای این محصول در این سفارش قبلاً نظر ثبت کرده‌اید."

    clean_name = str(customer_name or "").strip()[:60]
    if not clean_name:
        clean_name = data["customer_name"][:60] or "خریدار تاییدشده"

    clean_phone = normalize_mobile_lookup(raw_phone)
    now_iso = _utc_now_iso()

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO product_reviews (
                store_id, product_id, order_id, customer_name, phone_number,
                rating, comment, seller_reply, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, '', 'pending', ?)
        """, (store_id, safe_pid, int(order_id), clean_name, clean_phone, safe_rating, clean_comment, now_iso))
        new_id = cur.lastrowid
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        return False, "برای این محصول در این سفارش قبلاً نظر ثبت شده است."
    finally:
        conn.close()

    return True, {
        "id": new_id,
        "status": "pending",
        "message": "نظر و امتیاز شما با موفقیت ثبت شد و پس از تایید فروشنده در صفحه محصول نمایش داده می‌شود."
    }


def get_approved_product_reviews(store_id, product_id):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, customer_name, rating, comment, seller_reply, created_at
            FROM product_reviews
            WHERE store_id = ? AND product_id = ? AND status = 'approved'
            ORDER BY id DESC
        """, (store_id, int(product_id)))
        rows = cur.fetchall()
    finally:
        conn.close()

    distribution = {5: 0, 4: 0, 3: 0, 2: 0, 1: 0}
    total_score = 0
    reviews = []

    for r in rows:
        rt = max(1, min(5, int(r["rating"] or 0)))
        distribution[rt] += 1
        total_score += rt
        reviews.append({
            "id": r["id"],
            "customer_name": r["customer_name"],
            "rating": rt,
            "comment": r["comment"] or "",
            "seller_reply": r["seller_reply"] or "",
            "created_at": r["created_at"],
            "created_at_jalali": iso_to_jalali(r["created_at"]),
            "verified_purchase": True
        })

    count = len(reviews)
    avg_rating = round(total_score / count, 1) if count > 0 else 0.0

    return {
        "product_id": int(product_id),
        "avg_rating": avg_rating,
        "review_count": count,
        "distribution": distribution,
        "reviews": reviews
    }


def get_store_reviews_admin(store_id, status_filter="all"):
    conn = get_connection()
    try:
        cur = conn.cursor()
        params = [store_id]
        sql = """
            SELECT r.*,
                   COALESCE(p.name, 'محصول حذف‌شده #' || r.product_id) AS product_name
            FROM product_reviews r
            LEFT JOIN products p ON p.id = r.product_id AND p.store_id = r.store_id
            WHERE r.store_id = ?
        """
        if status_filter in ("pending", "approved", "rejected"):
            sql += " AND r.status = ?"
            params.append(status_filter)
        sql += " ORDER BY CASE r.status WHEN 'pending' THEN 0 WHEN 'approved' THEN 1 ELSE 2 END, r.id DESC"
        cur.execute(sql, tuple(params))
        rows = cur.fetchall()
    finally:
        conn.close()

    result = []
    for r in rows:
        d = dict(r)
        d["created_at_jalali"] = iso_to_jalali(d.get("created_at", ""))
        result.append(d)
    return result


def update_review_moderation(review_id, store_id, status, seller_reply=None):
    valid_statuses = {"pending", "approved", "rejected"}
    if status not in valid_statuses:
        return False, "وضعیت نظر نامعتبر است."

    conn = get_connection()
    try:
        cur = conn.cursor()
        if seller_reply is None:
            cur.execute("""
                UPDATE product_reviews
                SET status = ?
                WHERE id = ? AND store_id = ?
            """, (status, int(review_id), store_id))
        else:
            cur.execute("""
                UPDATE product_reviews
                SET status = ?, seller_reply = ?
                WHERE id = ? AND store_id = ?
            """, (status, str(seller_reply).strip()[:1000], int(review_id), store_id))
        updated = cur.rowcount > 0
        conn.commit()
    finally:
        conn.close()

    if not updated:
        return False, "نظر مورد نظر یافت نشد."
    return True, ""


def delete_review(review_id, store_id):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "DELETE FROM product_reviews WHERE id = ? AND store_id = ?",
            (int(review_id), store_id)
        )
        ok = cur.rowcount > 0
        conn.commit()
        return ok
    finally:
        conn.close()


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
    try:
        cur = conn.cursor()
        cur.execute("SELECT id FROM discount_codes WHERE store_id = ? AND code = ?", (store_id, clean_code))
        if cur.fetchone() is not None:
            return False, "این کد تخفیف قبلاً ثبت شده است."

        now_iso = _utc_now_iso()
        cur.execute("""
            INSERT INTO discount_codes (store_id, code, discount_type, discount_value, max_uses, used_count, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, 0, 1, ?)
        """, (store_id, clean_code, discount_type, val, max(0, int(max_uses or 0)), now_iso))
        new_id = cur.lastrowid
        conn.commit()
        return True, new_id
    finally:
        conn.close()


def get_store_discount_codes(store_id=1):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM discount_codes WHERE store_id = ? ORDER BY id DESC", (store_id,))
        return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def validate_discount_code(store_id, raw_code, subtotal_amount):
    clean_code = str(raw_code or "").strip().upper()
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM discount_codes WHERE store_id = ? AND code = ? AND is_active = 1",
            (store_id, clean_code)
        )
        row = cur.fetchone()
    finally:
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
    try:
        cur = conn.cursor()
        cur.execute(
            "UPDATE discount_codes SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END WHERE id = ? AND store_id = ?",
            (code_id, store_id)
        )
        ok = cur.rowcount > 0
        conn.commit()
        return ok
    finally:
        conn.close()


def delete_discount_code(code_id, store_id):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM discount_codes WHERE id = ? AND store_id = ?", (code_id, store_id))
        ok = cur.rowcount > 0
        conn.commit()
        return ok
    finally:
        conn.close()


# --- Chat Logs & Abandoned Cart Reminders ---

def save_chat_message(customer_id, role, message_text, store_id=1):
    conn = get_connection()
    try:
        now_iso = _utc_now_iso()
        conn.execute("""
            INSERT INTO chat_messages (store_id, customer_id, role, message_text, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (store_id, str(customer_id), role, str(message_text), now_iso))
        conn.commit()
    finally:
        conn.close()


def get_recent_chat_history(customer_id, limit=8, store_id=1):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT role, message_text FROM chat_messages
            WHERE store_id = ? AND customer_id = ?
            ORDER BY id DESC LIMIT ?
        """, (store_id, str(customer_id), limit))
        rows = cur.fetchall()
    finally:
        conn.close()

    history = []
    for r in reversed(rows):
        history.append({"role": r["role"], "content": r["message_text"]})
    return history


def get_store_chat_threads(store_id=1):
    conn = get_connection()
    try:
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
        return threads
    finally:
        conn.close()


def get_full_chat_thread(store_id, customer_id):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT role, message_text, created_at
            FROM chat_messages
            WHERE store_id = ? AND customer_id = ?
            ORDER BY id ASC
        """, (store_id, str(customer_id)))
        return [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()


def get_abandoned_pending_orders(store_id, minutes_threshold):
    cutoff = (_utc_now() - datetime.timedelta(minutes=minutes_threshold)).isoformat()
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT * FROM orders
            WHERE store_id = ?
              AND status = 'pending'
              AND reminder_sent = 0
              AND created_at <= ?
            ORDER BY id ASC
        """, (store_id, cutoff))
        rows = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    return [enrich_order_with_items(r) for r in rows]


def mark_order_reminder_sent(order_id):
    conn = get_connection()
    try:
        conn.execute("UPDATE orders SET reminder_sent = 1 WHERE id = ?", (order_id,))
        conn.commit()
    finally:
        conn.close()


# --- Super Admin Operations ---

def get_super_admin_overview():
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, store_name, slug, owner_name, email,
                   is_active, plan_type, max_orders_limit, created_at
            FROM stores
            ORDER BY id ASC
        """)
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
    finally:
        conn.close()

    return {
        "total_stores": len(stores),
        "total_gmv": total_gmv,
        "total_paid_orders": total_paid_orders,
        "stores": stores
    }


def update_store_plan_and_status(store_id, is_active, plan_type, max_orders_limit):
    valid_plans = {"free", "pro", "enterprise"}
    clean_plan = str(plan_type or "").strip().lower()
    if clean_plan not in valid_plans:
        return False, "نوع پلن انتخاب‌شده نامعتبر است."

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("""
            UPDATE stores
            SET is_active = ?, plan_type = ?, max_orders_limit = ?
            WHERE id = ?
        """, (1 if is_active else 0, clean_plan, max(1, int(max_orders_limit)), store_id))
        ok = cur.rowcount > 0
        if ok and not is_active:
            cur.execute(
                "DELETE FROM auth_sessions WHERE role = 'seller' AND store_id = ?",
                (int(store_id),)
            )
        conn.commit()
    finally:
        conn.close()

    return ok, "" if ok else "فروشگاه یافت نشد."