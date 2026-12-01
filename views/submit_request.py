"""
views/submit_request.py
-----------------------
Borrowing Item Request Details page for Teachers and Students.
Dynamic multi-item checklist connected directly to the inventory database.
"""

from datetime import date, time, timedelta

import streamlit as st

from backend.auth import validate_email, validate_phone_number
from backend.borrowing import create_multi_item_borrowing_request
from backend.items import get_all_items
from views.utils import check_auth, page_header, status_badge


def _item_status(available_qty: int) -> str:
    if available_qty <= 0:
        return "Out of Stock"
    if available_qty <= 2:
        return "Limited Availability"
    return "Available"


def _render_event_header(user: dict):
    """Render the event host and event information sections first."""
    with st.container(border=True):
        st.subheader("EVENT SET-UP & ITEM BORROWING REQUEST")
        st.caption("Please complete all required fields (*) to process your request.")

        st.markdown("#### EVENT HOST")
        host_date_col, division_col, office_col = st.columns([1, 1, 1.6])
        with host_date_col:
            date_filled = st.date_input("Date Filled *", value=date.today(), key="event_date_filled")
        with division_col:
            division = st.text_input(
                "Division *",
                placeholder="Enter division",
                key="event_division",
            )
        with office_col:
            office_unit = st.text_input(
                "Office / College / Unit *",
                placeholder="Enter requesting unit",
                key="event_office_unit",
            )

        st.divider()
        st.markdown("#### EVENT INFORMATION")
        event_title = st.text_input(
            "Event Title *",
            placeholder="e.g., Student Leadership Seminar",
            key="multi_req_event_title",
        )
        event_date_col, attendees_col = st.columns([2, 1])
        with event_date_col:
            event_date = st.date_input(
                "Event Date *", min_value=date.today(), value=date.today(), key="multi_req_event_date"
            )
        with attendees_col:
            expected_attendees = st.number_input(
                "Expected Attendees *", min_value=1, value=100, step=1, key="multi_req_expected_attendees"
            )
        event_time_col1, event_time_col2 = st.columns(2)
        with event_time_col1:
            event_time_from = st.time_input("From *", value=time(9, 0), key="multi_req_event_time_from")
        with event_time_col2:
            event_time_to = st.time_input("To *", value=time(17, 0), key="multi_req_event_time_to")
        event_venue = st.text_input("Venue *", placeholder="Enter the event venue", key="multi_req_event_venue")
        requested_by = st.text_input(
            "Requested By *", value=user.get("full_name", ""), key="event_requested_by"
        )
        requester_email_col, contact_col = st.columns(2)
        with requester_email_col:
            requester_email = st.text_input(
                "Gmail / Email Account *",
                value=user.get("email", ""),
                key="event_requester_email",
                help="Used for request and return notifications when Gmail delivery is configured.",
            )
        with contact_col:
            contact_number = st.text_input(
                "Phone Number *",
                value=user.get("contact_number", ""),
                key="event_contact_number",
                help="Philippine mobile format: 09XX XXX XXXX.",
            )
        event_purpose = st.text_area(
            "Event Set-up Request / Purpose",
            placeholder="Describe the event set-up and how the requested items will be used.",
            key="multi_req_event_purpose",
        )

    return (
        date_filled,
        division,
        office_unit,
        event_title,
        event_date,
        expected_attendees,
        event_time_from,
        event_time_to,
        event_venue,
        requested_by,
        requester_email,
        contact_number,
        event_purpose,
    )


