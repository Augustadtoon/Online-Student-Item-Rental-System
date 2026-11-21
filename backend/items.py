"""
backend/items.py
----------------
Handles rental item inventory:
  - View all rental items or only available ones
  - Look up a single item by ID
  - Keyword search across name, category, and description
  - Add, update, and delete items (Admin and Staff)
  - Guards prevent deleting or shrinking items that are actively rented
"""

import math
from io import BytesIO
from PIL import Image, UnidentifiedImageError

from backend.database import get_connection
from backend.auth import require_role


# ======================================================================
# READ OPERATIONS (any logged-in user)
# ======================================================================

def get_all_items() -> list[dict]:
    """Return every item in the inventory, ordered by name."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM items ORDER BY item_name ASC"
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_available_items() -> list[dict]:
    """Return only items that have at least 1 unit available to borrow."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM items WHERE available_quantity > 0 ORDER BY item_name ASC"
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_item_by_id(item_id: int) -> dict | None:
    """
    Return a single item as a dict, or None if the item_id does not exist.
    """
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM items WHERE item_id = ?", (item_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def search_items(keyword: str) -> list[dict]:
    """
    Search items whose name, category, or description contains the keyword.
    Case-insensitive (SQLite LIKE is case-insensitive for ASCII by default).
    """
    pattern = f"%{keyword}%"
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT * FROM items
        WHERE item_name   LIKE ?
           OR category    LIKE ?
           OR description LIKE ?
        ORDER BY item_name ASC
        """,
        (pattern, pattern, pattern),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


# ======================================================================
# WRITE OPERATIONS (Admin and Staff)
# ======================================================================

def _normalize_rental_price(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        amount = float(value)
    except (OverflowError, ValueError):
        return None
    if not math.isfinite(amount) or amount <= 0:
        return None
    return amount


def _validate_image_data(image_data: bytes | None) -> tuple[bool, str]:
    if image_data is None:
        return True, ""
    if not isinstance(image_data, bytes) or len(image_data) > 3 * 1024 * 1024:
        return False, "Item images must be valid files no larger than 3 MB."
    try:
        with Image.open(BytesIO(image_data)) as image:
            if image.format not in ("PNG", "JPEG", "WEBP"):
                return False, "Use a PNG, JPEG, or WEBP item image."
            image.verify()
    except (UnidentifiedImageError, OSError):
        return False, "The uploaded item image is not a valid image."
    return True, ""


def add_item(
    admin_user: dict,
    name: str,
    category: str,
    description: str,
    total_qty: int,
    rental_price_per_day: float,
    image_data: bytes | None = None,
) -> tuple[bool, str]:
    """
    Add a brand-new item to the inventory.
    - Admin or Staff only.
    - total_qty must be >= 0.
    - available_quantity starts equal to total_qty (nothing borrowed yet).
    Returns (True, success_message) or (False, error_message).
    """
    ok, msg = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return False, msg

    if not name.strip():
        return False, "Item name cannot be empty."
    if not category.strip():
        return False, "Category cannot be empty."
    if not isinstance(total_qty, int) or total_qty < 0:
        return False, "Total quantity must be a non-negative whole number."
    normalized_rental_price = _normalize_rental_price(rental_price_per_day)
    if normalized_rental_price is None:
        return False, "Daily rental price must be greater than zero."
    valid_image, image_message = _validate_image_data(image_data)
    if not valid_image:
        return False, image_message

    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO items
                (item_name, category, description, total_quantity, available_quantity,
                 rental_price_per_day, image_data)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name.strip(), category.strip(), description.strip(), total_qty,
                total_qty, normalized_rental_price, image_data,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return True, f"Item '{name.strip()}' added successfully."


def update_item(
    admin_user: dict,
    item_id: int,
    name: str,
    category: str,
    description: str,
    total_qty: int,
    rental_price_per_day: float,
    image_data: bytes | None = None,
) -> tuple[bool, str]:
    """
    Update an existing item's details.
    - Admin or Staff only.
    - Refuses to lower total_qty below the number of units currently borrowed
      or reserved for pending requests.
      (committed_units = total_quantity - available_quantity)
    Returns (True, success_message) or (False, error_message).
    """
    ok, msg = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return False, msg

    if not isinstance(total_qty, int) or total_qty < 0:
        return False, "Total quantity must be a non-negative whole number."
    if not name.strip():
        return False, "Item name cannot be empty."
    if not category.strip():
        return False, "Category cannot be empty."
    normalized_rental_price = _normalize_rental_price(rental_price_per_day)
    if normalized_rental_price is None:
        return False, "Daily rental price must be greater than zero."
    valid_image, image_message = _validate_image_data(image_data)
    if not valid_image:
        return False, image_message

    conn = get_connection()
    item = conn.execute(
        "SELECT total_quantity, available_quantity FROM items WHERE item_id = ?",
        (item_id,)
    ).fetchone()

    if item is None:
        conn.close()
        return False, "Item not found."

    committed_units = item["total_quantity"] - item["available_quantity"]

    if total_qty < committed_units:
        conn.close()
        return (
            False,
            f"Cannot set total quantity to {total_qty}. "
            f"{committed_units} unit(s) are borrowed or reserved for pending requests.",
        )

    # Recalculate available quantity after the update
    new_available = total_qty - committed_units

    conn.execute(
        """
        UPDATE items
        SET item_name = ?, category = ?, description = ?,
            total_quantity = ?, available_quantity = ?, rental_price_per_day = ?,
            image_data = COALESCE(?, image_data)
        WHERE item_id = ?
        """,
        (
            name.strip(), category.strip(), description.strip(), total_qty,
            new_available, normalized_rental_price, image_data, item_id,
        ),
    )
    conn.commit()
    conn.close()
    return True, f"Item '{name.strip()}' updated successfully."


def delete_item(admin_user: dict, item_id: int) -> tuple[bool, str]:
    """
    Permanently delete an item from the inventory.
    - Admin or Staff only.
    - Refuses if the item has any active borrowing records (Borrowed/Overdue)
      OR any pending borrowing requests.
    Returns (True, success_message) or (False, error_message).
    """
    ok, msg = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return False, msg

    conn = get_connection()

    # Check that the item exists
    item = conn.execute(
        "SELECT item_name FROM items WHERE item_id = ?", (item_id,)
    ).fetchone()

    if item is None:
        conn.close()
        return False, "Item not found."

    # Check for active borrow records
    active_borrows = conn.execute(
        """
        SELECT COUNT(*) as cnt FROM borrowing_records
        WHERE item_id = ? AND borrowing_status IN ('Borrowed', 'Overdue')
        """,
        (item_id,)
    ).fetchone()["cnt"]

    if active_borrows > 0:
        conn.close()
        return False, f"Cannot delete: {active_borrows} unit(s) are currently borrowed."

    # Check for pending requests
    pending_requests = conn.execute(
        """
        SELECT COUNT(*) as cnt FROM borrowing_requests
        WHERE item_id = ? AND request_status = 'Pending'
        """,
        (item_id,)
    ).fetchone()["cnt"]

    if pending_requests > 0:
        conn.close()
        return False, f"Cannot delete: {pending_requests} pending request(s) exist for this item."

    item_name = item["item_name"]
    conn.execute("DELETE FROM items WHERE item_id = ?", (item_id,))
    conn.commit()
    conn.close()
    return True, f"Item '{item_name}' deleted successfully."
