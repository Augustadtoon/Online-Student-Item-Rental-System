"""
backend/borrowing.py
--------------------
Handles the full borrowing lifecycle:
  - Create borrowing requests (Teachers/Students)
  - Admin: view pending requests, approve or reject them
  - Approval inserts a borrowing_record and deducts available_quantity
  - Admin: confirm item return, which restores available_quantity
  - Auto-detect overdue items (status flipped when expected date passes)
  - View records filtered by user or admin
"""

from datetime import date
import uuid
from backend.database import get_connection
from backend.auth import require_role
from backend.activity import log_activity, add_notification, add_admin_notification

PICKUP_LOCATION = "School Property Custodian"


# ======================================================================
# HELPER: fetch a fresh copy of the user from DB
# ======================================================================

def _get_fresh_user(user_id: int) -> dict | None:
    """Fetch the latest user row from DB (avoids trusting stale session data)."""
    conn = get_connection()
    row = conn.execute(
        "SELECT user_id, role, account_status FROM users WHERE user_id = ?",
        (user_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


# ======================================================================
# CREATE BORROWING REQUEST (Teacher / Student)
# ======================================================================

def _create_borrowing_request(
    user: dict,
    item_id: int,
    quantity: int,
    purpose: str,
    return_date: str,          # expected format: "YYYY-MM-DD"
    additional_needs: str = "",
    borrower_question: str = "",
    created_by: dict | None = None,
    request_source: str = "Online",
    rental_start_date: str | None = None,
    item_remarks: str = "",
    request_group_id: str = "",
) -> tuple[bool, str]:
    """
    Submit a new borrowing request.
    - Only approved Teachers and Students may be borrowers.
    - quantity must be > 0.
    - return_date must be today or a future date (YYYY-MM-DD string).
    - The item must have enough available units.
    Returns (True, success_message) or (False, error_message).
    """
    ok, msg = require_role(user, ["Teacher", "Student"])
    if not ok:
        return False, msg

    # Quantity validation
    if not isinstance(quantity, int) or quantity <= 0:
        return False, "Quantity must be a positive whole number."
    if request_source not in ("Online", "Staff-assisted"):
        return False, "Invalid request source."

    # Purpose validation
    if not purpose.strip():
        return False, "Purpose cannot be empty."

    # Rental dates must be valid, begin today or later, and be in order.
    try:
        parsed_start = date.fromisoformat(rental_start_date or date.today().isoformat())
        parsed_return = date.fromisoformat(return_date)
    except ValueError:
        return False, "Invalid date format. Use YYYY-MM-DD."

    if parsed_start < date.today():
        return False, "Rental start date cannot be in the past."
    if parsed_return < parsed_start:
        return False, "Expected return date must be on or after the rental start date."

    # Reserve inventory as the request is submitted so stock cannot be
    # requested by multiple borrowers before an admin reviews it.
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        item = conn.execute(
            "SELECT item_name, available_quantity, rental_price_per_day "
            "FROM items WHERE item_id = ?",
            (item_id,)
        ).fetchone()

        if item is None:
            conn.rollback()
            return False, "Item not found."

        if item["available_quantity"] < quantity:
            conn.rollback()
            return (
                False,
                f"Not enough stock. Only {item['available_quantity']} unit(s) available.",
            )

        stock_update = conn.execute(
            """
            UPDATE items
            SET available_quantity = available_quantity - ?
            WHERE item_id = ? AND available_quantity >= ?
            """,
            (quantity, item_id, quantity),
        )
        if stock_update.rowcount != 1:
            conn.rollback()
            return False, "This item is no longer available in the requested quantity."

        conn.execute(
            """
            INSERT INTO borrowing_requests
                (user_id, item_id, quantity, purpose, rental_start_date, expected_return_date,
                 item_remarks, request_group_id, additional_needs, borrower_question,
                 rental_price_per_day, stock_deducted, request_source, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                user["user_id"], item_id, quantity, purpose.strip(),
                parsed_start.isoformat(), parsed_return.isoformat(),
                item_remarks.strip(), request_group_id.strip(),
                additional_needs.strip(), borrower_question.strip(),
                item["rental_price_per_day"], request_source,
                created_by["user_id"] if created_by else None,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    activity_user = created_by or user
    log_activity(
        activity_user.get("full_name", "User"),
        "Submitted Borrowing Request" if request_source == "Online" else "Recorded Staff-assisted Borrowing",
        f"Renter: {user.get('full_name', 'User')}, Item: {item['item_name']}, Qty: {quantity}",
    )
    add_notification(
        user["user_id"],
        "Borrowing Request Submitted",
        f"Borrowing request submitted for '{item['item_name']}'. "
        f"{quantity} unit(s) are reserved while the request awaits approval.",
    )
    admin_title = (
        "Walk-in Borrowing Request Recorded"
        if request_source == "Staff-assisted"
        else "New Borrowing Request"
    )
    admin_message = (
        f"{user.get('full_name', 'A user')} ({user.get('role', 'Borrower')}) "
        f"requested {quantity}x {item['item_name']}. "
        f"{quantity} unit(s) are reserved while the request awaits approval. "
        "Review the request in Borrowing Requests."
    )
    add_admin_notification(
        admin_title,
        admin_message,
    )

    return True, f"Borrowing request submitted for '{item['item_name']}'."


def create_borrowing_request(
    user: dict,
    item_id: int,
    quantity: int,
    purpose: str,
    return_date: str,
    additional_needs: str = "",
    borrower_question: str = "",
    rental_start_date: str | None = None,
    item_remarks: str = "",
    request_group_id: str = "",
) -> tuple[bool, str]:
    """Submit an online request on behalf of the logged-in borrower."""
    return _create_borrowing_request(
        user,
        item_id,
        quantity,
        purpose,
        return_date,
        additional_needs,
        borrower_question,
        rental_start_date=rental_start_date,
        item_remarks=item_remarks,
        request_group_id=request_group_id,
    )


def create_multi_item_borrowing_request(
    user: dict,
    requested_items: list[dict],
    return_date: str,
    rental_start_date: str | None = None,
    additional_needs: str = "",
    borrower_question: str = "",
    event_title: str = "",
    event_date: str = "",
    event_time_from: str = "",
    event_time_to: str = "",
    event_venue: str = "",
    expected_attendees: int = 0,
    event_purpose: str = "",
) -> tuple[bool, str]:
    """
    Submit one borrowing request containing multiple items atomically.
    Each requested item is saved as an individual row in borrowing_requests,
    linked by a shared request_group_id, and reserves its stock in inventory.
    """
    ok, msg = require_role(user, ["Teacher", "Student"])
    if not ok:
        return False, msg

    if not requested_items:
        return False, "Add at least one item to your borrowing request."

    event_title = str(event_title).strip()
    event_venue = str(event_venue).strip()
    event_purpose = str(event_purpose).strip()
    if not event_title or not event_venue or not event_purpose:
        return False, "Enter the event title, venue, and purpose of borrowing."
    try:
        parsed_event_date = date.fromisoformat(event_date)
        expected_attendees = int(expected_attendees)
    except (TypeError, ValueError):
        return False, "Enter a valid event date and attendee count."
    if parsed_event_date < date.today():
        return False, "Event date cannot be in the past."
    if expected_attendees < 1:
        return False, "Expected number of attendees must be at least 1."
    try:
        from datetime import time
        start_time = time.fromisoformat(event_time_from)
        end_time = time.fromisoformat(event_time_to)
    except (TypeError, ValueError):
        return False, "Enter a valid event start and end time."
    if end_time <= start_time:
        return False, "Event end time must be later than its start time."

    try:
        parsed_start = date.fromisoformat(rental_start_date or date.today().isoformat())
        parsed_return = date.fromisoformat(return_date)
    except ValueError:
        return False, "Invalid date format. Use YYYY-MM-DD."

    if parsed_start < date.today():
        return False, "Borrowing start date cannot be in the past."
    if parsed_return < parsed_start:
        return False, "Expected return date must be on or after the borrowing start date."

    # Validate each requested item line before touching the database.
    normalized_lines: list[dict] = []
    qty_by_item: dict[int, int] = {}
    for idx, entry in enumerate(requested_items, start=1):
        try:
            item_id = int(entry["item_id"])
            qty = int(entry["quantity"])
        except (KeyError, TypeError, ValueError):
            return False, f"Invalid item or quantity on row {idx}."
        if qty <= 0:
            return False, f"Quantity must be greater than zero on row {idx}."
        purpose = str(entry.get("purpose") or "").strip()
        if not purpose:
            return False, f"Provide a purpose for item row {idx}."
        remarks = str(entry.get("remarks") or "").strip()
        qty_by_item[item_id] = qty_by_item.get(item_id, 0) + qty
        normalized_lines.append({
            "item_id": item_id,
            "quantity": qty,
            "purpose": purpose,
            "remarks": remarks,
        })

    group_id = f"REQ-{date.today():%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"
    item_summaries: list[str] = []

    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        item_cache: dict[int, dict] = {}
        for item_id, combined_qty in qty_by_item.items():
            row = conn.execute(
                "SELECT item_id, item_name, available_quantity, rental_price_per_day "
                "FROM items WHERE item_id = ?",
                (item_id,),
            ).fetchone()
            if row is None:
                conn.rollback()
                return False, f"Item #{item_id} was not found in inventory."
            if row["available_quantity"] < combined_qty:
                conn.rollback()
                return (
                    False,
                    f"Not enough stock for '{row['item_name']}'. "
                    f"Only {row['available_quantity']} unit(s) available.",
                )
            item_cache[item_id] = dict(row)

        for line in normalized_lines:
            item_info = item_cache[line["item_id"]]
            stock_update = conn.execute(
                """
                UPDATE items
                SET available_quantity = available_quantity - ?
                WHERE item_id = ? AND available_quantity >= ?
                """,
                (line["quantity"], line["item_id"], line["quantity"]),
            )
            if stock_update.rowcount != 1:
                conn.rollback()
                return (
                    False,
                    f"'{item_info['item_name']}' is no longer available in the requested quantity.",
                )

            conn.execute(
                """
                INSERT INTO borrowing_requests
                    (user_id, item_id, quantity, purpose, rental_start_date, expected_return_date,
                     item_remarks, request_group_id, additional_needs, borrower_question,
                     rental_price_per_day, stock_deducted, request_source, created_by,
                     event_title, event_date, event_time_from, event_time_to, event_venue,
                     expected_attendees, event_purpose)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'Online', NULL, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user["user_id"],
                    line["item_id"],
                    line["quantity"],
                    line["purpose"],
                    parsed_start.isoformat(),
                    parsed_return.isoformat(),
                    line["remarks"],
                    group_id,
                    additional_needs.strip(),
                    borrower_question.strip(),
                    item_info["rental_price_per_day"],
                    event_title,
                    parsed_event_date.isoformat(),
                    start_time.strftime("%H:%M"),
                    end_time.strftime("%H:%M"),
                    event_venue,
                    expected_attendees,
                    event_purpose,
                ),
            )
            item_summaries.append(f"{line['quantity']}x {item_info['item_name']}")

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    total_units = sum(line["quantity"] for line in normalized_lines)
    summary_text = ", ".join(item_summaries)
    log_activity(
        user.get("full_name", "User"),
        "Submitted Multi-Item Borrowing Request",
        f"Batch {group_id}: {summary_text} (Total Qty: {total_units})",
    )
    add_notification(
        user["user_id"],
        "Borrowing Request Submitted",
        f"Request {group_id} submitted for: {summary_text} (Total: {total_units} unit(s)). "
        "Items are reserved while awaiting approval.",
    )
    add_admin_notification(
        "New Borrowing Request",
        f"{user.get('full_name', 'A user')} ({user.get('role', 'Borrower')}) "
        f"submitted {group_id}: {summary_text}. Review in Borrowing Requests.",
    )
    return (
        True,
        f"Request {group_id} submitted ({len(normalized_lines)} item(s), {total_units} total unit(s)).",
    )


def get_eligible_borrowers(staff_user: dict) -> list[dict]:
    """Return approved students and teachers available for staff-assisted requests."""
    ok, _ = require_role(staff_user, ["Admin", "Staff"])
    if not ok:
        return []

    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT user_id, full_name, username, role, school_id, grade_department
            FROM users
            WHERE role IN ('Student', 'Teacher') AND account_status = 'Approved'
            ORDER BY full_name
            """
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def create_staff_assisted_request(
    staff_user: dict,
    borrower_id: int,
    item_id: int,
    quantity: int,
    purpose: str,
    return_date: str,
    rental_start_date: str | None = None,
) -> tuple[bool, str]:
    """Record a walk-in borrowing request for an approved student or teacher."""
    ok, msg = require_role(staff_user, ["Admin", "Staff"])
    if not ok:
        return False, msg

    conn = get_connection()
    try:
        borrower_row = conn.execute(
            """
            SELECT user_id, full_name, username, role
            FROM users
            WHERE user_id = ? AND account_status = 'Approved'
              AND role IN ('Student', 'Teacher')
            """,
            (borrower_id,),
        ).fetchone()
    finally:
        conn.close()

    if borrower_row is None:
        return False, "Select an approved student or teacher."

    return _create_borrowing_request(
        dict(borrower_row),
        item_id,
        quantity,
        purpose,
        return_date,
        created_by=staff_user,
        request_source="Staff-assisted",
        rental_start_date=rental_start_date,
    )


# ======================================================================
# VIEW REQUESTS
# ======================================================================

def get_pending_requests(admin_user: dict) -> list[dict]:
    """
    Return all borrowing requests with status 'Pending'.
    Joined with user and item details for easy display.
    Admin and Staff only — returns empty list if unauthorized.
    """
    ok, _ = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return []

    conn = get_connection()
    rows = conn.execute(
        """
        SELECT
            br.request_id,
            br.quantity,
            br.purpose,
            br.request_date,
            br.rental_start_date,
            br.expected_return_date,
            br.request_status,
            br.request_source,
            br.admin_remarks,
            br.item_remarks,
            br.request_group_id,
            br.additional_needs,
            br.borrower_question,
            br.event_title,
            br.event_date,
            br.event_time_from,
            br.event_time_to,
            br.event_venue,
            br.expected_attendees,
            br.event_purpose,
            u.user_id,
            u.full_name,
            u.username,
            u.role,
            i.item_id,
            i.item_name,
            i.category,
            i.available_quantity,
            br.rental_price_per_day
        FROM borrowing_requests br
        JOIN users u ON br.user_id = u.user_id
        JOIN items i ON br.item_id = i.item_id
        WHERE br.request_status = 'Pending'
        ORDER BY br.request_date ASC
        """
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_approved_pickups(admin_user: dict) -> list[dict]:
    """Return approved requests that have not yet been picked up."""
    ok, _ = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return []
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT br.request_id, br.quantity, br.request_date,
                   br.rental_start_date,
                   br.expected_return_date, br.request_source, br.admin_remarks,
                   br.rental_price_per_day, br.payment_confirmed,
                   br.payment_amount, u.full_name, u.username, u.role,
                   i.item_name, i.category
            FROM borrowing_requests br
            JOIN users u ON u.user_id = br.user_id
            JOIN items i ON i.item_id = br.item_id
            LEFT JOIN borrowing_records rec ON rec.request_id = br.request_id
            WHERE br.request_status = 'Approved'
              AND br.stock_deducted = 1
              AND rec.transaction_id IS NULL
            ORDER BY br.request_date ASC
            """
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_user_requests(user: dict) -> list[dict]:
    """
    Return all borrowing requests submitted by the calling user.
    Joined with item details for display.
    """
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT
            br.request_id,
            br.quantity,
            br.purpose,
            br.request_date,
            br.rental_start_date,
            br.expected_return_date,
            br.request_status,
            br.admin_remarks,
            br.item_remarks,
            br.request_group_id,
            br.additional_needs,
            br.borrower_question,
            br.event_title,
            br.event_date,
            br.event_time_from,
            br.event_time_to,
            br.event_venue,
            br.expected_attendees,
            br.event_purpose,
            i.item_id,
            i.item_name,
            i.category,
            br.rental_price_per_day
        FROM borrowing_requests br
        JOIN items i ON br.item_id = i.item_id
        WHERE br.user_id = ?
        ORDER BY br.request_date DESC
        """,
        (user["user_id"],),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


# ======================================================================
# APPROVE / REJECT REQUESTS (Admin and Staff)
# ======================================================================

def approve_request(admin_user: dict, request_id: int, admin_remarks: str = "") -> tuple[bool, str]:
    """
    Approve a pending borrowing request.
    Steps:
      1. Re-check request is Pending.
      2. Deduct stock for legacy pending requests that predate reservations.
      3. Mark the request approved; stock remains reserved until in-person pickup.
      4. Record admin remarks, log activity, and notify user.
    """
    ok, msg = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return False, msg

    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        req = conn.execute(
            """
            SELECT request_id, user_id, item_id, quantity,
                   rental_start_date, expected_return_date, request_status, stock_deducted,
                   rental_price_per_day
            FROM borrowing_requests
            WHERE request_id = ?
            """,
            (request_id,)
        ).fetchone()

        if req is None:
            return False, "Borrowing request not found."

        if req["request_status"] != "Pending":
            return False, f"Request is already '{req['request_status']}'. Only Pending requests can be approved."

        item = conn.execute(
            "SELECT available_quantity, item_name FROM items WHERE item_id = ?",
            (req["item_id"],)
        ).fetchone()

        if not req["stock_deducted"]:
            if item["available_quantity"] < req["quantity"]:
                return (
                    False,
                    f"Not enough stock. Only {item['available_quantity']} unit(s) available now.",
                )
            stock_update = conn.execute(
                """
                UPDATE items
                SET available_quantity = available_quantity - ?
                WHERE item_id = ? AND available_quantity >= ?
                """,
                (req["quantity"], req["item_id"], req["quantity"]),
            )
            if stock_update.rowcount != 1:
                return False, "This item no longer has enough available stock."

        # Inventory was reserved at submission, but the rental starts at pickup.
        status_update = conn.execute(
            """
            UPDATE borrowing_requests
            SET request_status = 'Approved', admin_remarks = ?, stock_deducted = 1
            WHERE request_id = ? AND request_status = 'Pending'
            """,
            (admin_remarks.strip(), request_id),
        )
        if status_update.rowcount != 1:
            return False, "This request is no longer pending."

        conn.commit()

        log_activity(
            admin_user.get("full_name", "Admin"),
            "Approved Borrowing Request",
            f"Request #{request_id} for '{item['item_name']}' (Qty: {req['quantity']})"
        )
        add_notification(
            req["user_id"],
            "Borrowing Request Approved",
            f"Your request for '{item['item_name']}' (Qty: {req['quantity']}) was approved. "
            f"Bring your approved request to the {PICKUP_LOCATION} for in-person pickup "
            f"on or after {req['rental_start_date']}."
            + (f" Admin remarks: {admin_remarks.strip()}" if admin_remarks.strip() else "")
        )
        add_admin_notification(
            "Borrowing Request Approved",
            f"{admin_user.get('full_name', 'An admin')} approved request #{request_id} "
            f"for {req['quantity']}x '{item['item_name']}'.",
        )

    except Exception as e:
        conn.rollback()
        return False, f"Approval failed: {str(e)}"
    finally:
        conn.close()

    return (
        True,
        f"Request #{request_id} approved. Complete face-to-face pickup at the {PICKUP_LOCATION}.",
    )


def record_pickup(
    admin_user: dict,
    request_id: int,
    pickup_condition: str = "Good",
) -> tuple[bool, str]:
    """Record a face-to-face pickup and start the active borrowing."""
    ok, msg = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return False, msg
    if pickup_condition not in ("Good", "Fair", "Damaged"):
        return False, "Choose Good, Fair, or Damaged for the pickup condition."
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        req = conn.execute(
            """
            SELECT br.request_id, br.user_id, br.item_id, br.quantity,
                   br.rental_start_date, br.expected_return_date, br.request_status,
                   br.stock_deducted, br.rental_price_per_day,
                   br.payment_confirmed, br.payment_amount, i.item_name
            FROM borrowing_requests br
            JOIN items i ON i.item_id = br.item_id
            WHERE br.request_id = ?
            """,
            (request_id,),
        ).fetchone()
        if req is None:
            return False, "Borrowing request not found."
        if req["request_status"] != "Approved":
            return False, "Only approved requests can be picked up."
        if req["rental_start_date"] > date.today().isoformat():
            return False, f"Pickup cannot be recorded before {req['rental_start_date']}."
        if req["expected_return_date"] < date.today().isoformat():
            return False, "The expected return date has passed. Update the borrowing dates before pickup."
        if not req["stock_deducted"]:
            return False, "The approved request no longer has a reserved quantity."
        existing = conn.execute(
            "SELECT 1 FROM borrowing_records WHERE request_id = ?", (request_id,)
        ).fetchone()
        if existing:
            return False, "Pickup has already been recorded."

        record = conn.execute(
            """
            INSERT INTO borrowing_records
                (request_id, user_id, item_id, quantity, rental_price_per_day,
                 date_borrowed, expected_return_date, borrowing_status, admin_remarks,
                 approved_by, picked_up_by, pickup_condition)
            SELECT br.request_id, br.user_id, br.item_id, br.quantity,
                   br.rental_price_per_day, date('now'), br.expected_return_date,
                   'Borrowed', br.admin_remarks, ?, ?, ?
            FROM borrowing_requests br
            WHERE br.request_id = ?
            """,
            (
                admin_user["user_id"], admin_user["user_id"], pickup_condition,
                request_id,
            ),
        )
        transaction_id = record.lastrowid
        conn.execute(
            "UPDATE borrowing_requests SET stock_deducted = 0 WHERE request_id = ?",
            (request_id,),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    log_activity(
        admin_user.get("full_name", "Staff"),
        "Recorded Borrowing Pickup",
        f"Request #{request_id}, item '{req['item_name']}', condition {pickup_condition}",
    )
    add_notification(
        req["user_id"],
        "Borrowing Item Picked Up",
        f"Your borrow of '{req['item_name']}' is now active. "
        f"Return it by {req['expected_return_date']}.",
    )
    pickup_message = (
        f"Pickup recorded for '{req['item_name']}'. "
        "Borrowing is now active."
    )
    return True, pickup_message


def reject_request(admin_user: dict, request_id: int, admin_remarks: str = "") -> tuple[bool, str]:
    """
    Reject a pending borrowing request.
    - Admin and Staff only.
    - Pending requests can be rejected; approved requests may be rejected before pickup.
    """
    ok, msg = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return False, msg

    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        req = conn.execute(
            """
            SELECT br.request_id, br.user_id, br.item_id, br.quantity,
                   br.request_status, br.stock_deducted, i.item_name
            FROM borrowing_requests br
            JOIN items i ON br.item_id = i.item_id
            WHERE br.request_id = ?
            """,
            (request_id,)
        ).fetchone()

        if req is None:
            return False, "Borrowing request not found."

        if req["request_status"] not in ("Pending", "Approved"):
            return False, f"Request is already '{req['request_status']}' and cannot be rejected."

        if req["request_status"] == "Approved":
            existing = conn.execute(
                "SELECT 1 FROM borrowing_records WHERE request_id = ?",
                (request_id,),
            ).fetchone()
            if existing:
                return False, "Pickup is already recorded; process the active borrowing instead."

        if req["stock_deducted"]:
            conn.execute(
                """
                UPDATE items
                SET available_quantity = available_quantity + ?
                WHERE item_id = ?
                """,
                (req["quantity"], req["item_id"]),
            )

        status_update = conn.execute(
            """
            UPDATE borrowing_requests
            SET request_status = 'Rejected', admin_remarks = ?, stock_deducted = 0
            WHERE request_id = ? AND request_status IN ('Pending', 'Approved')
            """,
            (admin_remarks.strip(), request_id),
        )
        if status_update.rowcount != 1:
            return False, "This request is no longer pending."
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    log_activity(
        admin_user.get("full_name", "Admin"),
        "Rejected Borrowing Request",
        f"Request #{request_id} rejected. Reason: {admin_remarks.strip() or 'None'}"
    )
    add_notification(
        req["user_id"],
        "Borrowing Request Rejected",
        f"Your request for '{req['item_name']}' was rejected. Reason: {admin_remarks.strip() or 'None provided.'}"
    )
    add_admin_notification(
        "Borrowing Request Rejected",
        f"{admin_user.get('full_name', 'An admin')} rejected request #{request_id} "
        f"for {req['quantity']}x '{req['item_name']}'.",
    )

    return True, f"Request #{request_id} has been rejected."


def cancel_request(user: dict, request_id: int) -> tuple[bool, str]:
    """
    Allow a student or teacher to cancel their own pending borrowing request.
    """
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        req = conn.execute(
            """
            SELECT request_id, user_id, item_id, quantity, request_status, stock_deducted
            FROM borrowing_requests WHERE request_id = ?
            """,
            (request_id,)
        ).fetchone()

        if req is None:
            return False, "Request not found."

        if req["request_status"] != "Pending":
            return False, f"Cannot cancel request with status '{req['request_status']}'."

        if req["user_id"] != user["user_id"] and user["role"] != "Admin":
            return False, "You can only cancel your own requests."

        if req["stock_deducted"]:
            conn.execute(
                "UPDATE items SET available_quantity = available_quantity + ? WHERE item_id = ?",
                (req["quantity"], req["item_id"]),
            )

        conn.execute("DELETE FROM borrowing_requests WHERE request_id = ?", (request_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    log_activity(user.get("full_name", "User"), "Cancelled Borrowing Request", f"Cancelled request #{request_id}")
    add_admin_notification(
        "Borrowing Request Cancelled",
        f"{user.get('full_name', 'A user')} cancelled request #{request_id}.",
    )
    return True, f"Request #{request_id} has been cancelled successfully."


# ======================================================================
# VIEW BORROWING RECORDS
# ======================================================================

def get_all_borrowing_records(admin_user: dict) -> list[dict]:
    """
    Return all borrowing records joined with user and item info.
    Admin and Staff only — returns empty list if unauthorized.
    """
    ok, _ = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return []

    conn = get_connection()
    rows = conn.execute(
        """
        SELECT
            rec.transaction_id,
            rec.quantity,
            rec.date_borrowed,
            rec.expected_return_date,
            rec.actual_return_date,
            rec.borrowing_status,
            rec.return_condition,
            rec.pickup_condition,
            rec.admin_remarks,
            rec.quantity_returned,
            rec.rental_price_per_day,
            u.full_name,
            u.username,
            u.role,
            i.item_id,
            i.item_name,
            i.category
        FROM borrowing_records rec
        JOIN users u ON rec.user_id = u.user_id
        JOIN items i ON rec.item_id = i.item_id
        ORDER BY rec.date_borrowed DESC
        """
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_user_borrowing_records(user: dict) -> list[dict]:
    """Return all borrowing records for the calling user, joined with item info."""
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT
            rec.transaction_id,
            rec.quantity,
            rec.date_borrowed,
            rec.expected_return_date,
            rec.actual_return_date,
            rec.borrowing_status,
            rec.return_condition,
            rec.pickup_condition,
            rec.admin_remarks,
            rec.quantity_returned,
            rec.rental_price_per_day,
            i.item_id,
            i.item_name,
            i.category
        FROM borrowing_records rec
        JOIN items i ON rec.item_id = i.item_id
        WHERE rec.user_id = ? AND rec.hidden_from_history = 0
        ORDER BY rec.date_borrowed DESC
        """,
        (user["user_id"],),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def hide_user_borrowing_record(user: dict, transaction_id: int) -> tuple[bool, str]:
    """Hide one completed borrowing record from the user's personal history."""
    ok, msg = require_role(user, ["Teacher", "Student"])
    if not ok:
        return False, msg
    conn = get_connection()
    try:
        cursor = conn.execute(
            """
            UPDATE borrowing_records
            SET hidden_from_history = 1
            WHERE transaction_id = ?
              AND user_id = ?
              AND borrowing_status = 'Returned'
              AND hidden_from_history = 0
            """,
            (transaction_id, user["user_id"]),
        )
        conn.commit()
        if cursor.rowcount != 1:
            return False, "Only your completed returned records can be removed."
        return True, "The completed record was removed from your history."
    finally:
        conn.close()


def clear_user_completed_history(user: dict) -> tuple[bool, str]:
    """Hide all completed returned records from the user's personal history."""
    ok, msg = require_role(user, ["Teacher", "Student"])
    if not ok:
        return False, msg
    conn = get_connection()
    try:
        cursor = conn.execute(
            """
            UPDATE borrowing_records
            SET hidden_from_history = 1
            WHERE user_id = ?
              AND borrowing_status = 'Returned'
              AND hidden_from_history = 0
            """,
            (user["user_id"],),
        )
        conn.commit()
        return True, f"Removed {cursor.rowcount} completed record(s) from your history."
    finally:
        conn.close()


# ======================================================================
# RETURN ITEM (Admin and Staff)
# ======================================================================

def return_item(
    admin_user: dict,
    transaction_id: int,
    return_date_str: str | None = None,
    return_condition: str = "Good",
    admin_remarks: str = "",
    quantity_returned: int | None = None,
) -> tuple[bool, str]:
    """
    Mark a borrowed item as returned.
    - Admin and Staff only.
    - Prevents double-returns (status must be Borrowed or Overdue).
    - Sets actual_return_date to return_date_str if provided, otherwise today.
    - Restores available_quantity only if return_condition == 'Good'.
    - Damaged or missing equipment does NOT automatically restore stock.
    Returns (True, success_message) or (False, error_message).
    """
    ok, msg = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return False, msg

    target_date = return_date_str or date.today().isoformat()
    try:
        date.fromisoformat(target_date)
    except ValueError:
        return False, "Invalid return date format. Use YYYY-MM-DD."

    valid_conditions = ("Good", "Damaged", "Missing")
    if return_condition not in valid_conditions:
        return False, f"Invalid return condition. Choose from: {', '.join(valid_conditions)}."

    conn = get_connection()
    try:
        rec = conn.execute(
            """
            SELECT rec.transaction_id, rec.user_id, rec.item_id, rec.quantity, rec.borrowing_status, i.item_name
            FROM borrowing_records rec
            JOIN items i ON rec.item_id = i.item_id
            WHERE rec.transaction_id = ?
            """,
            (transaction_id,)
        ).fetchone()

        if rec is None:
            return False, "Borrowing record not found."

        if rec["borrowing_status"] == "Returned":
            return False, "This item has already been returned."

        if rec["borrowing_status"] not in ("Borrowed", "Overdue"):
            return False, f"Cannot return: current status is '{rec['borrowing_status']}'."

        actual_qty = quantity_returned if (quantity_returned is not None and quantity_returned > 0) else rec["quantity"]

        # Mark as Returned with the specified return date and condition
        conn.execute(
            """
            UPDATE borrowing_records
            SET borrowing_status = 'Returned',
                actual_return_date = ?,
                return_condition = ?,
                admin_remarks = ?,
                quantity_returned = ?
            WHERE transaction_id = ?
            """,
            (target_date, return_condition, admin_remarks.strip(), actual_qty, transaction_id),
        )

        # Usable equipment restores available quantity; Damaged/Missing does not
        if return_condition == "Good":
            conn.execute(
                "UPDATE items SET available_quantity = available_quantity + ? WHERE item_id = ?",
                (actual_qty, rec["item_id"]),
            )

        conn.commit()

        log_activity(
            admin_user.get("full_name", "Admin"),
            "Processed Item Return",
            f"Transaction #{transaction_id} for '{rec['item_name']}' returned as {return_condition}"
        )
        add_notification(
            rec["user_id"],
            "Item Return Processed",
            f"Your borrowed item '{rec['item_name']}' has been processed as Returned ({return_condition})."
        )
        add_admin_notification(
            "Item Return Processed",
            f"{admin_user.get('full_name', 'An admin')} processed transaction "
            f"#{transaction_id} for '{rec['item_name']}' as Returned ({return_condition}).",
        )

    except Exception as e:
        conn.rollback()
        return False, f"Return failed: {str(e)}"
    finally:
        conn.close()

    stock_msg = "Stock restored." if return_condition == "Good" else f"Stock not restored ({return_condition} condition)."
    return True, f"Transaction #{transaction_id} marked as Returned on {target_date}. {stock_msg}"


def update_expected_return_date(admin_user: dict, transaction_id: int, new_expected_date: str) -> tuple[bool, str]:
    """
    Allow Admin to edit the expected return date (due date) for an active borrow.
    If the date is extended to today or future, flips status back from Overdue to Borrowed.
    """
    ok, msg = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return False, msg

    try:
        date.fromisoformat(new_expected_date)
    except ValueError:
        return False, "Invalid date format. Use YYYY-MM-DD."

    conn = get_connection()
    rec = conn.execute(
        "SELECT transaction_id, request_id, borrowing_status FROM borrowing_records WHERE transaction_id = ?",
        (transaction_id,)
    ).fetchone()

    if rec is None:
        conn.close()
        return False, "Borrowing record not found."

    if rec["borrowing_status"] == "Returned":
        conn.close()
        return False, "Cannot modify return date for an already returned item."

    today = date.today().isoformat()
    new_status = "Overdue" if new_expected_date < today else "Borrowed"

    conn.execute(
        """
        UPDATE borrowing_records
        SET expected_return_date = ?, borrowing_status = ?
        WHERE transaction_id = ?
        """,
        (new_expected_date, new_status, transaction_id),
    )
    if rec["request_id"]:
        conn.execute(
            "UPDATE borrowing_requests SET expected_return_date = ? WHERE request_id = ?",
            (new_expected_date, rec["request_id"]),
        )
    conn.execute(
        "DELETE FROM notification_reminders WHERE transaction_id = ?",
        (transaction_id,),
    )
    conn.commit()
    conn.close()
    return True, f"Expected return date updated to {new_expected_date}."


def update_actual_return_date(admin_user: dict, transaction_id: int, new_actual_date: str) -> tuple[bool, str]:
    """
    Allow Admin to edit the actual return date for an already returned record.
    """
    ok, msg = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return False, msg

    try:
        date.fromisoformat(new_actual_date)
    except ValueError:
        return False, "Invalid date format. Use YYYY-MM-DD."

    conn = get_connection()
    rec = conn.execute(
        "SELECT transaction_id, borrowing_status FROM borrowing_records WHERE transaction_id = ?",
        (transaction_id,)
    ).fetchone()

    if rec is None:
        conn.close()
        return False, "Borrowing record not found."

    if rec["borrowing_status"] != "Returned":
        conn.close()
        return False, "Item is not marked as Returned yet."

    conn.execute(
        "UPDATE borrowing_records SET actual_return_date = ? WHERE transaction_id = ?",
        (new_actual_date, transaction_id),
    )
    conn.commit()
    conn.close()
    return True, f"Return date updated to {new_actual_date}."


# ======================================================================
# VIEW ACTIVE BORROWS
# ======================================================================

def get_borrowed_items(admin_user: dict) -> list[dict]:
    """
    Return all records with status 'Borrowed' or 'Overdue'.
    Admin and Staff only. Automatically runs overdue detection first.
    """
    ok, _ = require_role(admin_user, ["Admin", "Staff"])
    if not ok:
        return []

    # Flip overdue statuses before reading
    get_overdue_items()

    conn = get_connection()
    rows = conn.execute(
        """
        SELECT
            rec.transaction_id,
            rec.quantity,
            rec.date_borrowed,
            rec.expected_return_date,
            rec.borrowing_status,
            rec.admin_remarks,
            rec.rental_price_per_day,
            u.full_name,
            u.username,
            u.role AS borrower_role,
            i.item_id,
            i.item_name,
            i.category,
            i.description,
            i.total_quantity,
            i.available_quantity
        FROM borrowing_records rec
        JOIN users u ON rec.user_id = u.user_id
        JOIN items i ON rec.item_id = i.item_id
        WHERE rec.borrowing_status IN ('Borrowed', 'Overdue')
        ORDER BY rec.expected_return_date ASC
        """
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


# ======================================================================
# OVERDUE AUTO-DETECTION
# ======================================================================

def get_overdue_items() -> list[dict]:
    """
    Automatically flip any 'Borrowed' record to 'Overdue' when
    expected_return_date < today, then return all overdue records.
    This function is safe to call at any time (e.g., on every page load).
    """
    today = date.today().isoformat()
    conn = get_connection()

    # Flip Borrowed -> Overdue for all past-due records
    conn.execute(
        """
        UPDATE borrowing_records
        SET borrowing_status = 'Overdue'
        WHERE borrowing_status = 'Borrowed'
          AND expected_return_date < ?
        """,
        (today,),
    )
    conn.commit()

    # Now return all overdue records with user and item details
    rows = conn.execute(
        """
        SELECT
            rec.transaction_id,
            rec.quantity,
            rec.date_borrowed,
            rec.expected_return_date,
            rec.borrowing_status,
            u.full_name,
            u.username,
            u.role,
            i.item_name,
            i.category
        FROM borrowing_records rec
        JOIN users u ON rec.user_id = u.user_id
        JOIN items i ON rec.item_id = i.item_id
        WHERE rec.borrowing_status = 'Overdue'
        ORDER BY rec.expected_return_date ASC
        """
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]
