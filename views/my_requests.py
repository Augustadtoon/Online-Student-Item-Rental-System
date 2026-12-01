"""
views/my_requests.py
--------------------
View personal rental requests and approval status.
Minimalist layout without symbols.
"""

import streamlit as st
from views.utils import check_auth, page_header, render_request_details, status_badge
from backend.activity import (
    clear_user_notifications,
    delete_notification,
    get_user_notifications,
    mark_notification_read,
)
from backend.borrowing import PICKUP_LOCATION, cancel_request, get_user_requests


def render():
    user = check_auth(["Teacher", "Student"])
    page_header(
        "My Borrowing Requests",
        "Check rental decisions, read updates, and cancel requests that are still pending.",
    )

    notifications = get_user_notifications(user["user_id"])
    st.caption("Request updates and pickup instructions appear here. Mark a message as read after reviewing it.")
    if notifications:
        unread = [n for n in notifications if not n["is_read"]]
        if unread:
            st.subheader(f"Recent Notifications ({len(unread)} unread)")
        else:
            st.subheader("Recent Notifications")
        confirm_clear_notifications = st.checkbox(
            "I understand that all notifications will be permanently deleted.",
            key="confirm_clear_notifications",
        )
        if st.button(
            "Clear all notifications",
            key="clear_all_notifications",
            disabled=not confirm_clear_notifications,
        ):
            removed = clear_user_notifications(user["user_id"])
            st.session_state["notification_cleanup_message"] = (
                "success",
                f"Removed {removed} notification(s).",
            )
            st.rerun()
        for notification in notifications:
            with st.container(border=not notification["is_read"]):
                title_col, action_col = st.columns([4, 1])
                with title_col:
                    st.write(notification["title"])
                with action_col:
                    confirm_delete = st.checkbox(
                        "Confirm",
                        key=f"confirm_delete_notification_{notification['notification_id']}",
                    )
                    if st.button(
                        "Remove",
                        key=f"delete_notification_{notification['notification_id']}",
                        disabled=not confirm_delete,
                    ):
                        if delete_notification(user["user_id"], notification["notification_id"]):
                            st.session_state["notification_cleanup_message"] = (
                                "success",
                                "Notification removed.",
                            )
                        else:
                            st.session_state["notification_cleanup_message"] = (
                                "error",
                                "Notification could not be removed.",
                            )
                        st.rerun()
                st.caption(notification["created_at"])
                st.write(notification["message"])
                if not notification["is_read"]:
                    if st.button(
                        "Mark as read",
                        key=f"mark_notification_read_{notification['notification_id']}",
                    ):
                        ok = mark_notification_read(
                            user["user_id"], notification["notification_id"]
                        )
                        if ok:
                            st.rerun()
                        else:
                            st.error("Could not update this notification. Please refresh and try again.")

    requests = get_user_requests(user)
    if "request_action_message" in st.session_state:
        message_type, message = st.session_state.pop("request_action_message")
        if message_type == "success":
            st.success(message)
        else:
            st.error(message)

    if "notification_cleanup_message" in st.session_state:
        message_type, message = st.session_state.pop("notification_cleanup_message")
        if message_type == "success":
            st.success(message)
        else:
            st.error(message)

    if not requests:
        st.info("You have not submitted any borrowing requests.")
        return

    total     = len(requests)
    pending   = sum(1 for r in requests if r["request_status"] == "Pending")
    approved  = sum(1 for r in requests if r["request_status"] == "Approved")
    rejected  = sum(1 for r in requests if r["request_status"] == "Rejected")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("Total", total)
    with c2:
        st.metric("Pending", pending)
    with c3:
        st.metric("Approved", approved)
    with c4:
        st.metric("Rejected", rejected)

    st.divider()

    status_filter = st.selectbox(
        "Filter by status",
        ["All", "Pending", "Approved", "Rejected"],
        help="Pending requests can be canceled. Approved requests include item pickup instructions.",
    )

    filtered = (
        requests
        if status_filter == "All"
        else [r for r in requests if r["request_status"] == status_filter]
    )

    if not filtered:
        st.info(f"No {status_filter.lower()} requests found.")
        return

    st.caption(f"Showing {len(filtered)} request(s)")

    for req in filtered:
        with st.expander(f"{req['item_name']} — {req['request_status']}", expanded=False):
            if req["request_status"] == "Approved":
                st.success(
                    f"Approved. Collect your item from the {PICKUP_LOCATION}."
                )
            elif req["request_status"] == "Rejected":
                st.error("This request was rejected.")
                if req.get("admin_remarks"):
                    st.write(f"**Reason:** {req['admin_remarks']}")

            st.markdown(
                f"""
                <div class="glass-card">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <span style="font-weight: 600; font-size: 0.95rem; color: var(--royal-blue);">{req["item_name"]}</span>
                        {status_badge(req["request_status"])}
                    </div>
                    <div style="font-size: 0.8rem; color: var(--muted); margin-top: 6px;">
                        Request #{req["request_id"]} &nbsp;|&nbsp;
                        {f'Batch: {req["request_group_id"]} &nbsp;|&nbsp; ' if req.get("request_group_id") else ''}Category: {req["category"]} &nbsp;|&nbsp;
                        Quantity: {req["quantity"]}
                    </div>
                    <div style="font-size: 0.8rem; color: var(--muted); margin-top: 4px;">
                        Start: {req.get("rental_start_date") or req["request_date"]} &nbsp;|&nbsp;
                        Expected Return: {req["expected_return_date"]}
                    </div>
                    <div style="font-size: 0.85rem; color: var(--charcoal); margin-top: 8px;">
                        <strong>Purpose:</strong> {req["purpose"]}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if req.get("event_title"):
                render_request_details(req, question_label="My question")
            if req.get("admin_remarks") and req["request_status"] != "Rejected":
                st.write(f"**Admin remarks:** {req['admin_remarks']}")

            if req["request_status"] == "Pending":
                st.caption("This request is holding its quantity in inventory. Cancel it to release the reserved units.")
                confirm_cancel = st.checkbox(
                    "Confirm cancellation",
                    key=f"confirm_cancel_request_{req['request_id']}",
                )
                if st.button(
                    "Cancel Request",
                    key=f"cancel_request_{req['request_id']}",
                    disabled=not confirm_cancel,
                ):
                    ok, message = cancel_request(user, req["request_id"])
                    st.session_state["request_action_message"] = (
                        "success" if ok else "error",
                        message,
                    )
                    st.rerun()


render()
