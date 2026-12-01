"""Login, registration, and password recovery screens."""

import streamlit as st

from backend.auth import (
    admin_exists,
    complete_password_reset,
    create_initial_admin,
    issue_session_token,
    login_user,
    login_with_firebase_token,
    register_user,
    request_password_reset,
)
from backend.firebase import (
    firebase_browser_auth_enabled,
    firebase_web_is_configured,
    get_web_config,
    send_firebase_password_reset,
)
from backend.firebase_component import firebase_auth_component
from backend.notification_delivery import is_smtp_configured


def go(page: str) -> None:
    st.session_state["auth_page"] = page
    st.rerun()


def firebase_login_options() -> None:
    """Render Google and phone authentication and create a local app session."""
    st.markdown('<div class="auth-divider">OR USE FIREBASE AUTHENTICATION</div>', unsafe_allow_html=True)
<<<<<<< HEAD
<<<<<<< HEAD
        if not firebase_browser_auth_enabled():
=======
    if not firebase_browser_auth_enabled():
>>>>>>> d660f16 (Fix Firebase component loading)
        st.caption(
            "Google and phone sign-in are disabled for this deployment. "
            "Use the native account login above."
        )
        return
<<<<<<< HEAD

=======
>>>>>>> d660f16 (Fix Firebase component loading)
    if not firebase_web_is_configured():
        st.info(
            "Google and phone sign-in are not enabled yet. Add the Firebase Web "
            "settings to .streamlit/secrets.toml, then restart Streamlit."
        )
        return

    result = firebase_auth_component(
        config=get_web_config(),
        key="firebase_auth_login",
        default=None,
    )
    if not isinstance(result, dict) or not result.get("id_token"):
        return

    ok, user_or_message = login_with_firebase_token(result["id_token"])
    if not ok:
        st.error(user_or_message)
        return

    token = issue_session_token(user_or_message["user_id"])
    st.session_state.user = user_or_message
    st.session_state["session_token"] = token
    st.session_state["post_login_redirect"] = True
    st.query_params["session"] = token
    st.rerun()


def header(title: str, subtitle: str) -> tuple:
    left, right = st.columns([1, 1.35], gap="large")
    with left:
        st.markdown("""
        <div class="auth-visual">
          <div class="auth-visual-brand">📚 OSBIM </div>
          <div><div class="auth-visual-kicker">SCHOOL ITEM BORROWING SYSTEM</div>
          <h1>Make every school resource count.</h1>
          <p>Find what you need, reserve it with confidence, and keep every return on track.</p>
          <div class="auth-visual-points">✓ Live inventory visibility<br>✓ Clear approval tracking<br>✓ Helpful due-date reminders</div></div>
          <small>© 2026 SchoolBorrow</small>
        </div>
        """, unsafe_allow_html=True)
    with right:
        st.markdown(f'<div class="auth-form-heading"><div class="auth-logo">📚 SchoolBorrow</div><h2>{title}</h2><p>{subtitle}</p></div>', unsafe_allow_html=True)
    return left, right


def login_page() -> None:
    _, form = header("Welcome back", "Sign in to your account")
    with form:
        with st.form("login_form"):
            username = st.text_input(
                "Username, email, or school ID",
                placeholder="Enter your Name",
            )
            password = st.text_input("Password", type="password", placeholder="Enter your password")
            submitted = st.form_submit_button("Log In", type="primary", use_container_width=True)
        st.caption("Use the identifier connected to your school account.")
        firebase_login_options()
        if st.button("Forgot password?", key="forgot_link", use_container_width=True):
            go("firebase_forgot")
        st.markdown('<div class="auth-switch-text">Don\'t have an account?</div>', unsafe_allow_html=True)
        if st.button("Sign up", key="signup_link", use_container_width=True):
            go("register")
        if not admin_exists():
            st.markdown('<div class="auth-switch-text">First-time system setup</div>', unsafe_allow_html=True)
            if st.button("Set up administrator", key="admin_setup_link", use_container_width=True):
                go("admin")
    if submitted:
        if not username.strip() or not password:
            st.error("Please enter both your email / ID and password.")
        else:
            ok, result = login_user(username.strip(), password)
            if ok:
                token = issue_session_token(result["user_id"])
                st.session_state.user = result
                st.session_state["session_token"] = token
                st.session_state["post_login_redirect"] = True
                st.query_params["session"] = token
                st.rerun()
            else:
                st.error(result)


