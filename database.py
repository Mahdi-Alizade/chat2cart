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
            sizes TEXT
        )
    """)

    product_migrations = [
        "ALTER TABLE products ADD COLUMN store_id INTEGER DEFAULT 1",
        "ALTER TABLE products ADD COLUMN colors TEXT",
        "ALTER TABLE products ADD COLUMN sizes TEXT"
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
            reminder_sent INTEGER DEFAULT 0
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
        "ALTER TABLE orders ADD COLUMN reminder_sent INTEGER DEFAULT 0"
    ]
    for alter_sql in order_migrations:
        try:
            cursor.execute(alter_sql)
        except sqlite3.OperationalError:
            pass

    now_utc_str = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute(
        "UPDATE orders SET created_at = ? WHERE created_at IS NULL OR created_at = ''",
        (now_utc_str,)
    )
    cursor.execute(
        "UPDATE orders SET reminder_sent = 0 WHERE reminder_sent IS NULL"
    )

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id INTEGER DEFAULT 1,
            customer_id TEXT NOT NULL,
            role TEXT NOT NULL,
            message_text TEXT NOT NULL
        )
    """)

    try:
        cursor.execute("ALTER TABLE chat_logs ADD COLUMN store_id INTEGER DEFAULT 1")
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
            PRIMARY KEY (store_id, customer_id)
        )
    """)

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
                abandoned_cart_minutes, is_active, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                now_utc_str
            )
        )

    cursor.execute("UPDATE products SET store_id = 1 WHERE store_id IS NULL")
    cursor.execute("UPDATE orders SET store_id = 1 WHERE store_id IS NULL")
    cursor.execute("UPDATE chat_logs SET store_id = 1 WHERE store_id IS NULL")

    cursor.execute("SELECT COUNT(*) FROM products WHERE store_id = 1")
    total_products = cursor.fetchone()[0]

    if total_products == 0:
        sample_items = [
            ("تی‌شرت نخی مشکی", 480000, 15, "جنس نخ پنبه سوپر", "مشکی, سفید", "M, L, XL"),
            ("هودی دورس طوسی", 950000, 8, "داخل کرک گرم، مناسب پاییز و زمستان", "طوسی, سرمه‌ای, مشکی", "L, XL, 2XL")
        ]
        for item in sample_items:
            cursor.execute(
                "INSERT INTO products (store_id, name, price, stock, description, colors, sizes) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (1, item[0], item[1], item[2], item[3], item[4], item[5])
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
        "created_at": row[12] or ""
    }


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
            abandoned_cart_minutes, is_active, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            now_str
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
               abandoned_cart_minutes, is_active, created_at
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
               abandoned_cart_minutes, is_active, created_at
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
               abandoned_cart_minutes, is_active, created_at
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
               abandoned_cart_minutes, is_active, created_at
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
               abandoned_cart_minutes, is_active, created_at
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


def update_store_settings(store_id, store_name, telegram_bot_token, zarinpal_merchant_id, zarinpal_sandbox, abandoned_cart_minutes):
    clean_name = store_name.strip()
    if clean_name == "":
        return False

    sandbox_int = 1 if zarinpal_sandbox else 0
    minutes_val = abandoned_cart_minutes if abandoned_cart_minutes > 0 else 30

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        UPDATE stores
        SET store_name = ?,
            telegram_bot_token = ?,
            zarinpal_merchant_id = ?,
            zarinpal_sandbox = ?,
            abandoned_cart_minutes = ?
        WHERE id = ?
        """,
        (
            clean_name,
            telegram_bot_token.strip(),
            zarinpal_merchant_id.strip(),
            sandbox_int,
            minutes_val,
            store_id
        )
    )
    updated = cursor.rowcount
    conn.commit()
    conn.close()
    return updated > 0


def get_all_products(store_id=1):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, store_id, name, price, stock, description, colors, sizes FROM products WHERE store_id = ? ORDER BY id DESC",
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
            "SELECT id, store_id, name, price, stock, description, colors, sizes FROM products WHERE id = ? AND store_id = ?",
            (product_id, store_id)
        )
    else:
        cursor.execute(
            "SELECT id, store_id, name, price, stock, description, colors, sizes FROM products WHERE id = ?",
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
        "color_list": parse_comma_list(raw_colors),
        "size_list": parse_comma_list(raw_sizes)
    }


def add_product(name, price, stock, description, colors="", sizes="", store_id=1):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO products (store_id, name, price, stock, description, colors, sizes) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (store_id, name, price, stock, description, colors, sizes)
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


def save_chat_message(customer_id, role, message_text, store_id=1):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO chat_logs (store_id, customer_id, role, message_text) VALUES (?, ?, ?, ?)",
        (store_id, customer_id, role, message_text)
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


def get_checkout_session(customer_id, store_id=1):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT customer_id, product_id, quantity, step, selected_color, selected_size,
               recipient_name, phone_number, province, city, shipping_address, postal_code, store_id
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
        "store_id": row[12]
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
            recipient_name, phone_number, province, city, shipping_address, postal_code
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (store_id, customer_id, product_id, quantity, initial_step, "", "", "", "", "", "", "", "")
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
        "postal_code": field_value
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
    store_id=1
):
    conn = get_connection()
    cursor = conn.cursor()
    created_time = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute(
        """
        INSERT INTO orders (
            store_id, customer_id, product_id, quantity, total_amount, status,
            selected_color, selected_size, recipient_name, phone_number,
            province, city, shipping_address, postal_code, created_at, reminder_sent
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            store_id,
            customer_id,
            product_id,
            quantity,
            total_amount,
            "pending",
            selected_color,
            selected_size,
            recipient_name,
            phone_number,
            province,
            city,
            shipping_address,
            postal_code,
            created_time,
            0
        )
    )
    new_order_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return new_order_id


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
               shipping_address, postal_code
        FROM orders
        WHERE id = ?
        """,
        (order_id,)
    )
    row = cursor.fetchone()
    conn.close()

    if row is None:
        return None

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
        "postal_code": row[16] or ""
    }


def get_order_by_authority(authority):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, store_id, customer_id, product_id, quantity, total_amount, status, authority, ref_id,
               selected_color, selected_size, recipient_name, phone_number, province, city,
               shipping_address, postal_code
        FROM orders
        WHERE authority = ?
        """,
        (authority,)
    )
    row = cursor.fetchone()
    conn.close()

    if row is None:
        return None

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
        "postal_code": row[16] or ""
    }


def mark_order_paid_and_reduce_stock(order_id, ref_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT product_id, quantity, status FROM orders WHERE id = ?",
        (order_id,)
    )
    row = cursor.fetchone()

    if row is None:
        conn.close()
        return False

    prod_id = row[0]
    qty = row[1]
    current_status = row[2]

    if current_status == "paid":
        conn.close()
        return True

    cursor.execute(
        "UPDATE orders SET status = ?, ref_id = ? WHERE id = ?",
        ("paid", str(ref_id), order_id)
    )

    cursor.execute(
        "UPDATE products SET stock = stock - ? WHERE id = ? AND stock >= ?",
        (qty, prod_id, qty)
    )

    conn.commit()
    conn.close()
    return True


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
               shipping_address, postal_code, created_at, reminder_sent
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
            "reminder_sent": r[17] or 0
        })

    return orders_list


def get_orders_by_customer(customer_id, store_id=1):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, product_id, quantity, total_amount, status, ref_id,
               selected_color, selected_size, recipient_name, province, city, shipping_address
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
            "shipping_address": r[11] or ""
        })

    return user_orders