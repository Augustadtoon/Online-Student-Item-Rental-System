"""
views/my_history.py
-------------------
View full rental history for the logged-in user.
Minimalist layout without symbols.
"""

import streamlit as st
import pandas as pd
from datetime import date
from views.utils import check_auth, page_header, status_badge
from backend.borrowing import get_user_borrowing_records
from backend.pricing import calculate_rental_total, format_price


def render():
    user = check_auth(["Teacher", "Student"])
    page_header(
        "My Rental History",
        "Review your active rentals, return dates, and completed rental history.",
    )

    records = get_user_borrowing_records(user)

    due_soon = []
    for record in records:
        if record["borrowing_status"] not in ("Borrowed", "Overdue"):
            continue
        days_until_due = (date.fromisoformat(record["expected_return_date"]) - date.today()).days
        if days_until_due <= 3:
            due_soon.append((record, days_until_due))

    if due_soon:
        st.subheader("Return Date Reminders")
        st.caption("Reminders are shown for active rentals due within three days or already past due.")
        for record, days_until_due in due_soon:
            if days_until_due < 0:
                st.error(
                    f"{record['item_name']} is past due "
                    f"(expected return: {record['expected_return_date']})."
                )
            elif days_until_due == 0:
                st.warning(
                    f"{record['item_name']} is due today "
                    f"({record['expected_return_date']})."
                )
            else:
                st.warning(
                    f"{record['item_name']} is due in {days_until_due} day(s) "
                    f"({record['expected_return_date']})."
                )

    if not records:
        st.info("No rental history records found.")
        return

    total      = len(records)
    borrowed   = sum(1 for r in records if r["borrowing_status"] == "Borrowed")
    returned   = sum(1 for r in records if r["borrowing_status"] == "Returned")
    overdue    = sum(1 for r in records if r["borrowing_status"] == "Overdue")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("Total Rentals", total)
    with c2:
        st.metric("Currently Rented", borrowed)
    with c3:
        st.metric("Returned", returned)
    with c4:
        st.metric("Overdue", overdue)

    st.divider()

    status_filter = st.selectbox(
        "Filter by status",
        ["All", "Borrowed", "Returned", "Overdue"],
        help="Borrowed and overdue entries are still active. Returned entries are completed rentals.",
    )

    filtered = (
        records
        if status_filter == "All"
        else [r for r in records if r["borrowing_status"] == status_filter]
    )

    if not filtered:
        st.info(f"No {status_filter.lower()} records found.")
        return

    for record in filtered:
        end_date = record.get("actual_return_date") or record["expected_return_date"]
        record["rental_total"] = calculate_rental_total(
            record["rental_price_per_day"],
            record["quantity"],
            record["date_borrowed"],
            end_date,
        )
    df = pd.DataFrame(filtered)
    df = df.rename(columns={
        "transaction_id":       "Transaction ID",
        "item_name":            "Item",
        "category":             "Category",
        "quantity":             "Quantity",
        "date_borrowed":        "Date Borrowed",
        "expected_return_date": "Expected Return",
        "actual_return_date":   "Actual Return",
        "borrowing_status":     "Status",
        "rental_price_per_day": "Daily Rate",
        "rental_total":         "Rental Total",
    })

    display_cols = [
        "Transaction ID", "Item", "Category", "Quantity",
        "Date Borrowed", "Expected Return", "Actual Return", "Daily Rate",
        "Rental Total", "Status",
    ]
    df = df[[c for c in display_cols if c in df.columns]]
    for column in ("Daily Rate", "Rental Total"):
        if column in df:
            df[column] = df[column].map(format_price)
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.subheader("Details")
    st.caption("Expand a transaction to review dates, daily rate, estimated total, and status.")
    for rec in filtered:
        actual_return = rec.get("actual_return_date") or "Not yet returned"
        rental_end_date = rec.get("actual_return_date") or rec["expected_return_date"]
        rental_total = calculate_rental_total(
            rec["rental_price_per_day"],
            rec["quantity"],
            rec["date_borrowed"],
            rental_end_date,
        )
        with st.expander(f"{rec['item_name']} — {rec['borrowing_status']}", expanded=False):
            st.markdown(
                f"""
                <div class="glass-card">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <span style="font-weight: 600; font-size: 0.95rem; color: #36523f;">{rec["item_name"]}</span>
                        {status_badge(rec["borrowing_status"])}
                    </div>
                    <div style="font-size: 0.8rem; color: #66766b; margin-top: 6px;">
                        Transaction ID: {rec["transaction_id"]} &nbsp;|&nbsp;
                        Category: {rec["category"]} &nbsp;|&nbsp;
                        Quantity: {rec["quantity"]} &nbsp;|&nbsp;
                        Daily Rate: {format_price(rec["rental_price_per_day"])} per item &nbsp;|&nbsp;
                        Rental Total: {format_price(rental_total)}
                    </div>
                    <div style="font-size: 0.8rem; color: #66766b; margin-top: 4px;">
                        Date Borrowed: {rec["date_borrowed"]} &nbsp;|&nbsp;
                        Expected Return: {rec["expected_return_date"]} &nbsp;|&nbsp;
                        Actual Return: {actual_return}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


render()
