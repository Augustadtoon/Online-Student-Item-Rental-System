"""Student and teacher rental overview."""

import pandas as pd
import streamlit as st

from backend.activity import get_user_notifications
from backend.borrowing import get_user_borrowing_records, get_user_requests
from views.utils import check_auth, page_header


user = check_auth(["Student", "Teacher"])
page_header("My Dashboard", "Your requests, active rentals, and latest updates.")

requests = get_user_requests(user)
records = get_user_borrowing_records(user)
notifications = get_user_notifications(user["user_id"], limit=5)

pending = sum(row["request_status"] == "Pending" for row in requests)
approved = sum(row["request_status"] == "Approved" for row in requests)
active = sum(row["borrowing_status"] in ("Borrowed", "Overdue") for row in records)

metric_cols = st.columns(4)
for col, label, value in zip(
    metric_cols,
    ("Total Requests", "Pending", "Approved", "Active Rentals"),
    (len(requests), pending, approved, active),
):
    col.metric(label, value)

st.subheader("Recent Rentals")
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
    st.info("Your rentals will appear here after staff records your in-person pickup.")

st.subheader("Latest Notifications")
if notifications:
    for notification in notifications:
        with st.container(border=True):
            st.markdown(f"**{notification['title']}**")
            st.caption(notification["created_at"])
            st.write(notification["message"])
else:
    st.info("You do not have any notifications yet.")
