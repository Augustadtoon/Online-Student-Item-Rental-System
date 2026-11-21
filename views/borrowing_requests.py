"""Admin-only page for reviewing and processing rental requests."""

import streamlit as st
from views.utils import check_auth, page_header
from backend.borrowing import (
    approve_request,
    get_approved_pickups,
    get_pending_requests,
    record_pickup,
    reject_request,
)
from backend.pricing import calculate_rental_total, format_price


def _process_request(action: str, request_id: int, admin_user: dict) -> None:
    if action == "approve":
        ok, message = approve_request(admin_user, request_id)
    else:
        ok, message = reject_request(admin_user, request_id)

    st.session_state["request_feedback"] = (
        "success" if ok else "error",
        message,
    )
    st.rerun()


user = check_auth(["Admin", "Staff"])
page_header(
    "Rental Requests",
    "Review rental requests, then approve or reject each one.",
)

if "request_feedback" in st.session_state:
    feedback_type, feedback_message = st.session_state.pop("request_feedback")
    if feedback_type == "success":
        st.success(feedback_message)
    else:
        st.error(feedback_message)

pending = get_pending_requests(user)
approved_pickups = get_approved_pickups(user)
st.metric("Pending Requests", len(pending))
st.caption(
    "Requested quantities are reserved when submitted. The displayed daily rate is locked for "
    "this request. Approving starts the rental; "
    "rejecting releases the reservation back to inventory."
)

st.subheader("Approved — Awaiting Face-to-Face Pickup")
if not approved_pickups:
    st.info("No approved rentals are awaiting pickup.")
else:
    for pickup in approved_pickups:
        with st.container(border=True):
            st.markdown(
                f"**{pickup['item_name']}** · Request #{pickup['request_id']} · "
                f"{pickup['full_name']} ({pickup['role']})"
            )
            st.caption(
                f"Quantity: {pickup['quantity']} · Rental period: "
                f"{pickup['rental_start_date']} to {pickup['expected_return_date']} · "
                f"{pickup['request_source']}"
            )
            if pickup.get("admin_remarks"):
                st.write(f"**Admin remarks:** {pickup['admin_remarks']}")
            condition = st.selectbox(
                "Condition at pickup",
                ["Good", "Fair", "Damaged"],
                key=f"pickup_condition_{pickup['request_id']}",
            )
            rental_total = calculate_rental_total(
                pickup["rental_price_per_day"],
                pickup["quantity"],
                pickup["rental_start_date"],
                pickup["expected_return_date"],
            )
            if pickup.get("payment_confirmed") == 1:
                st.success(
                    f"Cash payment confirmed: {format_price(pickup['payment_amount'])}"
                )
            else:
                st.warning(
                    f"Confirm the cash payment of {format_price(rental_total)} "
                    "in Manage Payments before recording pickup."
                )
            pickup_col, reject_col, _ = st.columns([1, 1, 4])
            if pickup_col.button(
                "Record Pickup",
                key=f"record_pickup_{pickup['request_id']}",
                type="primary",
                use_container_width=True,
            ):
                ok, message = record_pickup(
                    user,
                    pickup["request_id"],
                    condition,
                )
                if ok:
                    st.success(message)
                else:
                    st.error(message)
                st.rerun()
            reject_col.button(
                "Cancel Approval",
                key=f"cancel_approved_{pickup['request_id']}",
                use_container_width=True,
                on_click=_process_request,
                args=("reject", pickup["request_id"], user),
            )

st.divider()
st.subheader("Pending Requests")

if not pending:
    st.info("There are no pending requests to review.")
else:
    search = st.text_input(
        "Search requests",
        placeholder="Search by requester, item, purpose, additional needs, or questions",
    ).strip().casefold()

    filtered_requests = [
        request
        for request in pending
        if not search
        or search in " ".join(
            str(request.get(field) or "")
            for field in (
                "full_name", "item_name", "category", "purpose",
                "additional_needs", "borrower_question",
            )
        ).casefold()
    ]

    st.caption(f"Showing {len(filtered_requests)} of {len(pending)} pending requests")

    if not filtered_requests:
        st.info("No requests match your search.")

    for request in filtered_requests:
        request_id = request["request_id"]
        with st.container(border=True):
            st.subheader(request["item_name"])
            st.caption(
                f"Request #{request_id} · {request['full_name']} ({request['role']})"
                + (" · Staff-assisted" if request["request_source"] == "Staff-assisted" else "")
            )

            item_col, quantity_col, return_col, rate_col = st.columns(4)
            item_col.write(f"**Category**\n\n{request['category']}")
            quantity_col.write(f"**Quantity**\n\n{request['quantity']}")
            return_col.write(
                f"**Expected return**\n\n{request['expected_return_date']}"
            )
            rate_col.write(
                f"**Daily rate**\n\n{format_price(request['rental_price_per_day'])} per item"
            )
            estimate = calculate_rental_total(
                request["rental_price_per_day"],
                request["quantity"],
                request.get("rental_start_date") or request["request_date"],
                request["expected_return_date"],
            )
            st.write(f"**Estimated rental total:** {format_price(estimate)}")

            st.write(f"**Purpose:** {request['purpose']}")
            if request.get("additional_needs"):
                st.write(f"**Additional needs:** {request['additional_needs']}")
            if request.get("borrower_question"):
                st.write(f"**Borrower question:** {request['borrower_question']}")

            approve_col, reject_col, _ = st.columns([1, 1, 4])
            approve_col.button(
                "Approve",
                key=f"approve_req_{request_id}",
                type="primary",
                use_container_width=True,
                on_click=_process_request,
                args=("approve", request_id, user),
            )
            reject_col.button(
                "Reject",
                key=f"reject_req_{request_id}",
                use_container_width=True,
                on_click=_process_request,
                args=("reject", request_id, user),
            )
