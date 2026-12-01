"""
views/change_password.py
------------------------
Allows authenticated users to change their password.
Minimalist layout without symbols.
"""

import streamlit as st
from views.utils import check_auth, page_header
from backend.auth import change_password, update_notification_contacts

user = check_auth(["Admin", "Staff", "Teacher", "Student"])
page_header(
    "Change Password",
    "Change the password used to sign in to your account.",
)

_left, center, _right = st.columns([1, 2, 1])

with center:
    st.markdown('<div class="glass-card">', unsafe_allow_html=True)
    st.subheader("Notification & Recovery Contacts")
    st.caption(
        "Your Gmail/email receives password reset codes, borrowing request decisions, and return reminders. "
        "Your phone number lets school staff contact you urgently about pickups or overdue returns."
    )
    with st.form("notification_contacts_form"):
        notification_email = st.text_input(
            "Gmail / Email Account",
            value=user.get("email", ""),
            max_chars=254,
            help="Used for Forgot Password verification and email notifications.",
        )
        notification_phone = st.text_input(
            "Phone Number",
            value=user.get("contact_number", ""),
            max_chars=30,
            help="Used for urgent school staff contact and SMS alerts (international format, e.g. +639171234567).",
        )
        contacts_submitted = st.form_submit_button(
            "Save Notification Contacts", type="primary", use_container_width=True
        )

    if contacts_submitted:
        ok, message = update_notification_contacts(
            user, notification_email, notification_phone
        )
        if ok:
            st.session_state.user["email"] = notification_email.strip()
            st.session_state.user["contact_number"] = notification_phone.strip()
            st.success(message)
            st.rerun()
        else:
            st.error(message)

    st.divider()
    minimum_password_length = 10 if user["role"] == "Staff" else 8
    st.caption(
        "Enter your current password, then choose and confirm a new password "
        f"of at least {minimum_password_length} characters."
    )

    with st.form("change_password_form"):
        current_pw = st.text_input(
            "Current Password", type="password",
            placeholder="Enter current password",
        )
        new_pw = st.text_input(
            "New Password", type="password",
            placeholder=f"Minimum {minimum_password_length} characters",
        )
        confirm_pw = st.text_input(
            "Confirm New Password", type="password",
            placeholder="Confirm new password",
        )

        submitted = st.form_submit_button(
            "Update Password", type="primary", use_container_width=True,
        )

    if submitted:
        if not current_pw or not new_pw or not confirm_pw:
            st.error("Please fill in all three fields.")
        elif len(new_pw) < minimum_password_length:
            st.error(
                f"New password must be at least {minimum_password_length} characters."
            )
        elif new_pw != confirm_pw:
            st.error("New passwords do not match.")
        else:
            success, msg = change_password(
                user["user_id"], current_pw, new_pw, confirm_pw,
            )
            if success:
                st.success(msg)
            else:
                st.error(msg)

    st.markdown('</div>', unsafe_allow_html=True)
