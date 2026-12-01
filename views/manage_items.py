"""
views/manage_items.py
---------------------
Admin and Staff page for managing school inventory.
Provides organized stock monitoring, search/filters, and item CRUD.
"""

import streamlit as st
import pandas as pd
from views.utils import check_auth, page_header
from backend.items import get_all_items, get_item_by_id, add_item, update_item, delete_item
from backend.categories import get_categories, add_category, delete_category

user = check_auth(["Admin", "Staff"])
page_header(
    "Manage Items",
    "Maintain the school borrowing catalog, monitor stock levels, and organize categories.",
)

if "manage_items_feedback" in st.session_state:
    fb_type, fb_msg = st.session_state.pop("manage_items_feedback")
    if fb_type == "success":
        st.success(fb_msg)
    else:
        st.error(fb_msg)

CATEGORIES = get_categories()

tab_inventory, tab_add, tab_edit, tab_delete, tab_categories = st.tabs(
    ["Inventory", "Add Item", "Edit Item", "Delete Item", "Categories"]
)

# ── Tab 1: Inventory ──────────────────────────────────────────────────
with tab_inventory:
    st.caption("Monitor all school items, total stock, and units currently available for borrowing.")
    items = get_all_items()

    if not items:
        st.info("No items in inventory.")
    else:
        total_items = len(items)
        total_units = sum(i["total_quantity"] for i in items)
        avail_units = sum(i["available_quantity"] for i in items)
        out_or_reserved = total_units - avail_units

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Item Types", total_items)
        m2.metric("Total Units", total_units)
        m3.metric("Available Now", avail_units)
        m4.metric("Borrowed / Reserved", out_or_reserved)

        st.divider()

        col_search, col_cat, col_stock = st.columns([2, 1, 1])
        with col_search:
            inv_search = st.text_input(
                "Search inventory",
                placeholder="Search by item name, ID, or description...",
                key="inv_search",
            ).strip().lower()
        with col_cat:
            inv_cats = ["All Categories"] + sorted({i["category"] for i in items})
            inv_cat = st.selectbox("Category", inv_cats, key="inv_cat")
        with col_stock:
            inv_stock = st.selectbox(
                "Stock Status",
                ["All", "In Stock", "Low Stock (1-2)", "Out of Stock"],
                key="inv_stock",
            )

        filtered = items
        if inv_search:
            filtered = [
                i for i in filtered
                if inv_search in i["item_name"].lower()
                or inv_search in (i.get("description") or "").lower()
                or inv_search == str(i["item_id"])
            ]
        if inv_cat != "All Categories":
            filtered = [i for i in filtered if i["category"] == inv_cat]
        if inv_stock == "In Stock":
            filtered = [i for i in filtered if i["available_quantity"] > 2]
        elif inv_stock == "Low Stock (1-2)":
            filtered = [i for i in filtered if 0 < i["available_quantity"] <= 2]
        elif inv_stock == "Out of Stock":
            filtered = [i for i in filtered if i["available_quantity"] == 0]

        st.caption(f"Showing {len(filtered)} of {total_items} item(s)")

        if not filtered:
            st.info("No items match your filter criteria.")
        else:
            df = pd.DataFrame(filtered)
            df["Status"] = df["available_quantity"].apply(
                lambda q: "Out of Stock" if q == 0 else ("Low Stock" if q <= 2 else "Available")
            )
            df = df.rename(columns={
                "item_id":            "ID",
                "item_name":          "Item Name",
                "category":           "Category",
                "description":        "Description",
                "total_quantity":     "Total Qty",
                "available_quantity": "Available Qty",
                "created_at":         "Date Added",
            })
            st.dataframe(
                df[["ID", "Item Name", "Category", "Status",
                    "Available Qty", "Total Qty", "Description", "Date Added"]],
                use_container_width=True,
                hide_index=True,
            )

# ── Tab 2: Add Item ───────────────────────────────────────────────────
with tab_add:
    st.caption("Add an item and set its available quantity.")
    with st.form("add_item_form", clear_on_submit=True):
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
        submitted = st.form_submit_button("Add Borrowing Item", type="primary")

        if submitted:
            ok, msg = add_item(
                user, item_name, category, description, int(total_quantity),
                0,
                uploaded_image.getvalue() if uploaded_image else None,
            )
            st.session_state["manage_items_feedback"] = (
                "success" if ok else "error",
                msg,
            )
            st.rerun()

