import sqlite3
import datetime
import hashlib
import secrets
import re
import config


def get_connection():
    conn = sqlite3.connect(config.DB_FILE)
    return conn


def hash_password(plain_password):
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), 100000)
    return f"{salt}${dk.hex()}"


def verify_password(plain_password, stored_hash):
    if not stored_hash or "$" not in stored_hash:
        return False
    parts = stored_hash.split("$", 1)
    salt = parts[0]
    expected_hex = parts[1]
    dk = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), 100000)
    return secrets.compare_digest(dk.hex(), expected_hex)


def sanitize_slug(raw_slug):
    cleaned = str(raw_slug or "").strip().lower()
    cleaned = re.sub(r"[^a-z0-9\-]", "-", cleaned)
    cleaned = re.sub(r"-+", "-", cleaned).strip("-")
    return cleaned


def parse_comma_list(raw_text):
    if raw_text is None:
        return []

    normalized = str(raw_text).replace("،", ",")
    parts = normalized.split(",")
    result_list = []

    for part in parts:
        clean_item = part.strip()
        if clean_item != "":
            result_list.append(clean_item)

    return result_list


def normalize_tracking_digits(raw_code):
    digit_map = {
        "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4",
        "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9",
        "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
        "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9"
    }
    converted = str(raw_code or "").strip()
    for src_char, dst_char in digit_map.items():
        converted = converted.replace(src_char, dst_char)
    return converted.replace(" ", "").replace("-", "")


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS stores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT UNIQUE NOT NULL,
            store_name TEXT NOT NULL,
            owner_name TEXT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            api_token TEXT UNIQUE NOT NULL,
            telegram_bot_token TEXT,
            zarinpal_merchant_id TEXT,
            zarinpal_sandbox INTEGER DEFAULT 1,
            abandoned_cart_minutes INTEGER DEFAULT 30,
            is_active INTEGER DEFAULT 1,
            created_at TEXT,
            welcome_message TEXT,
            plan_type TEXT DEFAULT 'free',
            max_orders_limit INTEGER DEFAULT 50,
            shipping_fee INTEGER DEFAULT 0,
            free_shipping_threshold INTEGER DEFAULT 0,
            owner_telegram_chat_id TEXT DEFAULT ''
        )
    """)

    store_migrations = [
        "ALTER TABLE stores ADD COLUMN welcome_message TEXT",
        "ALTER TABLE stores ADD COLUMN plan_type TEXT DEFAULT 'free'",
        "ALTER TABLE stores ADD COLUMN max_orders_limit INTEGER DEFAULT 50",
        "ALTER TABLE stores ADD COLUMN shipping_fee INTEGER DEFAULT 0",
        "ALTER TABLE stores ADD COLUMN free_shipping_threshold INTEGER DEFAULT 0",
        "ALTER TABLE stores ADD COLUMN owner_telegram_chat_id TEXT DEFAULT ''"
    ]
    for st_sql in store_migrations:
        try:
            cursor.execute(st_sql)
        except sqlite3.OperationalError:
            pass

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS discount_codes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id INTEGER NOT NULL,
            code TEXT NOT NULL,
            discount_type TEXT NOT NULL,
            discount_value INTEGER NOT NULL,
            max_uses INTEGER DEFAULT 0,
            used_count INTEGER DEFAULT 0,
            is_active INTEGER DEFAULT 1,
            created_at TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id INTEGER DEFAULT 1,
            name TEXT NOT NULL,
            price INTEGER NOT NULL,
            stock INTEGER NOT NULL,
            description TEXT,
            colors TEXT,
            sizes TEXT,
            image_url TEXT
        )
    """)

    product_migrations = [
        "ALTER TABLE products ADD COLUMN store_id INTEGER DEFAULT 1",
        "ALTER TABLE products ADD COLUMN colors TEXT",
        "ALTER TABLE products ADD COLUMN sizes TEXT",
        "ALTER TABLE products ADD COLUMN image_url TEXT"
    ]
    for sql_cmd in product_migrations:
        try:
            cursor.execute(sql_cmd)
        except sqlite3.OperationalError:
            pass

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id INTEGER DEFAULT 1,
            customer_id TEXT NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            total_amount INTEGER NOT NULL,
            status TEXT NOT NULL,
            authority TEXT,
            ref_id TEXT,
            selected_color TEXT,
            selected_size TEXT,
            recipient_name TEXT,
            phone_number TEXT,
            province TEXT,
            city TEXT,
            shipping_address TEXT,
            postal_code TEXT,
            created_at TEXT,
            reminder_sent INTEGER DEFAULT 0,
            discount_code TEXT,
            discount_amount INTEGER DEFAULT 0,
            shipping_cost INTEGER DEFAULT 0,
            fulfillment_status TEXT DEFAULT 'pending_payment',
            tracking_code TEXT,
            shipped_at TEXT,
            items_summary TEXT DEFAULT ''
        )
    """)

    order_migrations = [
        "ALTER TABLE orders ADD COLUMN store_id INTEGER DEFAULT 1",
        "ALTER TABLE orders ADD COLUMN ref_id TEXT",
        "ALTER TABLE orders ADD COLUMN selected_color TEXT",
        "ALTER TABLE orders ADD COLUMN selected_size TEXT",
        "ALTER TABLE orders ADD COLUMN recipient_name TEXT",
        "ALTER TABLE orders ADD COLUMN phone_number TEXT",
        "ALTER TABLE orders ADD COLUMN province TEXT",
        "ALTER TABLE orders ADD COLUMN city TEXT",
        "ALTER TABLE orders ADD COLUMN shipping_address TEXT",
        "ALTER TABLE orders ADD COLUMN postal_code TEXT",
        "ALTER TABLE orders ADD COLUMN created_at TEXT",
        "ALTER TABLE orders ADD COLUMN reminder_sent INTEGER DEFAULT 0",
        "ALTER TABLE orders ADD COLUMN discount_code TEXT",
        "ALTER TABLE orders ADD COLUMN discount_amount INTEGER DEFAULT 0",
        "ALTER TABLE orders ADD COLUMN shipping_cost INTEGER DEFAULT 0",
        "ALTER TABLE orders ADD COLUMN fulfillment_status TEXT DEFAULT 'pending_payment'",
        "ALTER TABLE orders ADD COLUMN tracking_code TEXT",
        "ALTER TABLE orders ADD COLUMN shipped_at TEXT",
        "ALTER TABLE orders ADD COLUMN items_summary TEXT DEFAULT ''"
    ]
    for alter_sql in order_migrations:
        try:
            cursor.execute(alter_sql)
        except sqlite3.OperationalError:
            pass

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            unit_price INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            selected_color TEXT DEFAULT '',
            selected_size TEXT DEFAULT ''
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cart_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id INTEGER NOT NULL,
            customer_id TEXT NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            selected_color TEXT DEFAULT '',
            selected_size TEXT DEFAULT '',
            created_at TEXT
        )
    """)

    now_utc_str = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute(
        "UPDATE orders SET created_at = ? WHERE created_at IS NULL OR created_at = ''",
        (now_utc_str,)
    )
    cursor.execute("UPDATE orders SET reminder_sent = 0 WHERE reminder_sent IS NULL")
    cursor.execute("UPDATE orders SET discount_amount = 0 WHERE discount_amount IS NULL")
    cursor.execute("UPDATE orders SET shipping_cost = 0 WHERE shipping_cost IS NULL")
    cursor.execute("UPDATE orders SET items_summary = '' WHERE items_summary IS NULL")
    cursor.execute(
        "UPDATE orders SET fulfillment_status = 'preparing' WHERE status = 'paid' AND (fulfillment_status IS NULL OR fulfillment_status = '' OR fulfillment_status = 'pending_payment')"
    )
    cursor.execute(
        "UPDATE orders SET fulfillment_status = 'pending_payment' WHERE status != 'paid' AND (fulfillment_status IS NULL OR fulfillment_status = '')"
    )

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id INTEGER DEFAULT 1,
            customer_id TEXT NOT NULL,
            role TEXT NOT NULL,
            message_text TEXT NOT NULL,
            created_at TEXT
        )
    """)

    chat_migrations = [
        "ALTER TABLE chat_logs ADD COLUMN store_id INTEGER DEFAULT 1",
        "ALTER TABLE chat_logs ADD COLUMN created_at TEXT"
    ]
    for ch_sql in chat_migrations:
        try:
            cursor.execute(ch_sql)
        except sqlite3.OperationalError:
            pass

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS store_checkout_sessions (
            store_id INTEGER NOT NULL,
            customer_id TEXT NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            step TEXT NOT NULL,
            selected_color TEXT,
            selected_size TEXT,
            recipient_name TEXT,
            phone_number TEXT,
            province TEXT,
            city TEXT,
            shipping_address TEXT,
            postal_code TEXT,
            discount_code TEXT,
            discount_amount INTEGER DEFAULT 0,
            PRIMARY KEY (store_id, customer_id)
        )
    """)

    session_migrations = [
        "ALTER TABLE store_checkout_sessions ADD COLUMN discount_code TEXT",
        "ALTER TABLE store_checkout_sessions ADD COLUMN discount_amount INTEGER DEFAULT 0"
    ]
    for sess_sql in session_migrations:
        try:
            cursor.execute(sess_sql)
        except sqlite3.OperationalError:
            pass

    cursor.execute("SELECT COUNT(*) FROM stores")
    store_count = cursor.fetchone()[0]
    if store_count == 0:
        default_pwd = config.get_live_admin_password() or "admin1234"
        default_tg = config.get_live_telegram_token()
        default_merchant = config.get_live_zarinpal_merchant_id()
        default_sandbox = 1 if config.get_live_zarinpal_sandbox() else 0
        default_abandoned = config.get_live_abandoned_cart_minutes()

        cursor.execute(
            """
            INSERT INTO stores (
                slug, store_name, owner_name, email, password_hash, api_token,
                telegram_bot_token, zarinpal_merchant_id, zarinpal_sandbox,
                abandoned_cart_minutes, is_active, created_at, welcome_message,
                plan_type, max_orders_limit, shipping_fee, free_shipping_threshold,
                owner_telegram_chat_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "default",
                "فروشگاه اصلی Chat2Cart",
                "مدیر پلتفرم",
                "admin@chat2cart.ir",
                hash_password(default_pwd),
                secrets.token_hex(24),
                default_tg,
                default_merchant,
                default_sandbox,
                default_abandoned,
                1,
                now_utc_str,
                "",
                "enterprise",
                0,
                0,
                0,
                ""
            )
        )

    cursor.execute("UPDATE stores SET plan_type = 'enterprise' WHERE id = 1 AND (plan_type IS NULL OR plan_type = '')")
    cursor.execute("UPDATE stores SET max_orders_limit = 0 WHERE id = 1 AND max_orders_limit IS NULL")
    cursor.execute("UPDATE stores SET plan_type = 'free' WHERE plan_type IS NULL OR plan_type = ''")
    cursor.execute("UPDATE stores SET max_orders_limit = 50 WHERE max_orders_limit IS NULL")
    cursor.execute("UPDATE stores SET shipping_fee = 0 WHERE shipping_fee IS NULL")
    cursor.execute("UPDATE stores SET free_shipping_threshold = 0 WHERE free_shipping_threshold IS NULL")
    cursor.execute("UPDATE stores SET owner_telegram_chat_id = '' WHERE owner_telegram_chat_id IS NULL")

    cursor.execute("UPDATE products SET store_id = 1 WHERE store_id IS NULL")
    cursor.execute("UPDATE products SET image_url = '' WHERE image_url IS NULL")
    cursor.execute("UPDATE orders SET store_id = 1 WHERE store_id IS NULL")
    cursor.execute("UPDATE chat_logs SET store_id = 1 WHERE store_id IS NULL")

    cursor.execute("SELECT COUNT(*) FROM products WHERE store_id = 1")
    total_products = cursor.fetchone()[0]

    if total_products == 0:
        sample_items = [
            ("تی‌شرت نخی مشکی", 480000, 15, "جنس نخ پنبه سوپر", "مشکی, سفید", "M, L, XL", ""),
            ("هودی دورس طوسی", 950000, 8, "داخل کرک گرم، مناسب پاییز و زمستان", "طوسی, سرمه‌ای, مشکی", "L, XL, 2XL", "")
        ]
        for item in sample_items:
            cursor.execute(
                "INSERT INTO products (store_id, name, price, stock, description, colors, sizes, image_url) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (1, item[0], item[1], item[2], item[3], item[4], item[5], item[6])
            )

    conn.commit()
    conn.close()


def row_to_store_dict(row):
    if row is None:
        return None
    return {
        "id": row[0],
        "slug": row[1],
        "store_name": row[2],
        "owner_name": row[3] or "",
        "email": row[4],
        "password_hash": row[5],
        "api_token": row[6],
        "telegram_bot_token": row[7] or "",
        "zarinpal_merchant_id": row[8] or "",
        "zarinpal_sandbox": row[9] if row[9] is not None else 1,
        "abandoned_cart_minutes": row[10] if row[10] is not None else 30,
        "is_active": row[11] if row[11] is not None else 1,
        "created_at": row[12] or "",
        "welcome_message": row[13] or "",
        "plan_type": row[14] or "free",
        "max_orders_limit": row[15] if row[15] is not None else 50,
        "shipping_fee": row[16] if row[16] is not None else 0,
        "free_shipping_threshold": row[17] if row[17] is not None else 0,
        "owner_telegram_chat_id": row[18] or ""
    }


def calculate_shipping_cost(store, net_items_amount):
    if store is None:
        return 0
    fee = store.get("shipping_fee", 0) or 0
    threshold = store.get("free_shipping_threshold", 0) or 0

    if fee <= 0:
        return 0
    if threshold > 0 and net_items_amount >= threshold:
        return 0
    return fee


def register_store(store_name, raw_slug, owner_name, email, password, telegram_bot_token="", zarinpal_merchant_id="", zarinpal_sandbox=1):
    clean_name = store_name.strip()
    clean_slug = sanitize_slug(raw_slug)
    clean_email = email.strip().lower()

    if len(clean_name) < 2:
        return False, "نام فروشگاه باید حداقل ۲ کاراکتر باشد."
    if len(clean_slug) < 3 or len(clean_slug) > 30:
        return False, "نامک انگلیسی فروشگاه باید بین ۳ تا ۳۰ کاراکتر (حروف انگلیسی، عدد یا خط تیره) باشد."
    if "@" not in clean_email or "." not in clean_email:
        return False, "ایمیل وارد شده معتبر نیست."
    if len(password) < 6:
        return False, "رمز عبور باید حداقل ۶ کاراکتر باشد."

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM stores WHERE slug = ?", (clean_slug,))
    if cursor.fetchone() is not None:
        conn.close()
        return False, "این نامک فروشگاه قبلاً ثبت شده است. نامک دیگری انتخاب کنید."

    cursor.execute("SELECT id FROM stores WHERE email = ?", (clean_email,))
    if cursor.fetchone() is not None:
        conn.close()
        return False, "این ایمیل قبلاً در سیستم ثبت شده است."

    api_token = secrets.token_hex(24)
    pwd_hash = hash_password(password)
    now_str = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    sandbox_int = 1 if zarinpal_sandbox else 0

    cursor.execute(
        """
        INSERT INTO stores (
            slug, store_name, owner_name, email, password_hash, api_token,
            telegram_bot_token, zarinpal_merchant_id, zarinpal_sandbox,
            abandoned_cart_minutes, is_active, created_at, welcome_message,
            plan_type, max_orders_limit, shipping_fee, free_shipping_threshold,
            owner_telegram_chat_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            clean_slug,
            clean_name,
            owner_name.strip(),
            clean_email,
            pwd_hash,
            api_token,
            telegram_bot_token.strip(),
            zarinpal_merchant_id.strip(),
            sandbox_int,
            30,
            1,
            now_str,
            "",
            "free",
            50,
            0,
            0,
            ""
        )
    )
    new_store_id = cursor.lastrowid
    conn.commit()
    conn.close()

    created_store = get_store_by_id(new_store_id)
    return True, created_store


