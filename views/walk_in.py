"""Staff-assisted walk-in rental requests."""

from datetime import date

import streamlit as st

from backend.borrowing import create_staff_assisted_request, get_eligible_borrowers
from backend.items import get_available_items
from backend.pricing import calculate_rental_total, format_price
from views.utils import check_auth, page_header


user = check_auth(["Admin", "Staff"])
page_header(
    "Walk-in Rentals",
    "Record in-person rental requests, approve them in Rental Requests, and record returns in Active Rentals.",
)

borrowers = get_eligible_borrowers(user)
items = get_available_items()

if not borrowers:
    st.info("There are no approved student or teacher accounts to select.")
elif not items:
    st.info("No items are currently available for rent.")
else:
    borrower_labels = [
        f"{borrower['full_name']} ({borrower['role']}) · {borrower['username']}"
        for borrower in borrowers
    ]
    borrower_by_label = dict(zip(borrower_labels, borrowers))
    item_labels = [
        f"{item['item_name']} · {item['available_quantity']} available · "
        f"{format_price(item.get('rental_price_per_day', 0))}/day"
        for item in items
    ]
    item_by_label = dict(zip(item_labels, items))

    borrower_label = st.selectbox("Borrower", borrower_labels)
    item_label = st.selectbox("Item", item_labels)
    selected_item = item_by_label[item_label]
    st.write(
        f"**Daily rate:** {format_price(selected_item.get('rental_price_per_day', 0))} per item"
    )
    quantity = st.number_input(
        "Quantity",
        min_value=1,
        max_value=selected_item["available_quantity"],
        value=1,
        step=1,
    )
    rental_start_date = st.date_input(
        "Rental Start Date",
        min_value=date.today(),
        value=date.today(),
    )
    return_date = st.date_input(
        "Expected Return Date",
        min_value=rental_start_date,
        value=rental_start_date,
    )
    estimated_total = calculate_rental_total(
        selected_item.get("rental_price_per_day", 0),
        int(quantity),
        rental_start_date.isoformat(),
        return_date.isoformat(),
    )
    st.info(f"Estimated rental total: {format_price(estimated_total)}")

    with st.form("walk_in_request_form", clear_on_submit=True):
        purpose = st.text_area("Purpose")
        submitted = st.form_submit_button(
            "Record Rental Request", type="primary", use_container_width=True
        )

    if submitted:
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
            st.success(
                f"{message} Estimated rental total: {format_price(estimated_total)}. "
                "The quantity is reserved while the request awaits approval."
            )
        else:
            st.error(message)