def render():
    user = check_auth(["Teacher", "Student"])
    page_header(
        "Request to Borrow",
        "Check real-time item availability and submit a borrowing request online without visiting the school office.",
    )

    if "submit_request_feedback" in st.session_state:
        fb_type, fb_msg = st.session_state.pop("submit_request_feedback")
        if fb_type == "success":
            st.success(fb_msg)
        else:
            st.error(fb_msg)

    items = get_all_items()
    if not items:
        st.info("No items are currently listed in the inventory database.")
        return

    items_by_id = {it["item_id"]: it for it in items}

    # Initialize and sync the draft list with live DB inventory
    draft_items: list[dict] = st.session_state.setdefault("borrow_request_draft", [])
    synced_draft: list[dict] = []
    for entry in draft_items:
        live = items_by_id.get(entry["item_id"])
        if live and live["available_quantity"] > 0:
            clamped_qty = min(int(entry["quantity"]), live["available_quantity"])
            if clamped_qty > 0:
                synced_draft.append({
                    "item_id": entry["item_id"],
                    "quantity": clamped_qty,
                    "purpose": entry["purpose"],
                    "remarks": entry.get("remarks", ""),
                })
    if synced_draft != draft_items:
        st.session_state["borrow_request_draft"] = synced_draft
        draft_items = synced_draft

    draft_qty_by_id: dict[int, int] = {}
    for entry in draft_items:
        draft_qty_by_id[entry["item_id"]] = draft_qty_by_id.get(entry["item_id"], 0) + entry["quantity"]

    (
        date_filled,
        division,
        office_unit,
        event_title,
        event_date,
        expected_attendees,
        event_time_from,
        event_time_to,
        event_venue,
        requested_by,
        requester_email,
        contact_number,
        event_purpose,
    ) = _render_event_header(user)

    # ── Bordered Section: Borrowing Item Request Details ──────────────
    with st.container(border=True):
        st.markdown("#### BORROWING ITEM DETAILS")

        # Category filter + Item Selection
        categories = ["All Categories"] + sorted({it["category"] for it in items})
        filter_col, select_col = st.columns([1, 2])
        with filter_col:
            selected_category = st.selectbox(
                "Filter by Category",
                categories,
                key="req_category_filter",
            )

        filtered_items = (
            items
            if selected_category == "All Categories"
            else [it for it in items if it["category"] == selected_category]
        )

        if not filtered_items:
            st.info("No items found in this category.")
        else:
            item_labels = [
                f"#{it['item_id']} — {it['item_name']} ({it['category']} · Available: {it['available_quantity']})"
                for it in filtered_items
            ]
            label_to_item = dict(zip(item_labels, filtered_items))

            default_idx = 0
            preselected_id = st.session_state.get("selected_item_id")
            if preselected_id:
                for idx, it in enumerate(filtered_items):
                    if it["item_id"] == preselected_id:
                        default_idx = idx
                        break

            with select_col:
                selected_label = st.selectbox(
                    "Select Item from Inventory",
                    item_labels,
                    index=default_idx,
                    key="req_item_select",
                )

            selected_item = label_to_item[selected_label]
            item_id = selected_item["item_id"]
            total_qty = int(selected_item["total_quantity"])
            available_qty = int(selected_item["available_quantity"])
            in_draft_qty = draft_qty_by_id.get(item_id, 0)
            remaining_qty = max(0, available_qty - in_draft_qty)
            current_status = _item_status(available_qty)

            # 1. Item Selection & 2. Item Availability Display
            info_left, info_right = st.columns([1, 2])
            with info_left:
                if selected_item.get("image_data"):
                    st.image(selected_item["image_data"], use_container_width=True)
                else:
                    st.markdown(
                        """
                        <div class="clean-card" style="text-align:center; padding:28px 12px; color:var(--muted);">
                            <div style="font-size:0.85rem; font-weight:600;">No Item Image</div>
                            <div style="font-size:0.75rem; margin-top:4px;">School Property Inventory</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

            with info_right:
                st.markdown(
                    f"""
                    <div class="clean-card">
                        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
                            <div>
                                <div style="font-size:0.75rem; color:var(--muted); font-weight:600;">ITEM ID #{item_id} · {selected_item['category'].upper()}</div>
                                <div style="font-size:1.05rem; font-weight:700; color:var(--royal-blue); margin-top:2px;">{selected_item['item_name']}</div>
                            </div>
                            {status_badge(current_status)}
                        </div>
                        <div style="font-size:0.83rem; color:var(--charcoal); margin-top:8px;">
                            {selected_item.get('description') or 'No description provided.'}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                av1, av2, av3 = st.columns(3)
                av1.metric("Total Quantity", total_qty)
                av2.metric("Available Quantity", available_qty)
                av3.metric("Remaining to Add", remaining_qty)

            # 3. Borrowing Details & 4. Add Item Control
            if available_qty == 0:
                st.warning(f"'{selected_item['item_name']}' is currently Out of Stock and cannot be added.")
            elif remaining_qty == 0:
                st.info(
                    f"You have already added all {available_qty} available unit(s) of "
                    f"'{selected_item['item_name']}' to your checklist below."
                )
            else:
                st.markdown("**ADD TO REQUEST**")
                d_qty_col, d_remarks_col = st.columns([1, 3])
                with d_qty_col:
                    qty_to_add = st.number_input(
                        "Quantity Requested",
                        min_value=1,
                        max_value=remaining_qty,
                        value=1,
                        step=1,
                        key=f"add_qty_{item_id}_{remaining_qty}",
                    )
                with d_remarks_col:
                    item_remarks = st.text_input(
                        "Item Remarks (Optional)",
                        placeholder="e.g., Need long cord",
                        key="add_item_remarks",
                    )

                st.markdown("**ADD-ONS (OPTIONAL)**")
                st.caption("Choose one or more add-ons from the dropdown.")
                addon_options = [
                    "Power cable",
                    "HDMI cable",
                    "Audio cable",
                    "Mic / microphone",
                    "Mic stand",
                    "Panels Board",
                    "Decoration",
                ]
                selected_addons = []
                selected_addon_names = st.multiselect(
                    "Select add-ons",
                    addon_options,
                    key=f"item_addons_{item_id}",
                    placeholder="Choose add-ons...",
                )
                if selected_addon_names:
                    with st.expander("Set add-on quantities", expanded=True):
                        for addon_name in selected_addon_names:
                            addon_qty_col, addon_name_col = st.columns([1, 3])
                            with addon_qty_col:
                                addon_quantity = st.number_input(
                                    f"{addon_name} quantity",
                                    min_value=1,
                                    value=1,
                                    step=1,
                                    label_visibility="collapsed",
                                    key=f"item_addon_qty_{item_id}_{addon_name}",
                                )
                            with addon_name_col:
                                st.caption(addon_name)
                            selected_addons.append(f"{int(addon_quantity)} x {addon_name}")

                manual_addon_col, manual_qty_col = st.columns([3, 1])
                with manual_addon_col:
                    manual_addon_name = st.text_input(
                        "Manual add-on (Optional)",
                        placeholder="Type an add-on not listed above",
                        key=f"item_manual_addon_{item_id}",
                    ).strip()
                with manual_qty_col:
                    manual_addon_quantity = st.number_input(
                        "Manual add-on quantity",
                        min_value=1,
                        value=1,
                        step=1,
                        disabled=not manual_addon_name,
                        label_visibility="collapsed",
                        key=f"item_manual_addon_qty_{item_id}",
                    )
                if manual_addon_name:
                    selected_addons.append(
                        f"{int(manual_addon_quantity)} x {manual_addon_name}"
                    )

                if st.button(" Add to Request List", type="primary", key="btn_add_item", use_container_width=True):
                    if int(qty_to_add) > remaining_qty:
                        st.error(f"Requested quantity exceeds remaining available stock ({remaining_qty}).")
                    else:
                        item_purpose = event_title.strip() or "Event setup and item borrowing request"
                        addon_text = ", ".join(selected_addons)
                        combined_remarks = item_remarks.strip()
                        if addon_text:
                            combined_remarks = (
                                f"{combined_remarks} | Add-ons: {addon_text}"
                                if combined_remarks
                                else f"Add-ons: {addon_text}"
                            )
                        existing = next((x for x in draft_items if x["item_id"] == item_id), None)
                        if existing:
                            existing["quantity"] += int(qty_to_add)
                            existing["purpose"] = item_purpose.strip()
                            if combined_remarks:
                                existing["remarks"] = combined_remarks
                        else:
                            draft_items.append({
                                "item_id": item_id,
                                "quantity": int(qty_to_add),
                                "purpose": item_purpose.strip(),
                                "remarks": combined_remarks,
                            })
                        st.session_state["borrow_request_draft"] = draft_items
                        if "selected_item_id" in st.session_state:
                            del st.session_state["selected_item_id"]
                        st.rerun()

        st.divider()

        # ── Selected Items Table (Paper Checklist Style) ──────────────
        st.markdown(f"**SELECTED ITEMS CHECKLIST ({len(draft_items)} Items)**")
        if not draft_items:
            st.info("Your borrowing list is empty. Select an item above to add it.")
        else:
            hdr1, hdr2, hdr3, hdr4 = st.columns([3, 1.3, 1.7, 2])
            hdr1.markdown("**Item Name**")
            hdr2.markdown("**Available Quantity**")
            hdr3.markdown("**Quantity Requested**")
            hdr4.markdown("**Actions**")

            for idx, entry in enumerate(draft_items):
                live = items_by_id[entry["item_id"]]
                live_avail = int(live["available_quantity"])
                row_status = _item_status(live_avail)

                with st.container(border=True):
                    c_name, c_avail, c_qty, c_act = st.columns([3, 1.3, 1.7, 2])
                    with c_name:
                        st.markdown(
                            f"**{live['item_name']}** (`#{live['item_id']}`) "
                            f"{status_badge(row_status)}",
                            unsafe_allow_html=True,
                        )
                        st.caption(f"Category: {live['category']} · Total Stock: {live['total_quantity']}")
                        st.caption(f"Purpose: {entry['purpose']}")
                        if entry.get("remarks"):
                            st.caption(f"Remarks: {entry['remarks']}")
                    with c_avail:
                        st.markdown(f"**{live_avail}**")
                        st.caption("in inventory")
                    with c_qty:
                        updated_qty = st.number_input(
                            "Quantity Requested",
                            min_value=1,
                            max_value=live_avail,
                            value=min(int(entry["quantity"]), live_avail),
                            step=1,
                            label_visibility="collapsed",
                            key=f"draft_qty_{entry['item_id']}_{idx}",
                        )
                    with c_act:
                        b_upd, b_rem = st.columns(2)
                        if b_upd.button(
                            "Update Quantity",
                            key=f"btn_upd_{entry['item_id']}_{idx}",
                            use_container_width=True,
                        ):
                            if int(updated_qty) > live_avail:
                                st.error(f"Cannot exceed available quantity ({live_avail}).")
                            else:
                                draft_items[idx]["quantity"] = int(updated_qty)
                                st.session_state["borrow_request_draft"] = draft_items
                                st.rerun()
                        if b_rem.button(
                            "Remove Item",
                            key=f"btn_rem_{entry['item_id']}_{idx}",
                            use_container_width=True,
                        ):
                            draft_items.pop(idx)
                            st.session_state["borrow_request_draft"] = draft_items
                            st.rerun()

            total_requested_qty = sum(int(e["quantity"]) for e in draft_items)
            sum_c1, sum_c2 = st.columns(2)
            sum_c1.metric("Requested Item Types", len(draft_items))
            sum_c2.metric("Total Requested Quantity", total_requested_qty)

    # ── Schedule, add-ons, and submission ─────────────────────────────
    with st.container():
            st.subheader("SCHEDULE")
            ingress_col, egress_col = st.columns(2)
            with ingress_col:
                st.markdown("**INGRESS (SET-UP)**")
                ingress_date = st.date_input("Set-up Date", value=event_date, min_value=date.today(), key="ingress_date")
                ingress_time = st.time_input("Set-up Time", value=time(8, 0), key="ingress_time")
            with egress_col:
                st.markdown("**EGRESS (CLEAN-UP)**")
                egress_date = st.date_input("Clean-up Date", value=event_date, min_value=date.today(), key="egress_date")
                egress_time = st.time_input("Clean-up Time", value=time(18, 0), key="egress_time")
            instruction_cols = st.columns(3)
            instruction_lines = []
            for instruction_number, instruction_col in enumerate(instruction_cols, start=1):
                with instruction_col:
                    instruction_text = st.text_input(
                        f"Other Instructions {instruction_number}",
                        placeholder=f"Other instruction {instruction_number}",
                        key=f"other_instruction_{instruction_number}",
                    )
                if instruction_text.strip():
                    instruction_lines.append(instruction_text.strip())
            other_instructions = "\n".join(instruction_lines)
            setup_details = ""

            st.divider()
            st.subheader(" BORROWING SCHEDULE & FINAL DETAILS")
            date_col1, date_col2 = st.columns(2)
            with date_col1:
                rental_start_date = st.date_input(
                    "Borrowing Start Date",
                    min_value=date.today(),
                    value=date.today(),
                    key="multi_req_start_date",
                )
            with date_col2:
                return_date = st.date_input(
                    "Expected Return Date",
                    min_value=rental_start_date,
                    value=rental_start_date + timedelta(days=1) if rental_start_date == date.today() else rental_start_date,
                    key="multi_req_return_date",
                )

            has_question = st.selectbox(
                "Do you have any questions?",
                ["No", "Yes"],
                key="multi_req_has_question",
            )
            borrower_question = ""
            if has_question == "Yes":
                borrower_question = st.text_area(
                    "Your question",
                    placeholder="Type your question for the school staff...",
                    key="multi_req_question",
                )

            host_details = (
                f"Date filled: {date_filled.isoformat()} | Division: {division} | "
                f"Office/College/Unit: {office_unit or 'Not provided'} | "
                f"Requested by: {requested_by or user.get('full_name', '')} | "
                f"Email: {requester_email or user.get('email', '')} | "
                f"Contact: {contact_number or user.get('contact_number', '')}"
            )
            full_event_purpose = f"{event_purpose.strip()}\n\nHost details: {host_details}"
            schedule_details = (
                f"Ingress set-up: {ingress_date.isoformat()} at {ingress_time.isoformat(timespec='minutes')} | "
                f"Egress clean-up: {egress_date.isoformat()} at {egress_time.isoformat(timespec='minutes')}"
            )
            full_additional_needs = "\n".join(
                filter(None, [setup_details, schedule_details, other_instructions.strip()])
            )

            if st.button("🚀 Submit Full Request", type="primary", use_container_width=True):
                required_values = {
                    "Division": division.strip(),
                    "Office / College / Unit": office_unit.strip(),
                    "Event Title": event_title.strip(),
                    "Venue": event_venue.strip(),
                    "Requested By": requested_by.strip(),
                    "Email": requester_email.strip(),
                    "Contact": contact_number.strip(),
                }
                missing_fields = [label for label, value in required_values.items() if not value]
                if missing_fields:
                    st.error(f"Please complete the required fields: {', '.join(missing_fields)}.")
                else:
                    valid_email, email_message = validate_email(requester_email.strip())
                    valid_phone, normalized_phone = validate_phone_number(contact_number.strip())
                    if not valid_email:
                        st.error(f"Gmail / Email Account: {email_message}")
                    elif not valid_phone:
                        st.error(f"Phone Number: {normalized_phone}")
                    elif event_time_to <= event_time_from:
                        st.error("Event end time must be later than its start time.")
                    elif not draft_items:
                        st.error("Select at least one inventory item and click 'Add to Request' before submitting.")
                    elif return_date < rental_start_date:
                        st.error("Expected return date must be on or after the borrowing start date.")
                    else:
                        if normalized_phone != contact_number.strip():
                            contact_number = normalized_phone
                        ok, msg = create_multi_item_borrowing_request(
                            user=user,
                            requested_items=draft_items,
                            return_date=return_date.isoformat(),
                            rental_start_date=rental_start_date.isoformat(),
                            additional_needs=full_additional_needs,
                            borrower_question=borrower_question,
                            event_title=event_title,
                            event_date=event_date.isoformat(),
                            event_time_from=event_time_from.isoformat(timespec="minutes"),
                            event_time_to=event_time_to.isoformat(timespec="minutes"),
                            event_venue=event_venue,
                            expected_attendees=int(expected_attendees),
                            event_purpose=full_event_purpose,
                        )
                        if ok:
                            st.session_state["borrow_request_draft"] = []
                            st.session_state["submit_request_feedback"] = (
                                "success",
                                f"{msg} Stock is reserved while awaiting staff approval.",
                            )
                            st.rerun()
                        else:
                            st.error(msg)


render()