def authenticate_store(email, password):
    clean_email = email.strip().lower()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, slug, store_name, owner_name, email, password_hash, api_token,
               telegram_bot_token, zarinpal_merchant_id, zarinpal_sandbox,
               abandoned_cart_minutes, is_active, created_at, welcome_message,
               plan_type, max_orders_limit, shipping_fee, free_shipping_threshold,
               owner_telegram_chat_id
        FROM stores
        WHERE email = ?
        """,
        (clean_email,)
    )
    row = cursor.fetchone()
    conn.close()

    store = row_to_store_dict(row)
    if store is None:
        return None
    if not verify_password(password, store["password_hash"]):
        return None
    return store


def get_store_by_token(api_token):
    clean_token = str(api_token or "").strip()
    if clean_token == "":
        return None

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, slug, store_name, owner_name, email, password_hash, api_token,
               telegram_bot_token, zarinpal_merchant_id, zarinpal_sandbox,
               abandoned_cart_minutes, is_active, created_at, welcome_message,
               plan_type, max_orders_limit, shipping_fee, free_shipping_threshold,
               owner_telegram_chat_id
        FROM stores
        WHERE api_token = ? AND is_active = 1
        """,
        (clean_token,)
    )
    row = cursor.fetchone()
    conn.close()
    return row_to_store_dict(row)


