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
/* ── Cozy minimalist design tokens ── */
:root {
    --royal-blue: #355C8A;
    --soft-blue: #A9CBE8;
    --warm-bg: #F8F8F5;
    --surface: #FFFFFF;
    --sage: #E9E1D5;
    --charcoal: #303846;
    --muted: #858B95;
    --line: #E7E9ED;
    --shadow: 0 8px 24px rgba(48, 54, 64, 0.06);
}

@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    letter-spacing: -0.012em;
}

.stApp {
    background-color: var(--warm-bg);
    color: var(--charcoal);
}
[data-testid="stAppViewContainer"] .main .block-container {
    max-width: 1440px;
    padding: 2rem 3rem 3.5rem;
}
h1, h2, h3, h4 {
    color: var(--white) !important;
    font-weight: 600 !important;
    letter-spacing: -0.035em !important;
}
h2 { font-size: 1.35rem !important; }
h3 { font-size: 1.05rem !important; }

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background-color: var(--surface);
    border-right: 1px solid var(--line);
    box-shadow: 4px 0 18px rgba(48, 54, 64, 0.025);
}
[data-testid="stSidebar"] * {
    color: var(--charcoal);
}
[data-testid="stSidebarNavLink"] {
    border-radius: 10px;
    margin: 3px 6px;
    font-weight: 500;
    font-size: 0.88rem;
    padding: 8px 12px;
    transition: background 0.15s ease;
}
[data-testid="stSidebarNavLink"]:hover {
    background-color: var(--soft-blue) !important;
    color: var(--royal-blue) !important;
}
[data-testid="stSidebarNavLink"][aria-selected="true"] {
    background-color: var(--soft-blue) !important;
    border-left: 3px solid var(--royal-blue);
    color: var(--royal-blue) !important;
}

/* ── Metric cards ── */
[data-testid="stMetric"] {
    background-color: var(--surface);
    border: 1px solid var(--line);
    border-radius: 16px;
    padding: 18px 20px;
    box-shadow: var(--shadow);
}
[data-testid="stMetricLabel"] > div {
    color: var(--muted) !important;
    font-size: 0.72rem !important;
    font-weight: 600 !important;
    text-transform: uppercase;
    letter-spacing: 0.08em;
}
[data-testid="stMetricValue"] > div {
    color: var(--royal-blue) !important;
    font-weight: 600 !important;
    font-size: 1.8rem !important;
}

/* ── Buttons ── */
.stButton > button {
    border-radius: 10px;
    font-weight: 500;
    font-size: 0.85rem;
    padding: 8px 16px;
    transition: all 0.15s ease;
    border: 1px solid #C9D3DC;
}
.stButton > button[kind="primary"] {
    background-color: var(--royal-blue) !important;
    color: #ffffff !important;
    border: 1px solid var(--royal-blue) !important;
}
.stButton > button[kind="primary"]:hover {
    background-color: #29496E !important;
    border-color: #29496E !important;
}
.stButton > button[kind="secondary"] {
    background-color: var(--soft-blue) !important;
    color: var(--royal-blue) !important;
    border: 1px solid #8CB8D8 !important;
}
.stButton > button[kind="secondary"]:hover {
    background-color: #BDD9EC !important;
    color: var(--royal-blue) !important;
}

/* ── Inputs ── */
.stTextInput > div > div > input,
.stNumberInput > div > div > input,
.stDateInput > div > div > input,
.stTextArea > div > div > textarea,
.stSelectbox > div > div {
    background-color: var(--surface) !important;
    border: 1px solid #D5DAD7 !important;
    border-radius: 10px !important;
    color: var(--charcoal) !important;
    font-size: 0.88rem !important;
}
.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus {
    border-color: var(--royal-blue) !important;
    box-shadow: 0 0 0 3px rgba(53, 92, 138, 0.14) !important;
}
label, .stSelectbox label, .stTextInput label {
    color: var(--charcoal) !important;
    font-weight: 500 !important;
    font-size: 0.8rem !important;
}

