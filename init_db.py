"""
Initialize or update the SQLite database schema.
Safe to rerun: existing tables are preserved and missing columns are added.

Usage:
    python init_db.py
"""

from backend.database import initialize_database

if __name__ == "__main__":
    initialize_database()
    print("Database initialized.")
