"""
views/active_borrows.py
-----------------------
Admin-only page for managing active and overdue borrows.
Includes options to set custom return dates, edit expected due dates, and correct recorded dates.
"""

import streamlit as st
from datetime import date
from views.utils import check_auth, page_header, status_badge
from backend.borrowing import (
    get_borrowed_items,
    return_item,
    update_expected_return_date,
    update_actual_return_date,
)
from backend.pricing import calculate_rental_total, format_price


def render():
    user = check_auth(["Admin", "Staff"])
    page_header(
        "Active Rentals",
        "Track rented items, update due dates, and record returns.",
    )

    records = get_borrowed_items(user)

    col1, _ = st.columns([1, 4])
    with col1:
        st.metric("Active Borrows", len(records))

    tab_all, tab_overdue, tab_edit = st.tabs(
        ["All Active", "Overdue Only", "Edit Recorded Return Date"]
    )

    # ── Tab 1: All Active ─────────────────────────────────────────────
    with tab_all:
        st.caption("Use Mark Returned after an item is physically returned. Rental totals use the saved daily rate and return dates.")
        if not records:
            st.info("No items are currently rented.")
        else:
            _render_records(records, user, key_prefix="all")

    # ── Tab 2: Overdue Only ───────────────────────────────────────────
    with tab_overdue:
        st.caption("This list includes active rentals past their expected return date.")
        overdue = [r for r in records if r["borrowing_status"] == "Overdue"]
        if not overdue:
            st.info("No overdue items.")
        else:
            st.caption(f"{len(overdue)} overdue item(s)")
            _render_records(overdue, user, key_prefix="overdue")

    # ── Tab 3: Edit Past Records ──────────────────────────────────────
    with tab_edit:
        st.caption("Correct the actual return date on a completed transaction. This does not change item availability.")
        with st.form("edit_past_return_form"):
            t_id = st.number_input("Transaction ID", min_value=1, step=1)
            new_date = st.date_input("Correct Return Date", value=date.today())
            submitted = st.form_submit_button("Update Return Date", type="primary")

            if submitted:
                ok, msg = update_actual_return_date(user, int(t_id), new_date.isoformat())
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)
                st.rerun()


def _render_records(records: list[dict], user: dict, key_prefix: str):
    for idx, rec in enumerate(records):
        with st.container(border=True):
            title_col, status_col = st.columns([4, 1])
            title_col.subheader(rec["item_name"])
            status_col.markdown(status_badge(rec["borrowing_status"]), unsafe_allow_html=True)
            estimate = calculate_rental_total(
                rec["rental_price_per_day"],
                rec["quantity"],
                rec["date_borrowed"],
                rec["expected_return_date"],
            )
            st.caption(
                f"Transaction #{rec['transaction_id']} · {rec['quantity']} unit(s) · "
                f"{format_price(rec['rental_price_per_day'])} per item / day"
            )
            st.write(f"**Estimated rental total through expected return:** {format_price(estimate)}")

            borrower_col, borrowed_col, due_col = st.columns(3)
            borrower_col.write("**Borrower**")
            borrower_col.write(rec["full_name"])
            borrower_col.caption(f"{rec['borrower_role']} · {rec['username']}")
            borrowed_col.write("**Date borrowed**")
            borrowed_col.write(rec["date_borrowed"])
            due_col.write("**Expected return**")
            due_col.write(rec["expected_return_date"])

            with st.expander("Item information"):
                st.write(f"**Item ID:** {rec['item_id']}")
                st.write(f"**Category:** {rec['category']}")
                st.write(f"**Description:** {rec.get('description') or 'No description provided.'}")
                st.write(f"**Condition at pickup:** {rec.get('pickup_condition') or 'Not recorded'}")

                total_col, available_col = st.columns(2)
                total_col.metric("Total stock", rec["total_quantity"])
                available_col.metric("Available now", rec["available_quantity"])

                if rec.get("admin_remarks"):
                    st.write(f"**Admin remarks:** {rec['admin_remarks']}")

            col_date, col_btn = st.columns([2, 2])
            with col_date:
                ret_date = st.date_input(
                    "Date Returned",
                    value=date.today(),
                    key=f"ret_date_{key_prefix}_{rec['transaction_id']}_{idx}",
                )
            with col_btn:
                st.write("")
                st.write("")
                if st.button(
                    "Mark Returned",
                    key=f"btn_ret_{key_prefix}_{rec['transaction_id']}_{idx}",
                    type="primary",
                ):
                    ok, msg = return_item(user, rec["transaction_id"], ret_date.isoformat())
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)
                    st.rerun()

            with st.expander("Edit Expected Due Date"):
                col_exp_date, col_exp_btn = st.columns([2, 2])
                with col_exp_date:
                    try:
                        curr_expected = date.fromisoformat(rec["expected_return_date"])
                    except ValueError:
                        curr_expected = date.today()

                    new_expected = st.date_input(
                        "New Expected Return Date",
                        value=curr_expected,
                        key=f"exp_date_{key_prefix}_{rec['transaction_id']}_{idx}",
                    )
                with col_exp_btn:
                    st.write("")
                    st.write("")
                    if st.button(
                        "Update Due Date",
                        key=f"btn_exp_{key_prefix}_{rec['transaction_id']}_{idx}",
                    ):
                        ok, msg = update_expected_return_date(
                            user, rec["transaction_id"], new_expected.isoformat()
                        )
                        if ok:
                            st.success(msg)
                        else:
                            st.error(msg)
                        st.rerun()


render()