# ── Tab 3: Edit Item ──────────────────────────────────────────────────
with tab_edit:
    st.caption("Select an item to update its details or stock quantity.")
    all_items_for_edit = get_all_items()
    if not all_items_for_edit:
        st.info("No items available to edit.")
    else:
        edit_labels = [
            f"#{it['item_id']} — {it['item_name']} ({it['available_quantity']}/{it['total_quantity']} avail)"
            for it in all_items_for_edit
        ]
        edit_map = dict(zip(edit_labels, all_items_for_edit))
        selected_edit_label = st.selectbox("Select Item to Edit", edit_labels, key="edit_item_select")
        item_data = edit_map[selected_edit_label]
        edit_id = item_data["item_id"]

        try:
            cat_index = CATEGORIES.index(item_data["category"])
        except ValueError:
            cat_index = len(CATEGORIES) - 1

        with st.form("edit_item_form"):
            new_name = st.text_input("Item Name", value=item_data["item_name"])
            new_category = st.selectbox("Category", options=CATEGORIES, index=cat_index)
            new_description = st.text_area("Description", value=item_data.get("description") or "")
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
            submitted = st.form_submit_button("Update Borrowing Item", type="primary")

            if submitted:
                ok, msg = update_item(
                    user,
                    int(edit_id),
                    new_name,
                    new_category,
                    new_description,
                    int(new_total_qty),
                    0,
                    new_image.getvalue() if new_image else None,
                )
                st.session_state["manage_items_feedback"] = (
                    "success" if ok else "error",
                    msg,
                )
                st.rerun()

# ── Tab 4: Delete Item ────────────────────────────────────────────────
with tab_delete:
    st.caption("Select an item and confirm before deleting. Items with active borrows or pending requests cannot be removed.")
    all_items_for_del = get_all_items()
    if not all_items_for_del:
        st.info("No items available to delete.")
    else:
        del_labels = [
            f"#{it['item_id']} — {it['item_name']} ({it['available_quantity']}/{it['total_quantity']} avail)"
            for it in all_items_for_del
        ]
        del_map = dict(zip(del_labels, all_items_for_del))
        selected_del_label = st.selectbox("Select Item to Delete", del_labels, key="delete_item_select")
        del_item = del_map[selected_del_label]
        del_id = del_item["item_id"]

        st.markdown(
            f"""
            <div class="glass-card">
                <div style="font-weight: 600; font-size: 0.95rem; color: var(--royal-blue);">{del_item['item_name']}</div>
                <div style="font-size: 0.8rem; color: var(--muted); margin-top: 4px;">
                    Category: {del_item['category']} &nbsp;|&nbsp;
                    Total: {del_item['total_quantity']} &nbsp;|&nbsp;
                    Available: {del_item['available_quantity']}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        confirm = st.checkbox("Confirm permanent deletion of this borrowing item", key="confirm_delete")

        if st.button("Delete Borrowing Item", type="primary", disabled=not confirm, use_container_width=True):
            ok, msg = delete_item(user, int(del_id))
            st.session_state["manage_items_feedback"] = (
                "success" if ok else "error",
                msg,
            )
            st.rerun()

# ── Tab 5: Manage Categories ─────────────────────────────────────────
with tab_categories:
    st.caption("Categories are shared by the item catalog and inventory. Categories in use cannot be deleted.")
    with st.form("add_category_form", clear_on_submit=True):
        new_category_name = st.text_input("New Category", max_chars=80)
        add_category_submitted = st.form_submit_button("Add Category", type="primary")
    if add_category_submitted:
        ok, message = add_category(user, new_category_name)
        st.session_state["manage_items_feedback"] = (
            "success" if ok else "error",
            message,
        )
        st.rerun()

    current_categories = get_categories()
    if current_categories:
        category_to_delete = st.selectbox("Category to delete", current_categories)
        if st.button("Delete Category", key="delete_category_button"):
            ok, message = delete_category(user, category_to_delete)
            st.session_state["manage_items_feedback"] = (
                "success" if ok else "error",
                message,
            )
            st.rerun()
