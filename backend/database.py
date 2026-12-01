"""
backend/database.py
-------------------
Handles the SQLite database connection and table creation.
Every other backend module imports get_connection() from here.
"""

import os
import re
import sqlite3
import tomllib
from pathlib import Path
from typing import Any

# Path to the SQLite database file (inside the 'database/' folder)
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "database", "school_items.db")
ROOT_DIR = Path(__file__).resolve().parent.parent


def _settings() -> dict[str, Any]:
    values: dict[str, Any] = {}
    secrets_path = ROOT_DIR / ".streamlit" / "secrets.toml"
    if secrets_path.exists():
        with secrets_path.open("rb") as file:
            values = tomllib.load(file).get("database", {})
    for name, env_name in {
        "engine": "DATABASE_ENGINE", "host": "MYSQL_HOST", "port": "MYSQL_PORT",
        "user": "MYSQL_USER", "password": "MYSQL_PASSWORD", "database": "MYSQL_DATABASE",
    }.items():
        if os.getenv(env_name) is not None:
            values[name] = os.getenv(env_name)
    return values


def using_mysql() -> bool:
    return str(_settings().get("engine", "sqlite")).lower() in {"mysql", "mariadb"}


class _MySQLConnection:
    """Small compatibility wrapper for the sqlite-style API used by this app."""

    def __init__(self, connection: Any) -> None:
        self._connection = connection

    def execute(self, sql: str, parameters=()):
        return _MySQLCursor(self._connection.cursor(dictionary=True), sql, parameters)

    def cursor(self):
        return _MySQLCursor(self._connection.cursor(dictionary=True))

    def commit(self):
        self._connection.commit()

    def rollback(self):
        self._connection.rollback()

    def close(self):
        self._connection.close()


class _MySQLCursor:
    def __init__(self, cursor: Any, sql: str | None = None, parameters=()) -> None:
        self._cursor = cursor
        self.rowcount = 0
        if sql is not None:
            self.execute(sql, parameters)

    def execute(self, sql: str, parameters=()):
        self._cursor.execute(_mysql_sql(sql), tuple(parameters))
        self.rowcount = self._cursor.rowcount
        return self

    @property
    def lastrowid(self):
        return self._cursor.lastrowid

    def fetchone(self):
        return self._cursor.fetchone()

    def fetchall(self):
        return self._cursor.fetchall()

    def __iter__(self):
        return iter(self._cursor)

    def close(self):
        self._cursor.close()


def _mysql_sql(sql: str) -> str:
    sql = re.sub(r"\bINSERT\s+OR\s+IGNORE\b", "INSERT IGNORE", sql, flags=re.I)
    sql = re.sub(r"\bBEGIN\s+IMMEDIATE\b", "START TRANSACTION", sql, flags=re.I)
    sql = sql.replace("last_insert_rowid()", "LAST_INSERT_ID()")
    sql = sql.replace("datetime('now')", "CURRENT_TIMESTAMP")
    sql = sql.replace("date('now')", "CURRENT_DATE")
    return sql.replace("?", "%s")


def get_connection():
    """
    Open and return a SQLite connection with:
      - Row factory so columns are accessible by name (e.g., row['username'])
      - Foreign key enforcement turned ON
    """
    if using_mysql():
        try:
            import mysql.connector
        except ImportError as error:
            raise RuntimeError(
                "MySQL mode requires mysql-connector-python. Run "
                ".\\venv\\bin\\python.exe -m pip install mysql-connector-python."
            ) from error
        settings = _settings()
        return _MySQLConnection(mysql.connector.connect(
            host=settings.get("host", "127.0.0.1"),
            port=int(settings.get("port", 3306)),
            user=settings.get("user", "root"),
            password=settings.get("password", ""),
            database=settings.get("database", "school_items"),
        ))

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row          # lets you do row['column_name']
    conn.execute("PRAGMA foreign_keys = ON") # enforce FK constraints
    return conn


def database_exists():
    """
    Return True if the database file already exists on disk.
    Useful so init_db.py can warn if called a second time.
    """
    return True if using_mysql() else os.path.isfile(DB_PATH)


