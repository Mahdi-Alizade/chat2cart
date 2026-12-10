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
            authority TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id TEXT NOT NULL,
            role TEXT NOT NULL,
            message_text TEXT NOT NULL
        )
    """)

    # بررسی اینکه اگر محصولی ثبت نشده دو مورد نمونه اضافه شود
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
    cursor.execute("SELECT id, name, price, stock, description FROM products")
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


def find_product_by_keyword(user_text):
    all_items = get_all_products()
    cleaned_text = user_text.strip()

    for prod in all_items:
        prod_name = prod["name"]
        if prod_name in cleaned_text:
            return prod

        # چک کردن کلمات کلیدی کوتاه‌تر مثل تی‌شرت یا هودی
        name_parts = prod_name.split(" ")
        first_word = name_parts[0]
        if len(first_word) > 2 and first_word in cleaned_text:
            return prod

    return None