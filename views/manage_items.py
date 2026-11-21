"""
views/manage_items.py
---------------------
Admin-only page for managing school inventory.
Minimalist layout without symbols.
"""

import streamlit as st
import pandas as pd
from views.utils import check_auth, page_header
from backend.items import get_all_items, get_item_by_id, add_item, update_item, delete_item
from backend.pricing import CURRENCY_LABEL, format_price
from backend.categories import get_categories, add_category, delete_category

user = check_auth(["Admin", "Staff"])
page_header(
    "Manage Items",
    "Maintain the rental catalog, daily rates, and stock quantities.",
)

CATEGORIES = get_categories()

tab_add, tab_inventory, tab_edit, tab_delete, tab_categories = st.tabs(
    ["Add Item", "Inventory", "Edit Item", "Delete Item", "Categories"]
)

# ── Tab 1: Add Item ───────────────────────────────────────────────────
with tab_add:
    st.caption("Add a rental item and set its rate per unit per day.")
    with st.form("add_item_form"):
        item_name = st.text_input("Item Name")
        category = st.selectbox("Category", options=CATEGORIES)
        description = st.text_area("Description", placeholder="Item specifications or description")
        uploaded_image = st.file_uploader(
            "Item Image (Optional)",
            type=["png", "jpg", "jpeg", "webp"],
            max_upload_size=3,
            help="The image is stored in the local database and works without internet.",
        )
        total_quantity = st.number_input("Total Quantity", min_value=0, step=1, value=1)
        rental_price_per_day = st.number_input(
            f"Daily Rental Price ({CURRENCY_LABEL} per item)",
            min_value=0.01,
            step=0.01,
            value=100.0,
            format="%.2f",
        )

        submitted = st.form_submit_button("Add Rental Item", type="primary")

        if submitted:
            ok, msg = add_item(
                user, item_name, category, description, int(total_quantity),
                float(rental_price_per_day),
                uploaded_image.getvalue() if uploaded_image else None,
            )
            if ok:
                st.success(msg)
            else:
                st.error(msg)
            st.rerun()

# ── Tab 2: Inventory ──────────────────────────────────────────────────
with tab_inventory:
    st.caption("Review rental rates, stock levels, and currently available units.")
    items = get_all_items()

    if not items:
        st.info("No items in inventory.")
    else:
        df = pd.DataFrame(items)
        df = df.rename(columns={
            "item_id":            "ID",
            "item_name":          "Item Name",
            "category":           "Category",
            "description":        "Description",
            "total_quantity":     "Total Quantity",
            "available_quantity": "Available Quantity",
            "rental_price_per_day": "Daily Rate",
            "image_data":          "Image",
            "created_at":         "Date Added",
        })
        st.dataframe(
            df[["ID", "Item Name", "Category", "Description",
                "Total Quantity", "Available Quantity", "Daily Rate", "Date Added"]].assign(
                    **{"Daily Rate": df["Daily Rate"].map(format_price)}
                ),
            use_container_width=True,
            hide_index=True,
        )

        total_items = len(items)
        total_units = sum(i["total_quantity"] for i in items)
        col1, col2 = st.columns(2)
        col1.metric("Total Items", total_items)
        col2.metric("Total Units", total_units)

# ── Tab 3: Edit Item ──────────────────────────────────────────────────
with tab_edit:
    st.caption("Enter an item ID to update its details, daily rental rate, or stock.")
    edit_id = st.number_input("Item ID to edit", min_value=1, step=1, key="edit_item_id")
    item_data = get_item_by_id(int(edit_id))

    if item_data is None:
        st.caption("Enter a valid Item ID to load its details.")
    else:
        st.caption(f"Editing: {item_data['item_name']} (ID {item_data['item_id']})")

        try:
            cat_index = CATEGORIES.index(item_data["category"])
        except ValueError:
            cat_index = len(CATEGORIES) - 1

        with st.form("edit_item_form"):
            new_name = st.text_input("Item Name", value=item_data["item_name"])
            new_category = st.selectbox("Category", options=CATEGORIES, index=cat_index)
            new_description = st.text_area("Description", value=item_data.get("description", ""))
            if item_data.get("image_data"):
                st.image(item_data["image_data"], width=180)
            new_image = st.file_uploader(
                "Replace Item Image (Optional)",
                type=["png", "jpg", "jpeg", "webp"],
                max_upload_size=3,
                key=f"edit_item_image_{edit_id}",
            )
            new_total_qty = st.number_input(
                "Total Quantity",
                min_value=0,
                step=1,
                value=item_data["total_quantity"],
            )
            new_rental_price_per_day = st.number_input(
                f"Daily Rental Price ({CURRENCY_LABEL} per item)",
                min_value=0.01,
                step=0.01,
                value=max(float(item_data.get("rental_price_per_day", 0)), 0.01),
                format="%.2f",
            )

            submitted = st.form_submit_button("Update Rental Item", type="primary")

            if submitted:
                ok, msg = update_item(
                    user,
                    int(edit_id),
                    new_name,
                    new_category,
                    new_description,
                    int(new_total_qty),
                    float(new_rental_price_per_day),
                    new_image.getvalue() if new_image else None,
                )
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)
                st.rerun()

# ── Tab 5: Manage Categories ─────────────────────────────────────────
with tab_categories:
    st.caption("Categories are shared by the item catalog and inventory. Categories in use cannot be deleted.")
    with st.form("add_category_form", clear_on_submit=True):
        new_category_name = st.text_input("New Category", max_chars=80)
        add_category_submitted = st.form_submit_button("Add Category", type="primary")
    if add_category_submitted:
        ok, message = add_category(user, new_category_name)
        if ok:
            st.success(message)
            st.rerun()
        else:
            st.error(message)

    current_categories = get_categories()
    if current_categories:
        category_to_delete = st.selectbox("Category to delete", current_categories)
        if st.button("Delete Category", key="delete_category_button"):
            ok, message = delete_category(user, category_to_delete)
            if ok:
                st.success(message)
                st.rerun()
            else:
                st.error(message)

# ── Tab 4: Delete Item ────────────────────────────────────────────────
with tab_delete:
    st.caption("Select an item by ID and confirm before deleting. Items with active rentals cannot be removed.")
    del_id = st.number_input("Item ID to delete", min_value=1, step=1, key="delete_item_id")
    del_item = get_item_by_id(int(del_id))

    if del_item is None:
        st.caption("Enter a valid Item ID to select for deletion.")
    else:
        st.markdown(
            f"""
            <div class="glass-card">
                <div style="font-weight: 600; font-size: 0.95rem; color: #36523f;">{del_item['item_name']}</div>
                <div style="font-size: 0.8rem; color: #66766b; margin-top: 4px;">
                    Category: {del_item['category']} &nbsp;|&nbsp;
                    Total: {del_item['total_quantity']} &nbsp;|&nbsp;
                    Available: {del_item['available_quantity']} &nbsp;|&nbsp;
                    Daily rate: {format_price(del_item.get('rental_price_per_day', 0))}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        confirm = st.checkbox("Confirm permanent deletion of this rental item", key="confirm_delete")

        if st.button("Delete Rental Item", type="primary", disabled=not confirm, use_container_width=True):
            ok, msg = delete_item(user, int(del_id))
            if ok:
                st.success(msg)
            else:
                st.error(msg)
            st.rerun()
