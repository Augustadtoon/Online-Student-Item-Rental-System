"""Self-service profile form."""

import streamlit as st

from backend.profile import get_user_profile, update_user_profile
from views.utils import check_auth, page_header


user = check_auth(["Student", "Teacher", "Staff", "Admin"])
page_header("My Profile", "Update the contact and school information on your account.")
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
        )
        email = st.text_input(
            "Email Address",
            value=profile.get("email") or "",
            placeholder="example@gmail.com",
            max_chars=254,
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
