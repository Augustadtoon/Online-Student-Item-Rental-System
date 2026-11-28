"""Student and teacher borrowing overview."""

from datetime import date

import pandas as pd
import streamlit as st

from backend.activity import get_user_notifications
from backend.borrowing import get_user_borrowing_records, get_user_requests
from views.utils import check_auth, page_header


user = check_auth(["Student", "Teacher"])
page_header("My Dashboard", "Your requests, active borrows, and latest updates.")

requests = get_user_requests(user)
records = get_user_borrowing_records(user)
notifications = get_user_notifications(user["user_id"], limit=5)

pending = sum(row["request_status"] == "Pending" for row in requests)
approved = sum(row["request_status"] == "Approved" for row in requests)
active = sum(row["borrowing_status"] in ("Borrowed", "Overdue") for row in records)
overdue = sum(row["borrowing_status"] == "Overdue" for row in records)

metric_cols = st.columns(5)
for col, label, value in zip(
    metric_cols,
    ("Total Requests", "Pending", "Approved", "Active Borrows", "Overdue"),
    (len(requests), pending, approved, active, overdue),
):
    col.metric(label, value)

# ── Overdue alerts ────────────────────────────────────────────────────
overdue_records = [r for r in records if r["borrowing_status"] == "Overdue"]
if overdue_records:
    st.subheader("Overdue Items")
    for rec in overdue_records:
        try:
            days_over = (date.today() - date.fromisoformat(rec["expected_return_date"])).days
        except ValueError:
            days_over = 0
        st.error(
            f"**{rec['item_name']}** — overdue by {days_over} day(s) "
            f"(due: {rec['expected_return_date']})"
        )

# ── Due soon alerts ──────────────────────────────────────────────────
due_soon = [
    r for r in records
    if r["borrowing_status"] == "Borrowed"
    and 0 <= (date.fromisoformat(r["expected_return_date"]) - date.today()).days <= 3
]
if due_soon:
    st.subheader("Due Soon")
    for rec in due_soon:
        days_left = (date.fromisoformat(rec["expected_return_date"]) - date.today()).days
        if days_left == 0:
            st.warning(f"**{rec['item_name']}** is due **today** ({rec['expected_return_date']})")
        else:
            st.warning(f"**{rec['item_name']}** is due in {days_left} day(s) ({rec['expected_return_date']})")

st.subheader("Recent Borrows")
if records:
    recent_df = pd.DataFrame(records[:8]).rename(
        columns={
            "item_name": "Item",
            "quantity": "Quantity",
            "date_borrowed": "Picked Up",
            "expected_return_date": "Due Date",
            "borrowing_status": "Status",
        }
    )
    st.dataframe(
        recent_df[[c for c in ("Item", "Quantity", "Picked Up", "Due Date", "Status") if c in recent_df]],
        use_container_width=True,
        hide_index=True,
    )
else:
    st.info("Your borrows will appear here after staff records your in-person pickup.")

st.subheader("Latest Notifications")
if notifications:
    for notification in notifications:
        with st.container(border=True):
            st.markdown(f"**{notification['title']}**")
            st.caption(notification["created_at"])
            st.write(notification["message"])
else:
    st.info("You do not have any notifications yet.")
