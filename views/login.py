"""
views/login.py
--------------
Authentication page for visitors.
Three tabs:
  1. Login
  2. Register
  3. Admin Setup (only shown if no admin exists)
"""

import streamlit as st
from backend.auth import (
    admin_exists,
    create_initial_admin,
    issue_session_token,
    login_user,
    register_user,
)


def _welcome_header():
    st.markdown(
        """
        <div style="text-align: left; margin-bottom: 28px; padding: 4px 0 16px; border-bottom: 1px solid #dbe5d6;">
            <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 8px;">
                <svg width="38" height="38" viewBox="0 0 40 40" role="img" aria-label="School Resource Hub logo">
                    <rect width="40" height="40" rx="11" fill="#334155"/>
                    <path d="M9 12.5c4.2-.8 7.8-.1 11 2.2v14c-3.2-2.3-6.8-3-11-2.2zm22 0c-4.2-.8-7.8-.1-11 2.2v14c3.2-2.3 6.8-3 11-2.2z" fill="none" stroke="#fff" stroke-width="2" stroke-linejoin="round"/>
                    <path d="M20 15v14" stroke="#fff" stroke-width="2"/>
                </svg>
                <p style="color: #334155; font-size: 0.72rem; font-weight: 700; letter-spacing: 0.12em; text-transform: uppercase; margin: 0;">
                    School Resource Hub
                </p>
            </div>
            <h1 style="margin: 0 0 8px; color: #0f172a; font-size: 1.8rem; line-height: 1.2; font-weight: 700; letter-spacing: -0.03em;">
                Item Borrowing &amp; Tracking
            </h1>
            <p style="color: #64748b; font-size: 0.9rem; line-height: 1.5; margin: 0;">
                Browse school items, submit borrowing requests, and track return dates.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ── Page layout: centered clean card ──────────────────────────────────
_left, center, _right = st.columns([1, 2, 1])

with center:
    st.markdown('<div class="glass-card">', unsafe_allow_html=True)

    _welcome_header()

    current_user = st.session_state.get("user")
    if current_user is not None:
        st.info(
            f"You are signed in as {current_user['full_name']} "
            f"({current_user['role']}). Sign in below to switch accounts."
        )

    show_admin_tab = not admin_exists()
    tab_labels = ["Login", "Register"]
    if show_admin_tab:
        tab_labels.append("Admin Setup")

    tabs = st.tabs(tab_labels)

    # ── TAB 1: Login ──────────────────────────────────────────────────
    with tabs[0]:
        st.caption("Sign in with your school account to access the borrowing system.")
        with st.form("login_form"):
            username = st.text_input("Username", placeholder="Enter username")
            password = st.text_input("Password", type="password", placeholder="Enter password")
            submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)

        if submitted:
            if not username or not password:
                st.error("Please enter both username and password.")
            else:
                success, result = login_user(username.strip(), password)
                if success:
                    token = issue_session_token(result["user_id"])
                    st.session_state.user = result
                    st.session_state["session_token"] = token
                    st.session_state["post_login_redirect"] = True
                    st.query_params["session"] = token
                    st.rerun()
                else:
                    st.error(result)

    # ── TAB 2: Register ───────────────────────────────────────────────
    with tabs[1]:
        st.caption("Create a student or teacher account. You can sign in as soon as registration is complete.")
        with st.form("register_form"):
            reg_full_name = st.text_input("Full Name", placeholder="Full name")
            reg_username  = st.text_input("Username", placeholder="Desired username")
            reg_role      = st.selectbox("Role", ["Student", "Teacher"])
            reg_school_id = st.text_input("School ID (Optional)", max_chars=50)
            reg_grade_department = st.text_input(
                "Grade / Section or Department (Optional)", max_chars=100
            )
            reg_contact_number = st.text_input(
                "Phone Number",
                placeholder="09XX XXX XXXX",
                max_chars=14,
            )
            reg_email = st.text_input(
                "Email Address",
                placeholder="example@gmail.com",
                max_chars=254,
            )
            password_minimum = 8
            reg_password  = st.text_input(
                "Password", type="password",
                placeholder=f"Minimum {password_minimum} characters",
            )
            reg_confirm   = st.text_input("Confirm Password", type="password", placeholder="Confirm password")
            reg_submitted = st.form_submit_button("Register", type="primary", use_container_width=True)

        if reg_submitted:
            if reg_password != reg_confirm:
                st.error("Passwords do not match.")
            elif len(reg_password) < password_minimum:
                st.error(f"Password must be at least {password_minimum} characters.")
            else:
                success, msg = register_user(
                    reg_full_name.strip(),
                    reg_username.strip(),
                    reg_password,
                    reg_role,
                    reg_school_id,
                    reg_grade_department,
                    reg_contact_number,
                    reg_email,
                )
                if success:
                    st.success(msg)
                else:
                    st.error(msg)

    # ── TAB 3: Admin Setup (only when no Admin exists) ────────────────
    if show_admin_tab:
        with tabs[2]:
            st.info(
                "First-time setup: no administrator account exists. Create the primary admin account here. "
                "This option disappears after the first admin is created."
            )

            with st.form("admin_setup_form"):
                adm_full_name = st.text_input("Full Name", placeholder="Administrator name")
                adm_username  = st.text_input("Username", placeholder="Administrator username")
                adm_email = st.text_input("Email Address", max_chars=254)
                adm_password  = st.text_input("Password", type="password", placeholder="Minimum 10 characters")
                adm_confirm   = st.text_input("Confirm Password", type="password", placeholder="Confirm password")
                adm_submitted = st.form_submit_button("Create Administrator", type="primary", use_container_width=True)

            if adm_submitted:
                if adm_password != adm_confirm:
                    st.error("Passwords do not match.")
                elif len(adm_password) < 10:
                    st.error("Administrator password must be at least 10 characters.")
                else:
                    success, msg = create_initial_admin(
                        adm_full_name.strip(), adm_username.strip(), adm_password, adm_email
                    )
                    if success:
                        st.success(f"{msg} You can now log in.")
                        st.rerun()
                    else:
                        st.error(msg)

    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown(
        """
        <div style="margin-top:16px;padding:14px 16px;border:1px solid #e2e8f0;border-radius:10px;background:#fff;">
            <div style="font-size:0.82rem;font-weight:700;color:#0f172a;margin-bottom:3px;">Support &amp; Inquiries</div>
            <div style="font-size:0.78rem;color:#64748b;margin-bottom:10px;">For assistance, please contact us using the details below.</div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;font-size:0.82rem;line-height:1.5;">
                <div>
                    <div style="font-size:0.7rem;font-weight:600;color:#64748b;text-transform:uppercase;letter-spacing:0.04em;">Telephone</div>
                    <a href="tel:+639171234567" style="color:#334155;text-decoration:none;">+63 917 123 4567</a>
                </div>
                <div>
                    <div style="font-size:0.7rem;font-weight:600;color:#64748b;text-transform:uppercase;letter-spacing:0.04em;">Email</div>
                    <a href="mailto:schoolsupport@gmail.com" style="color:#334155;text-decoration:none;">schoolsupport@gmail.com</a>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
