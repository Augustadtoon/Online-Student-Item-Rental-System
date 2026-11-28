"""
backend/auth.py
---------------
Handles everything related to users:
  - Password hashing and verification (bcrypt)
  - Username validation
  - User registration and initial Admin creation
  - Login with role/status checks
  - Admin-only: list pending users, change account status
  - Central role guard used by other modules
"""

import re
import bcrypt
import hashlib
import hmac
import time
from backend.database import get_connection


SESSION_LIFETIME_SECONDS = 7 * 24 * 60 * 60


def issue_session_token(user_id: int) -> str:
    """Create a signed, time-limited token for a browser reload."""
    conn = get_connection()
    row = conn.execute(
        "SELECT password_hash FROM users WHERE user_id = ?",
        (int(user_id),),
    ).fetchone()
    conn.close()
    if row is None:
        raise ValueError("Cannot create a session for a missing user.")

    expires_at = int(time.time()) + SESSION_LIFETIME_SECONDS
    payload = f"{int(user_id)}:{expires_at}"
    signature = hmac.new(
        row["password_hash"].encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{payload}:{signature}"


def get_session_user(token: str) -> dict | None:
    """Verify a session token and return the latest approved user record."""
    if not isinstance(token, str):
        return None
    try:
        user_id_text, expires_text, signature = token.split(":")
        user_id = int(user_id_text)
        expires_at = int(expires_text)
    except (TypeError, ValueError):
        return None

    if expires_at < int(time.time()):
        return None

    payload = f"{user_id_text}:{expires_text}"
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM users WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    conn.close()
    if row is None or row["account_status"] != "Approved":
        return None
    expected_signature = hmac.new(
        row["password_hash"].encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(signature, expected_signature):
        return None

    return {
        "user_id": row["user_id"],
        "full_name": row["full_name"],
        "username": row["username"],
        "role": row["role"],
        "account_status": row["account_status"],
        "email": row["email"],
        "contact_number": row["contact_number"],
    }


# ======================================================================
# PASSWORD HELPERS
# ======================================================================

def hash_password(password: str) -> str:
    """
    Hash a plain-text password with bcrypt and return it as a string.
    bcrypt automatically generates a unique salt each time.
    """
    password_bytes = password.encode("utf-8")
    hashed = bcrypt.hashpw(password_bytes, bcrypt.gensalt())
    return hashed.decode("utf-8")   # store as text in SQLite


def verify_password(password: str, password_hash: str) -> bool:
    """
    Return True if 'password' matches the stored bcrypt hash.
    Always use this — never compare passwords directly!
    """
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


# ======================================================================
# USERNAME VALIDATION
# ======================================================================

def validate_username(username: str) -> tuple[bool, str]:
    """
    Username rules:
      - 3 to 30 characters long
      - Only letters, digits, underscores, or dots  [A-Za-z0-9_.]
    Returns (True, "") on success or (False, error_message) on failure.
    """
    if len(username) < 3 or len(username) > 30:
        return False, "Username must be between 3 and 30 characters."
    if not re.fullmatch(r"[A-Za-z0-9_.]+", username):
        return False, "Username may only contain letters, digits, underscores, or dots."
    return True, ""


def validate_email(email: str) -> tuple[bool, str]:
    """Validate an optional email address before storing it for notifications."""
    if not email:
        return True, ""
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return False, "Enter a valid email address."
    return True, ""


def validate_phone_number(phone_number: str) -> tuple[bool, str]:
    """Validate an optional Philippine mobile number and return its normalized form."""
    normalized = re.sub(r"[\s-]", "", phone_number)
    if normalized and not re.fullmatch(r"09\d{9}", normalized):
        return False, "Phone number must contain 11 digits and start with 09."
    return True, normalized


def username_exists(username: str) -> bool:
    """Return True if the username is already taken in the database."""
    conn = get_connection()
    row = conn.execute(
        "SELECT 1 FROM users WHERE username = ?", (username,)
    ).fetchone()
    conn.close()
    return row is not None


# ======================================================================
# REGISTRATION
# ======================================================================

def register_user(
    full_name: str,
    username: str,
    password: str,
    role: str,
    school_id: str = "",
    grade_department: str = "",
    contact_number: str = "",
    email: str = "",
) -> tuple[bool, str]:
    """
    Register a new Student or Teacher account.
    - New accounts are approved immediately.
    - Passwords must be at least 8 characters.
    Returns (True, success_message) or (False, error_message).
    """
    if role not in ("Teacher", "Student"):
        return False, "Choose Student or Teacher."

    if len(password) < 8:
        return False, "Password must be at least 8 characters."

    # Username format check
    valid, msg = validate_username(username)
    if not valid:
        return False, msg

    # Duplicate username check
    if username_exists(username):
        return False, "Username already taken. Please choose another."

    # Full name check
    if not full_name.strip():
        return False, "Full name cannot be empty."

    school_id = school_id.strip()
    grade_department = grade_department.strip()
    contact_number = contact_number.strip()
    email = email.strip()
    if not contact_number:
        return False, "Phone number is required."
    if not email:
        return False, "Email address is required."
    valid, normalized_phone = validate_phone_number(contact_number)
    if not valid:
        return False, normalized_phone
    contact_number = normalized_phone
    if (
        len(school_id) > 50
        or len(grade_department) > 100
        or len(contact_number) > 30
        or len(email) > 254
    ):
        return False, "School ID, grade/department, contact number, or email is too long."
    valid, msg = validate_email(email)
    if not valid:
        return False, msg

    # All checks passed — insert into DB
    hashed = hash_password(password)
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO users (
                full_name, username, password_hash, role, account_status,
                school_id, grade_department, contact_number, email
            )
            VALUES (?, ?, ?, ?, 'Approved', ?, ?, ?, ?)
            """,
            (
                full_name.strip(), username, hashed, role,
                school_id or None, grade_department, contact_number, email,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return True, "Account created and approved. You can now sign in."


# ======================================================================
# INITIAL ADMIN CREATION
# ======================================================================

def admin_exists() -> bool:
    """Return True if at least one Admin account already exists."""
    conn = get_connection()
    row = conn.execute(
        "SELECT 1 FROM users WHERE role = 'Admin' LIMIT 1"
    ).fetchone()
    conn.close()
    return row is not None


def create_initial_admin(
    full_name: str, username: str, password: str, email: str = ""
) -> tuple[bool, str]:
    """
    Create the very first Admin account.
    - Fails if ANY Admin already exists (one-time operation).
    - Admin password must be at least 10 characters.
    - The Admin account is automatically 'Approved'.
    Returns (True, success_message) or (False, error_message).
    """
    if admin_exists():
        return False, "An Admin account already exists."

    if len(password) < 10:
        return False, "Admin password must be at least 10 characters."

    valid, msg = validate_username(username)
    if not valid:
        return False, msg

    if username_exists(username):
        return False, "Username already taken."

    if not full_name.strip():
        return False, "Full name cannot be empty."

    email = email.strip()
    if not email:
        return False, "Email address is required."
    valid, msg = validate_email(email)
    if not valid:
        return False, msg

    hashed = hash_password(password)
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO users (
                full_name, username, password_hash, role, account_status, email
            )
            VALUES (?, ?, ?, 'Admin', 'Approved', ?)
            """,
            (full_name.strip(), username, hashed, email),
        )
        conn.commit()
    finally:
        conn.close()

    return True, "Admin account created."


# ======================================================================
# LOGIN
# ======================================================================

def login_user(username: str, password: str) -> tuple[bool, dict | str]:
    """
    Verify credentials and return user info.
    - Returns (True, user_dict) on success.
    - Returns (False, error_message) on any failure.
    - Refuses to log in accounts that are not 'Approved'.
    user_dict keys: user_id, full_name, username, role, account_status
    """
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()
    conn.close()

    if row is None:
        return False, "Username not found."

    if not verify_password(password, row["password_hash"]):
        return False, "Incorrect password."

    status = row["account_status"]
    if status == "Pending":
        return False, "Account is Pending. Contact Admin."
    if status == "Rejected":
        return False, "Account has been Rejected. Contact Admin."
    if status == "Inactive":
        return False, "Account is Inactive. Contact Admin."
    if status != "Approved":
        return False, f"Account status '{status}' is not allowed to log in."

    user_dict = {
        "user_id":        row["user_id"],
        "full_name":      row["full_name"],
        "username":       row["username"],
        "role":           row["role"],
        "account_status": row["account_status"],
        "email":          row["email"],
        "contact_number": row["contact_number"],
    }
    return True, user_dict


# ======================================================================
# ROLE GUARD
# ======================================================================

def require_role(user: dict, allowed_roles: list[str]) -> tuple[bool, str]:
    """
    Central role-checking guard used by every protected function.
    - Re-fetches the user from the DB (never trusts the passed-in dict alone).
    - Returns (True, "") if the user's role is in allowed_roles.
    - Returns (False, error_message) otherwise.

    Usage example:
        ok, msg = require_role(user, ["Admin"])
        if not ok:
            return False, msg
    """
    conn = get_connection()
    row = conn.execute(
        "SELECT role, account_status FROM users WHERE user_id = ?",
        (user["user_id"],)
    ).fetchone()
    conn.close()

    if row is None:
        return False, "User not found."
    if row["account_status"] != "Approved":
        return False, "Your account is not Approved."
    if row["role"] not in allowed_roles:
        return False, f"Access denied. Required role(s): {', '.join(allowed_roles)}."
    return True, ""


# ======================================================================
# ADMIN: MANAGE USER ACCOUNTS
# ======================================================================

def get_pending_users(admin_user: dict) -> list[dict]:
    """
    Return a list of all users whose account_status = 'Pending'.
    Admin only. Returns an empty list if the caller is not Admin.
    """
    ok, _ = require_role(admin_user, ["Admin"])
    if not ok:
        return []

    conn = get_connection()
    rows = conn.execute(
        """
        SELECT
            user_id, full_name, username, role, account_status,
            school_id, grade_department, contact_number, email, created_at
        FROM users
        WHERE account_status = 'Pending'
        ORDER BY created_at ASC
        """
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def set_account_status(admin_user: dict, target_user_id: int, new_status: str) -> tuple[bool, str]:
    """
    Change a user's account_status (Admin only).
    - Allowed new statuses: Approved, Rejected, Inactive, Pending
    - Admins cannot modify other Admin accounts (protection rule).
    Returns (True, success_message) or (False, error_message).
    """
    ok, msg = require_role(admin_user, ["Admin"])
    if not ok:
        return False, msg

    allowed_statuses = ("Approved", "Rejected", "Inactive", "Pending")
    if new_status not in allowed_statuses:
        return False, f"Invalid status. Choose from: {', '.join(allowed_statuses)}."

    # Fetch the target user to check their role
    conn = get_connection()
    target = conn.execute(
        "SELECT role FROM users WHERE user_id = ?", (target_user_id,)
    ).fetchone()

    if target is None:
        conn.close()
        return False, "Target user not found."

    if target["role"] == "Admin":
        conn.close()
        return False, "Cannot modify another Admin's account status."

    conn.execute(
        "UPDATE users SET account_status = ? WHERE user_id = ?",
        (new_status, target_user_id),
    )
    conn.commit()
    conn.close()
    return True, f"Account status updated to '{new_status}'."


def update_user_role(admin_user: dict, target_user_id: int, new_role: str) -> tuple[bool, str]:
    """Change a non-admin account's role. Admin roles cannot be reassigned here."""
    ok, msg = require_role(admin_user, ["Admin"])
    if not ok:
        return False, msg

    if new_role not in ("Student", "Teacher", "Staff"):
        return False, "Choose Student, Teacher, or Staff."

    conn = get_connection()
    try:
        target = conn.execute(
            "SELECT role FROM users WHERE user_id = ?", (target_user_id,)
        ).fetchone()
        if target is None:
            return False, "Target user not found."
        if target["role"] == "Admin":
            return False, "Cannot change an Admin account's role."

        conn.execute(
            "UPDATE users SET role = ? WHERE user_id = ?",
            (new_role, target_user_id),
        )
        conn.commit()
        return True, f"User #{target_user_id} role updated to '{new_role}'."
    finally:
        conn.close()


# ======================================================================
# CHANGE PASSWORD
# ======================================================================

def change_password(user_id: int, old_password: str, new_password: str, confirm_password: str) -> tuple[bool, str]:
    """
    Allow a logged-in user to change their own password.
    - Verifies old password is correct.
    - New password must be at least 10 characters for Staff, otherwise 8.
    - New password and confirm must match.
    Returns (True, success_message) or (False, error_message).
    """
    if new_password != confirm_password:
        return False, "New passwords do not match."

    if old_password == new_password:
        return False, "New password must be different from the old password."

    conn = get_connection()
    row = conn.execute(
        "SELECT password_hash, role FROM users WHERE user_id = ?", (user_id,)
    ).fetchone()

    if row is None:
        conn.close()
        return False, "User not found."

    minimum_password_length = 10 if row["role"] == "Staff" else 8
    if len(new_password) < minimum_password_length:
        conn.close()
        return False, (
            f"New password must be at least {minimum_password_length} characters."
        )

    if not verify_password(old_password, row["password_hash"]):
        conn.close()
        return False, "Current password is incorrect."

    new_hash = hash_password(new_password)
    conn.execute(
        "UPDATE users SET password_hash = ? WHERE user_id = ?",
        (new_hash, user_id),
    )
    conn.commit()
    conn.close()
    return True, "Password changed successfully."


# ======================================================================
# PROFILE UPDATE
# ======================================================================

def update_profile_name(user_id: int, new_full_name: str) -> tuple[bool, str]:
    """Allow a user to update their full name."""
    if not new_full_name.strip():
        return False, "Full name cannot be empty."

    conn = get_connection()
    conn.execute("UPDATE users SET full_name = ? WHERE user_id = ?", (new_full_name.strip(), user_id))
    conn.commit()
    conn.close()
    return True, "Profile updated successfully."


def update_notification_contacts(
    user: dict, email: str, contact_number: str
) -> tuple[bool, str]:
    """Update the signed-in user's optional email and SMS destinations."""
    ok, msg = require_role(user, ["Admin", "Staff", "Teacher", "Student"])
    if not ok:
        return False, msg

    email = email.strip()
    contact_number = contact_number.strip()
    if len(email) > 254 or len(contact_number) > 30:
        return False, "Email or contact number is too long."
    valid, msg = validate_email(email)
    if not valid:
        return False, msg
    if contact_number and not re.fullmatch(r"\+[1-9]\d{7,14}", contact_number):
        return False, "Enter the contact number in international format, such as +15551234567."

    conn = get_connection()
    try:
        conn.execute(
            "UPDATE users SET email = ?, contact_number = ? WHERE user_id = ?",
            (email, contact_number, user["user_id"]),
        )
        conn.commit()
        return True, "Notification contact details updated."
    finally:
        conn.close()


# ======================================================================
# GET ALL USERS (Admin)
# ======================================================================

def get_all_users(admin_user: dict) -> list[dict]:
    """
    Return a list of ALL user accounts (Admin only).
    Used for administrator account reporting.
    """
    ok, _ = require_role(admin_user, ["Admin"])
    if not ok:
        return []

    conn = get_connection()
    rows = conn.execute(
        """
        SELECT
            user_id, full_name, username, role, account_status,
            school_id, grade_department, contact_number, email, created_at
        FROM users
        ORDER BY created_at DESC
        """
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]
