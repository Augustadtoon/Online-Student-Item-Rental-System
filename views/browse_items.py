"""
views/browse_items.py
---------------------
Item Inventory page for Students and Teachers.
Includes:
  - Search bar
  - Category filter & Availability filter
  - Item cards / clean layout with status badges (Available, Limited Availability, Out of Stock)
  - View Details and Borrow Item actions with a request dialog
"""

import streamlit as st
from datetime import date, timedelta
from views.utils import check_auth, page_header, status_badge
from backend.items import get_all_items, search_items
from backend.borrowing import create_borrowing_request

user = check_auth(["Student", "Teacher", "Admin"])
page_header(
    "Item Catalog",
    "Browse available items and submit a borrowing request.",
)
st.caption(
    "Available counts exclude items reserved for pending requests and active borrows. "
    "Use search and filters to narrow the list."
)

if "browse_feedback" in st.session_state:
    fb_type, fb_msg = st.session_state.pop("browse_feedback")
    if fb_type == "success":
        st.success(fb_msg)
    else:
        st.error(fb_msg)


def get_availability_status(avail: int) -> str:
    if avail == 0:
        return "Out of Stock"
    elif avail <= 2:
        return "Limited Availability"
    return "Available"


@st.dialog("Borrow Item")
def borrow_item_dialog(item: dict):
    st.caption("Choose a quantity and borrowing period. Submitting reserves the quantity while an admin reviews your request.")
    st.markdown(f"### {item['item_name']}")
    st.caption(f"Category: {item['category']} | Available: {item['available_quantity']} of {item['total_quantity']}")

    if item.get("description"):
        st.write(item["description"])

    qty = st.number_input(
        "Quantity to Borrow",
        min_value=1,
        max_value=item["available_quantity"],
        value=1,
        step=1,
        key=f"rent_qty_{item['item_id']}",
    )
    rental_start_date = st.date_input(
        "Borrowing Start Date",
        min_value=date.today(),
        value=date.today(),
        key=f"rent_start_{item['item_id']}",
    )
    ret_date = st.date_input(
        "Expected Return Date",
        min_value=rental_start_date,
        value=rental_start_date + timedelta(days=1) if rental_start_date == date.today() else rental_start_date,
        key=f"rent_return_{item['item_id']}",
    )

    has_question = st.selectbox(
        "Do you have any questions?",
        ["No", "Yes"],
        key=f"borrow_has_question_{item['item_id']}",
    )

    with st.form(f"borrow_form_{item['item_id']}"):
        st.markdown(f"**Borrower:** {user['full_name']} ({user['role']})")
        purpose = st.text_area("Purpose", placeholder="Explain what you will use the borrowed item for.")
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
        submitted = st.form_submit_button("Submit Borrowing Request", type="primary", use_container_width=True)

        if submitted:
            if not purpose.strip():
                st.error("Please specify a purpose for borrowing this item.")
            elif ret_date < rental_start_date:
                st.error("Return date must be on or after the start date.")
            else:
                ok, msg = create_borrowing_request(
                    user, item["item_id"], int(qty), purpose, ret_date.isoformat(),
                    additional_needs, borrower_question,
                    rental_start_date.isoformat(),
                )
                if ok:
                    st.session_state["browse_feedback"] = (
                        "success",
                        f"{msg} You can track this under 'My Borrowing Requests'.",
                    )
                    st.rerun()
                else:
                    st.error(msg)


# ── Availability Overview ─────────────────────────────────────────────
all_items = get_all_items()
avail_count = sum(1 for i in all_items if i["available_quantity"] > 2)
limited_count = sum(1 for i in all_items if 0 < i["available_quantity"] <= 2)
out_count = sum(1 for i in all_items if i["available_quantity"] == 0)

ov1, ov2, ov3, ov4 = st.columns(4)
ov1.metric("Total Item Types", len(all_items))
ov2.metric("Available", avail_count)
ov3.metric("Limited Stock", limited_count)
ov4.metric("Out of Stock", out_count)

# ── Filters & Search ──────────────────────────────────────────────────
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
                        <span style="font-size: 0.72rem; color: var(--muted); font-weight: 600;">ID #{it['item_id']}</span>
                        {status_badge(status_label)}
                    </div>
                    <div style="font-size: 1rem; font-weight: 700; color: var(--royal-blue); margin: 4px 0 2px 0;">
                        {it['item_name']}
                    </div>
                    <div style="font-size: 0.75rem; color: var(--muted); font-weight: 600; text-transform: uppercase;">
                        {it['category']}
                    </div>
                    <div style="font-size: 0.8rem; color: var(--charcoal); margin: 8px 0; min-height: 38px;">
                        {it.get('description') or 'No description provided.'}
                    </div>
                    <div style="font-size: 0.82rem; color: var(--muted); border-top: 1px solid var(--line); padding-top: 8px;">
                        Available: <strong style="color: var(--royal-blue);">{avail}</strong> / {total} Total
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
                    st.write(f"**Description:** {it.get('description') or 'N/A'}")
                    st.write(f"**Date Added:** {it.get('created_at') or 'N/A'}")
            with btn_col2:
                if avail > 0:
                    if user["role"] in ("Student", "Teacher"):
                        if st.button("Borrow", key=f"borrow_btn_{it['item_id']}", type="primary", use_container_width=True):
                            borrow_item_dialog(it)
                    else:
                        st.button("Admin View", key=f"borrow_btn_{it['item_id']}", disabled=True, use_container_width=True)
                else:
                    st.button("Unavailable", key=f"borrow_btn_{it['item_id']}", disabled=True, use_container_width=True)

            st.write("")  # spacing