def get_store_by_id(store_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, slug, store_name, owner_name, email, password_hash, api_token,
               telegram_bot_token, zarinpal_merchant_id, zarinpal_sandbox,
               abandoned_cart_minutes, is_active, created_at, welcome_message,
               plan_type, max_orders_limit, shipping_fee, free_shipping_threshold,
               owner_telegram_chat_id
        FROM stores
        WHERE id = ?
        """,
        (store_id,)
    )
    row = cursor.fetchone()
    conn.close()
    return row_to_store_dict(row)


def get_store_by_slug(slug):
    clean_slug = sanitize_slug(slug)
    if clean_slug == "":
        clean_slug = "default"

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, slug, store_name, owner_name, email, password_hash, api_token,
               telegram_bot_token, zarinpal_merchant_id, zarinpal_sandbox,
               abandoned_cart_minutes, is_active, created_at, welcome_message,
               plan_type, max_orders_limit, shipping_fee, free_shipping_threshold,
               owner_telegram_chat_id
        FROM stores
        WHERE slug = ? AND is_active = 1
        """,
        (clean_slug,)
    )
    row = cursor.fetchone()
    conn.close()
    return row_to_store_dict(row)


def get_all_active_stores():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, slug, store_name, owner_name, telegram_bot_token
        FROM stores
        WHERE is_active = 1
        ORDER BY id ASC
        """
    )
    rows = cursor.fetchall()
    conn.close()

    stores = []
    for r in rows:
        has_bot = bool(r[4] and "your_" not in r[4] and len(r[4].strip()) > 10)
        stores.append({
            "id": r[0],
            "slug": r[1],
            "store_name": r[2],
            "owner_name": r[3] or "",
            "has_telegram_bot": has_bot
        })
    return stores


def get_all_stores_internal():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, slug, store_name, owner_name, email, password_hash, api_token,
               telegram_bot_token, zarinpal_merchant_id, zarinpal_sandbox,
               abandoned_cart_minutes, is_active, created_at, welcome_message,
               plan_type, max_orders_limit, shipping_fee, free_shipping_threshold,
               owner_telegram_chat_id
        FROM stores
        ORDER BY id ASC
        """
    )
    rows = cursor.fetchall()
    conn.close()

    result = []
    for r in rows:
        result.append(row_to_store_dict(r))
    return result


