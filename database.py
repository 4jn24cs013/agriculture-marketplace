import sqlite3
from pathlib import Path
from datetime import datetime, timedelta

DB_PATH = Path(__file__).resolve().parent.parent / "agriconnect.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_conn()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT UNIQUE NOT NULL,
            role TEXT NOT NULL DEFAULT 'Farmer',
            location TEXT DEFAULT '',
            language TEXT DEFAULT 'English',
            crops_info TEXT DEFAULT '',
            wallet_balance REAL DEFAULT 0,
            reward_points INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS crops (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            farmer_id INTEGER,
            farmer_name TEXT NOT NULL,
            crop TEXT NOT NULL,
            qty INTEGER NOT NULL,
            quality TEXT NOT NULL,
            ai_quality_score INTEGER DEFAULT 92,
            price REAL NOT NULL,
            harvest_date TEXT DEFAULT '',
            location TEXT NOT NULL,
            details TEXT DEFAULT '',
            image_data TEXT DEFAULT '',
            emoji TEXT DEFAULT '🌱',
            status TEXT DEFAULT 'Open',
            auction_end TEXT NOT NULL,
            created_at TEXT NOT NULL,
            batch_id TEXT DEFAULT '',
            variety TEXT DEFAULT 'Local Hybrid',
            farming_method TEXT DEFAULT 'Traditional',
            qr_token TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS bids (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            crop_id INTEGER NOT NULL,
            crop_name TEXT NOT NULL,
            buyer_id INTEGER,
            buyer_name TEXT NOT NULL,
            qty INTEGER NOT NULL,
            amount REAL NOT NULL,
            delivery TEXT DEFAULT 'Farm pickup',
            status TEXT DEFAULT 'Pending',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ref TEXT UNIQUE NOT NULL,
            crop_id INTEGER NOT NULL,
            crop_name TEXT NOT NULL,
            farmer_name TEXT NOT NULL,
            buyer_name TEXT NOT NULL,
            qty INTEGER NOT NULL,
            price REAL NOT NULL,
            total_amount REAL NOT NULL,
            status TEXT DEFAULT 'Completed',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS wallet_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            type TEXT NOT NULL,
            amount REAL NOT NULL,
            note TEXT DEFAULT 'Simulated',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS points_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            reason TEXT NOT NULL,
            points INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            crop_id INTEGER,
            sender_name TEXT NOT NULL,
            sender_role TEXT NOT NULL,
            receiver_name TEXT NOT NULL,
            text TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS equipment_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            item_name TEXT NOT NULL,
            category TEXT NOT NULL,
            points_used INTEGER DEFAULT 0,
            price_paid REAL DEFAULT 0,
            status TEXT DEFAULT 'Confirmed (Demo)',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_number TEXT UNIQUE NOT NULL,
            transaction_id INTEGER UNIQUE NOT NULL,
            transaction_ref TEXT NOT NULL,
            crop_id INTEGER NOT NULL,
            farmer_id INTEGER,
            farmer_name TEXT NOT NULL,
            farmer_location TEXT DEFAULT '',
            farmer_phone TEXT DEFAULT '',
            buyer_id INTEGER,
            buyer_name TEXT NOT NULL,
            buyer_location TEXT DEFAULT '',
            buyer_phone TEXT DEFAULT '',
            crop_name TEXT NOT NULL,
            qty_kg INTEGER NOT NULL,
            unit_price_qtl REAL NOT NULL,
            gross_amount REAL NOT NULL,
            transport_charges REAL DEFAULT 0,
            tax_rate REAL DEFAULT 0,
            tax_amount REAL DEFAULT 0,
            total_payable REAL NOT NULL,
            payment_status TEXT DEFAULT 'Pending',
            created_at TEXT NOT NULL,
            FOREIGN KEY (transaction_id) REFERENCES transactions(id)
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor_name TEXT NOT NULL,
            actor_role TEXT NOT NULL,
            action TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            details TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );
        """
    )

    # Seed initial demo data if empty
    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        now = datetime.utcnow().isoformat()
        cur.executemany(
            """
            INSERT INTO users (name, phone, role, location, language, crops_info, wallet_balance, reward_points, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                ("Ravi Kumar", "9876543210", "Farmer", "Shivamogga, Karnataka", "Kannada", "Tomato, Rice", 0, 120, now),
                ("Lakshmi Devi", "9876543211", "Farmer", "Davanagere, Karnataka", "Kannada", "Onion, Maize", 0, 150, now),
                ("FreshMart Wholesale", "9876500001", "Buyer", "Bengaluru, Karnataka", "English", "Vegetables & Grains", 5000, 0, now),
                ("GreenBasket Retail", "9876500002", "Buyer", "Mysuru, Karnataka", "English", "Fresh Produce", 12000, 0, now),
                ("Platform Admin", "9999999999", "Admin", "Bengaluru, Karnataka", "English", "Operations", 0, 0, now),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM crops").fetchone()[0] == 0:
        now = datetime.utcnow()
        end1 = (now + timedelta(hours=6)).isoformat()
        end2 = (now + timedelta(hours=10)).isoformat()
        end3 = (now + timedelta(hours=14)).isoformat()
        cur.executemany(
            """
            INSERT INTO crops (farmer_id, farmer_name, crop, qty, quality, ai_quality_score, price, harvest_date, location, details, emoji, status, auction_end, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (1, "Ravi Kumar", "Tomato", 500, "Grade A", 94, 2400, "2026-12-01", "Shivamogga", "Freshly harvested hybrid tomatoes, crate packed.", "🍅", "Open", end1, now.isoformat()),
                (2, "Lakshmi Devi", "Onion", 800, "Premium", 96, 2100, "2026-11-30", "Davanagere", "Dry cured red onions, uniform size.", "🧅", "Open", end2, now.isoformat()),
                (1, "Ravi Kumar", "Rice", 1200, "Grade A", 91, 3200, "2026-11-28", "Mandya", "Sona Masoori paddy, moisture < 13%.", "🌾", "Open", end3, now.isoformat()),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM bids").fetchone()[0] == 0:
        now = datetime.utcnow().isoformat()
        cur.executemany(
            """
            INSERT INTO bids (crop_id, crop_name, buyer_id, buyer_name, qty, amount, delivery, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (1, "Tomato", 3, "FreshMart Wholesale", 500, 2450, "Farm pickup", "Pending", now),
                (1, "Tomato", 4, "GreenBasket Retail", 500, 2520, "Shivamogga delivery", "Pending", now),
                (2, "Onion", 3, "City Foods", 800, 2180, "Farm pickup", "Pending", now),
                (3, "Rice", 4, "Annapurna Traders", 1200, 3300, "Warehouse", "Pending", now),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM wallet_history").fetchone()[0] == 0:
        now = datetime.utcnow().isoformat()
        cur.execute(
            "INSERT INTO wallet_history (user_id, type, amount, note, created_at) VALUES (?, ?, ?, ?, ?)",
            (3, "Opening demo balance", 5000, "Simulated", now),
        )

    if cur.execute("SELECT COUNT(*) FROM points_history").fetchone()[0] == 0:
        now = datetime.utcnow().isoformat()
        cur.executemany(
            "INSERT INTO points_history (user_id, reason, points, created_at) VALUES (?, ?, ?, ?)",
            [
                (1, "Welcome & Profile Completion", 20, now),
                (1, "Initial Crop Listings", 100, now),
            ],
        )

    # Safe migrations for existing databases
    for col, col_def in [
        ("batch_id", "TEXT DEFAULT ''"),
        ("variety", "TEXT DEFAULT 'Local Hybrid'"),
        ("farming_method", "TEXT DEFAULT 'Traditional'"),
        ("qr_token", "TEXT DEFAULT ''"),
    ]:
        try:
            cur.execute(f"ALTER TABLE crops ADD COLUMN {col} {col_def}")
        except sqlite3.OperationalError:
            pass

    # Backfill qr_token & batch_id for any existing crops without one
    import uuid
    for row in cur.execute("SELECT id FROM crops WHERE qr_token IS NULL OR qr_token = ''").fetchall():
        cur.execute(
            "UPDATE crops SET qr_token = ?, batch_id = ? WHERE id = ?",
            (uuid.uuid4().hex[:12], f"BATCH-2026-{row['id']:04d}", row["id"]),
        )

    conn.commit()
    conn.close()
