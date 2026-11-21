"""Rental fee and deposit recording."""

import math

from backend.auth import require_role
from backend.database import get_connection
from backend.activity import add_notification, log_activity
from backend.pricing import calculate_rental_total


def get_payment_transactions(user: dict) -> list[dict]:
    """Return rentals that can receive an in-person fee or deposit record."""
    ok, _ = require_role(user, ["Admin", "Staff"])
    if not ok:
        return []
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT rec.transaction_id, rec.user_id, rec.item_id, rec.quantity,
                   rec.rental_price_per_day, rec.date_borrowed, rec.expected_return_date,
                   rec.actual_return_date, rec.borrowing_status,
                   u.full_name, i.item_name,
                   COALESCE(SUM(p.amount), 0) AS amount_paid,
                   COALESCE(SUM(CASE WHEN p.payment_type = 'Rental Fee'
                                     THEN p.amount ELSE 0 END), 0) AS rental_fee_paid,
                   COALESCE(SUM(CASE WHEN p.payment_type = 'Deposit'
                                     THEN p.amount ELSE 0 END), 0) AS deposit_paid
            FROM borrowing_records rec
            JOIN users u ON u.user_id = rec.user_id
            JOIN items i ON i.item_id = rec.item_id
            LEFT JOIN payments p ON p.transaction_id = rec.transaction_id
            GROUP BY rec.transaction_id
            ORDER BY rec.date_borrowed DESC, rec.transaction_id DESC
            """
        ).fetchall()
        transactions = []
        for row in rows:
            transaction = dict(row)
            end_date = transaction["actual_return_date"] or transaction["expected_return_date"]
            transaction["rental_fee_due"] = calculate_rental_total(
                transaction["rental_price_per_day"],
                transaction["quantity"],
                transaction["date_borrowed"],
                end_date,
            )
            transaction["remaining_fee"] = round(
                max(0, transaction["rental_fee_due"] - transaction["rental_fee_paid"]),
                2,
            )
            transactions.append(transaction)
        return transactions
    finally:
        conn.close()


def get_pending_payment_confirmations(user: dict) -> list[dict]:
    """Return approved rentals awaiting cash-payment confirmation."""
    ok, _ = require_role(user, ["Admin", "Staff"])
    if not ok:
        return []
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT br.request_id, br.quantity, br.rental_start_date,
                   br.expected_return_date, br.rental_price_per_day,
                   br.payment_confirmed, br.payment_amount,
                   u.full_name, u.role, i.item_name
            FROM borrowing_requests br
            JOIN users u ON u.user_id = br.user_id
            JOIN items i ON i.item_id = br.item_id
            LEFT JOIN borrowing_records rec ON rec.request_id = br.request_id
            WHERE br.request_status = 'Approved'
              AND br.stock_deducted = 1
              AND rec.transaction_id IS NULL
            ORDER BY br.request_id ASC
            """
        ).fetchall()
        requests = []
        for row in rows:
            request = dict(row)
            request["rental_fee_due"] = calculate_rental_total(
                request["rental_price_per_day"],
                request["quantity"],
                request["rental_start_date"],
                request["expected_return_date"],
            )
            requests.append(request)
        return requests
    finally:
        conn.close()


def confirm_request_cash_payment(
    user: dict,
    request_id: int,
    amount: float,
) -> tuple[bool, str]:
    """Confirm that an approved renter has paid the full rental fee in cash."""
    ok, message = require_role(user, ["Admin", "Staff"])
    if not ok:
        return False, message
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        return False, "Enter a valid cash amount."
    amount = float(amount)
    if not math.isfinite(amount) or amount <= 0:
        return False, "Cash amount must be greater than zero."

    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        request = conn.execute(
            """
            SELECT br.request_id, br.user_id, br.quantity, br.request_status,
                   br.stock_deducted, br.rental_start_date,
                   br.expected_return_date, br.rental_price_per_day,
                   br.payment_confirmed, i.item_name
            FROM borrowing_requests br
            JOIN items i ON i.item_id = br.item_id
            WHERE br.request_id = ?
            """,
            (request_id,),
        ).fetchone()
        if request is None:
            return False, "Approved rental request not found."
        if request["request_status"] != "Approved" or not request["stock_deducted"]:
            return False, "This request is not awaiting pickup."
        if request["payment_confirmed"]:
            return False, "Cash payment has already been confirmed."

        total_due = calculate_rental_total(
            request["rental_price_per_day"],
            request["quantity"],
            request["rental_start_date"],
            request["expected_return_date"],
        )
        if amount + 0.004 < total_due:
            return False, (
                f"Full cash payment of ₱{total_due:,.2f} is required. "
                f"Only ₱{amount:,.2f} was entered."
            )

        conn.execute(
            """
            UPDATE borrowing_requests
            SET payment_confirmed = 1,
                payment_amount = ?,
                payment_confirmed_at = datetime('now'),
                payment_confirmed_by = ?
            WHERE request_id = ? AND payment_confirmed = 0
            """,
            (amount, user["user_id"], request_id),
        )
        conn.commit()
    except Exception as error:
        conn.rollback()
        return False, f"Could not confirm payment: {error}"
    finally:
        conn.close()

    add_notification(
        request["user_id"],
        "Cash Payment Confirmed",
        f"The cash payment of ₱{total_due:,.2f} for '{request['item_name']}' "
        "was confirmed. The item may now be picked up.",
    )
    log_activity(
        user.get("full_name", "Staff"),
        "Confirmed Cash Payment",
        f"Request #{request_id}, item '{request['item_name']}', cash ₱{amount:,.2f}",
    )
    change = round(amount - total_due, 2)
    message = f"Cash payment of ₱{total_due:,.2f} confirmed."
    if change > 0:
        message += f" Change: ₱{change:,.2f}."
    return True, message


