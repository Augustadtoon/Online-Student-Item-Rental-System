"""
views/my_history.py
-------------------
View full borrowing history for the logged-in user.
Minimalist layout without symbols.
"""

import streamlit as st
import pandas as pd
from datetime import date
from views.utils import check_auth, page_header, status_badge
from backend.borrowing import (
    clear_user_completed_history,
    get_user_borrowing_records,
    hide_user_borrowing_record,
)
from backend.feedback import get_borrowing_feedback, submit_borrowing_feedback


def render():
    user = check_auth(["Teacher", "Student"])
    page_header(
        "My Borrowing History",
        "Review your active borrows, return dates, and completed borrowing history.",
    )

    records = get_user_borrowing_records(user)

    if "borrowing_feedback_message" in st.session_state:
        feedback_type, feedback_message = st.session_state.pop("borrowing_feedback_message")
        if feedback_type == "success":
            st.success(feedback_message)
        else:
            st.error(feedback_message)

    if "history_cleanup_message" in st.session_state:
        feedback_type, feedback_message = st.session_state.pop("history_cleanup_message")
        if feedback_type == "success":
            st.success(feedback_message)
        else:
            st.error(feedback_message)

    # ── Return date reminders ─────────────────────────────────────────
    due_soon = []
    for record in records:
        if record["borrowing_status"] not in ("Borrowed", "Overdue"):
            continue
        try:
            days_until_due = (date.fromisoformat(record["expected_return_date"]) - date.today()).days
        except ValueError:
            continue
        if days_until_due <= 3:
            due_soon.append((record, days_until_due))

    if due_soon:
        st.subheader("Return Date Reminders")
        st.caption("Reminders are shown for active borrows due within three days or already past due.")
        for record, days_until_due in due_soon:
            if days_until_due < 0:
                st.error(
                    f"{record['item_name']} is past due by {abs(days_until_due)} day(s) "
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
        st.info("No borrowing history records found.")
        return

    total      = len(records)
    borrowed   = sum(1 for r in records if r["borrowing_status"] == "Borrowed")
    returned   = sum(1 for r in records if r["borrowing_status"] == "Returned")
    overdue    = sum(1 for r in records if r["borrowing_status"] == "Overdue")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("Total Borrows", total)
    with c2:
        st.metric("Currently Borrowed", borrowed)
    with c3:
        st.metric("Returned", returned)
    with c4:
        st.metric("Overdue", overdue)

    with st.expander("History cleanup", expanded=False):
        st.caption(
            "You can remove completed returned records from your personal view. "
            "Active and overdue records are kept for inventory and audit purposes."
        )
        confirm_clear = st.checkbox(
            "I understand that completed history will be removed from my view.",
            key="confirm_clear_completed_history",
        )
        if st.button(
            "Clear completed history",
            key="clear_completed_history",
            disabled=not confirm_clear,
        ):
            ok, message = clear_user_completed_history(user)
            st.session_state["history_cleanup_message"] = ("success" if ok else "error", message)
            st.rerun()

    st.divider()

    # ── Filters ───────────────────────────────────────────────────────
    filter_col, search_col = st.columns([1, 2])
    with filter_col:
        status_filter = st.selectbox(
            "Filter by status",
            ["All", "Borrowed", "Returned", "Overdue"],
            help="Borrowed and overdue entries are still active. Returned entries are completed.",
        )
    with search_col:
        search_q = st.text_input(
            "Search",
            placeholder="Search by item name or category...",
        ).strip().lower()

    filtered = (
        records
        if status_filter == "All"
        else [r for r in records if r["borrowing_status"] == status_filter]
    )

    if search_q:
        filtered = [
            r for r in filtered
            if search_q in r["item_name"].lower()
            or search_q in r["category"].lower()
        ]

    if not filtered:
        st.info(f"No {status_filter.lower()} records found." if not search_q else "No records match your search.")
        return

    st.caption(f"Showing {len(filtered)} of {total} record(s)")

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
    })

    display_cols = [
        "Transaction ID", "Item", "Category", "Quantity",
        "Date Borrowed", "Expected Return", "Actual Return", "Status",
    ]
    df = df[[c for c in display_cols if c in df.columns]]
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.subheader("Details")
    st.caption("Expand a transaction to review dates, condition, and status.")
    for rec in filtered:
        actual_return = rec.get("actual_return_date") or "Not yet returned"
        return_cond = rec.get("return_condition") or "—"
        pickup_cond = rec.get("pickup_condition") or "—"

        with st.expander(f"{rec['item_name']} — {rec['borrowing_status']}", expanded=False):
            st.markdown(
                f"""
                <div class="glass-card">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <span style="font-weight: 600; font-size: 0.95rem; color: var(--royal-blue);">{rec["item_name"]}</span>
                        {status_badge(rec["borrowing_status"])}
                    </div>
                    <div style="font-size: 0.8rem; color: var(--muted); margin-top: 6px;">
                        Transaction ID: {rec["transaction_id"]} &nbsp;|&nbsp;
                        Category: {rec["category"]} &nbsp;|&nbsp;
                        Quantity: {rec["quantity"]}
                    </div>
                    <div style="font-size: 0.8rem; color: var(--muted); margin-top: 4px;">
                        Date Borrowed: {rec["date_borrowed"]} &nbsp;|&nbsp;
                        Expected Return: {rec["expected_return_date"]} &nbsp;|&nbsp;
                        Actual Return: {actual_return}
                    </div>
                    <div style="font-size: 0.8rem; color: var(--muted); margin-top: 4px;">
                        Pickup Condition: {pickup_cond} &nbsp;|&nbsp;
                        Return Condition: {return_cond}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if rec.get("admin_remarks"):
                st.write(f"**Admin remarks:** {rec['admin_remarks']}")

            if rec["borrowing_status"] == "Returned":
                if st.button(
                    "Remove from my history",
                    key=f"hide_history_{rec['transaction_id']}",
                ):
                    ok, message = hide_user_borrowing_record(user, rec["transaction_id"])
                    st.session_state["history_cleanup_message"] = ("success" if ok else "error", message)
                    st.rerun()
                saved_feedback = get_borrowing_feedback(user, rec["transaction_id"])
                if saved_feedback:
                    st.markdown("**Your feedback**")
                    st.write(f"Rating: {saved_feedback['rating']} / 5")
                    if saved_feedback["comments"]:
                        st.write(saved_feedback["comments"])
                    st.caption(f"Submitted {saved_feedback['created_at']}")
                else:
                    st.markdown("**Share feedback about your borrowing experience**")
                    with st.form(f"borrowing_feedback_form_{rec['transaction_id']}"):
                        rating = st.select_slider(
                            "Overall rating",
                            options=[1, 2, 3, 4, 5],
                            value=5,
                            format_func=lambda value: f"{value} / 5",
                        )
                        comments = st.text_area(
                            "Comments (optional)",
                            max_chars=2000,
                            placeholder="Tell us about the item condition or borrowing process.",
                        )
                        submitted = st.form_submit_button("Submit feedback", type="primary")
                    if submitted:
                        ok, message = submit_borrowing_feedback(
                            user, rec["transaction_id"], rating, comments
                        )
                        st.session_state["borrowing_feedback_message"] = (
                            "success" if ok else "error",
                            message,
                        )
                        st.rerun()


render()