MYSQL_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
 user_id INT PRIMARY KEY AUTO_INCREMENT, full_name VARCHAR(255) NOT NULL,
 username VARCHAR(255) NOT NULL UNIQUE, password_hash TEXT NOT NULL,
 role VARCHAR(20) NOT NULL, account_status VARCHAR(20) NOT NULL DEFAULT 'Pending',
 school_id VARCHAR(255), grade_department VARCHAR(255) NOT NULL DEFAULT '',
 contact_number VARCHAR(100) NOT NULL DEFAULT '', email VARCHAR(255) NOT NULL DEFAULT '',
 firebase_uid VARCHAR(255) UNIQUE, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS items (
 item_id INT PRIMARY KEY AUTO_INCREMENT, item_name VARCHAR(255) NOT NULL,
 category VARCHAR(255) NOT NULL, description TEXT, total_quantity INT NOT NULL,
 available_quantity INT NOT NULL, rental_price_per_day DECIMAL(12,2) NOT NULL DEFAULT 0,
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, image_data LONGBLOB
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS categories (
 category_id INT PRIMARY KEY AUTO_INCREMENT, name VARCHAR(255) NOT NULL UNIQUE,
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS borrowing_requests (
 request_id INT PRIMARY KEY AUTO_INCREMENT, user_id INT NOT NULL, item_id INT NOT NULL,
 quantity INT NOT NULL, purpose TEXT NOT NULL, request_date DATE NOT NULL DEFAULT (CURRENT_DATE),
 rental_start_date VARCHAR(30) NOT NULL DEFAULT '', expected_return_date VARCHAR(30) NOT NULL,
 request_status VARCHAR(20) NOT NULL DEFAULT 'Pending', admin_remarks TEXT,
 item_remarks TEXT NOT NULL DEFAULT '', request_group_id VARCHAR(255) NOT NULL DEFAULT '', additional_needs TEXT NOT NULL DEFAULT '',
 borrower_question TEXT NOT NULL DEFAULT '', rental_price_per_day DECIMAL(12,2) NOT NULL DEFAULT 0,
 stock_deducted TINYINT NOT NULL DEFAULT 0, request_source VARCHAR(30) NOT NULL DEFAULT 'Online',
 created_by INT, event_title VARCHAR(255) NOT NULL DEFAULT '', event_date VARCHAR(30) NOT NULL DEFAULT '',
 event_time_from VARCHAR(30) NOT NULL DEFAULT '', event_time_to VARCHAR(30) NOT NULL DEFAULT '', event_venue VARCHAR(255) NOT NULL DEFAULT '',
 expected_attendees INT NOT NULL DEFAULT 0, event_purpose TEXT NOT NULL DEFAULT '',
 payment_confirmed TINYINT NOT NULL DEFAULT 0, payment_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
 payment_confirmed_at DATETIME NULL, payment_confirmed_by INT NULL,
 FOREIGN KEY (user_id) REFERENCES users(user_id), FOREIGN KEY (item_id) REFERENCES items(item_id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS borrowing_records (
 transaction_id INT PRIMARY KEY AUTO_INCREMENT, request_id INT NOT NULL UNIQUE, user_id INT NOT NULL,
 item_id INT NOT NULL, quantity INT NOT NULL, rental_price_per_day DECIMAL(12,2) NOT NULL DEFAULT 0,
 date_borrowed DATE NOT NULL DEFAULT (CURRENT_DATE), expected_return_date VARCHAR(30) NOT NULL, actual_return_date VARCHAR(30),
 borrowing_status VARCHAR(20) NOT NULL DEFAULT 'Borrowed', admin_remarks TEXT,
 return_condition VARCHAR(100) DEFAULT 'Good', quantity_returned INT, approved_by INT,
 picked_up_by INT, pickup_condition VARCHAR(100) NOT NULL DEFAULT 'Good',
 hidden_from_history TINYINT NOT NULL DEFAULT 0,
 FOREIGN KEY (request_id) REFERENCES borrowing_requests(request_id), FOREIGN KEY (user_id) REFERENCES users(user_id),
 FOREIGN KEY (item_id) REFERENCES items(item_id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS notifications (
 notification_id INT PRIMARY KEY AUTO_INCREMENT, user_id INT, title VARCHAR(255) NOT NULL,
 message TEXT NOT NULL, is_read TINYINT NOT NULL DEFAULT 0, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS activity_logs (
 log_id INT PRIMARY KEY AUTO_INCREMENT, user_name VARCHAR(255) NOT NULL, activity VARCHAR(255) NOT NULL,
 details TEXT, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS notification_reminders (
 transaction_id INT NOT NULL, reminder_type VARCHAR(30) NOT NULL, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY (transaction_id, reminder_type), FOREIGN KEY (transaction_id) REFERENCES borrowing_records(transaction_id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS payments (
 payment_id INT PRIMARY KEY AUTO_INCREMENT, transaction_id INT NOT NULL, user_id INT NOT NULL,
 amount DECIMAL(12,2) NOT NULL, payment_type VARCHAR(30) NOT NULL, payment_method VARCHAR(30) NOT NULL,
 reference VARCHAR(255) NOT NULL DEFAULT '', recorded_by INT NOT NULL, paid_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY (transaction_id) REFERENCES borrowing_records(transaction_id), FOREIGN KEY (user_id) REFERENCES users(user_id),
 FOREIGN KEY (recorded_by) REFERENCES users(user_id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS borrowing_feedback (
 feedback_id INT PRIMARY KEY AUTO_INCREMENT, transaction_id INT NOT NULL UNIQUE, user_id INT NOT NULL,
 rating INT NOT NULL, comments TEXT NOT NULL, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY (transaction_id) REFERENCES borrowing_records(transaction_id), FOREIGN KEY (user_id) REFERENCES users(user_id)
) ENGINE=InnoDB;
CREATE TABLE IF NOT EXISTS password_resets (
 reset_id INT PRIMARY KEY AUTO_INCREMENT, user_id INT NOT NULL, code_hash TEXT NOT NULL,
 expires_at BIGINT NOT NULL, attempts INT NOT NULL DEFAULT 0, used TINYINT NOT NULL DEFAULT 0,
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY (user_id) REFERENCES users(user_id)
) ENGINE=InnoDB;
"""

DEFAULT_CATEGORIES = (
    "Audio Equipment", "Computer Equipment", "Classroom Equipment", "Office Equipment",
    "Sports Equipment", "Event Equipment", "Electronics", "Laboratory Equipment",
    "Books & References", "Office Supplies", "Furniture", "Audio/Visual", "Other",
)


def _create_mysql_tables():
    conn = get_connection()
    try:
        for statement in MYSQL_SCHEMA.split(";"):
            if statement.strip():
                conn.execute(statement)
        for category in DEFAULT_CATEGORIES:
            conn.execute("INSERT IGNORE INTO categories (name) VALUES (?)", (category,))
        conn.commit()
    finally:
        conn.close()


def create_tables():
    """
    Create or migrate the application tables while preserving existing records.
    Uses CHECK constraints to enforce allowed values and quantity rules.
    """
    if using_mysql():
        _create_mysql_tables()
        print("MySQL tables created (or already existed).")
        return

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
            firebase_uid   TEXT    UNIQUE,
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
            ('Audio Equipment'), ('Computer Equipment'), ('Classroom Equipment'),
            ('Office Equipment'), ('Sports Equipment'), ('Event Equipment'),
            ('Electronics'), ('Laboratory Equipment'),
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
            item_remarks         TEXT    NOT NULL DEFAULT '',
            request_group_id     TEXT    NOT NULL DEFAULT '',
            additional_needs     TEXT    NOT NULL DEFAULT '',
            borrower_question    TEXT    NOT NULL DEFAULT '',
            rental_price_per_day REAL    NOT NULL DEFAULT 0
                                 CHECK(rental_price_per_day >= 0),
            stock_deducted       INTEGER NOT NULL DEFAULT 0
                                 CHECK(stock_deducted IN (0, 1)),
            request_source       TEXT    NOT NULL DEFAULT 'Online'
                                 CHECK(request_source IN ('Online', 'Staff-assisted')),
            created_by           INTEGER REFERENCES users(user_id),
            event_title          TEXT    NOT NULL DEFAULT '',
            event_date           TEXT    NOT NULL DEFAULT '',
            event_time_from      TEXT    NOT NULL DEFAULT '',
            event_time_to        TEXT    NOT NULL DEFAULT '',
            event_venue          TEXT    NOT NULL DEFAULT '',
            expected_attendees   INTEGER NOT NULL DEFAULT 0 CHECK(expected_attendees >= 0),
            event_purpose        TEXT    NOT NULL DEFAULT ''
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
            approved_by          INTEGER REFERENCES users(user_id),
            hidden_from_history  INTEGER NOT NULL DEFAULT 0
                                   CHECK(hidden_from_history IN (0, 1))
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

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS borrowing_feedback (
            feedback_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_id INTEGER NOT NULL UNIQUE REFERENCES borrowing_records(transaction_id),
            user_id       INTEGER NOT NULL REFERENCES users(user_id),
            rating        INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
            comments      TEXT NOT NULL DEFAULT '',
            created_at    TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS password_resets (
            reset_id    INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL REFERENCES users(user_id),
            code_hash   TEXT    NOT NULL,
            expires_at  INTEGER NOT NULL,
            attempts    INTEGER NOT NULL DEFAULT 0,
            used        INTEGER NOT NULL DEFAULT 0 CHECK(used IN (0, 1)),
            created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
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
    if "firebase_uid" not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN firebase_uid TEXT")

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
    if "item_remarks" not in br_cols:
        cursor.execute(
            "ALTER TABLE borrowing_requests ADD COLUMN item_remarks TEXT NOT NULL DEFAULT ''"
        )
    if "request_group_id" not in br_cols:
        cursor.execute(
            "ALTER TABLE borrowing_requests ADD COLUMN request_group_id TEXT NOT NULL DEFAULT ''"
        )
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
    for column in ("event_title", "event_date", "event_time_from", "event_time_to", "event_venue", "event_purpose"):
        if column not in br_cols:
            cursor.execute(
                f"ALTER TABLE borrowing_requests ADD COLUMN {column} TEXT NOT NULL DEFAULT ''"
            )
    if "expected_attendees" not in br_cols:
        cursor.execute(
            "ALTER TABLE borrowing_requests ADD COLUMN expected_attendees INTEGER NOT NULL DEFAULT 0"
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
    if "hidden_from_history" not in brec_cols:
        cursor.execute(
            "ALTER TABLE borrowing_records ADD COLUMN hidden_from_history "
            "INTEGER NOT NULL DEFAULT 0 CHECK(hidden_from_history IN (0, 1))"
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