/* ── Dataframe / Tables ── */
[data-testid="stDataFrame"] {
    border-radius: 14px;
    border: 1px solid var(--line);
    background-color: var(--surface);
    box-shadow: var(--shadow);
}
[data-testid="stDataFrame"] th {
    background-color: var(--soft-blue) !important;
    color: var(--royal-blue) !important;
    font-weight: 600;
    font-size: 0.8rem;
    text-transform: uppercase;
    letter-spacing: 0.04em;
}

/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"] {
    background-color: transparent;
    border-bottom: 1px solid var(--line);
    gap: 16px;
    padding: 0;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 0;
    border-bottom: 2px solid transparent;
    color: var(--muted);
    font-weight: 500;
    font-size: 0.85rem;
    padding: 8px 4px;
    background: transparent !important;
}
.stTabs [aria-selected="true"] {
    color: var(--royal-blue) !important;
    border-bottom: 2px solid var(--royal-blue) !important;
    background: transparent !important;
}

/* ── Details / Expanders ── */
details {
    background-color: var(--surface) !important;
    border: 1px solid var(--line) !important;
    border-radius: 14px !important;
    padding: 6px 12px;
}
summary {
    font-weight: 500;
    color: var(--charcoal);
    font-size: 0.88rem;
    cursor: pointer;
}

/* ── Alerts ── */
.stAlert {
    border-radius: 12px !important;
    border-width: 1px !important;
}

/* ── Divider ── */
hr {
    border-color: var(--line) !important;
    margin: 1.5rem 0 !important;
}

/* ── Utility classes ── */
.page-header {
    margin-bottom: 1.5rem;
    padding-bottom: 0.75rem;
    border-bottom: 1px solid var(--line);
}
.page-header h1 {
    font-size: 1.45rem;
    font-weight: 600;
    color: var(--royal-blue);
    margin: 0;
    letter-spacing: -0.02em;
}
.page-header p {
    color: var(--muted);
    font-size: 0.85rem;
    margin: 4px 0 0 0;
}

.glass-card {
    background-color: var(--surface);
    border: 1px solid var(--line);
    border-radius: 16px;
    padding: 18px 20px;
    margin-bottom: 12px;
    box-shadow: var(--shadow);
}