def update_store_settings(
    store_id,
    store_name,
    telegram_bot_token,
    zarinpal_merchant_id,
    zarinpal_sandbox,
    abandoned_cart_minutes,
    welcome_message="",
    shipping_fee=0,
    free_shipping_threshold=0,
    owner_telegram_chat_id=""
):
    clean_name = store_name.strip()
    if clean_name == "":
        return False

    sandbox_int = 1 if zarinpal_sandbox else 0
    minutes_val = abandoned_cart_minutes if abandoned_cart_minutes > 0 else 30
    safe_shipping = shipping_fee if shipping_fee >= 0 else 0
    safe_threshold = free_shipping_threshold if free_shipping_threshold >= 0 else 0
    clean_owner_chat = normalize_tracking_digits(owner_telegram_chat_id)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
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
        """,
        (
            clean_name,
            telegram_bot_token.strip(),
            zarinpal_merchant_id.strip(),
            sandbox_int,
            minutes_val,
            str(welcome_message or "").strip(),
            safe_shipping,
            safe_threshold,
            clean_owner_chat,
            store_id
        )
    )
    updated = cursor.rowcount
    conn.commit()
    conn.close()
    return updated > 0


# --- Super Admin & SaaS Subscription Management ---

def check_store_can_accept_order(store_id):
    store = get_store_by_id(store_id)
    if store is None:
        return False, "فروشگاه مورد نظر یافت نشد."
    if store["is_active"] != 1:
        return False, "این فروشگاه در حال حاضر غیرفعال است و امکان ثبت سفارش ندارد."

    limit_val = store["max_orders_limit"]
    if limit_val > 0:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM orders WHERE store_id = ?", (store_id,))
        current_orders = cursor.fetchone()[0]
        conn.close()

        if current_orders >= limit_val:
            return False, "سقف تعداد سفارش‌های مجاز این فروشگاه در پلن فعلی تکمیل شده است."

    return True, ""


def update_store_plan_and_status(store_id, is_active, plan_type, max_orders_limit):
    allowed_plans = ("free", "pro", "enterprise")
    clean_plan = str(plan_type or "free").strip().lower()
    if clean_plan not in allowed_plans:
        return False, "نوع پلن انتخابی معتبر نیست."

    active_int = 1 if is_active else 0
    safe_limit = max_orders_limit if max_orders_limit >= 0 else 0

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        UPDATE stores
        SET is_active = ?,
            plan_type = ?,
            max_orders_limit = ?
        WHERE id = ?
        """,
        (active_int, clean_plan, safe_limit, store_id)
    )
    updated = cursor.rowcount
    conn.commit()
    conn.close()

    if updated == 0:
        return False, "فروشگاه یافت نشد."
    return True, "تغییرات با موفقیت اعمال شد."


def get_super_admin_overview():
    stores = get_all_stores_internal()
    conn = get_connection()
    cursor = conn.cursor()

    total_platform_revenue = 0
    total_platform_paid_orders = 0
    total_platform_orders = 0
    total_platform_products = 0
    active_stores_count = 0

    enriched_stores = []
    for st in stores:
        st_id = st["id"]
        if st["is_active"] == 1:
            active_stores_count = active_stores_count + 1

        cursor.execute("SELECT COUNT(*) FROM products WHERE store_id = ?", (st_id,))
        prod_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM orders WHERE store_id = ?", (st_id,))
        ord_count = cursor.fetchone()[0]

        cursor.execute(
            "SELECT COUNT(*), COALESCE(SUM(total_amount), 0) FROM orders WHERE store_id = ? AND status = 'paid'",
            (st_id,)
        )
        paid_row = cursor.fetchone()
        paid_count = paid_row[0] or 0
        st_revenue = paid_row[1] or 0

        total_platform_revenue = total_platform_revenue + st_revenue
        total_platform_paid_orders = total_platform_paid_orders + paid_count
        total_platform_orders = total_platform_orders + ord_count
        total_platform_products = total_platform_products + prod_count

        has_tg = bool(st["telegram_bot_token"] and "your_" not in st["telegram_bot_token"] and len(st["telegram_bot_token"]) > 10)

        enriched_stores.append({
            "id": st_id,
            "slug": st["slug"],
            "store_name": st["store_name"],
            "owner_name": st["owner_name"],
            "email": st["email"],
            "is_active": st["is_active"],
            "plan_type": st["plan_type"],
            "max_orders_limit": st["max_orders_limit"],
            "created_at": st["created_at"],
            "has_telegram_bot": has_tg,
            "products_count": prod_count,
            "orders_count": ord_count,
            "paid_orders_count": paid_count,
            "revenue": st_revenue
        })

    conn.close()

    return {
        "stats": {
            "total_stores": len(stores),
            "active_stores": active_stores_count,
            "suspended_stores": len(stores) - active_stores_count,
            "platform_revenue": total_platform_revenue,
            "platform_paid_orders": total_platform_paid_orders,
            "platform_total_orders": total_platform_orders,
            "platform_products": total_platform_products
        },
        "stores": enriched_stores
    }


# --- Discount Codes Management ---

def create_discount_code(store_id, raw_code, discount_type, discount_value, max_uses=0):
    clean_code = re.sub(r"[^A-Za-z0-9_\-]", "", str(raw_code or "").strip()).upper()
    if len(clean_code) < 2 or len(clean_code) > 25:
        return False, "کد تخفیف باید بین ۲ تا ۲۵ کاراکتر انگلیسی یا عدد باشد."

    if discount_type not in ("percent", "fixed"):
        return False, "نوع تخفیف نامعتبر است."

    if discount_value <= 0:
        return False, "مقدار تخفیف باید بزرگ‌تر از صفر باشد."

    if discount_type == "percent" and discount_value > 100:
        return False, "تخفیف درصدی نمی‌تواند بیشتر از ۱۰۰ درصد باشد."

    safe_max = max_uses if max_uses > 0 else 0

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id FROM discount_codes WHERE store_id = ? AND code = ?",
        (store_id, clean_code)
    )
    if cursor.fetchone() is not None:
        conn.close()
        return False, "این کد تخفیف قبلاً در فروشگاه شما ثبت شده است."

    now_str = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute(
        """
        INSERT INTO discount_codes (
            store_id, code, discount_type, discount_value, max_uses, used_count, is_active, created_at
        ) VALUES (?, ?, ?, ?, ?, 0, 1, ?)
        """,
        (store_id, clean_code, discount_type, discount_value, safe_max, now_str)
    )
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return True, new_id


def get_store_discount_codes(store_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, code, discount_type, discount_value, max_uses, used_count, is_active, created_at
        FROM discount_codes
        WHERE store_id = ?
        ORDER BY id DESC
        """,
        (store_id,)
    )
    rows = cursor.fetchall()
    conn.close()

    codes = []
    for r in rows:
        codes.append({
            "id": r[0],
            "code": r[1],
            "discount_type": r[2],
            "discount_value": r[3],
            "max_uses": r[4],
            "used_count": r[5],
            "is_active": r[6],
            "created_at": r[7] or ""
        })
    return codes


def toggle_discount_code(code_id, store_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT is_active FROM discount_codes WHERE id = ? AND store_id = ?",
        (code_id, store_id)
    )
    row = cursor.fetchone()
    if row is None:
        conn.close()
        return False

    new_status = 0 if row[0] == 1 else 1
    cursor.execute(
        "UPDATE discount_codes SET is_active = ? WHERE id = ? AND store_id = ?",
        (new_status, code_id, store_id)
    )
    conn.commit()
    conn.close()
    return True


def delete_discount_code(code_id, store_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM discount_codes WHERE id = ? AND store_id = ?",
        (code_id, store_id)
    )
    deleted = cursor.rowcount
    conn.commit()
    conn.close()
    return deleted > 0


def validate_discount_code(store_id, raw_code, subtotal_amount):
    clean_code = str(raw_code or "").strip().upper()
    if clean_code == "":
        return {"ok": False, "message": "کد تخفیف وارد نشده است."}

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, code, discount_type, discount_value, max_uses, used_count, is_active
        FROM discount_codes
        WHERE store_id = ? AND code = ?
        """,
        (store_id, clean_code)
    )
    row = cursor.fetchone()
    conn.close()

    if row is None:
        return {"ok": False, "message": "کد تخفیف وارد شده معتبر نیست."}

    if row[6] != 1:
        return {"ok": False, "message": "این کد تخفیف غیرفعال شده است."}

    max_uses = row[4]
    used_count = row[5]
    if max_uses > 0 and used_count >= max_uses:
        return {"ok": False, "message": "ظرفیت استفاده از این کد تخفیف به پایان رسیده است."}

    disc_type = row[2]
    disc_val = row[3]

    if disc_type == "percent":
        raw_discount = int((subtotal_amount * disc_val) / 100)
    else:
        raw_discount = int(disc_val)

    min_payable = 1000 if subtotal_amount > 1000 else subtotal_amount
    max_allowed_discount = max(0, subtotal_amount - min_payable)
    applied_discount = min(raw_discount, max_allowed_discount)
    final_amount = subtotal_amount - applied_discount

    return {
        "ok": True,
        "code": row[1],
        "discount_type": disc_type,
        "discount_value": disc_val,
        "discount_amount": applied_discount,
        "final_amount": final_amount
    }


