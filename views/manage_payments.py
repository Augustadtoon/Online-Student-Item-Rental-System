"""Admin and Staff page for in-person rental payments and deposits."""

import pandas as pd
import streamlit as st

from backend.payments import (
    confirm_request_cash_payment,
    get_pending_payment_confirmations,
    get_payments,
)
from views.utils import check_auth, page_header


user = check_auth(["Admin", "Staff"])
page_header(
    "Manage Payments",
    "Record cash rental fees and deposits received in person at the rental location.",
)
st.info("Confirm full cash payment here after approval and before the user picks up the item.")

pending_confirmations = get_pending_payment_confirmations(user)
confirmed_count = sum(
    1 for request in pending_confirmations if request["payment_confirmed"] == 1
)
paid_col, waiting_col = st.columns(2)
paid_col.metric("Payments Confirmed", confirmed_count)
waiting_col.metric(
    "Awaiting Confirmation",
    sum(1 for request in pending_confirmations if request["payment_confirmed"] == 0),
)

st.subheader("Approved Rentals — Cash Confirmation")
if not pending_confirmations:
    st.info("There are no approved rentals awaiting cash confirmation.")
else:
    for request in pending_confirmations:
        with st.container(border=True):
            st.markdown(
                f"**{request['item_name']}** · Request #{request['request_id']} · "
                f"{request['full_name']} ({request['role']})"
            )
            st.caption(
                f"Quantity: {request['quantity']} · Rental period: "
                f"{request['rental_start_date']} to {request['expected_return_date']}"
            )
            st.write(f"**Cash required:** ₱{request['rental_fee_due']:,.2f}")

            if request["payment_confirmed"] == 1:
                st.success(
                    f"Cash payment confirmed: ₱{request['payment_amount']:,.2f}. "
                    "The item is ready for pickup."
                )
            else:
                cash_amount = st.number_input(
                    "Cash received (₱)",
                    min_value=0.01,
                    step=10.0,
                    value=float(request["rental_fee_due"]),
                    key=f"confirm_payment_{request['request_id']}",
                )
                if st.button(
                    "Confirm Cash Payment",
                    key=f"confirm_payment_button_{request['request_id']}",
                    type="primary",
                    use_container_width=True,
                ):
                    ok, message = confirm_request_cash_payment(
                        user,
                        request["request_id"],
                        float(cash_amount),
                    )
                    if ok:
                        st.success(message)
                    else:
                        st.error(message)
                    st.rerun()

st.subheader("Payment Ledger")
payments = get_payments(user)
if payments:
    payment_df = pd.DataFrame(payments).rename(
        columns={
            "payment_id": "Payment ID",
            "transaction_id": "Rental Transaction",
            "full_name": "Renter",
            "item_name": "Item",
            "amount": "Amount",
            "payment_type": "Type",
            "payment_method": "Method",
            "reference": "Reference",
            "paid_at": "Recorded At",
            "recorded_by": "Recorded By",
        }
    )
    payment_df["Amount"] = payment_df["Amount"].map(lambda value: f"₱{value:,.2f}")
    st.dataframe(payment_df, use_container_width=True, hide_index=True)
else:
    st.info("No payments have been recorded.")