.clean-card {
    background-color: var(--surface);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 14px 16px;
    box-shadow: var(--shadow);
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
.badge-success { background: #EAF1E7; color: #456242; border: 1px solid #C5D5BE; }
.badge-warning { background: #FFF4D8; color: #87651D; border: 1px solid #EAD59A; }
.badge-danger  { background: #FCEBE8; color: #9A4C43; border: 1px solid #EBC5BF; }
.badge-info    { background: var(--soft-blue); color: var(--royal-blue); border: 1px solid #C7D9E8; }
.badge-neutral { background: #F0F1EF; color: #626A64; border: 1px solid #D7DBD6; }

.user-card {
    background-color: var(--surface);
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 12px 14px;
}
.user-card-name {
    font-weight: 600;
    font-size: 0.9rem;
    color: var(--royal-blue);
}
.user-card-role {
    font-size: 0.72rem;
    color: var(--muted);
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-top: 2px;
}

.item-card {
    background-color: var(--surface);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 14px 16px;
    margin-bottom: 10px;
}
.item-card:hover {
    border-color: var(--soft-blue);
}

.stat-number {
    font-size: 1.8rem;
    font-weight: 600;
    color: var(--royal-blue);
    line-height: 1.2;
}
.stat-label {
    font-size: 0.72rem;
    color: var(--muted);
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
/* Authentication card layout */
.auth-card { max-width:520px; margin:1.5rem auto; padding:2rem; border:1px solid var(--line); border-radius:16px; background:var(--surface); box-shadow:0 16px 40px rgba(48,56,70,.08); }
.login-card-title { margin:8px 0 4px; color:var(--charcoal); font-size:1.7rem; font-weight:800; letter-spacing:-.04em; }
.login-card-subtitle { margin-bottom:20px; color:var(--muted); font-size:.88rem; }
.auth-divider { margin:18px 0 8px; color:var(--muted); font-size:.72rem; text-align:center; }
.auth-switch-text { margin:18px 0 8px; color:var(--muted); font-size:.8rem; text-align:center; }
.auth-card .stButton > button, .auth-card .stFormSubmitButton > button { min-height:44px; border-radius:10px; font-weight:700; }
/* Authentication screen */
.auth-visual { min-height:560px; display:flex; flex-direction:column; justify-content:space-between; padding:34px; border-radius:20px; color:#fff; background:var(--royal-blue); box-shadow:0 18px 42px rgba(53,92,138,.18); }
.auth-visual-brand { font-size:1rem; font-weight:800; letter-spacing:-.03em; }
.auth-visual-kicker { margin-bottom:14px; color:var(--soft-blue); font-size:.68rem; font-weight:800; letter-spacing:.13em; }
.auth-visual h1 { margin:0 0 15px; color:#fff; font-size:clamp(2rem,4vw,3.1rem); line-height:1.08; letter-spacing:-.06em; }
.auth-visual p { color:#E7F1F8; font-size:.92rem; }
.auth-visual-points { margin-top:25px; color:#F3F7FA; font-size:.82rem; font-weight:600; line-height:2; }
.auth-visual small { color:#DCEAF4; font-size:.72rem; }
.auth-form-heading { margin-bottom:20px; }
.auth-logo { margin-bottom:26px; color:var(--royal-blue); font-weight:800; letter-spacing:-.03em; }
.auth-form-heading h2 { margin:0 0 6px; color:var(--charcoal); font-size:2rem; letter-spacing:-.05em; }
.auth-form-heading p { margin:0; color:var(--muted); font-size:.88rem; }
.auth-divider { margin:18px 0 8px; color:var(--muted); font-size:.72rem; text-align:center; }
.auth-switch-text { margin:18px 0 8px; color:var(--muted); font-size:.8rem; text-align:center; }
@media (max-width: 850px) { .auth-visual { min-height:250px; padding:24px; margin-bottom:8px; } .auth-visual h1 { font-size:2rem; } }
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
                <rect width="40" height="40" rx="11" fill="#355C8A"/>
                <path d="M9 12.5c4.2-.8 7.8-.1 11 2.2v14c-3.2-2.3-6.8-3-11-2.2zm22 0c-4.2-.8-7.8-.1-11 2.2v14c3.2-2.3 6.8-3 11-2.2z" fill="none" stroke="#fff" stroke-width="2" stroke-linejoin="round"/>
                <path d="M20 15v14" stroke="#fff" stroke-width="2"/>
            </svg>
            <div style="font-weight:700;font-size:0.9rem;line-height:1.2;color:#355C8A;">
                School Resource Hub
                <div style="font-size:0.65rem;letter-spacing:0.08em;font-weight:600;margin-top:3px;">ITEM BORROWING SYSTEM</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        st.markdown("""
        <div style="padding:12px;margin-bottom:12px;border:1px solid #E7E9ED;border-radius:12px;background:#fff;">
            <div style="font-size:0.76rem;font-weight:700;color:#303846;margin-bottom:3px;">Support &amp; Inquiries</div>
            <div style="font-size:0.68rem;color:#858B95;margin-bottom:8px;">For assistance, please contact us:</div>
            <div style="font-size:0.72rem;line-height:1.6;color:#475569;">
                <div><span style="font-weight:600;">Telephone</span><br>
                    <a href="tel:+639171234567" style="color:#355C8A;text-decoration:none;">+63 917 123 4567</a></div>
                <div style="margin-top:5px;"><span style="font-weight:600;">Email</span><br>
                    <a href="mailto:schoolsupport@gmail.com" style="color:#355C8A;text-decoration:none;">schoolsupport@gmail.com</a></div>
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
