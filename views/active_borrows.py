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


def render():
    user = check_auth(["Admin", "Staff"])
    page_header(
        "Active Borrows",
        "Track borrowed items, update due dates, and record returns.",
    )

    if "active_borrows_feedback" in st.session_state:
        fb_type, fb_msg = st.session_state.pop("active_borrows_feedback")
        if fb_type == "success":
            st.success(fb_msg)
        else:
            st.error(fb_msg)

    records = get_borrowed_items(user)

    # ── Summary metrics ───────────────────────────────────────────────
    total_active = len(records)
    overdue_count = sum(1 for r in records if r["borrowing_status"] == "Overdue")
    borrowed_count = total_active - overdue_count

    c1, c2, c3 = st.columns(3)
    c1.metric("Active Borrows", total_active)
    c2.metric("On Time", borrowed_count)
    c3.metric("Overdue", overdue_count)

    # ── Search ────────────────────────────────────────────────────────
    search = st.text_input(
        "Search active borrows",
        placeholder="Search by borrower name, item name, or category...",
    ).strip().casefold()

    tab_all, tab_overdue, tab_edit = st.tabs(
        ["All Active", "Overdue Only", "Edit Recorded Return Date"]
    )

    # ── Tab 1: All Active ─────────────────────────────────────────────
    with tab_all:
        st.caption("Use Mark Returned after an item is physically returned.")
        filtered = _filter_records(records, search)
        if not filtered:
            st.info("No items are currently borrowed." if not search else "No active borrows match your search.")
        else:
            if search:
                st.caption(f"Showing {len(filtered)} of {total_active} active borrows")
            _render_records(filtered, user, key_prefix="all")

    # ── Tab 2: Overdue Only ───────────────────────────────────────────
    with tab_overdue:
        st.caption("This list includes active borrows past their expected return date.")
        overdue = [r for r in records if r["borrowing_status"] == "Overdue"]
        overdue_filtered = _filter_records(overdue, search)
        if not overdue_filtered:
            st.info("No overdue items." if not search else "No overdue items match your search.")
        else:
            st.caption(f"{len(overdue_filtered)} overdue item(s)")
            _render_records(overdue_filtered, user, key_prefix="overdue")

    # ── Tab 3: Edit Past Records ──────────────────────────────────────
    with tab_edit:
        st.caption("Correct the actual return date on a completed transaction. This does not change item availability.")
        with st.form("edit_past_return_form"):
            t_id = st.number_input("Transaction ID", min_value=1, step=1)
            new_date = st.date_input("Correct Return Date", value=date.today())
            submitted = st.form_submit_button("Update Return Date", type="primary")

        if submitted:
            ok, msg = update_actual_return_date(user, int(t_id), new_date.isoformat())
            st.session_state["active_borrows_feedback"] = (
                "success" if ok else "error",
                msg,
            )
            st.rerun()


def _filter_records(records: list[dict], search: str) -> list[dict]:
    """Filter records by search term across borrower, item, and category."""
    if not search:
        return records
    return [
        r for r in records
        if search in r.get("full_name", "").casefold()
        or search in r.get("item_name", "").casefold()
        or search in r.get("category", "").casefold()
        or search in r.get("username", "").casefold()
    ]


def _render_records(records: list[dict], user: dict, key_prefix: str):
    for idx, rec in enumerate(records):
        with st.container(border=True):
            title_col, status_col = st.columns([4, 1])
            title_col.subheader(rec["item_name"])
            status_col.markdown(status_badge(rec["borrowing_status"]), unsafe_allow_html=True)
            st.caption(
                f"Transaction #{rec['transaction_id']} · {rec['quantity']} unit(s)"
            )

            borrower_col, borrowed_col, due_col = st.columns(3)
            borrower_col.write("**Borrower**")
            borrower_col.write(rec["full_name"])
            borrower_col.caption(f"{rec['borrower_role']} · {rec['username']}")
            borrowed_col.write("**Date borrowed**")
            borrowed_col.write(rec["date_borrowed"])
            due_col.write("**Expected return**")
            due_col.write(rec["expected_return_date"])

            # Show days info
            try:
                days_left = (date.fromisoformat(rec["expected_return_date"]) - date.today()).days
                if days_left < 0:
                    st.error(f"Overdue by {abs(days_left)} day(s)")
                elif days_left == 0:
                    st.warning("Due today")
                elif days_left <= 3:
                    st.warning(f"Due in {days_left} day(s)")
            except ValueError:
                pass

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

            # ── Return section ────────────────────────────────────────
            st.markdown("**Process Return**")
            col_date, col_condition, col_btn = st.columns([2, 1, 1])
            with col_date:
                ret_date = st.date_input(
                    "Date Returned",
                    value=date.today(),
                    key=f"ret_date_{key_prefix}_{rec['transaction_id']}_{idx}",
                )
            with col_condition:
                return_condition = st.selectbox(
                    "Return Condition",
                    ["Good", "Damaged", "Missing"],
                    key=f"ret_condition_{key_prefix}_{rec['transaction_id']}_{idx}",
                    help="Good: stock restored. Damaged/Missing: stock not restored.",
                )
            with col_btn:
                st.write("")
                st.write("")
                if st.button(
                    "Mark Returned",
                    key=f"btn_ret_{key_prefix}_{rec['transaction_id']}_{idx}",
                    type="primary",
                ):
                    ok, msg = return_item(
                        user,
                        rec["transaction_id"],
                        ret_date.isoformat(),
                        return_condition=return_condition,
                    )
                    st.session_state["active_borrows_feedback"] = (
                        "success" if ok else "error",
                        msg,
                    )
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
                        st.session_state["active_borrows_feedback"] = (
                            "success" if ok else "error",
                            msg,
                        )
                        st.rerun()


render()
