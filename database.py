import sqlite3
import datetime
import config


def get_connection():
    conn = sqlite3.connect(config.DB_FILE)
    return conn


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
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price INTEGER NOT NULL,
            stock INTEGER NOT NULL,
            description TEXT,
            colors TEXT,
            sizes TEXT
        )
    """)

    product_migrations = [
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
            customer_id TEXT NOT NULL,
            role TEXT NOT NULL,
            message_text TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS checkout_sessions (
            customer_id TEXT PRIMARY KEY,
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
            postal_code TEXT
        )
    """)

    session_migrations = [
        "ALTER TABLE checkout_sessions ADD COLUMN selected_color TEXT",
        "ALTER TABLE checkout_sessions ADD COLUMN selected_size TEXT",
        "ALTER TABLE checkout_sessions ADD COLUMN province TEXT",
        "ALTER TABLE checkout_sessions ADD COLUMN city TEXT"
    ]
    for sess_sql in session_migrations:
        try:
            cursor.execute(sess_sql)
        except sqlite3.OperationalError:
            pass

    cursor.execute("SELECT COUNT(*) FROM products")
    row = cursor.fetchone()
    total_products = 0
    if row is not None:
        total_products = row[0]

    if total_products == 0:
        sample_items = [
            ("تی‌شرت نخی مشکی", 480000, 15, "جنس نخ پنبه سوپر", "مشکی, سفید", "M, L, XL"),
            ("هودی دورس طوسی", 950000, 8, "داخل کرک گرم، مناسب پاییز و زمستان", "طوسی, سرمه‌ای, مشکی", "L, XL, 2XL")
        ]
        for item in sample_items:
            cursor.execute(
                "INSERT INTO products (name, price, stock, description, colors, sizes) VALUES (?, ?, ?, ?, ?, ?)",
                (item[0], item[1], item[2], item[3], item[4], item[5])
            )
    else:
        cursor.execute(
            "UPDATE products SET colors = 'مشکی, سفید', sizes = 'M, L, XL' WHERE name LIKE '%تی‌شرت%' AND (colors IS NULL OR colors = '')"
        )
        cursor.execute(
            "UPDATE products SET colors = 'طوسی, سرمه‌ای, مشکی', sizes = 'L, XL, 2XL' WHERE name LIKE '%هودی%' AND (colors IS NULL OR colors = '')"
        )

    conn.commit()
    conn.close()


def get_all_products():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, price, stock, description, colors, sizes FROM products ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()

    products_list = []
    for r in rows:
        raw_colors = r[5] or ""
        raw_sizes = r[6] or ""

        item_dict = {}
        item_dict["id"] = r[0]
        item_dict["name"] = r[1]
        item_dict["price"] = r[2]
        item_dict["stock"] = r[3]
        item_dict["description"] = r[4] or ""
        item_dict["colors"] = raw_colors
        item_dict["sizes"] = raw_sizes
        item_dict["color_list"] = parse_comma_list(raw_colors)
        item_dict["size_list"] = parse_comma_list(raw_sizes)
        products_list.append(item_dict)

    return products_list


def get_product_by_id(product_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, name, price, stock, description, colors, sizes FROM products WHERE id = ?",
        (product_id,)
    )
    row = cursor.fetchone()
    conn.close()

    if row is None:
        return None

    raw_colors = row[5] or ""
    raw_sizes = row[6] or ""

    prod = {}
    prod["id"] = row[0]
    prod["name"] = row[1]
    prod["price"] = row[2]
    prod["stock"] = row[3]
    prod["description"] = row[4] or ""
    prod["colors"] = raw_colors
    prod["sizes"] = raw_sizes
    prod["color_list"] = parse_comma_list(raw_colors)
    prod["size_list"] = parse_comma_list(raw_sizes)
    return prod


def add_product(name, price, stock, description, colors="", sizes=""):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO products (name, price, stock, description, colors, sizes) VALUES (?, ?, ?, ?, ?, ?)",
        (name, price, stock, description, colors, sizes)
    )
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return new_id


def update_product_stock(product_id, new_stock):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE products SET stock = ? WHERE id = ?",
        (new_stock, product_id)
    )
    updated_rows = cursor.rowcount
    conn.commit()
    conn.close()
    if updated_rows > 0:
        return True
    return False


def delete_product(product_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM products WHERE id = ?",
        (product_id,)
    )
    deleted_rows = cursor.rowcount
    conn.commit()
    conn.close()
    if deleted_rows > 0:
        return True
    return False


def save_chat_message(customer_id, role, message_text):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO chat_logs (customer_id, role, message_text) VALUES (?, ?, ?)",
        (customer_id, role, message_text)
    )
    conn.commit()
    conn.close()


