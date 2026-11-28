"""
views/dashboard.py
------------------
Admin-only dashboard page.
Displays system overview metrics and overdue listings with a minimalist aesthetic.
"""

import streamlit as st
import pandas as pd
from views.utils import check_auth, page_header
from backend.reports import get_admin_dashboard_data, get_recent_transactions


def dashboard_page():
    user = check_auth(["Admin", "Staff"])
    page_header(
        "Dashboard",
        "A quick overview of borrowing inventory, pending requests, and items due back.",
    )

    metrics, inventory, overdue_items = get_admin_dashboard_data(user)

    first_row = st.columns(4)
    second_row = st.columns(3)

    for column, label, key in zip(
        first_row,
        ("Registered Students", "Borrowing Item Types", "Available Units", "Active Borrows"),
        ("registered_students", "item_types", "available_units", "active_rentals"),
    ):
        column.metric(label=label, value=metrics[key])
    st.caption(
        "Available units exclude both pending-request reservations and checked-out items. "
        "Reserved units are awaiting admin review."
    )

    for column, label, key in zip(
        second_row,
        ("Pending Requests", "Units Reserved", "Overdue Records"),
        ("pending_requests", "reserved_units", "overdue_records"),
    ):
        column.metric(label=label, value=metrics[key])

    st.divider()

    st.subheader("Inventory Overview")
    st.caption(
        "Compare each item's total quantity with available units, pending reservations, "
        "and units currently checked out."
    )
    if inventory:
        inventory_df = pd.DataFrame(inventory).rename(columns={
            "item_name": "Item",
            "category": "Category",
            "total_quantity": "Total Units",
            "available_quantity": "Available",
            "reserved_quantity": "Reserved for Pending Requests",
            "borrowed_quantity": "Checked Out",
        })
        st.dataframe(
            inventory_df[[
                "Item", "Category", "Total Units", "Available",
                "Reserved for Pending Requests", "Checked Out",
            ]],
            use_container_width=True,
            hide_index=True,
        )
        st.bar_chart(
            inventory_df.set_index("Item")[["Total Units", "Available"]]
        )
    else:
        st.info("No items have been added to the inventory.")

    st.divider()

    st.subheader("Recent Borrowing Transactions")
    recent = get_recent_transactions(user)
    if recent:
        recent_df = pd.DataFrame(recent).rename(columns={
            "transaction_id": "Transaction ID",
            "date_borrowed": "Date",
            "borrowing_status": "Status",
            "quantity": "Quantity",
            "full_name": "Student",
            "item_name": "Item",
        })
        st.dataframe(recent_df, use_container_width=True, hide_index=True)
    else:
        st.info("No borrowing transactions have been recorded.")

    st.divider()

    # ── Overdue list ──────────────────────────────────────────────────
    st.subheader("Overdue Items")
    st.caption("These active loans have passed their expected return date.")

    if not overdue_items:
        st.info("No items are currently overdue.")
    else:
        overdue_df = pd.DataFrame(overdue_items)
        display_df = overdue_df.rename(columns={
            "full_name":            "Borrower",
            "item_name":            "Item",
            "quantity":             "Quantity",
            "date_borrowed":        "Date Borrowed",
            "expected_return_date": "Expected Return",
        })[["Borrower", "Item", "Quantity", "Date Borrowed", "Expected Return"]]

        st.dataframe(display_df, use_container_width=True, hide_index=True)

    st.divider()

    # ── Quick links ───────────────────────────────────────────────────
    st.subheader("Navigation")
    st.caption("Use the sidebar to open inventory, review requests, or manage active loans and reports.")

    qa1, qa2, qa3 = st.columns(3)
    with qa1:
        st.caption("Manage Items")
        st.write("Add new inventory items or update current stock levels.")
    with qa2:
        st.caption("Borrowing Requests")
        st.write("Review, approve, or reject pending borrowing requests.")
    with qa3:
        st.caption("Reports & Export")
        st.write("View rental history and download CSV records.")


dashboard_page()
