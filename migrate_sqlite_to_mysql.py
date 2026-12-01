"""Copy the existing SQLite data into the configured MySQL database.

Run after creating the ``school_items`` database and configuring
``.streamlit/secrets.toml`` with ``engine = "mysql"``.
"""

import sqlite3
from pathlib import Path

from backend.database import DB_PATH, get_connection, initialize_database, using_mysql


TABLES = (
    "users", "categories", "items", "borrowing_requests", "borrowing_records",
    "notifications", "activity_logs", "notification_reminders", "payments",
    "borrowing_feedback", "password_resets",
)


def main() -> None:
    if not using_mysql():
        raise SystemExit("Set engine = 'mysql' in .streamlit/secrets.toml first.")

    initialize_database()
    source = sqlite3.connect(DB_PATH)
    source.row_factory = sqlite3.Row
    target = get_connection()
    try:
        for table in TABLES:
            columns = [row[1] for row in source.execute(f"PRAGMA table_info({table})")]
            rows = source.execute(f"SELECT {', '.join(columns)} FROM {table}").fetchall()
            if not rows:
                continue
            placeholders = ", ".join("?" for _ in columns)
            column_sql = ", ".join(columns)
            for row in rows:
                target.execute(
                    f"INSERT IGNORE INTO {table} ({column_sql}) VALUES ({placeholders})",
                    tuple(row[column] for column in columns),
                )
            print(f"Copied {len(rows)} rows from {table}.")
        target.commit()
    finally:
        source.close()
        target.close()


if __name__ == "__main__":
    main()
