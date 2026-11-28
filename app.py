"""
app.py
------
Streamlit entry point.
- Minimalist, clean design with no symbols/emojis.
- Uses st.navigation() to show role-appropriate pages.
- Persistent sidebar with user info and logout button.

Run with:  py -3.11 -m streamlit run app.py
"""

import streamlit as st
import sqlite3
from backend.auth import get_session_user, issue_session_token
from backend.database import initialize_database
from backend.activity import (
    generate_due_notifications,
    get_unread_notification_count,
    get_user_notifications,
    mark_notification_read,
)
from backend.backups import create_weekly_backup

# ── Page config ────────────────────────────────────────────────────────
st.set_page_config(
    page_title="School Item Borrowing System",
    layout="wide",
    initial_sidebar_state="auto",
)


@st.cache_resource
def _initialize_local_database() -> None:
    initialize_database()


_initialize_local_database()

# ── Session state defaults ────────────────────────────────────────────
if "user" not in st.session_state:
    st.session_state.user = None

if st.session_state.user is None and "session" in st.query_params:
    token = st.query_params["session"]
    restored_user = get_session_user(token)
    if restored_user is not None:
        st.session_state.user = restored_user
        st.session_state["session_token"] = token
    else:
        st.query_params.pop("session", None)

if st.session_state.user is not None:
    if "session_token" not in st.session_state:
        st.session_state["session_token"] = issue_session_token(
            st.session_state.user["user_id"]
        )
    if st.query_params.get("session") != st.session_state["session_token"]:
        st.query_params["session"] = st.session_state["session_token"]

