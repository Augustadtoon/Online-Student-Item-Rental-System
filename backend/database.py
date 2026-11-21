"""
backend/database.py
-------------------
Handles the SQLite database connection and table creation.
Every other backend module imports get_connection() from here.
"""

import sqlite3
import os

# Path to the SQLite database file (inside the 'database/' folder)
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "database", "school_items.db")


def get_connection():
    """
    Open and return a SQLite connection with:
      - Row factory so columns are accessible by name (e.g., row['username'])
      - Foreign key enforcement turned ON
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row          # lets you do row['column_name']
    conn.execute("PRAGMA foreign_keys = ON") # enforce FK constraints
    return conn


def database_exists():
    """
    Return True if the database file already exists on disk.
    Useful so init_db.py can warn if called a second time.
    """
    return os.path.isfile(DB_PATH)


def create_tables():
    """
    Create or migrate the application tables while preserving existing records.
    Uses CHECK constraints to enforce allowed values and quantity rules.
    """
    conn = get_connection()
    conn.execute("PRAGMA foreign_keys = OFF")
    cursor = conn.cursor()

    # ------------------------------------------------------------------
    # Table 1: users
    # ------------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id        INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name      TEXT    NOT NULL,
            username       TEXT    NOT NULL UNIQUE,
            password_hash  TEXT    NOT NULL,
            role           TEXT    NOT NULL
                           CHECK(role IN ('Admin', 'Teacher', 'Student', 'Staff')),
            account_status TEXT    NOT NULL DEFAULT 'Pending'
                           CHECK(account_status IN ('Pending', 'Approved', 'Rejected', 'Inactive')),
            school_id      TEXT,
            grade_department TEXT NOT NULL DEFAULT '',
            contact_number TEXT    NOT NULL DEFAULT '',
            email          TEXT    NOT NULL DEFAULT '',
            created_at     TEXT    NOT NULL DEFAULT (datetime('now'))
        )
    """)

    # ------------------------------------------------------------------
    # Table 2: items
    # ------------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS items (
            item_id            INTEGER PRIMARY KEY AUTOINCREMENT,
            item_name          TEXT    NOT NULL,
            category           TEXT    NOT NULL,
            description        TEXT,
            total_quantity     INTEGER NOT NULL CHECK(total_quantity >= 0),
            available_quantity INTEGER NOT NULL CHECK(available_quantity >= 0),
            rental_price_per_day REAL NOT NULL DEFAULT 0
                                 CHECK(rental_price_per_day >= 0),
            created_at         TEXT    NOT NULL DEFAULT (datetime('now')),
            -- available can never exceed total
            CHECK(available_quantity <= total_quantity)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS categories (
            category_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL UNIQUE,
            created_at  TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    cursor.execute("""
        INSERT OR IGNORE INTO categories (name) VALUES
            ('Electronics'), ('Laboratory Equipment'), ('Sports Equipment'),
            ('Books & References'), ('Office Supplies'), ('Furniture'),
            ('Audio/Visual'), ('Other')
    """)

    # ------------------------------------------------------------------
    # Table 3: borrowing_requests
    # ------------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS borrowing_requests (
            request_id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id              INTEGER NOT NULL REFERENCES users(user_id),
            item_id              INTEGER NOT NULL REFERENCES items(item_id),
            quantity             INTEGER NOT NULL CHECK(quantity > 0),
            purpose              TEXT    NOT NULL,
            request_date         TEXT    NOT NULL DEFAULT (date('now')),
            rental_start_date    TEXT    NOT NULL DEFAULT '',
            expected_return_date TEXT    NOT NULL,
            request_status       TEXT    NOT NULL DEFAULT 'Pending'
                                 CHECK(request_status IN ('Pending', 'Approved', 'Rejected')),
            admin_remarks        TEXT,
            additional_needs     TEXT    NOT NULL DEFAULT '',
            borrower_question    TEXT    NOT NULL DEFAULT '',
            rental_price_per_day REAL    NOT NULL DEFAULT 0
                                 CHECK(rental_price_per_day >= 0),
            stock_deducted       INTEGER NOT NULL DEFAULT 0
                                 CHECK(stock_deducted IN (0, 1)),
            request_source       TEXT    NOT NULL DEFAULT 'Online'
                                 CHECK(request_source IN ('Online', 'Staff-assisted')),
            created_by           INTEGER REFERENCES users(user_id)
        )
    """)

    # ------------------------------------------------------------------
    # Table 4: borrowing_records
    # ------------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS borrowing_records (
            transaction_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id           INTEGER NOT NULL UNIQUE REFERENCES borrowing_requests(request_id),
            user_id              INTEGER NOT NULL REFERENCES users(user_id),
            item_id              INTEGER NOT NULL REFERENCES items(item_id),
            quantity             INTEGER NOT NULL CHECK(quantity > 0),
            rental_price_per_day REAL    NOT NULL DEFAULT 0
                                   CHECK(rental_price_per_day >= 0),
            date_borrowed        TEXT    NOT NULL DEFAULT (date('now')),
            expected_return_date TEXT    NOT NULL,
            actual_return_date   TEXT,
            borrowing_status     TEXT    NOT NULL DEFAULT 'Borrowed'
                                 CHECK(borrowing_status IN ('Borrowed', 'Returned', 'Overdue')),
            admin_remarks        TEXT,
            return_condition     TEXT    DEFAULT 'Good',
            quantity_returned    INTEGER,
            approved_by          INTEGER REFERENCES users(user_id)
        )
    """)

    # ------------------------------------------------------------------
    # Table 5: notifications
    # ------------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            notification_id      INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id              INTEGER,
            title                TEXT    NOT NULL,
            message              TEXT    NOT NULL,
            is_read              INTEGER NOT NULL DEFAULT 0,
            created_at           TEXT    NOT NULL DEFAULT (datetime('now'))
        )
    """)

    # ------------------------------------------------------------------
    # Table 6: activity_logs
    # ------------------------------------------------------------------
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS activity_logs (
            log_id               INTEGER PRIMARY KEY AUTOINCREMENT,
            user_name            TEXT    NOT NULL,
            activity             TEXT    NOT NULL,
            details              TEXT,
            created_at           TEXT    NOT NULL DEFAULT (datetime('now'))
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notification_reminders (
            transaction_id INTEGER NOT NULL REFERENCES borrowing_records(transaction_id),
            reminder_type  TEXT    NOT NULL
                           CHECK(reminder_type IN ('Due soon', 'Due today', 'Overdue')),
            created_at     TEXT    NOT NULL DEFAULT (datetime('now')),
            PRIMARY KEY (transaction_id, reminder_type)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            payment_id    INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_id INTEGER NOT NULL REFERENCES borrowing_records(transaction_id),
            user_id       INTEGER NOT NULL REFERENCES users(user_id),
            amount        REAL NOT NULL CHECK(amount > 0),
            payment_type  TEXT NOT NULL CHECK(payment_type IN ('Rental Fee', 'Deposit')),
            payment_method TEXT NOT NULL CHECK(payment_method IN ('Cash', 'Bank Transfer', 'Other')),
            reference     TEXT NOT NULL DEFAULT '',
            recorded_by   INTEGER NOT NULL REFERENCES users(user_id),
            paid_at       TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)

    cursor.execute("PRAGMA table_info(items)")
    item_cols = [r["name"] for r in cursor.fetchall()]
    if "image_data" not in item_cols:
        cursor.execute("ALTER TABLE items ADD COLUMN image_data BLOB")

    cursor.execute("PRAGMA table_info(users)")
    user_cols = [r["name"] for r in cursor.fetchall()]
    if "school_id" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN school_id TEXT")
    if "grade_department" not in user_cols:
        cursor.execute(
            "ALTER TABLE users ADD COLUMN grade_department TEXT NOT NULL DEFAULT ''"
        )
    if "contact_number" not in user_cols:
        cursor.execute(
            "ALTER TABLE users ADD COLUMN contact_number TEXT NOT NULL DEFAULT ''"
        )
    if "email" not in user_cols:
        cursor.execute(
            "ALTER TABLE users ADD COLUMN email TEXT NOT NULL DEFAULT ''"
        )

    if "rental_price_per_day" not in item_cols:
        cursor.execute(
            "ALTER TABLE items ADD COLUMN rental_price_per_day "
            "REAL NOT NULL DEFAULT 0 CHECK(rental_price_per_day >= 0)"
        )

    # Check for missing columns in existing database instances
    cursor.execute("PRAGMA table_info(borrowing_requests)")
    br_cols = [r["name"] for r in cursor.fetchall()]
    if "rental_start_date" not in br_cols:
        cursor.execute(
            "ALTER TABLE borrowing_requests ADD COLUMN rental_start_date TEXT NOT NULL DEFAULT ''"
        )
    cursor.execute(
        "UPDATE borrowing_requests SET rental_start_date = request_date "
        "WHERE rental_start_date = ''"
    )
    if "rental_price_per_day" not in br_cols:
        cursor.execute(
            "ALTER TABLE borrowing_requests ADD COLUMN rental_price_per_day "
            "REAL NOT NULL DEFAULT 0 CHECK(rental_price_per_day >= 0)"
        )
    if "admin_remarks" not in br_cols:
        cursor.execute("ALTER TABLE borrowing_requests ADD COLUMN admin_remarks TEXT")
    if "additional_needs" not in br_cols:
        cursor.execute(
            "ALTER TABLE borrowing_requests ADD COLUMN additional_needs TEXT NOT NULL DEFAULT ''"
        )
    if "borrower_question" not in br_cols:
        cursor.execute(
            "ALTER TABLE borrowing_requests ADD COLUMN borrower_question TEXT NOT NULL DEFAULT ''"
        )
    if "stock_deducted" not in br_cols:
        cursor.execute(
            "ALTER TABLE borrowing_requests ADD COLUMN stock_deducted INTEGER NOT NULL DEFAULT 0"
        )
    if "request_source" not in br_cols:
        cursor.execute(
            "ALTER TABLE borrowing_requests ADD COLUMN request_source TEXT NOT NULL DEFAULT 'Online'"
        )
    if "created_by" not in br_cols:
        cursor.execute(
            "ALTER TABLE borrowing_requests ADD COLUMN created_by INTEGER REFERENCES users(user_id)"
        )
    if "payment_confirmed" not in br_cols:
        cursor.execute(
            "ALTER TABLE borrowing_requests ADD COLUMN payment_confirmed "
            "INTEGER NOT NULL DEFAULT 0 CHECK(payment_confirmed IN (0, 1))"
        )
    if "payment_amount" not in br_cols:
        cursor.execute(
            "ALTER TABLE borrowing_requests ADD COLUMN payment_amount REAL "
            "NOT NULL DEFAULT 0 CHECK(payment_amount >= 0)"
        )
    if "payment_confirmed_at" not in br_cols:
        cursor.execute(
            "ALTER TABLE borrowing_requests ADD COLUMN payment_confirmed_at TEXT"
        )
    if "payment_confirmed_by" not in br_cols:
        cursor.execute(
            "ALTER TABLE borrowing_requests ADD COLUMN payment_confirmed_by "
            "INTEGER REFERENCES users(user_id)"
        )

    cursor.execute("PRAGMA table_info(borrowing_records)")
    brec_cols = [r["name"] for r in cursor.fetchall()]
    if "rental_price_per_day" not in brec_cols:
        cursor.execute(
            "ALTER TABLE borrowing_records ADD COLUMN rental_price_per_day "
            "REAL NOT NULL DEFAULT 0 CHECK(rental_price_per_day >= 0)"
        )
    if "admin_remarks" not in brec_cols:
        cursor.execute("ALTER TABLE borrowing_records ADD COLUMN admin_remarks TEXT")
    if "return_condition" not in brec_cols:
        cursor.execute("ALTER TABLE borrowing_records ADD COLUMN return_condition TEXT DEFAULT 'Good'")
    if "quantity_returned" not in brec_cols:
        cursor.execute("ALTER TABLE borrowing_records ADD COLUMN quantity_returned INTEGER")
    if "approved_by" not in brec_cols:
        cursor.execute(
            "ALTER TABLE borrowing_records ADD COLUMN approved_by INTEGER REFERENCES users(user_id)"
        )
    if "picked_up_by" not in brec_cols:
        cursor.execute(
            "ALTER TABLE borrowing_records ADD COLUMN picked_up_by INTEGER REFERENCES users(user_id)"
        )
    if "pickup_condition" not in brec_cols:
        cursor.execute(
            "ALTER TABLE borrowing_records ADD COLUMN pickup_condition TEXT NOT NULL DEFAULT 'Good'"
        )

    user_table_sql = cursor.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'users'"
    ).fetchone()["sql"]
    if "'Staff'" not in user_table_sql:
        cursor.execute("""
            CREATE TABLE users_new (
                user_id          INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name        TEXT    NOT NULL,
                username         TEXT    NOT NULL UNIQUE,
                password_hash    TEXT    NOT NULL,
                role             TEXT    NOT NULL
                                 CHECK(role IN ('Admin', 'Teacher', 'Student', 'Staff')),
                account_status   TEXT    NOT NULL DEFAULT 'Pending'
                                 CHECK(account_status IN ('Pending', 'Approved', 'Rejected', 'Inactive')),
                school_id        TEXT,
                grade_department TEXT    NOT NULL DEFAULT '',
                contact_number   TEXT    NOT NULL DEFAULT '',
                email            TEXT    NOT NULL DEFAULT '',
                created_at       TEXT    NOT NULL DEFAULT (datetime('now'))
            )
        """)
        cursor.execute("""
            INSERT INTO users_new (
                user_id, full_name, username, password_hash, role, account_status,
                school_id, grade_department, contact_number, email, created_at
            )
            SELECT
                user_id, full_name, username, password_hash, role, account_status,
                school_id, grade_department, contact_number, email, created_at
            FROM users
        """)
        cursor.execute("DROP TABLE users")
        cursor.execute("ALTER TABLE users_new RENAME TO users")

    conn.commit()
    conn.execute("PRAGMA foreign_keys = ON")
    conn.close()
    print("All tables created (or already existed).")


def initialize_database():
    """
    Main entry point called by init_db.py.
    Ensures the 'database/' folder exists, then creates all tables.
    """
    # Make sure the database directory exists
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    create_tables()
