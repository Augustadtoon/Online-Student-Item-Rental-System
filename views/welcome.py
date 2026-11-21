"""Welcome page shown to visitors before they sign in."""

import streamlit as st


user = st.session_state.get("user")
if user is not None:
    destination = (
        "views/dashboard.py"
        if user["role"] in ("Admin", "Staff")
        else "views/student_dashboard.py"
    )
    st.switch_page(destination)

st.markdown(
    """
    <div class="page-header">
        <h1>Welcome to School Resource Hub</h1>
        <p>Browse school rental items, submit requests, and track every borrowing period.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

col1, col2, col3 = st.columns(3)
with col1:
    st.markdown(
        '<div class="glass-card"><h3>Browse Items</h3>'
        '<p>View available school resources and rental details.</p></div>',
        unsafe_allow_html=True,
    )
with col2:
    st.markdown(
        '<div class="glass-card"><h3>Submit Requests</h3>'
        '<p>Choose an item and send a rental request for approval.</p></div>',
        unsafe_allow_html=True,
    )
with col3:
    st.markdown(
        '<div class="glass-card"><h3>Track Rentals</h3>'
        '<p>Follow request status, due dates, returns, and rental costs.</p></div>',
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)
if st.button("Login or Register", type="primary", use_container_width=True):
    st.switch_page("views/login.py")