# ── Minimalist CSS ────────────────────────────────────────────────────
st.markdown("""
<style>
/* ── Font ── */
html, body, [class*="css"] {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    letter-spacing: -0.01em;
}

.stApp {
    background-color: #f8fafc;
    color: #1f2937;
}

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background-color: #ffffff;
    border-right: 1px solid #e2e8f0;
}
[data-testid="stSidebar"] * {
    color: #334155;
}
[data-testid="stSidebarNavLink"] {
    border-radius: 8px;
    margin: 2px 6px;
    font-weight: 500;
    font-size: 0.88rem;
    padding: 6px 12px;
    transition: background 0.15s ease;
}
[data-testid="stSidebarNavLink"]:hover {
    background-color: #f1f5f9 !important;
    color: #0f172a !important;
}
[data-testid="stSidebarNavLink"][aria-selected="true"] {
    background-color: #e2e8f0 !important;
    border-left: 3px solid #334155;
    color: #0f172a !important;
}

/* ── Metric cards ── */
[data-testid="stMetric"] {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 16px 20px;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
}
[data-testid="stMetricLabel"] > div {
    color: #64748b !important;
    font-size: 0.72rem !important;
    font-weight: 600 !important;
    text-transform: uppercase;
    letter-spacing: 0.08em;
}
[data-testid="stMetricValue"] > div {
    color: #0f172a !important;
    font-weight: 600 !important;
    font-size: 1.8rem !important;
}

/* ── Buttons ── */
.stButton > button {
    border-radius: 8px;
    font-weight: 500;
    font-size: 0.85rem;
    padding: 8px 16px;
    transition: all 0.15s ease;
    border: 1px solid #cbd5e1;
}
.stButton > button[kind="primary"] {
    background-color: #334155 !important;
    color: #ffffff !important;
    border: 1px solid #334155 !important;
}
.stButton > button[kind="primary"]:hover {
    background-color: #1e293b !important;
    border-color: #1e293b !important;
}
.stButton > button[kind="secondary"] {
    background-color: #ffffff !important;
    color: #334155 !important;
    border: 1px solid #cbd5e1 !important;
}
.stButton > button[kind="secondary"]:hover {
    background-color: #f1f5f9 !important;
    color: #0f172a !important;
}

/* ── Inputs ── */
.stTextInput > div > div > input,
.stNumberInput > div > div > input,
.stDateInput > div > div > input,
.stTextArea > div > div > textarea,
.stSelectbox > div > div {
    background-color: #ffffff !important;
    border: 1px solid #cbd5e1 !important;
    border-radius: 8px !important;
    color: #1f2937 !important;
    font-size: 0.88rem !important;
}
.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus {
    border-color: #64748b !important;
    box-shadow: 0 0 0 2px rgba(100, 116, 139, 0.16) !important;
}
label, .stSelectbox label, .stTextInput label {
    color: #475569 !important;
    font-weight: 500 !important;
    font-size: 0.8rem !important;
}

/* ── Dataframe / Tables ── */
[data-testid="stDataFrame"] {
    border-radius: 10px;
    border: 1px solid #e2e8f0;
    background-color: #ffffff;
}
[data-testid="stDataFrame"] th {
    background-color: #f1f5f9 !important;
    color: #334155 !important;
    font-weight: 600;
    font-size: 0.8rem;
    text-transform: uppercase;
    letter-spacing: 0.04em;
}

/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"] {
    background-color: transparent;
    border-bottom: 1px solid #e2e8f0;
    gap: 16px;
    padding: 0;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 0;
    border-bottom: 2px solid transparent;
    color: #64748b;
    font-weight: 500;
    font-size: 0.85rem;
    padding: 8px 4px;
    background: transparent !important;
}
.stTabs [aria-selected="true"] {
    color: #0f172a !important;
    border-bottom: 2px solid #334155 !important;
    background: transparent !important;
}

/* ── Details / Expanders ── */
details {
    background-color: #ffffff !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 10px !important;
    padding: 6px 12px;
}
summary {
    font-weight: 500;
    color: #334155;
    font-size: 0.88rem;
    cursor: pointer;
}

/* ── Alerts ── */
.stAlert {
    border-radius: 6px !important;
    border-width: 1px !important;
}

/* ── Divider ── */
hr {
    border-color: #e2e8f0 !important;
    margin: 1.5rem 0 !important;
}

/* ── Utility classes ── */
.page-header {
    margin-bottom: 1.5rem;
    padding-bottom: 0.75rem;
    border-bottom: 1px solid #e2e8f0;
}
.page-header h1 {
    font-size: 1.45rem;
    font-weight: 600;
    color: #0f172a;
    margin: 0;
    letter-spacing: -0.02em;
}
.page-header p {
    color: #64748b;
    font-size: 0.85rem;
    margin: 4px 0 0 0;
}

.glass-card {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 18px 20px;
    margin-bottom: 12px;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
}

.clean-card {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
    padding: 14px 16px;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
}

.badge {
    display: inline-block;
    padding: 2px 7px;
    border-radius: 4px;
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
}
.badge-success { background: #ecfdf5; color: #047857; border: 1px solid #a7f3d0; }
.badge-warning { background: #fffbeb; color: #b45309; border: 1px solid #fde68a; }
.badge-danger  { background: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; }
.badge-info    { background: #eef2ff; color: #3730a3; border: 1px solid #c7d2fe; }
.badge-neutral { background: #f1f5f9; color: #475569; border: 1px solid #cbd5e1; }

.user-card {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 12px 14px;
}
.user-card-name {
    font-weight: 600;
    font-size: 0.9rem;
    color: #0f172a;
}
.user-card-role {
    font-size: 0.72rem;
    color: #64748b;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-top: 2px;
}

.item-card {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 14px 16px;
    margin-bottom: 10px;
}
.item-card:hover {
    border-color: #94a3b8;
}

.stat-number {
    font-size: 1.8rem;
    font-weight: 600;
    color: #334155;
    line-height: 1.2;
}
.stat-label {
    font-size: 0.72rem;
    color: #64748b;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    font-weight: 600;
}

/* ── Tablet and mobile layouts ── */
@media (max-width: 768px) {
    [data-testid="stAppViewContainer"] .main .block-container {
        padding: 1.25rem 1rem 2rem;
    }

    [data-testid="stHorizontalBlock"] {
        flex-wrap: wrap !important;
        gap: 0.75rem !important;
    }

    [data-testid="stHorizontalBlock"] > [data-testid="column"] {
        flex: 1 1 calc(50% - 0.75rem) !important;
        min-width: calc(50% - 0.75rem) !important;
        max-width: 100% !important;
    }

    .glass-card {
        padding: 14px;
    }

    [data-testid="stMetric"] {
        padding: 12px 14px;
    }

    [data-testid="stMetricValue"] > div {
        font-size: 1.5rem !important;
    }

    .page-header {
        margin-bottom: 1rem;
    }

    .page-header h1 {
        font-size: 1.3rem;
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        overflow-x: auto;
        flex-wrap: nowrap;
    }

    .stTabs [data-baseweb="tab"] {
        flex-shrink: 0;
        white-space: nowrap;
    }

    [data-testid="stDataFrame"] {
        max-width: 100%;
        overflow-x: auto;
    }

    .stButton > button,
    .stFormSubmitButton > button {
        min-height: 44px;
    }

    .stTextInput input,
    .stNumberInput input,
    .stDateInput input,
    .stTextArea textarea,
    .stSelectbox [role="combobox"] {
        font-size: 16px !important;
    }
}

@media (max-width: 520px) {
    [data-testid="stAppViewContainer"] .main .block-container {
        padding: 1rem 0.75rem 1.5rem;
    }

    [data-testid="stHorizontalBlock"] > [data-testid="column"] {
        flex-basis: 100% !important;
        min-width: 100% !important;
    }

    [data-testid="stMetricLabel"] > div {
        font-size: 0.65rem !important;
    }

    .page-header h1 {
        font-size: 1.2rem;
    }

    .stButton > button,
    .stFormSubmitButton > button {
        width: 100%;
    }
}
</style>
""", unsafe_allow_html=True)

