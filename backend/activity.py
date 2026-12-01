"""Activity logging and notification helpers."""

from datetime import date, timedelta

from backend.database import get_connection
from backend.notification_delivery import deliver_notification


def log_activity(user_name: str, activity: str, details: str = "") -> None:
    """Record a user action in the activity log."""
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO activity_logs (user_name, activity, details)
            VALUES (?, ?, ?)
            """,
            (user_name, activity, details),
        )
        conn.commit()
    finally:
        conn.close()


def add_notification(user_id: int | None, title: str, message: str) -> None:
    """Create a notification for a user, or a system-wide notification."""
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO notifications (user_id, title, message)
            VALUES (?, ?, ?)
            """,
            (user_id, title, message),
        )
        conn.commit()
    finally:
        conn.close()
    if user_id is not None:
        deliver_notification(user_id, title, message)


def add_admin_notification(title: str, message: str) -> None:
    """Create a notification for every administrator and staff member."""
    conn = get_connection()
    try:
        admin_ids = [
            row["user_id"]
            for row in conn.execute(
                "SELECT user_id FROM users WHERE role IN ('Admin', 'Staff')"
            ).fetchall()
        ]
        conn.execute(
            """
            INSERT INTO notifications (user_id, title, message)
            SELECT user_id, ?, ?
            FROM users
            WHERE role IN ('Admin', 'Staff')
            """,
            (title, message),
        )
        conn.commit()
    finally:
        conn.close()
    for admin_id in admin_ids:
        deliver_notification(admin_id, title, message)


def add_administrator_notification(title: str, message: str) -> None:
    """Create and deliver a notification to administrators only."""
    conn = get_connection()
    try:
        admin_ids = [
            row["user_id"]
            for row in conn.execute(
                "SELECT user_id FROM users WHERE role = 'Admin'"
            ).fetchall()
        ]
        conn.execute(
            """
            INSERT INTO notifications (user_id, title, message)
            SELECT user_id, ?, ?
            FROM users
            WHERE role = 'Admin'
            """,
            (title, message),
        )
        conn.commit()
    finally:
        conn.close()
    for admin_id in admin_ids:
        deliver_notification(admin_id, title, message)


def get_user_notifications(user_id: int, limit: int = 10) -> list[dict]:
    """Return the most recent notifications addressed to one user."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT notification_id, title, message, created_at, is_read
            FROM notifications
            WHERE user_id = ?
            ORDER BY notification_id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_unread_notification_count(user_id: int) -> int:
    """Return the number of unread notifications addressed to a user."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT COUNT(*) AS count FROM notifications WHERE user_id = ? AND is_read = 0",
            (user_id,),
        ).fetchone()
        return row["count"]
    finally:
        conn.close()


def mark_notification_read(user_id: int, notification_id: int) -> bool:
    """Mark one of the user's notifications as read."""
    conn = get_connection()
    try:
        cursor = conn.execute(
            """
            UPDATE notifications
            SET is_read = 1
            WHERE notification_id = ? AND user_id = ?
            """,
            (notification_id, user_id),
        )
        conn.commit()
        return cursor.rowcount == 1
    finally:
        conn.close()


def delete_notification(user_id: int, notification_id: int) -> bool:
    """Permanently delete one notification owned by the calling user."""
    conn = get_connection()
    try:
        cursor = conn.execute(
            "DELETE FROM notifications WHERE notification_id = ? AND user_id = ?",
            (notification_id, user_id),
        )
        conn.commit()
        return cursor.rowcount == 1
    finally:
        conn.close()


def clear_user_notifications(user_id: int) -> int:
    """Permanently delete all notifications owned by the calling user."""
    conn = get_connection()
    try:
        cursor = conn.execute(
            "DELETE FROM notifications WHERE user_id = ?",
            (user_id,),
        )
        conn.commit()
        return cursor.rowcount
    finally:
        conn.close()


def generate_due_notifications(today: date | None = None) -> int:
    """Create one in-app reminder per due milestone for each active loan."""
    current_date = today or date.today()
    today_text = current_date.isoformat()
    due_soon_limit = (current_date + timedelta(days=3)).isoformat()
    conn = get_connection()
    created_count = 0
    deliveries: list[tuple[int, str, str]] = []
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            """
            UPDATE borrowing_records
            SET borrowing_status = 'Overdue'
            WHERE borrowing_status = 'Borrowed' AND expected_return_date < ?
            """,
            (today_text,),
        )
        records = conn.execute(
            """
            SELECT
                rec.transaction_id, rec.user_id, rec.expected_return_date,
                u.full_name, i.item_name
            FROM borrowing_records rec
            JOIN users u ON u.user_id = rec.user_id
            JOIN items i ON i.item_id = rec.item_id
            WHERE rec.borrowing_status IN ('Borrowed', 'Overdue')
              AND rec.expected_return_date <= ?
            """,
            (due_soon_limit,),
        ).fetchall()

        for record in records:
            due_date = record["expected_return_date"]
            if due_date < today_text:
                reminder_type = "Overdue"
                title = "Rental Item Overdue"
                message = (
                    f"'{record['item_name']}' (Transaction #{record['transaction_id']}) "
                    f"was due on {due_date}. Please return it as soon as possible."
                )
            elif due_date == today_text:
                reminder_type = "Due today"
                title = "Rental Item Due Today"
                message = (
                    f"'{record['item_name']}' (Transaction #{record['transaction_id']}) "
                    "is due today."
                )
            else:
                reminder_type = "Due soon"
                title = "Rental Item Due Soon"
                message = (
                    f"'{record['item_name']}' (Transaction #{record['transaction_id']}) "
                    f"is due on {due_date}."
                )

            reminder = conn.execute(
                """
                INSERT OR IGNORE INTO notification_reminders
                    (transaction_id, reminder_type)
                VALUES (?, ?)
                """,
                (record["transaction_id"], reminder_type),
            )
            if reminder.rowcount != 1:
                continue

            conn.execute(
                """
                INSERT INTO notifications (user_id, title, message)
                VALUES (?, ?, ?)
                """,
                (record["user_id"], title, message),
            )
            deliveries.append((record["user_id"], title, message))
            staff_notifications = conn.execute(
                "SELECT user_id FROM users WHERE role IN ('Admin', 'Staff')"
            ).fetchall()
            staff_message = f"{record['full_name']}: {message}"
            conn.execute(
                """
                INSERT INTO notifications (user_id, title, message)
                SELECT user_id, ?, ?
                FROM users
                WHERE role IN ('Admin', 'Staff')
                """,
                (
                    title,
                    staff_message,
                ),
            )
            deliveries.extend(
                (staff["user_id"], title, staff_message)
                for staff in staff_notifications
            )
            created_count += 1

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    for user_id, title, message in deliveries:
        deliver_notification(user_id, title, message)
    return created_count
