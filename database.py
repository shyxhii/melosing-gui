"""database.py - SQLite setup."""
import sqlite3
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS rooms (
    name TEXT PRIMARY KEY,
    room_type TEXT NOT NULL CHECK (room_type IN ('Standard', 'Party')),
    min_pax INTEGER NOT NULL CHECK (min_pax >= 1),
    max_pax INTEGER NOT NULL CHECK (max_pax >= min_pax),
    hourly_rate REAL NOT NULL CHECK (hourly_rate >= 0)
);
CREATE TABLE IF NOT EXISTS menu_items (
    id INTEGER PRIMARY KEY,
    category TEXT NOT NULL,
    name TEXT NOT NULL UNIQUE,
    price REAL NOT NULL CHECK (price >= 0)
);
CREATE TABLE IF NOT EXISTS reservations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer TEXT NOT NULL,
    pax INTEGER NOT NULL CHECK (pax >= 1),
    room_name TEXT NOT NULL REFERENCES rooms(name),
    start_time TEXT NOT NULL,
    booked_minutes INTEGER NOT NULL CHECK (booked_minutes >= 60),
    extended_minutes INTEGER NOT NULL DEFAULT 0 CHECK (extended_minutes >= 0),
    status TEXT NOT NULL DEFAULT 'Reserved'
        CHECK (status IN ('Reserved', 'Active', 'Completed', 'Cancelled')),
    actual_start TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reservation_addons (
    id INTEGER PRIMARY KEY,
    reservation_id INTEGER NOT NULL REFERENCES reservations(id) ON DELETE CASCADE,
    item_id INTEGER NOT NULL REFERENCES menu_items(id),
    qty INTEGER NOT NULL CHECK (qty >= 1),
    unit_price REAL NOT NULL CHECK (unit_price >= 0)
);
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY,
    reservation_id INTEGER NOT NULL UNIQUE REFERENCES reservations(id),
    total REAL NOT NULL CHECK (total >= 0),
    cash REAL NOT NULL CHECK (cash >= total),
    change_amount REAL NOT NULL CHECK (change_amount >= 0),
    paid_at TEXT NOT NULL,
    receipt_path TEXT,
    method TEXT NOT NULL DEFAULT 'Cash' CHECK (method IN ('Cash', 'QR Ph')),
    reference TEXT
);
"""

ROOMS = [("Duet", "Standard", 1, 2, 120), ("Quartet", "Standard", 3, 4, 200),
         ("Choir", "Standard", 5, 8, 350), ("Concert", "Party", 15, 20, 800)]

MENU = {
    "Food": {"Chips": 80, "Fried Chicken": 250, "Fries": 100, "Nachos": 150,
             "Pizza": 350, "Burger": 180},
    "Drinks": {"Water": 30, "Soda": 60, "Juice": 70,
               "Iced Tea": 70, "Hot Tea": 60, "Boba Tea": 120, "Beer": 90, "Soju": 180},
    "Items": {"Tissues": 20, "Wet Wipes": 20, "Extra Microphone": 50},
}


class Database:
    def __init__(self, path="melosing.db"):
        self.path = path
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            self._add_missing_payment_columns(conn)
            conn.executemany("INSERT OR IGNORE INTO rooms VALUES (?, ?, ?, ?, ?)", ROOMS)
            conn.executemany(
                "INSERT OR IGNORE INTO menu_items(category, name, price) VALUES (?, ?, ?)",
                [(c, n, p) for c, items in MENU.items() for n, p in items.items()])

    @staticmethod
    def _add_missing_payment_columns(conn):
        """Databases made before the payment-method update get the two new columns."""
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(payments)")}
        if "method" not in columns:
            conn.execute("ALTER TABLE payments ADD COLUMN method TEXT NOT NULL DEFAULT 'Cash'"
                         " CHECK (method IN ('Cash', 'QR Ph'))")
        if "reference" not in columns:
            conn.execute("ALTER TABLE payments ADD COLUMN reference TEXT")

    @contextmanager
    def connect(self):
        """Commit on success, roll back on error, always close."""
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            with conn:
                yield conn
        finally:
            conn.close()
