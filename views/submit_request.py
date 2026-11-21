"""
views/submit_request.py
-----------------------
Rental request submission page for Teachers and Students.
Minimalist layout without symbols.
"""

import streamlit as st
from datetime import date
from views.utils import check_auth, page_header
from backend.items import get_available_items
from backend.borrowing import create_borrowing_request
from backend.pricing import calculate_rental_total, format_price


def render():
    user = check_auth(["Teacher", "Student"])
    page_header(
        "Request a Rental",
        "Send a rental request to the administrator for review.",
    )
    st.caption(
        "Rates are charged per item per day. Available quantities exclude existing reservations; "
        "a rejected or canceled request releases the reserved quantity."
    )

    items = get_available_items()

    if not items:
        st.info("No items are currently available for rent.")
        return

    item_labels = [
        f"{it['item_name']} (Available: {it['available_quantity']})"
        for it in items
    ]
    label_to_item = {label: it for label, it in zip(item_labels, items)}

    # Default to preselected item if set from browse page
    default_idx = 0
    preselected_id = st.session_state.get("selected_item_id")
    if preselected_id:
        for idx, it in enumerate(items):
            if it["item_id"] == preselected_id:
                default_idx = idx
                break

    _left, center, _right = st.columns([1, 2, 1])

    with center:
        st.markdown('<div class="glass-card">', unsafe_allow_html=True)

        st.subheader("Request Details")
        st.caption("Choose the item and rental period, provide a purpose, and review the estimated total.")

        has_question = st.selectbox(
            "Do you have any questions?",
            ["No", "Yes"],
            key="submit_request_has_question",
        )

        selected_label = st.selectbox("Item", item_labels, index=default_idx)
        selected_item = label_to_item[selected_label]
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

        with st.form("borrow_request_form", clear_on_submit=True):
            purpose = st.text_area(
                "Purpose",
                placeholder="Explain what you will use the rental item for...",
            )

            additional_needs = st.text_area(
                "What additional items or support do you need? (Optional)",
                placeholder="Share any other resources or support you need...",
            )
            borrower_question = ""
            if has_question == "Yes":
                borrower_question = st.text_area(
                    "Your question",
                    placeholder="Type your question for the administrator...",
                )

            submitted = st.form_submit_button("Submit Rental Request", type="primary", use_container_width=True)

        if submitted:
            if not purpose.strip():
                st.error("Please provide a purpose for renting.")
            else:
                return_date_str = return_date.isoformat()
                ok, msg = create_borrowing_request(
                    user,
                    selected_item["item_id"],
                    int(quantity),
                    purpose,
                    return_date_str,
                    additional_needs,
                    borrower_question,
                    rental_start_date.isoformat(),
                )
                if ok:
                    st.success(
                        f"{msg} Estimated rental total: {format_price(estimated_total)}. "
                        "The quantity is reserved while awaiting approval."
                    )
                    if "selected_item_id" in st.session_state:
                        del st.session_state["selected_item_id"]
                else:
                    st.error(msg)

        st.markdown('</div>', unsafe_allow_html=True)


render()