# --- Products Management ---

def get_all_products(store_id=1):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, store_id, name, price, stock, description, colors, sizes, image_url
        FROM products
        WHERE store_id = ?
        ORDER BY id DESC
        """,
        (store_id,)
    )
    rows = cursor.fetchall()
    conn.close()

    products_list = []
    for r in rows:
        raw_colors = r[6] or ""
        raw_sizes = r[7] or ""

        item_dict = {
            "id": r[0],
            "store_id": r[1],
            "name": r[2],
            "price": r[3],
            "stock": r[4],
            "description": r[5] or "",
            "colors": raw_colors,
            "sizes": raw_sizes,
            "image_url": r[8] or "",
            "color_list": parse_comma_list(raw_colors),
            "size_list": parse_comma_list(raw_sizes)
        }
        products_list.append(item_dict)

    return products_list


def get_product_by_id(product_id, store_id=None):
    conn = get_connection()
    cursor = conn.cursor()
    if store_id is not None:
        cursor.execute(
            """
            SELECT id, store_id, name, price, stock, description, colors, sizes, image_url
            FROM products
            WHERE id = ? AND store_id = ?
            """,
            (product_id, store_id)
        )
    else:
        cursor.execute(
            """
            SELECT id, store_id, name, price, stock, description, colors, sizes, image_url
            FROM products
            WHERE id = ?
            """,
            (product_id,)
        )
    row = cursor.fetchone()
    conn.close()

    if row is None:
        return None

    raw_colors = row[6] or ""
    raw_sizes = row[7] or ""

    return {
        "id": row[0],
        "store_id": row[1],
        "name": row[2],
        "price": row[3],
        "stock": row[4],
        "description": row[5] or "",
        "colors": raw_colors,
        "sizes": raw_sizes,
        "image_url": row[8] or "",
        "color_list": parse_comma_list(raw_colors),
        "size_list": parse_comma_list(raw_sizes)
    }


def add_product(name, price, stock, description, colors="", sizes="", store_id=1, image_url=""):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO products (store_id, name, price, stock, description, colors, sizes, image_url)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (store_id, name, price, stock, description, colors, sizes, str(image_url or "").strip())
    )
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return new_id


def update_product_stock(product_id, new_stock, store_id=None):
    conn = get_connection()
    cursor = conn.cursor()
    if store_id is not None:
        cursor.execute(
            "UPDATE products SET stock = ? WHERE id = ? AND store_id = ?",
            (new_stock, product_id, store_id)
        )
    else:
        cursor.execute(
            "UPDATE products SET stock = ? WHERE id = ?",
            (new_stock, product_id)
        )
    updated_rows = cursor.rowcount
    conn.commit()
    conn.close()
    return updated_rows > 0


def update_product_image(product_id, image_url, store_id=None):
    clean_url = str(image_url or "").strip()
    conn = get_connection()
    cursor = conn.cursor()
    if store_id is not None:
        cursor.execute(
            "UPDATE products SET image_url = ? WHERE id = ? AND store_id = ?",
            (clean_url, product_id, store_id)
        )
    else:
        cursor.execute(
            "UPDATE products SET image_url = ? WHERE id = ?",
            (clean_url, product_id)
        )
    updated_rows = cursor.rowcount
    conn.commit()
    conn.close()
    return updated_rows > 0


def delete_product(product_id, store_id=None):
    conn = get_connection()
    cursor = conn.cursor()
    if store_id is not None:
        cursor.execute(
            "DELETE FROM products WHERE id = ? AND store_id = ?",
            (product_id, store_id)
        )
    else:
        cursor.execute(
            "DELETE FROM products WHERE id = ?",
            (product_id,)
        )
    deleted_rows = cursor.rowcount
    conn.commit()
    conn.close()
    return deleted_rows > 0


# --- Multi-Item Shopping Cart Management ---

def add_item_to_cart(store_id, customer_id, product_id, quantity, selected_color="", selected_size=""):
    product = get_product_by_id(product_id, store_id=store_id)
    if product is None:
        return False, "محصول مورد نظر یافت نشد."

    if quantity <= 0:
        return False, "تعداد محصول باید حداقل ۱ عدد باشد."

    clean_color = str(selected_color or "").strip()
    clean_size = str(selected_size or "").strip()

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT COALESCE(SUM(quantity), 0) FROM cart_items WHERE store_id = ? AND customer_id = ? AND product_id = ?",
        (store_id, customer_id, product_id)
    )
    already_in_cart_total = cursor.fetchone()[0] or 0

    if already_in_cart_total + quantity > product["stock"]:
        remaining = max(0, product["stock"] - already_in_cart_total)
        conn.close()
        return False, f"موجودی انبار برای «{product['name']}» فقط {product['stock']} عدد است (شما قبلاً {already_in_cart_total} عدد در سبد دارید و حداکثر {remaining} عدد دیگر می‌توانید اضافه کنید)."

    cursor.execute(
        """
        SELECT id, quantity
        FROM cart_items
        WHERE store_id = ? AND customer_id = ? AND product_id = ? AND selected_color = ? AND selected_size = ?
        """,
        (store_id, customer_id, product_id, clean_color, clean_size)
    )
    existing_row = cursor.fetchone()

    if existing_row is not None:
        new_qty = existing_row[1] + quantity
        cursor.execute(
            "UPDATE cart_items SET quantity = ? WHERE id = ?",
            (new_qty, existing_row[0])
        )
    else:
        now_str = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute(
            """
            INSERT INTO cart_items (store_id, customer_id, product_id, quantity, selected_color, selected_size, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (store_id, customer_id, product_id, quantity, clean_color, clean_size, now_str)
        )
        new_qty = quantity

    conn.commit()
    conn.close()
    return True, new_qty


