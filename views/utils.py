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
