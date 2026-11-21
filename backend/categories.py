"""Rental item category management."""

from backend.auth import require_role
from backend.database import get_connection


def get_categories() -> list[str]:
    """Return all categories alphabetically."""
    conn = get_connection()
    try:
        rows = conn.execute("SELECT name FROM categories ORDER BY name").fetchall()
        return [row["name"] for row in rows]
    finally:
        conn.close()


def add_category(admin_user: dict, name: str) -> tuple[bool, str]:
    """Create a category. Admin and Staff only."""
    ok, message = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return False, message
    name = name.strip()
    if not name or len(name) > 80:
        return False, "Category name must contain 1 to 80 characters."

    conn = get_connection()
    try:
        conn.execute("INSERT INTO categories (name) VALUES (?)", (name,))
        conn.commit()
        return True, f"Category '{name}' added."
    except Exception as error:
        if "UNIQUE constraint failed" in str(error):
            return False, "That category already exists."
        raise
    finally:
        conn.close()


def delete_category(admin_user: dict, name: str) -> tuple[bool, str]:
    """Delete an unused category. Admin and Staff only."""
    ok, message = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return False, message

    conn = get_connection()
    try:
        used = conn.execute(
            "SELECT 1 FROM items WHERE category = ? LIMIT 1", (name,)
        ).fetchone()
        if used:
            return False, "This category is assigned to inventory items."
        deleted = conn.execute("DELETE FROM categories WHERE name = ?", (name,))
        conn.commit()
        if not deleted.rowcount:
            return False, "Category not found."
        return True, f"Category '{name}' deleted."
    finally:
        conn.close()