def get_customer_cart(store_id, customer_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, product_id, quantity, selected_color, selected_size
        FROM cart_items
        WHERE store_id = ? AND customer_id = ?
        ORDER BY id ASC
        """,
        (store_id, customer_id)
    )
    rows = cursor.fetchall()
    conn.close()

    cart_list = []
    for r in rows:
        prod = get_product_by_id(r[1], store_id=store_id)
        if prod is None:
            continue
        unit_price = prod["price"]
        qty = r[2]
        cart_list.append({
            "id": r[0],
            "product_id": r[1],
            "product_name": prod["name"],
            "unit_price": unit_price,
            "quantity": qty,
            "selected_color": r[3] or "",
            "selected_size": r[4] or "",
            "line_total": unit_price * qty,
            "stock": prod["stock"]
        })

    return cart_list


def remove_cart_item(store_id, customer_id, cart_item_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM cart_items WHERE id = ? AND store_id = ? AND customer_id = ?",
        (cart_item_id, store_id, customer_id)
    )
    deleted = cursor.rowcount
    conn.commit()
    conn.close()
    return deleted > 0


def clear_customer_cart(store_id, customer_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM cart_items WHERE store_id = ? AND customer_id = ?",
        (store_id, customer_id)
    )
    conn.commit()
    conn.close()


def format_items_summary_text(items_list):
    if not items_list:
        return ""
    parts = []
    for it in items_list:
        meta = []
        if it.get("selected_color"):
            meta.append(f"رنگ: {it['selected_color']}")
        if it.get("selected_size"):
            meta.append(f"سایز: {it['selected_size']}")
        meta_str = f" ({' | '.join(meta)})" if meta else ""
        parts.append(f"{it['product_name']}{meta_str} × {it['quantity']} عدد")
    return " + ".join(parts)


# --- Chat & Checkout Sessions ---

def save_chat_message(customer_id, role, message_text, store_id=1):
    now_str = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO chat_logs (store_id, customer_id, role, message_text, created_at) VALUES (?, ?, ?, ?, ?)",
        (store_id, customer_id, role, message_text, now_str)
    )
    conn.commit()
    conn.close()


def get_recent_chat_history(customer_id, limit=8, store_id=1):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT role, message_text FROM chat_logs WHERE store_id = ? AND customer_id = ? ORDER BY id DESC LIMIT ?",
        (store_id, customer_id, limit)
    )
    rows = cursor.fetchall()
    conn.close()

    history = []
    for r in reversed(rows):
        history.append({
            "role": r[0],
            "content": r[1]
        })

    return history


def get_store_chat_threads(store_id, limit=60):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT customer_id, COUNT(*) as msg_count, MAX(id) as last_msg_id
        FROM chat_logs
        WHERE store_id = ?
        GROUP BY customer_id
        ORDER BY last_msg_id DESC
        LIMIT ?
        """,
        (store_id, limit)
    )
    groups = cursor.fetchall()

    threads = []
    for g in groups:
        cust_id = g[0]
        msg_count = g[1]
        last_id = g[2]

        cursor.execute(
            "SELECT role, message_text, created_at FROM chat_logs WHERE id = ?",
            (last_id,)
        )
        last_row = cursor.fetchone()

        cursor.execute(
            "SELECT COUNT(*) FROM orders WHERE store_id = ? AND customer_id = ?",
            (store_id, cust_id)
        )
        ord_count = cursor.fetchone()[0]

        channel = "تلگرام" if str(cust_id).startswith("tg_") else "چت وب‌سایت"
        threads.append({
            "customer_id": cust_id,
            "channel": channel,
            "message_count": msg_count,
            "last_role": last_row[0] if last_row else "user",
            "last_message": last_row[1] if last_row else "",
            "last_time": (last_row[2] or "") if last_row else "",
            "orders_count": ord_count
        })

    conn.close()
    return threads


def get_full_chat_thread(store_id, customer_id, limit=150):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, role, message_text, created_at
        FROM chat_logs
        WHERE store_id = ? AND customer_id = ?
        ORDER BY id DESC
        LIMIT ?
        """,
        (store_id, customer_id, limit)
    )
    rows = cursor.fetchall()
    conn.close()

    messages = []
    for r in reversed(rows):
        messages.append({
            "id": r[0],
            "role": r[1],
            "message_text": r[2],
            "created_at": r[3] or ""
        })
    return messages


def get_checkout_session(customer_id, store_id=1):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT customer_id, product_id, quantity, step, selected_color, selected_size,
               recipient_name, phone_number, province, city, shipping_address, postal_code,
               store_id, discount_code, discount_amount
        FROM store_checkout_sessions
        WHERE store_id = ? AND customer_id = ?
        """,
        (store_id, customer_id)
    )
    row = cursor.fetchone()
    conn.close()

    if row is None:
        return None

    return {
        "customer_id": row[0],
        "product_id": row[1],
        "quantity": row[2],
        "step": row[3],
        "selected_color": row[4] or "",
        "selected_size": row[5] or "",
        "recipient_name": row[6] or "",
        "phone_number": row[7] or "",
        "province": row[8] or "",
        "city": row[9] or "",
        "shipping_address": row[10] or "",
        "postal_code": row[11] or "",
        "store_id": row[12],
        "discount_code": row[13] or "",
        "discount_amount": row[14] or 0
    }


def start_checkout_session(customer_id, product_id, quantity=1, initial_step="ask_color", store_id=1):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM store_checkout_sessions WHERE store_id = ? AND customer_id = ?",
        (store_id, customer_id)
    )
    cursor.execute(
        """
        INSERT INTO store_checkout_sessions (
            store_id, customer_id, product_id, quantity, step, selected_color, selected_size,
            recipient_name, phone_number, province, city, shipping_address, postal_code,
            discount_code, discount_amount
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (store_id, customer_id, product_id, quantity, initial_step, "", "", "", "", "", "", "", "", "", 0)
    )
    conn.commit()
    conn.close()


def update_checkout_step(customer_id, next_step, field_name, field_value, store_id=1):
    allowed_fields = {
        "selected_color": field_value,
        "selected_size": field_value,
        "quantity": int(field_value) if field_name == "quantity" else field_value,
        "recipient_name": field_value,
        "phone_number": field_value,
        "province": field_value,
        "city": field_value,
        "shipping_address": field_value,
        "postal_code": field_value,
        "discount_code": field_value,
        "discount_amount": int(field_value) if field_name == "discount_amount" else field_value
    }
    if field_name not in allowed_fields:
        return

    conn = get_connection()
    cursor = conn.cursor()
    query = f"UPDATE store_checkout_sessions SET {field_name} = ?, step = ? WHERE store_id = ? AND customer_id = ?"
    cursor.execute(query, (allowed_fields[field_name], next_step, store_id, customer_id))
    conn.commit()
    conn.close()


def clear_checkout_session(customer_id, store_id=1):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM store_checkout_sessions WHERE store_id = ? AND customer_id = ?",
        (store_id, customer_id)
    )
    conn.commit()
    conn.close()


# --- Orders & Fulfillment Management ---

def get_order_items(order_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, product_id, product_name, unit_price, quantity, selected_color, selected_size
        FROM order_items
        WHERE order_id = ?
        ORDER BY id ASC
        """,
        (order_id,)
    )
    rows = cursor.fetchall()
    conn.close()

    items = []
    for r in rows:
        items.append({
            "id": r[0],
            "product_id": r[1],
            "product_name": r[2],
            "unit_price": r[3],
            "quantity": r[4],
            "selected_color": r[5] or "",
            "selected_size": r[6] or "",
            "line_total": r[3] * r[4]
        })
    return items


