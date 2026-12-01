"""
views/manage_users.py
---------------------
Admin-only page for reviewing user accounts.
Minimalist layout without symbols.
"""

import streamlit as st
import pandas as pd
from views.utils import check_auth, page_header
from backend.auth import (
    get_pending_users,
    get_all_users,
    set_account_status,
    update_user_role,
)

user = check_auth(["Admin"])
page_header(
    "Manage Users",
    "Approve student, teacher, and staff accounts or update access for existing users.",
)

if "manage_users_feedback" in st.session_state:
    fb_type, fb_msg = st.session_state.pop("manage_users_feedback")
    if fb_type == "success":
        st.success(fb_msg)
    elif fb_type == "warning":
        st.warning(fb_msg)
    else:
        st.error(fb_msg)

tab_pending, tab_all = st.tabs(["Pending Approvals", "All Users"])

# ── Tab 1: Pending Approvals ──────────────────────────────────────────
with tab_pending:
    st.caption("Approve an account to allow sign-in, or reject a registration that should not receive access.")
    pending = get_pending_users(user)

    if not pending:
        st.info("No pending registrations awaiting review.")
    else:
        st.caption(f"{len(pending)} pending registration(s)")

        for pending_user in pending:
            with st.container():
                st.markdown(
                    f"""
                    <div class="glass-card">
                        <div style="font-weight: 600; font-size: 0.95rem; color: var(--royal-blue);">{pending_user['full_name']}</div>
                        <div style="font-size: 0.8rem; color: var(--muted); margin-top: 4px;">
                            Username: {pending_user['username']} &nbsp;|&nbsp;
                            Role: {pending_user['role']} &nbsp;|&nbsp;
                            Registered: {pending_user['created_at']}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                profile_details = " · ".join(
                    value for value in (
                        f"School ID: {pending_user['school_id']}" if pending_user.get("school_id") else "",
                        pending_user.get("grade_department", ""),
                        f"Contact: {pending_user['contact_number']}" if pending_user.get("contact_number") else "",
                        f"Email: {pending_user['email']}" if pending_user.get("email") else "",
                    ) if value
                )
                if profile_details:
                    st.caption(profile_details)

                col_approve, col_reject, _spacer = st.columns([1, 1, 4])

                with col_approve:
                    if st.button("Approve", key=f"approve_{pending_user['user_id']}", type="primary", use_container_width=True):
                        ok, msg = set_account_status(user, pending_user["user_id"], "Approved")
                        st.session_state["manage_users_feedback"] = (
                            "success" if ok else "error",
                            msg,
                        )
                        st.rerun()

                with col_reject:
                    if st.button("Reject", key=f"reject_{pending_user['user_id']}", use_container_width=True):
                        ok, msg = set_account_status(user, pending_user["user_id"], "Rejected")
                        st.session_state["manage_users_feedback"] = (
                            "warning" if ok else "error",
                            msg,
                        )
                        st.rerun()

                st.divider()

# ── Tab 2: All Users ──────────────────────────────────────────────────
with tab_all:
    st.caption("Review registered accounts and their current access status. Use the form below to change a user's status.")
    all_users = get_all_users(user)

    if not all_users:
        st.info("No user accounts found.")
    else:
        df = pd.DataFrame(all_users)
        df = df.rename(columns={
            "user_id":        "ID",
            "full_name":      "Full Name",
            "username":       "Username",
            "role":           "Role",
            "account_status": "Status",
            "school_id":      "School ID",
            "grade_department": "Grade / Section / Department",
            "contact_number": "Contact Number",
            "email":          "Email",
            "created_at":     "Joined",
        })
        st.dataframe(
            df[[
                "ID", "Full Name", "Username", "Role", "Status",
                "School ID", "Grade / Section / Department", "Contact Number", "Email", "Joined",
            ]],
            use_container_width=True,
            hide_index=True,
        )

        st.caption(f"Total registered accounts: {len(all_users)}")

    with st.expander("Change User Status"):
        with st.form("change_status_form"):
            target_id = st.number_input(
                "User ID",
                min_value=1,
                step=1,
                help="ID of the user account to update.",
            )
            new_status = st.selectbox(
                "New Status",
                options=["Approved", "Rejected", "Inactive", "Pending"],
            )
            submitted = st.form_submit_button("Update Status", type="primary")

            if submitted:
                ok, msg = set_account_status(user, int(target_id), new_status)
                st.session_state["manage_users_feedback"] = (
                    "success" if ok else "error",
                    msg,
                )
                st.rerun()

    with st.expander("Change User Role"):
        st.caption("Admin accounts cannot be reassigned to another role.")
        with st.form("change_role_form"):
            role_target_id = st.number_input(
                "User ID",
                min_value=1,
                step=1,
                key="change_role_user_id",
            )
            new_role = st.selectbox(
                "New Role",
                options=["Student", "Teacher", "Staff"],
            )
            role_submitted = st.form_submit_button("Update Role", type="primary")

            if role_submitted:
                ok, msg = update_user_role(user, int(role_target_id), new_role)
                st.session_state["manage_users_feedback"] = (
                    "success" if ok else "error",
                    msg,
                )
                st.rerun()
