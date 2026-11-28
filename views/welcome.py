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
        <p>Check school item availability online without visiting the Property Office, submit borrowing requests, and track return dates.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

col1, col2, col3 = st.columns(3)
with col1:
    st.markdown(
        '<div class="glass-card"><h3>Check Availability</h3>'
        '<p>Instantly see which school items are available, limited, or out of stock from anywhere.</p></div>',
        unsafe_allow_html=True,
    )
with col2:
    st.markdown(
        '<div class="glass-card"><h3>Easy Borrowing</h3>'
        '<p>Students and teachers can submit borrowing requests online without lining up at the Property Office.</p></div>',
        unsafe_allow_html=True,
    )
with col3:
    st.markdown(
        '<div class="glass-card"><h3>Organized Tracking</h3>'
        '<p>Property office staff can monitor inventory, manage pickups, and track due dates in one place.</p></div>',
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)
if st.button("Login or Register", type="primary", use_container_width=True):
    st.switch_page("views/login.py")
