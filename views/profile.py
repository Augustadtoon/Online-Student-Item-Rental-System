"""Self-service profile form."""

import streamlit as st

from backend.profile import get_user_profile, update_user_profile
from views.utils import check_auth, page_header


user = check_auth(["Student", "Teacher","Admin"])
page_header("My Profile", "Update the contact and school information on your account.")
st.info(
    "**Contact Purpose:** Your **Phone Number** allows school staff to coordinate pickups and overdue returns quickly, "
    "while your **Gmail / Email Account** is used for **Forgot Password** verification and borrowing status notifications."
)
profile = get_user_profile(user)

if profile is None:
    st.error("Could not load your profile.")
else:
    with st.form("profile_form"):
        full_name = st.text_input("Full Name", value=profile["full_name"])
        school_id = st.text_input("School ID (Optional)", value=profile.get("school_id") or "")
        department = st.text_input(
            "Grade / Section or Department (Optional)",
            value=profile.get("grade_department") or "",
        )
        phone = st.text_input(
            "Phone Number",
            value=profile.get("contact_number") or "",
            placeholder="09XX XXX XXXX",
            max_chars=14,
            help="Used by school staff for pickup coordination and overdue follow-ups.",
        )
        email = st.text_input(
            "Gmail / Email Account",
            value=profile.get("email") or "",
            placeholder="yourname@gmail.com",
            max_chars=254,
            help="Used for Forgot Password recovery codes, request decisions, and return reminders.",
        )
        submitted = st.form_submit_button("Save Profile", type="primary")

    if submitted:
        ok, message = update_user_profile(
            user, full_name, school_id, department, phone, email
        )
        if ok:
            st.session_state.user["full_name"] = full_name.strip()
            st.success(message)
        else:
            st.error(message)
