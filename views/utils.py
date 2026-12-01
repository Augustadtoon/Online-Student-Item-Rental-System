"""
views/utils.py
--------------
Shared helpers used by every view page:
  - check_auth()   : verify login + role, stop if unauthorized
  - page_header()  : render a clean, minimalist page title without symbols
  - status_badge() : return an HTML badge for a status string
"""

import streamlit as st
from backend.auth import require_role


# ── Status to CSS badge class mapping ─────────────────────────────────
_STATUS_CLASSES = {
    "Approved":              "badge-success",
    "Pending":               "badge-warning",
    "Rejected":              "badge-danger",
    "Inactive":              "badge-neutral",
    "Borrowed":              "badge-info",
    "Returned":              "badge-success",
    "Overdue":               "badge-danger",
    "Available":             "badge-success",
    "Limited Availability":  "badge-warning",
    "Out of Stock":          "badge-danger",
}


def status_badge(status: str) -> str:
    """Return an HTML <span> badge colored for the given status."""
    css = _STATUS_CLASSES.get(status, "badge-neutral")
    return f'<span class="badge {css}">{status}</span>'


def render_request_details(request: dict, question_label: str = "Borrower question") -> None:
    """Render event, host, schedule, and request notes in a readable layout."""
    event_purpose = str(request.get("event_purpose") or "").strip()
    host_details = ""
    if "\n\nHost details:" in event_purpose:
        event_purpose, host_details = event_purpose.split("\n\nHost details:", 1)
        host_details = host_details.strip()

    with st.container(border=True):
        st.markdown("#### Event / Activity Information")
        title_col, venue_col = st.columns(2)
        with title_col:
            st.caption("Event title")
            st.write(request.get("event_title") or "—")
        with venue_col:
            st.caption("Venue")
            st.write(request.get("event_venue") or "—")

        date_col, time_col, attendees_col = st.columns(3)
        with date_col:
            st.caption("Event date")
            st.write(request.get("event_date") or "—")
        with time_col:
            st.caption("Time")
            start = request.get("event_time_from") or "—"
            end = request.get("event_time_to") or "—"
            st.write(f"{start} – {end}")
        with attendees_col:
            st.caption("Expected attendees")
            st.write(request.get("expected_attendees") or "—")

        if event_purpose:
            st.caption("Purpose of borrowing")
            st.write(event_purpose)

        if host_details:
            st.divider()
            st.markdown("**Event host and contact**")
            host_values = [
                part.strip()
                for part in host_details.split("|")
                if part.strip()
            ]
            host_cols = st.columns(2)
            for index, value in enumerate(host_values):
                label, separator, detail = value.partition(":")
                with host_cols[index % 2]:
                    st.caption(label.strip() if separator else "Host detail")
                    st.write(detail.strip() if separator else value)

    additional_needs = str(request.get("additional_needs") or "").strip()
    if additional_needs:
        with st.container(border=True):
            st.markdown("#### Schedule and Additional Needs")
            for line in additional_needs.splitlines():
                if line.strip():
                    st.write(line.strip())

    if request.get("item_remarks"):
        st.markdown("**Item remarks**")
        st.write(request["item_remarks"])

    if request.get("borrower_question"):
        st.info(f"**{question_label}:** {request['borrower_question']}")


def check_auth(allowed_roles: list) -> dict:
    """
    Ensure the visitor is logged in and has one of the allowed roles.
    Stops the page with an error if not authorized.
    Returns the user dict on success.
    """
    user = st.session_state.get("user")
    if not user:
        st.error("Please log in to access this page.")
        st.stop()
        return {}

    ok, msg = require_role(user, allowed_roles)
    if not ok:
        st.error(msg)
        st.stop()
        return {}

    return user


def page_header(*args, **kwargs) -> None:
    """
    Render a clean, styled page header without symbols.
    Supports:
      page_header("Title", "Subtitle")
      page_header("Icon", "Title", "Subtitle")  <- ignores icon for minimalism
    """
    if len(args) >= 3:
        # Called as page_header(icon, title, subtitle)
        title = args[1]
        subtitle = args[2]
    elif len(args) == 2:
        # Called as page_header(title, subtitle)
        title = args[0]
        subtitle = args[1]
    elif len(args) == 1:
        title = args[0]
        subtitle = kwargs.get("subtitle", "")
    else:
        title = kwargs.get("title", "")
        subtitle = kwargs.get("subtitle", "")

    sub_html = f"<p>{subtitle}</p>" if subtitle else ""
    st.markdown(
        f'<div class="page-header"><h1>{title}</h1>{sub_html}</div>',
        unsafe_allow_html=True,
    )
