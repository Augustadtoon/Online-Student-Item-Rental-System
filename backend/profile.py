"""Self-service profile updates."""

from backend.auth import require_role, validate_email, validate_phone_number
from backend.database import get_connection


def get_user_profile(user: dict) -> dict | None:
    """Fetch the current user's editable profile fields."""
    ok, _ = require_role(user, ["Student", "Teacher", "Staff", "Admin"])
    if not ok:
        return None
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT full_name, school_id, grade_department, contact_number, email
            FROM users WHERE user_id = ?
            """,
            (user["user_id"],),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def update_user_profile(
    user: dict,
    full_name: str,
    school_id: str,
    grade_department: str,
    contact_number: str,
    email: str,
) -> tuple[bool, str]:
    """Validate and update the signed-in user's profile only."""
    ok, message = require_role(user, ["Student", "Teacher", "Staff", "Admin"])
    if not ok:
        return False, message

    full_name = full_name.strip()
    school_id = school_id.strip()
    grade_department = grade_department.strip()
    if not full_name:
        return False, "Full name cannot be empty."
    if len(full_name) > 120 or len(school_id) > 50 or len(grade_department) > 100:
        return False, "One or more profile fields are too long."
    contact_number = contact_number.strip()
    email = email.strip()
    if not contact_number:
        return False, "Phone number is required."
    if not email:
        return False, "Email address is required."
    valid, normalized_phone = validate_phone_number(contact_number)
    if not valid:
        return False, normalized_phone
    valid, message = validate_email(email)
    if not valid:
        return False, message

    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE users
            SET full_name = ?, school_id = ?, grade_department = ?,
                contact_number = ?, email = ?
            WHERE user_id = ?
            """,
            (
                full_name, school_id or None, grade_department, normalized_phone,
                email, user["user_id"],
            ),
        )
        conn.commit()
        return True, "Profile updated."
    finally:
        conn.close()
