import os, sqlite3
from pathlib import Path

DB_PATH = os.getenv('DATABASE_PATH', str(Path(__file__).resolve().parent / 'twiggy.db'))

def conn():
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c

def init_db():
    with conn() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS restaurants(id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL, is_open INTEGER DEFAULT 1, avg_eta INTEGER DEFAULT 30, rating REAL DEFAULT 4.0);
        CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY, restaurant_id INTEGER NOT NULL REFERENCES restaurants(id), name TEXT NOT NULL, description TEXT DEFAULT '', price REAL NOT NULL, is_veg INTEGER DEFAULT 0, spice_level INTEGER DEFAULT 0, allergens TEXT DEFAULT '[]', allergen_info_known INTEGER DEFAULT 0, tags TEXT DEFAULT '[]', available INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS carts(id INTEGER PRIMARY KEY, user_id INTEGER UNIQUE NOT NULL REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS cart_items(id INTEGER PRIMARY KEY, cart_id INTEGER NOT NULL REFERENCES carts(id) ON DELETE CASCADE, item_id INTEGER NOT NULL REFERENCES items(id), quantity INTEGER NOT NULL DEFAULT 1, UNIQUE(cart_id,item_id));
        CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), status TEXT NOT NULL, total REAL NOT NULL, eta_minutes INTEGER NOT NULL, restaurant_id INTEGER NOT NULL REFERENCES restaurants(id), created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS order_items(id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id), item_id INTEGER NOT NULL REFERENCES items(id), item_name TEXT NOT NULL, unit_price REAL NOT NULL, quantity INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS pending_confirmations(code TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), cart_snapshot TEXT NOT NULL, total REAL NOT NULL, restaurant_id INTEGER NOT NULL, eta_minutes INTEGER NOT NULL, expires_at INTEGER NOT NULL);
        ''')
        c.commit()