# ── Navigation ───────────────────────────────────────────────────────
user = st.session_state.user
backup_error = None

try:
    create_weekly_backup()
except (OSError, sqlite3.Error) as error:
    backup_error = str(error)

if user is not None:
    generate_due_notifications()

if user is None:
    pages = {
        "": [
            st.Page("views/welcome.py", title="Welcome", icon=":material/waving_hand:"),
            st.Page("views/login.py", title="Login / Register", icon=":material/login:")
        ]
    }

elif user["role"] == "Admin":
    pages = {
        "Administration": [
            st.Page("views/dashboard.py",         title="Dashboard", icon=":material/dashboard:"),
            st.Page("views/manage_items.py",       title="Manage Items", icon=":material/inventory_2:"),
            st.Page("views/borrowing_requests.py", title="Borrowing Requests", icon=":material/request_page:"),
            st.Page("views/walk_in.py",            title="Walk-in Borrowings", icon=":material/storefront:"),
            st.Page("views/active_borrows.py",     title="Active Borrows", icon=":material/swap_horiz:"),
            st.Page("views/manage_users.py",       title="Manage Users", icon=":material/group:"),
            st.Page("views/reports.py",            title="Reports & Export", icon=":material/assessment:"),
        ],
        "Account": [
            st.Page("views/login.py", title="Login / Switch Account", icon=":material/switch_account:"),
            st.Page("views/change_password.py", title="Change Password", icon=":material/password:"),
            st.Page("views/profile.py",         title="My Profile", icon=":material/person:"),
        ]
    }

elif user["role"] == "Staff":
    pages = {
        "Rental Management": [
            st.Page("views/dashboard.py",         title="Dashboard", icon=":material/dashboard:"),
            st.Page("views/manage_items.py",       title="Manage Items", icon=":material/inventory_2:"),
            st.Page("views/borrowing_requests.py", title="Borrowing Requests", icon=":material/request_page:"),
            st.Page("views/walk_in.py",            title="Walk-in Borrowings", icon=":material/storefront:"),
            st.Page("views/active_borrows.py",     title="Active Borrows", icon=":material/swap_horiz:"),
            st.Page("views/reports.py",            title="Reports & Export", icon=":material/assessment:"),
        ],
        "Account": [
            st.Page("views/login.py", title="Login / Switch Account", icon=":material/switch_account:"),
            st.Page("views/change_password.py", title="Change Password", icon=":material/password:"),
            st.Page("views/profile.py",         title="My Profile", icon=":material/person:"),
        ]
    }

else:  # Teacher or Student
    pages = {
        "Borrowings": [
            st.Page("views/student_dashboard.py", title="My Dashboard", icon=":material/dashboard:"),
            st.Page("views/browse_items.py",   title="Item Catalog", icon=":material/category:"),
            st.Page("views/submit_request.py", title="Request to Borrow", icon=":material/add_circle:"),
            st.Page("views/my_requests.py",    title="My Borrowing Requests", icon=":material/list_alt:"),
            st.Page("views/my_history.py",     title="Borrowing History", icon=":material/history:"),
        ],
        "Account": [
            st.Page("views/login.py", title="Login / Switch Account", icon=":material/switch_account:"),
            st.Page("views/change_password.py", title="Change Password", icon=":material/password:"),
            st.Page("views/profile.py",         title="My Profile", icon=":material/person:"),
        ]
    }