def get_payments(user: dict) -> list[dict]:
    """Return recorded payments. Admin and Staff only."""
    ok, _ = require_role(user, ["Admin", "Staff"])
    if not ok:
        return []
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT p.payment_id, p.transaction_id, u.full_name, i.item_name,
                   p.amount, p.payment_type, p.payment_method, p.reference,
                   p.paid_at, recorder.full_name AS recorded_by
            FROM payments p
            JOIN borrowing_records rec ON rec.transaction_id = p.transaction_id
            JOIN users u ON u.user_id = p.user_id
            JOIN items i ON i.item_id = rec.item_id
            JOIN users recorder ON recorder.user_id = p.recorded_by
            ORDER BY p.paid_at DESC, p.payment_id DESC
            """
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def record_payment(
    user: dict,
    transaction_id: int,
    amount: float,
    payment_type: str,
    payment_method: str,
    reference: str = "",
) -> tuple[bool, str]:
    """Record an in-person payment or deposit against a rental transaction."""
    ok, message = require_role(user, ["Admin", "Staff"])
    if not ok:
        return False, message
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        return False, "Enter a valid payment amount."
    amount = float(amount)
    if not math.isfinite(amount) or amount <= 0:
        return False, "Payment amount must be greater than zero."
    if payment_type not in ("Rental Fee", "Deposit"):
        return False, "Choose Rental Fee or Deposit."
    if payment_method != "Cash":
        return False, "Cash is the only accepted payment method."
    reference = reference.strip()
    if len(reference) > 100:
        return False, "Reference must be 100 characters or fewer."

    conn = get_connection()
    try:
        transaction = conn.execute(
            """
            SELECT user_id, item_id, quantity, rental_price_per_day,
                   date_borrowed, expected_return_date, actual_return_date
            FROM borrowing_records WHERE transaction_id = ?
            """,
            (transaction_id,),
        ).fetchone()
        if transaction is None:
            return False, "Rental transaction not found."
        if payment_type == "Rental Fee":
            end_date = transaction["actual_return_date"] or transaction["expected_return_date"]
            total_due = calculate_rental_total(
                transaction["rental_price_per_day"],
                transaction["quantity"],
                transaction["date_borrowed"],
                end_date,
            )
            paid_so_far = conn.execute(
                """
                SELECT COALESCE(SUM(amount), 0) FROM payments
                WHERE transaction_id = ? AND payment_type = 'Rental Fee'
                """,
                (transaction_id,),
            ).fetchone()[0]
            remaining = round(total_due - paid_so_far, 2)
            if amount > remaining:
                return False, f"Rental fee payment exceeds the remaining balance of ₱{max(remaining, 0):,.2f}."
        conn.execute(
            """
            INSERT INTO payments
                (transaction_id, user_id, amount, payment_type, payment_method,
                 reference, recorded_by)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                transaction_id, transaction["user_id"], amount, payment_type,
                payment_method, reference, user["user_id"],
            ),
        )
        conn.commit()
    finally:
        conn.close()
    add_notification(
        transaction["user_id"],
        "Payment Recorded",
        f"A {payment_type.lower()} of ₱{amount:,.2f} was recorded for rental transaction #{transaction_id}.",
    )
    log_activity(
        user.get("full_name", "Staff"),
        "Recorded Rental Payment",
        f"{payment_type} ₱{amount:,.2f} for rental transaction #{transaction_id}",
    )
    return True, f"{payment_type} payment of ₱{amount:,.2f} recorded."