def get_recent_chat_history(customer_id, limit=8):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT role, message_text FROM chat_logs WHERE customer_id = ? ORDER BY id DESC LIMIT ?",
        (customer_id, limit)
    )
    rows = cursor.fetchall()
    conn.close()

    history = []
    for r in reversed(rows):
        msg_obj = {}
        msg_obj["role"] = r[0]
        msg_obj["content"] = r[1]
        history.append(msg_obj)

    return history


def get_checkout_session(customer_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT customer_id, product_id, quantity, step, selected_color, selected_size,
               recipient_name, phone_number, province, city, shipping_address, postal_code
        FROM checkout_sessions
        WHERE customer_id = ?
        """,
        (customer_id,)
    )
    row = cursor.fetchone()
    conn.close()

    if row is None:
        return None

    session_obj = {}
    session_obj["customer_id"] = row[0]
    session_obj["product_id"] = row[1]
    session_obj["quantity"] = row[2]
    session_obj["step"] = row[3]
    session_obj["selected_color"] = row[4] or ""
    session_obj["selected_size"] = row[5] or ""
    session_obj["recipient_name"] = row[6] or ""
    session_obj["phone_number"] = row[7] or ""
    session_obj["province"] = row[8] or ""
    session_obj["city"] = row[9] or ""
    session_obj["shipping_address"] = row[10] or ""
    session_obj["postal_code"] = row[11] or ""
    return session_obj


def start_checkout_session(customer_id, product_id, quantity=1, initial_step="ask_color"):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM checkout_sessions WHERE customer_id = ?", (customer_id,))
    cursor.execute(
        """
        INSERT INTO checkout_sessions (
            customer_id, product_id, quantity, step, selected_color, selected_size,
            recipient_name, phone_number, province, city, shipping_address, postal_code
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (customer_id, product_id, quantity, initial_step, "", "", "", "", "", "", "", "")
    )
    conn.commit()
    conn.close()


def update_checkout_step(customer_id, next_step, field_name, field_value):
    conn = get_connection()
    cursor = conn.cursor()

    if field_name == "selected_color":
        cursor.execute(
            "UPDATE checkout_sessions SET selected_color = ?, step = ? WHERE customer_id = ?",
            (field_value, next_step, customer_id)
        )
    elif field_name == "selected_size":
        cursor.execute(
            "UPDATE checkout_sessions SET selected_size = ?, step = ? WHERE customer_id = ?",
            (field_value, next_step, customer_id)
        )
    elif field_name == "quantity":
        cursor.execute(
            "UPDATE checkout_sessions SET quantity = ?, step = ? WHERE customer_id = ?",
            (int(field_value), next_step, customer_id)
        )
    elif field_name == "recipient_name":
        cursor.execute(
            "UPDATE checkout_sessions SET recipient_name = ?, step = ? WHERE customer_id = ?",
            (field_value, next_step, customer_id)
        )
    elif field_name == "phone_number":
        cursor.execute(
            "UPDATE checkout_sessions SET phone_number = ?, step = ? WHERE customer_id = ?",
            (field_value, next_step, customer_id)
        )
    elif field_name == "province":
        cursor.execute(
            "UPDATE checkout_sessions SET province = ?, step = ? WHERE customer_id = ?",
            (field_value, next_step, customer_id)
        )
    elif field_name == "city":
        cursor.execute(
            "UPDATE checkout_sessions SET city = ?, step = ? WHERE customer_id = ?",
            (field_value, next_step, customer_id)
        )
    elif field_name == "shipping_address":
        cursor.execute(
            "UPDATE checkout_sessions SET shipping_address = ?, step = ? WHERE customer_id = ?",
            (field_value, next_step, customer_id)
        )
    elif field_name == "postal_code":
        cursor.execute(
            "UPDATE checkout_sessions SET postal_code = ?, step = ? WHERE customer_id = ?",
            (field_value, next_step, customer_id)
        )

    conn.commit()
    conn.close()


def clear_checkout_session(customer_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM checkout_sessions WHERE customer_id = ?", (customer_id,))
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
    postal_code=""
):
    conn = get_connection()
    cursor = conn.cursor()
    created_time = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute(
        """
        INSERT INTO orders (
            customer_id, product_id, quantity, total_amount, status,
            selected_color, selected_size, recipient_name, phone_number,
            province, city, shipping_address, postal_code, created_at, reminder_sent
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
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
        SELECT id, customer_id, product_id, quantity, total_amount, status, authority, ref_id,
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

    order_data = {}
    order_data["id"] = row[0]
    order_data["customer_id"] = row[1]
    order_data["product_id"] = row[2]
    order_data["quantity"] = row[3]
    order_data["total_amount"] = row[4]
    order_data["status"] = row[5]
    order_data["authority"] = row[6] or ""
    order_data["ref_id"] = row[7] or ""
    order_data["selected_color"] = row[8] or ""
    order_data["selected_size"] = row[9] or ""
    order_data["recipient_name"] = row[10] or ""
    order_data["phone_number"] = row[11] or ""
    order_data["province"] = row[12] or ""
    order_data["city"] = row[13] or ""
    order_data["shipping_address"] = row[14] or ""
    order_data["postal_code"] = row[15] or ""
    return order_data


def get_order_by_authority(authority):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, customer_id, product_id, quantity, total_amount, status, authority, ref_id,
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

    order_data = {}
    order_data["id"] = row[0]
    order_data["customer_id"] = row[1]
    order_data["product_id"] = row[2]
    order_data["quantity"] = row[3]
    order_data["total_amount"] = row[4]
    order_data["status"] = row[5]
    order_data["authority"] = row[6]
    order_data["ref_id"] = row[7]
    order_data["selected_color"] = row[8] or ""
    order_data["selected_size"] = row[9] or ""
    order_data["recipient_name"] = row[10] or ""
    order_data["phone_number"] = row[11] or ""
    order_data["province"] = row[12] or ""
    order_data["city"] = row[13] or ""
    order_data["shipping_address"] = row[14] or ""
    order_data["postal_code"] = row[15] or ""
    return order_data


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


def get_abandoned_orders(minutes_limit):
    cutoff_dt = datetime.datetime.utcnow() - datetime.timedelta(minutes=minutes_limit)
    cutoff_str = cutoff_dt.strftime("%Y-%m-%d %H:%M:%S")

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, customer_id, product_id, quantity, total_amount, authority, recipient_name
        FROM orders
        WHERE status = 'pending'
          AND (reminder_sent IS NULL OR reminder_sent = 0)
          AND authority IS NOT NULL
          AND authority != ''
          AND created_at IS NOT NULL
          AND created_at <= ?
        """,
        (cutoff_str,)
    )
    rows = cursor.fetchall()
    conn.close()

    abandoned_list = []
    for r in rows:
        item = {}
        item["id"] = r[0]
        item["customer_id"] = r[1]
        item["product_id"] = r[2]
        item["quantity"] = r[3]
        item["total_amount"] = r[4]
        item["authority"] = r[5]
        item["recipient_name"] = r[6] or ""
        abandoned_list.append(item)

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


def get_all_orders():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, customer_id, product_id, quantity, total_amount, status, authority, ref_id,
               selected_color, selected_size, recipient_name, phone_number, province, city,
               shipping_address, postal_code, created_at, reminder_sent
        FROM orders
        ORDER BY id DESC
        """
    )
    rows = cursor.fetchall()
    conn.close()

    orders_list = []
    for r in rows:
        item = {}
        item["id"] = r[0]
        item["customer_id"] = r[1]
        item["product_id"] = r[2]
        item["quantity"] = r[3]
        item["total_amount"] = r[4]
        item["status"] = r[5]
        item["authority"] = r[6]
        item["ref_id"] = r[7]
        item["selected_color"] = r[8] or ""
        item["selected_size"] = r[9] or ""
        item["recipient_name"] = r[10] or ""
        item["phone_number"] = r[11] or ""
        item["province"] = r[12] or ""
        item["city"] = r[13] or ""
        item["shipping_address"] = r[14] or ""
        item["postal_code"] = r[15] or ""
        item["created_at"] = r[16] or ""
        item["reminder_sent"] = r[17] or 0
        orders_list.append(item)

    return orders_list


def get_orders_by_customer(customer_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, product_id, quantity, total_amount, status, ref_id,
               selected_color, selected_size, recipient_name, province, city, shipping_address
        FROM orders
        WHERE customer_id = ?
        ORDER BY id DESC
        LIMIT 10
        """,
        (customer_id,)
    )
    rows = cursor.fetchall()
    conn.close()

    user_orders = []
    for r in rows:
        entry = {}
        entry["id"] = r[0]
        entry["product_id"] = r[1]
        entry["quantity"] = r[2]
        entry["total_amount"] = r[3]
        entry["status"] = r[4]
        entry["ref_id"] = r[5]
        entry["selected_color"] = r[6] or ""
        entry["selected_size"] = r[7] or ""
        entry["recipient_name"] = r[8] or ""
        entry["province"] = r[9] or ""
        entry["city"] = r[10] or ""
        entry["shipping_address"] = r[11] or ""
        user_orders.append(entry)

    return user_orders