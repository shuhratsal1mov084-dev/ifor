import sqlite3

DB_PATH = "bot_data.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    cur = conn.cursor()

    # Menyu kategoriyalari
    cur.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            emoji TEXT DEFAULT '🍽'
        )
    """)

    # Menyu taomlar
    cur.execute("""
        CREATE TABLE IF NOT EXISTS menu_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_id INTEGER,
            name TEXT NOT NULL,
            description TEXT,
            price INTEGER NOT NULL,
            available INTEGER DEFAULT 1,
            FOREIGN KEY (category_id) REFERENCES categories(id)
        )
    """)

    # Zakazlar
    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            user_name TEXT,
            phone TEXT,
            address TEXT,
            latitude REAL,
            longitude REAL,
            items TEXT,
            total_price INTEGER,
            status TEXT DEFAULT 'yangi',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()

# ── Kategoriyalar ──────────────────────────────────────────
def add_category(name, emoji="🍽"):
    conn = get_conn()
    conn.execute("INSERT INTO categories (name, emoji) VALUES (?, ?)", (name, emoji))
    conn.commit()
    conn.close()

def get_categories():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM categories").fetchall()
    conn.close()
    return rows

def delete_category(cat_id):
    conn = get_conn()
    conn.execute("DELETE FROM menu_items WHERE category_id=?", (cat_id,))
    conn.execute("DELETE FROM categories WHERE id=?", (cat_id,))
    conn.commit()
    conn.close()

# ── Menyu taomlar ──────────────────────────────────────────
def add_menu_item(category_id, name, description, price):
    conn = get_conn()
    conn.execute(
        "INSERT INTO menu_items (category_id, name, description, price) VALUES (?,?,?,?)",
        (category_id, name, description, price)
    )
    conn.commit()
    conn.close()

def get_items_by_category(category_id):
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM menu_items WHERE category_id=? AND available=1", (category_id,)
    ).fetchall()
    conn.close()
    return rows

def get_all_items():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM menu_items").fetchall()
    conn.close()
    return rows

def toggle_item(item_id):
    conn = get_conn()
    conn.execute(
        "UPDATE menu_items SET available = CASE WHEN available=1 THEN 0 ELSE 1 END WHERE id=?",
        (item_id,)
    )
    conn.commit()
    conn.close()

def delete_item(item_id):
    conn = get_conn()
    conn.execute("DELETE FROM menu_items WHERE id=?", (item_id,))
    conn.commit()
    conn.close()

def get_item(item_id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM menu_items WHERE id=?", (item_id,)).fetchone()
    conn.close()
    return row

# ── Zakazlar ───────────────────────────────────────────────
def create_order(user_id, user_name, phone, address, lat, lon, items, total):
    conn = get_conn()
    cur = conn.execute(
        """INSERT INTO orders
           (user_id, user_name, phone, address, latitude, longitude, items, total_price)
           VALUES (?,?,?,?,?,?,?,?)""",
        (user_id, user_name, phone, address, lat, lon, items, total)
    )
    order_id = cur.lastrowid
    conn.commit()
    conn.close()
    return order_id

def get_orders(status=None):
    conn = get_conn()
    if status:
        rows = conn.execute(
            "SELECT * FROM orders WHERE status=? ORDER BY created_at DESC", (status,)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM orders ORDER BY created_at DESC LIMIT 50"
        ).fetchall()
    conn.close()
    return rows

def update_order_status(order_id, status):
    conn = get_conn()
    conn.execute("UPDATE orders SET status=? WHERE id=?", (status, order_id))
    conn.commit()
    conn.close()