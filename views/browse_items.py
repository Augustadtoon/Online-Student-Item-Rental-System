"""
views/browse_items.py
---------------------
Item Inventory page for Students and Teachers.
Includes:
  - Search bar
  - Category filter & Availability filter
  - Item cards / clean layout with status badges (Available, Limited Availability, Out of Stock)
  - View Details and Rent Item actions with a request dialog
"""

import streamlit as st
from datetime import date
from views.utils import check_auth, page_header, status_badge
from backend.items import get_all_items, search_items
from backend.borrowing import create_borrowing_request
from backend.pricing import calculate_rental_total, format_price

user = check_auth(["Student", "Teacher", "Admin"])
page_header(
    "Rental Catalog",
    "Browse available items, compare daily rates, and submit a rental request.",
)
st.caption(
    "Available counts exclude items reserved for pending requests and active rentals. "
    "Use search and filters to narrow the list."
)


def get_availability_status(avail: int) -> str:
    if avail == 0:
        return "Out of Stock"
    elif avail <= 2:
        return "Limited Availability"
    return "Available"


@st.dialog("Rent Equipment")
def borrow_item_dialog(item: dict):
    st.caption("Choose a quantity and rental period. The daily rate is per item; submitting reserves the quantity while admin reviews your request.")
    st.markdown(f"### {item['item_name']}")
    st.caption(f"Category: {item['category']} | Available: {item['available_quantity']} of {item['total_quantity']}")
    st.write(f"**Daily rate:** {format_price(item.get('rental_price_per_day', 0))} per item")

    if item.get("description"):
        st.write(item["description"])

    has_question = st.selectbox(
        "Do you have any questions?",
        ["No", "Yes"],
        key=f"borrow_has_question_{item['item_id']}",
    )

    qty = st.number_input(
        "Quantity to Rent",
        min_value=1,
        max_value=item["available_quantity"],
        value=1,
        step=1,
        key=f"rent_qty_{item['item_id']}",
    )
    rental_start_date = st.date_input(
        "Rental Start Date",
        min_value=date.today(),
        value=date.today(),
        key=f"rent_start_{item['item_id']}",
    )
    ret_date = st.date_input(
        "Expected Return Date",
        min_value=rental_start_date,
        value=rental_start_date,
        key=f"rent_return_{item['item_id']}",
    )
    estimated_total = calculate_rental_total(
        item.get("rental_price_per_day", 0),
        int(qty),
        rental_start_date.isoformat(),
        ret_date.isoformat(),
    )
    st.info(f"Estimated rental total: {format_price(estimated_total)}")

    with st.form(f"borrow_form_{item['item_id']}"):
        st.markdown(f"**Borrower:** {user['full_name']} ({user['role']})")
        purpose = st.text_area("Purpose", placeholder="Explain what you will use the rental item for.")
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
                st.error("Please specify a purpose for renting this item.")
            else:
                ok, msg = create_borrowing_request(
                    user, item["item_id"], int(qty), purpose, ret_date.isoformat(),
                    additional_needs, borrower_question,
                    rental_start_date.isoformat(),
                )
                if ok:
                    st.success(
                        f"{msg} Estimated rental total: {format_price(estimated_total)}. "
                        "You can track this under 'My Requests'."
                    )
                    st.rerun()
                else:
                    st.error(msg)


# ── Filters & Search ──────────────────────────────────────────────────
all_items = get_all_items()
categories = sorted(list({i["category"] for i in all_items}))

col_search, col_cat, col_avail = st.columns([2, 1, 1])

with col_search:
    search_q = st.text_input("Search inventory", placeholder="Search by name, description, or keyword...")

with col_cat:
    selected_cat = st.selectbox("Category Filter", ["All Categories"] + categories)

with col_avail:
    selected_avail = st.selectbox("Availability", ["All", "Available", "Limited Availability", "Out of Stock"])

# Apply Filters
filtered = all_items
if search_q.strip():
    pattern = search_q.strip().lower()
    filtered = [
        i for i in filtered
        if pattern in i["item_name"].lower()
        or pattern in i["category"].lower()
        or pattern in (i.get("description") or "").lower()
    ]

if selected_cat != "All Categories":
    filtered = [i for i in filtered if i["category"] == selected_cat]

if selected_avail != "All":
    filtered = [i for i in filtered if get_availability_status(i["available_quantity"]) == selected_avail]

st.caption(f"Showing **{len(filtered)}** item(s)")

if not filtered:
    st.info("No items match your filter criteria.")
else:
    cols = st.columns(3)
    for idx, it in enumerate(filtered):
        col = cols[idx % 3]
        avail = it["available_quantity"]
        total = it["total_quantity"]
        status_label = get_availability_status(avail)

        with col:
            if it.get("image_data"):
                st.image(it["image_data"], use_container_width=True)
            st.markdown(
                f"""
                <div class="clean-card" style="margin-bottom: 8px;">
                    <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                        <span style="font-size: 0.72rem; color: #64748B; font-weight: 600;">ID #{it['item_id']}</span>
                        {status_badge(status_label)}
                    </div>
                    <div style="font-size: 1rem; font-weight: 700; color: #26352b; margin: 4px 0 2px 0;">
                        {it['item_name']}
                    </div>
                    <div style="font-size: 0.75rem; color: #475569; font-weight: 600; text-transform: uppercase;">
                        {it['category']}
                    </div>
                    <div style="font-size: 0.9rem; color: #334155; font-weight: 600; margin-top: 6px;">
                        {format_price(it.get('rental_price_per_day', 0))} per item / day
                    </div>
                    <div style="font-size: 0.8rem; color: #435449; margin: 8px 0; min-height: 38px;">
                        {it.get('description') or 'No description provided.'}
                    </div>
                    <div style="font-size: 0.82rem; color: #66766b; border-top: 1px solid #e8eee4; padding-top: 8px;">
                        Available: <strong style="color: #26352b;">{avail}</strong> / {total} Total
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            btn_col1, btn_col2 = st.columns(2)
            with btn_col1:
                with st.popover("Details", use_container_width=True):
                    st.write(f"**Item ID:** #{it['item_id']}")
                    st.write(f"**Item Name:** {it['item_name']}")
                    st.write(f"**Category:** {it['category']}")
                    st.write(f"**Total Stock:** {it['total_quantity']}")
                    st.write(f"**Available Units:** {it['available_quantity']}")
                    st.write(f"**Daily Rental Rate:** {format_price(it.get('rental_price_per_day', 0))} per item")
                    st.write(f"**Description:** {it.get('description') or 'N/A'}")
                    st.write(f"**Date Added:** {it.get('created_at') or 'N/A'}")
            with btn_col2:
                if avail > 0:
                    if st.button("Rent", key=f"borrow_btn_{it['item_id']}", type="primary", use_container_width=True):
                        borrow_item_dialog(it)
                else:
                    st.button("Unavailable", key=f"borrow_btn_{it['item_id']}", disabled=True, use_container_width=True)

            st.write("")  # spacing