def create_order_from_cart(
    customer_id,
    cart_items,
    total_amount,
    recipient_name="",
    phone_number="",
    province="",
    city="",
    shipping_address="",
    postal_code="",
    store_id=1,
    discount_code="",
    discount_amount=0,
    shipping_cost=0
):
    first_item = cart_items[0]
    total_qty = sum(it["quantity"] for it in cart_items)
    summary_str = format_items_summary_text(cart_items)

    if len(cart_items) == 1:
        main_color = first_item.get("selected_color", "")
        main_size = first_item.get("selected_size", "")
    else:
        main_color = "چندمحصولی"
        main_size = ""

    conn = get_connection()
    cursor = conn.cursor()
    created_time = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute(
        """
        INSERT INTO orders (
            store_id, customer_id, product_id, quantity, total_amount, status,
            selected_color, selected_size, recipient_name, phone_number,
            province, city, shipping_address, postal_code, created_at, reminder_sent,
            discount_code, discount_amount, shipping_cost, fulfillment_status, tracking_code, shipped_at,
            items_summary
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            store_id,
            customer_id,
            first_item["product_id"],
            total_qty,
            total_amount,
            "pending",
            main_color,
            main_size,
            recipient_name,
            phone_number,
            province,
            city,
            shipping_address,
            postal_code,
            created_time,
            0,
            discount_code,
            discount_amount,
            shipping_cost,
            "pending_payment",
            "",
            "",
            summary_str
        )
    )
    new_order_id = cursor.lastrowid

    for item in cart_items:
        cursor.execute(
            """
            INSERT INTO order_items (
                order_id, product_id, product_name, unit_price, quantity, selected_color, selected_size
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_order_id,
                item["product_id"],
                item["product_name"],
                item["unit_price"],
                item["quantity"],
                item.get("selected_color", ""),
                item.get("selected_size", "")
            )
        )

    conn.commit()
    conn.close()
    return new_order_id


def create_order(
    customer_id,
    product_id,
    quantity,
    total_amount,
    selected_color="",
    selected_size="",
    recipient_name="",
    phone_number="",
    province="",
    city="",
    shipping_address="",
    postal_code="",
    store_id=1,
    discount_code="",
    discount_amount=0,
    shipping_cost=0
):
    prod = get_product_by_id(product_id, store_id=store_id)
    prod_name = prod["name"] if prod is not None else "محصول"
    unit_price = prod["price"] if prod is not None else int(total_amount / max(1, quantity))

    single_item_list = [{
        "product_id": product_id,
        "product_name": prod_name,
        "unit_price": unit_price,
        "quantity": quantity,
        "selected_color": selected_color,
        "selected_size": selected_size
    }]
    return create_order_from_cart(
        customer_id=customer_id,
        cart_items=single_item_list,
        total_amount=total_amount,
        recipient_name=recipient_name,
        phone_number=phone_number,
        province=province,
        city=city,
        shipping_address=shipping_address,
        postal_code=postal_code,
        store_id=store_id,
        discount_code=discount_code,
        discount_amount=discount_amount,
        shipping_cost=shipping_cost
    )


def set_order_authority(order_id, authority):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE orders SET authority = ? WHERE id = ?",
        (authority, order_id)
    )
    conn.commit()
    conn.close()


def get_order_by_id(order_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, store_id, customer_id, product_id, quantity, total_amount, status, authority, ref_id,
               selected_color, selected_size, recipient_name, phone_number, province, city,
               shipping_address, postal_code, discount_code, discount_amount,
               shipping_cost, fulfillment_status, tracking_code, shipped_at, items_summary
        FROM orders
        WHERE id = ?
        """,
        (order_id,)
    )
    row = cursor.fetchone()
    conn.close()

    if row is None:
        return None

    items = get_order_items(row[0])
    return {
        "id": row[0],
        "store_id": row[1] or 1,
        "customer_id": row[2],
        "product_id": row[3],
        "quantity": row[4],
        "total_amount": row[5],
        "status": row[6],
        "authority": row[7] or "",
        "ref_id": row[8] or "",
        "selected_color": row[9] or "",
        "selected_size": row[10] or "",
        "recipient_name": row[11] or "",
        "phone_number": row[12] or "",
        "province": row[13] or "",
        "city": row[14] or "",
        "shipping_address": row[15] or "",
        "postal_code": row[16] or "",
        "discount_code": row[17] or "",
        "discount_amount": row[18] or 0,
        "shipping_cost": row[19] or 0,
        "fulfillment_status": row[20] or ("preparing" if row[6] == "paid" else "pending_payment"),
        "tracking_code": row[21] or "",
        "shipped_at": row[22] or "",
        "items_summary": row[23] or "",
        "items": items
    }


def get_order_by_authority(authority):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, store_id, customer_id, product_id, quantity, total_amount, status, authority, ref_id,
               selected_color, selected_size, recipient_name, phone_number, province, city,
               shipping_address, postal_code, discount_code, discount_amount,
               shipping_cost, fulfillment_status, tracking_code, shipped_at, items_summary
        FROM orders
        WHERE authority = ?
        """,
        (authority,)
    )
    row = cursor.fetchone()
    conn.close()

    if row is None:
        return None

    items = get_order_items(row[0])
    return {
        "id": row[0],
        "store_id": row[1] or 1,
        "customer_id": row[2],
        "product_id": row[3],
        "quantity": row[4],
        "total_amount": row[5],
        "status": row[6],
        "authority": row[7] or "",
        "ref_id": row[8] or "",
        "selected_color": row[9] or "",
        "selected_size": row[10] or "",
        "recipient_name": row[11] or "",
        "phone_number": row[12] or "",
        "province": row[13] or "",
        "city": row[14] or "",
        "shipping_address": row[15] or "",
        "postal_code": row[16] or "",
        "discount_code": row[17] or "",
        "discount_amount": row[18] or 0,
        "shipping_cost": row[19] or 0,
        "fulfillment_status": row[20] or ("preparing" if row[6] == "paid" else "pending_payment"),
        "tracking_code": row[21] or "",
        "shipped_at": row[22] or "",
        "items_summary": row[23] or "",
        "items": items
    }


