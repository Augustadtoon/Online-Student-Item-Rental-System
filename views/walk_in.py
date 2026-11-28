"""Staff-assisted walk-in borrowing requests."""

from datetime import date, timedelta

import streamlit as st

from backend.borrowing import create_staff_assisted_request, get_eligible_borrowers
from backend.items import get_available_items
from views.utils import check_auth, page_header


user = check_auth(["Admin", "Staff"])
page_header(
    "Walk-in Borrowings",
    "Record in-person borrowing requests for students and teachers.",
)

borrowers = get_eligible_borrowers(user)
items = get_available_items()

if not borrowers:
    st.info("There are no approved student or teacher accounts to select.")
elif not items:
    st.info("No items are currently available to borrow.")
else:
    # ── Search for borrowers ──────────────────────────────────────────
    borrower_search = st.text_input(
        "Search borrower",
        placeholder="Type a name, username, or role to filter...",
    ).strip().lower()

    if borrower_search:
        borrowers = [
            b for b in borrowers
            if borrower_search in b["full_name"].lower()
            or borrower_search in b["username"].lower()
            or borrower_search in b["role"].lower()
        ]
        if not borrowers:
            st.warning("No borrowers match your search.")
            st.stop()

    borrower_labels = [
        f"{borrower['full_name']} ({borrower['role']}) · {borrower['username']}"
        for borrower in borrowers
    ]
    borrower_by_label = dict(zip(borrower_labels, borrowers))
    item_labels = [
        f"{item['item_name']} · {item['available_quantity']} available"
        for item in items
    ]
    item_by_label = dict(zip(item_labels, items))

    borrower_label = st.selectbox("Borrower", borrower_labels)
    item_label = st.selectbox("Item", item_labels)
    selected_item = item_by_label[item_label]

    # Show item details
    if selected_item.get("description"):
        st.caption(f"Description: {selected_item['description']}")

    quantity = st.number_input(
        "Quantity",
        min_value=1,
        max_value=selected_item["available_quantity"],
        value=1,
        step=1,
    )
    rental_start_date = st.date_input(
        "Borrowing Start Date",
        min_value=date.today(),
        value=date.today(),
    )
    return_date = st.date_input(
        "Expected Return Date",
        min_value=rental_start_date,
        value=rental_start_date + timedelta(days=1) if rental_start_date == date.today() else rental_start_date,
    )

    with st.form("walk_in_request_form", clear_on_submit=True):
        purpose = st.text_area("Purpose", placeholder="Explain the purpose of borrowing...")
        submitted = st.form_submit_button(
            "Record Borrowing Request", type="primary", use_container_width=True
        )

    if submitted:
        if not purpose.strip():
            st.error("Please provide a purpose for borrowing.")
        elif return_date < rental_start_date:
            st.error("Return date must be on or after the start date.")
        else:
            selected_borrower = borrower_by_label[borrower_label]
            ok, message = create_staff_assisted_request(
                user,
                selected_borrower["user_id"],
                selected_item["item_id"],
                int(quantity),
                purpose,
                return_date.isoformat(),
                rental_start_date.isoformat(),
            )
            if ok:
                st.success(f"{message} The quantity is reserved while the request awaits approval.")
            else:
                st.error(message)
