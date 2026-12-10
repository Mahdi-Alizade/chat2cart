import sqlite3
import config


def get_connection():
    conn = sqlite3.connect(config.DB_FILE)
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price INTEGER NOT NULL,
            stock INTEGER NOT NULL,
            description TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id TEXT NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            total_amount INTEGER NOT NULL,
            status TEXT NOT NULL,
            authority TEXT,
            ref_id TEXT
        )
    """)

    try:
        cursor.execute("ALTER TABLE orders ADD COLUMN ref_id TEXT")
    except sqlite3.OperationalError:
        pass

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id TEXT NOT NULL,
            role TEXT NOT NULL,
            message_text TEXT NOT NULL
        )
    """)

    cursor.execute("SELECT COUNT(*) FROM products")
    row = cursor.fetchone()
    total_products = 0
    if row is not None:
        total_products = row[0]

    if total_products == 0:
        sample_items = [
            ("تی‌شرت نخی مشکی", 480000, 15, "جنس نخ پنبه سوپر، سایزبندی L و XL"),
            ("هودی دورس طوسی", 950000, 8, "داخل کرک گرم، مناسب پاییز و زمستان")
        ]
        for item in sample_items:
            cursor.execute(
                "INSERT INTO products (name, price, stock, description) VALUES (?, ?, ?, ?)",
                (item[0], item[1], item[2], item[3])
            )

    conn.commit()
    conn.close()


def get_all_products():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, price, stock, description FROM products ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()

    products_list = []
    for r in rows:
        item_dict = {}
        item_dict["id"] = r[0]
        item_dict["name"] = r[1]
        item_dict["price"] = r[2]
        item_dict["stock"] = r[3]
        item_dict["description"] = r[4]
        products_list.append(item_dict)

    return products_list


def get_product_by_id(product_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, name, price, stock, description FROM products WHERE id = ?",
        (product_id,)
    )
    row = cursor.fetchone()
    conn.close()

    if row is None:
        return None

    prod = {}
    prod["id"] = row[0]
    prod["name"] = row[1]
    prod["price"] = row[2]
    prod["stock"] = row[3]
    prod["description"] = row[4]
    return prod


def add_product(name, price, stock, description):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO products (name, price, stock, description) VALUES (?, ?, ?, ?)",
        (name, price, stock, description)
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


def create_order(customer_id, product_id, quantity, total_amount):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO orders (customer_id, product_id, quantity, total_amount, status) VALUES (?, ?, ?, ?, ?)",
        (customer_id, product_id, quantity, total_amount, "pending")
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


def get_order_by_authority(authority):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, customer_id, product_id, quantity, total_amount, status, authority, ref_id FROM orders WHERE authority = ?",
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


def get_all_orders():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, customer_id, product_id, quantity, total_amount, status, authority, ref_id FROM orders ORDER BY id DESC"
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
        orders_list.append(item)

    return orders_list


def get_orders_by_customer(customer_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, product_id, quantity, total_amount, status, ref_id FROM orders WHERE customer_id = ? ORDER BY id DESC LIMIT 10",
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
        user_orders.append(entry)

    return user_orders