# ── Sidebar ───────────────────────────────────────────────────────────


@st.fragment(run_every="30s")
def _render_notifications(current_user: dict) -> None:
    unread_count = get_unread_notification_count(current_user["user_id"])
    with st.expander(f"Notifications ({unread_count} unread)", expanded=False):
        notifications = get_user_notifications(current_user["user_id"], limit=5)
        if not notifications:
            st.caption("No notifications yet.")
            return

        for notification in notifications:
            st.markdown(f"**{notification['title']}**")
            st.caption(notification["created_at"])
            st.write(notification["message"])
            if not notification["is_read"] and st.button(
                "Mark as read",
                key=f"user_notification_read_{current_user['user_id']}_{notification['notification_id']}",
            ):
                if not mark_notification_read(
                    current_user["user_id"], notification["notification_id"]
                ):
                    st.error("Could not update this notification. Please try again.")
                st.rerun()


if user is not None:
    with st.sidebar:
        st.markdown("""
        <div style="display:flex;align-items:center;gap:10px;padding:4px 2px 14px;">
            <svg width="38" height="38" viewBox="0 0 40 40" role="img" aria-label="School Resource Hub logo">
                <rect width="40" height="40" rx="11" fill="#334155"/>
                <path d="M9 12.5c4.2-.8 7.8-.1 11 2.2v14c-3.2-2.3-6.8-3-11-2.2zm22 0c-4.2-.8-7.8-.1-11 2.2v14c3.2-2.3 6.8-3 11-2.2z" fill="none" stroke="#fff" stroke-width="2" stroke-linejoin="round"/>
                <path d="M20 15v14" stroke="#fff" stroke-width="2"/>
            </svg>
            <div style="font-weight:700;font-size:0.9rem;line-height:1.2;color:#0f172a;">
                School Resource Hub
                <div style="font-size:0.65rem;letter-spacing:0.08em;font-weight:600;margin-top:3px;">ITEM BORROWING SYSTEM</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        st.markdown("""
        <div style="padding:12px;margin-bottom:12px;border:1px solid #e2e8f0;border-radius:8px;background:#fff;">
            <div style="font-size:0.76rem;font-weight:700;color:#0f172a;margin-bottom:3px;">Support &amp; Inquiries</div>
            <div style="font-size:0.68rem;color:#64748b;margin-bottom:8px;">For assistance, please contact us:</div>
            <div style="font-size:0.72rem;line-height:1.6;color:#475569;">
                <div><span style="font-weight:600;">Telephone</span><br>
                    <a href="tel:+639171234567" style="color:#334155;text-decoration:none;">+63 917 123 4567</a></div>
                <div style="margin-top:5px;"><span style="font-weight:600;">Email</span><br>
                    <a href="mailto:schoolsupport@gmail.com" style="color:#334155;text-decoration:none;">schoolsupport@gmail.com</a></div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        st.markdown(f"""
        <div class="user-card">
            <div class="user-card-name">{user['full_name']}</div>
            <div class="user-card-role">{user['role']}</div>
        </div>
        """, unsafe_allow_html=True)
        if backup_error and user["role"] == "Admin":
            st.error(f"Weekly database backup failed: {backup_error}")
        _render_notifications(user)
        st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)
        if st.button("Logout", use_container_width=True, key="global_logout"):
            st.session_state.user = None
            st.session_state.pop("session_token", None)
            st.session_state["post_logout_redirect"] = True
            st.query_params.pop("session", None)
            st.rerun()
        st.divider()

# ── Run navigation ────────────────────────────────────────────────────
pg = st.navigation(pages, position="sidebar")
if user is None and st.session_state.pop("post_logout_redirect", False):
    st.switch_page("views/login.py")
if user is not None and st.session_state.pop("post_login_redirect", False):
    st.switch_page(
        "views/dashboard.py"
        if user["role"] in ("Admin", "Staff")
        else "views/student_dashboard.py"
    )
pg.run()
