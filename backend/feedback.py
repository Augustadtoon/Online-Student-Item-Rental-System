"""Borrower feedback for completed borrowing transactions."""

from backend.auth import require_role
from backend.database import get_connection


def submit_borrowing_feedback(
    user: dict, transaction_id: int, rating: int, comments: str = ""
) -> tuple[bool, str]:
    """Save one rating per returned transaction, owned by the signed-in borrower."""
    ok, message = require_role(user, ["Teacher", "Student"])
    if not ok:
        return False, message
    try:
        rating = int(rating)
    except (TypeError, ValueError):
        return False, "Choose a rating from 1 to 5."
    if not 1 <= rating <= 5:
        return False, "Choose a rating from 1 to 5."
    comments = (comments or "").strip()
    if len(comments) > 2000:
        return False, "Feedback must be 2,000 characters or fewer."

    conn = get_connection()
    try:
        record = conn.execute(
            "SELECT user_id, borrowing_status FROM borrowing_records WHERE transaction_id = ?",
            (transaction_id,),
        ).fetchone()
        if record is None or record["user_id"] != user["user_id"]:
            return False, "Borrowing record not found."
        if record["borrowing_status"] != "Returned":
            return False, "Feedback is available after the item has been returned."
        conn.execute(
            "INSERT INTO borrowing_feedback (transaction_id, user_id, rating, comments) VALUES (?, ?, ?, ?)",
            (transaction_id, user["user_id"], rating, comments),
        )
        conn.commit()
        return True, "Thank you. Your feedback has been saved."
    except Exception as error:
        conn.rollback()
        if "UNIQUE constraint failed" in str(error):
            return False, "You have already submitted feedback for this item."
        return False, "Could not save your feedback. Please try again."
    finally:
        conn.close()


def get_borrowing_feedback(user: dict, transaction_id: int) -> dict | None:
    """Return feedback only when the transaction belongs to the signed-in borrower."""
    conn = get_connection()
    row = conn.execute(
        """
        SELECT f.rating, f.comments, f.created_at
        FROM borrowing_feedback f
        JOIN borrowing_records r ON r.transaction_id = f.transaction_id
        WHERE f.transaction_id = ? AND f.user_id = ? AND r.user_id = ?
        """,
        (transaction_id, user["user_id"], user["user_id"]),
    ).fetchone()
    conn.close()
    return dict(row) if row else None