def mark_order_paid_and_reduce_stock(order_id, ref_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT store_id, product_id, quantity, status, discount_code FROM orders WHERE id = ?",
        (order_id,)
    )
    row = cursor.fetchone()

    if row is None:
        conn.close()
        return False

    st_id = row[0] or 1
    prod_id = row[1]
    qty = row[2]
    current_status = row[3]
    disc_code = row[4] or ""

    if current_status == "paid":
        conn.close()
        return True

    cursor.execute(
        "UPDATE orders SET status = ?, ref_id = ?, fulfillment_status = ? WHERE id = ?",
        ("paid", str(ref_id), "preparing", order_id)
    )

    cursor.execute(
        "SELECT product_id, quantity FROM order_items WHERE order_id = ?",
        (order_id,)
    )
    item_rows = cursor.fetchall()

    if len(item_rows) > 0:
        for ir in item_rows:
            cursor.execute(
                "UPDATE products SET stock = stock - ? WHERE id = ? AND stock >= ?",
                (ir[1], ir[0], ir[1])
            )
    else:
        cursor.execute(
            "UPDATE products SET stock = stock - ? WHERE id = ? AND stock >= ?",
            (qty, prod_id, qty)
        )

    if disc_code != "":
        cursor.execute(
            "UPDATE discount_codes SET used_count = used_count + 1 WHERE store_id = ? AND code = ?",
            (st_id, disc_code)
        )

    conn.commit()
    conn.close()
    return True


def update_order_fulfillment(order_id, store_id, fulfillment_status, tracking_code=""):
    allowed_statuses = ("preparing", "shipped", "delivered")
    clean_status = str(fulfillment_status or "").strip().lower()
    if clean_status not in allowed_statuses:
        return False, "وضعیت ارسال انتخابی معتبر نیست."

    order = get_order_by_id(order_id)
    if order is None or order["store_id"] != store_id:
        return False, "سفارش مورد نظر در این فروشگاه یافت نشد."

    if order["status"] != "paid":
        return False, "فقط سفارش‌های پرداخت‌شده امکان تغییر وضعیت ارسال دارند."

    clean_tracking = normalize_tracking_digits(tracking_code)
    if clean_tracking == "" and order["tracking_code"] != "":
        clean_tracking = order["tracking_code"]

    if clean_status == "shipped" and len(clean_tracking) < 10:
        return False, "برای ثبت وضعیت «ارسال‌شده»، وارد کردن کد رهگیری معتبر (حداقل ۱۰ رقم، معمولاً ۲۴ رقمی پست) الزامی است."

    shipped_time = order["shipped_at"]
    if clean_status == "shipped" and shipped_time == "":
        shipped_time = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        UPDATE orders
        SET fulfillment_status = ?,
            tracking_code = ?,
            shipped_at = ?
        WHERE id = ? AND store_id = ?
        """,
        (clean_status, clean_tracking, shipped_time, order_id, store_id)
    )
    conn.commit()
    conn.close()

    updated_order = get_order_by_id(order_id)
    return True, updated_order


def get_abandoned_orders_for_store(store_id, minutes_limit):
    cutoff_dt = datetime.datetime.utcnow() - datetime.timedelta(minutes=minutes_limit)
    cutoff_str = cutoff_dt.strftime("%Y-%m-%d %H:%M:%S")

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, customer_id, product_id, quantity, total_amount, authority, recipient_name
        FROM orders
        WHERE store_id = ?
          AND status = 'pending'
          AND (reminder_sent IS NULL OR reminder_sent = 0)
          AND authority IS NOT NULL
          AND authority != ''
          AND created_at IS NOT NULL
          AND created_at <= ?
        """,
        (store_id, cutoff_str)
    )
    rows = cursor.fetchall()
    conn.close()

    abandoned_list = []
    for r in rows:
        abandoned_list.append({
            "id": r[0],
            "customer_id": r[1],
            "product_id": r[2],
            "quantity": r[3],
            "total_amount": r[4],
            "authority": r[5],
            "recipient_name": r[6] or ""
        })

    return abandoned_list


def mark_order_reminder_sent(order_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE orders SET reminder_sent = 1 WHERE id = ?",
        (order_id,)
    )
    conn.commit()
    conn.close()


def get_all_orders(store_id=1):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, customer_id, product_id, quantity, total_amount, status, authority, ref_id,
               selected_color, selected_size, recipient_name, phone_number, province, city,
               shipping_address, postal_code, created_at, reminder_sent, discount_code, discount_amount,
               shipping_cost, fulfillment_status, tracking_code, shipped_at, items_summary
        FROM orders
        WHERE store_id = ?
        ORDER BY id DESC
        """,
        (store_id,)
    )
    rows = cursor.fetchall()
    conn.close()

    orders_list = []
    for r in rows:
        items = get_order_items(r[0])
        orders_list.append({
            "id": r[0],
            "customer_id": r[1],
            "product_id": r[2],
            "quantity": r[3],
            "total_amount": r[4],
            "status": r[5],
            "authority": r[6] or "",
            "ref_id": r[7] or "",
            "selected_color": r[8] or "",
            "selected_size": r[9] or "",
            "recipient_name": r[10] or "",
            "phone_number": r[11] or "",
            "province": r[12] or "",
            "city": r[13] or "",
            "shipping_address": r[14] or "",
            "postal_code": r[15] or "",
            "created_at": r[16] or "",
            "reminder_sent": r[17] or 0,
            "discount_code": r[18] or "",
            "discount_amount": r[19] or 0,
            "shipping_cost": r[20] or 0,
            "fulfillment_status": r[21] or ("preparing" if r[5] == "paid" else "pending_payment"),
            "tracking_code": r[22] or "",
            "shipped_at": r[23] or "",
            "items_summary": r[24] or "",
            "items": items
        })

    return orders_list


def get_orders_by_customer(customer_id, store_id=1):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, product_id, quantity, total_amount, status, ref_id,
               selected_color, selected_size, recipient_name, province, city, shipping_address,
               shipping_cost, fulfillment_status, tracking_code, items_summary
        FROM orders
        WHERE store_id = ? AND customer_id = ?
        ORDER BY id DESC
        LIMIT 10
        """,
        (store_id, customer_id)
    )
    rows = cursor.fetchall()
    conn.close()

    user_orders = []
    for r in rows:
        user_orders.append({
            "id": r[0],
            "product_id": r[1],
            "quantity": r[2],
            "total_amount": r[3],
            "status": r[4],
            "ref_id": r[5] or "",
            "selected_color": r[6] or "",
            "selected_size": r[7] or "",
            "recipient_name": r[8] or "",
            "province": r[9] or "",
            "city": r[10] or "",
            "shipping_address": r[11] or "",
            "shipping_cost": r[12] or 0,
            "fulfillment_status": r[13] or ("preparing" if r[4] == "paid" else "pending_payment"),
            "tracking_code": r[14] or "",
            "items_summary": r[15] or ""
        })

    return user_orders