def register_page() -> None:
    _, form = header("Create your account", "Join your school’s simpler way to borrow.")
    with form:
        role = st.radio("Account type", ["Student"], horizontal=True, label_visibility="collapsed")
        with st.form("register_form"):
            name = st.text_input("Full name", placeholder="Enter Full Name")
            username = st.text_input("Username", placeholder="Choose a username")
            school_id = st.text_input("Student", placeholder="Enter Student Number")
            email = st.text_input("Email address", placeholder="name@gmail.com")
            department = st.text_input("Grade / Section or Department (Optional)")
            phone = st.text_input("Phone number", placeholder="09XX XXX XXXX")
            password = st.text_input("Password", type="password", placeholder="At least 8 characters")
            if password:
                score = sum((len(password) >= 8, any(c.isupper() for c in password), any(c.isdigit() for c in password), any(not c.isalnum() for c in password)))
                st.progress(score / 4, text=f"Password strength: {score}/4")
            confirm = st.text_input("Confirm password", type="password") 
            agree = st.checkbox("I agree to the Borrowing Rules and school policies")
            submitted = st.form_submit_button("Create Account", type="primary", use_container_width=True)
        if submitted:
            selected_role = "Teacher" if "Teacher" in role else "Student"
            if not all((name.strip(), username.strip(), email.strip(), password, confirm)):
                st.error("Please complete all required fields.")
            elif password != confirm:
                st.error("Passwords do not match.")
            elif len(password) < 8:
                st.error("Password must be at least 8 characters.")
            elif not agree:
                st.warning("You must agree to the Borrowing Rules.")
            else:
                ok, message = register_user(name.strip(), username.strip(), password, selected_role, school_id.strip(), department.strip(), phone.strip(), email.strip())
                if ok:
                    st.success(message)
                else:
                    st.error(message)
        st.markdown('<div class="auth-switch-text">Already have an account?</div>', unsafe_allow_html=True)
        if st.button("Back to Log In", key="register_login", use_container_width=True):
            go("login")


def firebase_forgot_password_page():
    _, form = header(
        "Reset your password",
        "We'll send a password reset link to your email."
    )

    with form:
        with st.form("firebase_forgot_password_form"):
            email = st.text_input(
                "Registered email address",
                placeholder="name@gmail.com"
            )

            submitted = st.form_submit_button(
                "Send Reset Link",
                type="primary",
                use_container_width=True
            )

        if submitted:
            if not email.strip():
                st.error("Please enter your email address.")
            else:
                ok, message = send_firebase_password_reset(email)

                if ok:
                    st.success(message)
                    st.info(
                        "Check your inbox and follow the password "
                        "reset link from Firebase."
                    )
                else:
                    st.error(message)

        if st.button(
            "Back to Log In",
            key="firebase_forgot_login",
            use_container_width=True
        ):
            go("login")

def forgot_page() -> None:
    _, form = header("Forgot your password?", "Enter your details and we’ll send a verification code.")
    with form:
        smtp_ready = is_smtp_configured()
        stage = st.session_state.get("forgot_stage", "request")
        if stage == "request":
            with st.form("forgot_request_form"):
                username = st.text_input("Username", placeholder="Enter your username")
                email = st.text_input("Registered email address", placeholder="username@gmail.com")
                phone = st.text_input("Registered phone number", placeholder="09XX XXX XXXX") if not smtp_ready else ""
                submitted = st.form_submit_button("Send Reset Code", type="primary", use_container_width=True)
            if submitted:
                ok, message, demo_code = request_password_reset(username, email, phone)
                if ok:
                    st.session_state.update(forgot_stage="verify", reset_username=username.strip())
                    st.rerun()
                st.error(message)
        else:
            st.info(f"Resetting password for **{st.session_state.get('reset_username', '')}**")
            with st.form("forgot_verify_form"):
                code = st.text_input("6-digit verification code", max_chars=6)
                new_password = st.text_input("New password", type="password")
                confirm = st.text_input("Confirm new password", type="password")
                submitted = st.form_submit_button("Reset Password", type="primary", use_container_width=True)
            if submitted:
                ok, message = complete_password_reset(st.session_state.get("reset_username", ""), code, new_password, confirm)
                if ok:
                    st.success(message)
                    st.session_state["forgot_stage"] = "request"
                else:
                    st.error(message)
            if st.button("Start over", key="reset_start_over", use_container_width=True):
                st.session_state["forgot_stage"] = "request"
                st.rerun()
        st.markdown('<div class="auth-switch-text">Remembered your password?</div>', unsafe_allow_html=True)
        if st.button("Back to Log In", key="forgot_login", use_container_width=True):
            go("login")


def admin_page() -> None:
    _, form = header("Set up your administrator account", "Create the first system administrator.")
    with form:
        with st.form("admin_setup_form"):
            name = st.text_input("Full name")
            username = st.text_input("Username")
            email = st.text_input("Email address")
            password = st.text_input("Password", type="password")
            confirm = st.text_input("Confirm password", type="password")
            submitted = st.form_submit_button("Create Administrator", type="primary", use_container_width=True)
        if submitted:
            if password != confirm:
                st.error("Passwords do not match.")
            elif len(password) < 10:
                st.error("Administrator password must be at least 10 characters.")
            else:
                ok, message = create_initial_admin(name.strip(), username.strip(), password, email.strip())
                if ok:
                    st.success(message)
                    go("login")
                else:
                    st.error(message)


page = st.session_state.setdefault("auth_page", "login")
if page == "register":
    register_page()
elif page == "forgot":
    forgot_page()
elif page == "firebase_forgot":
    firebase_forgot_password_page()
elif page == "admin" and not admin_exists():
    admin_page()
else:
    login_page()
