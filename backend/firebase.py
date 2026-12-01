"""Firebase Admin and Authentication helpers.

This module is intentionally separate from the existing SQLite data layer while
the application is being migrated. It provides one controlled entry point for
Firestore and Firebase Authentication credentials.
"""

from __future__ import annotations

from functools import lru_cache

import requests
import streamlit as st


def _secret(name: str, default: str = "") -> str:
    try:
        value = st.secrets.get(name, default)
    except Exception:
        # Firebase is optional during local development. Streamlit raises
        # when no secrets.toml exists, so treat missing configuration as empty.
        value = default
    return str(value).strip()


def get_web_config() -> dict[str, str]:
    """Return the public Firebase Web SDK configuration for the browser component."""
    return {
        "apiKey": _secret("FIREBASE_WEB_API_KEY"),
        "authDomain": _secret("FIREBASE_AUTH_DOMAIN"),
        "projectId": _secret("FIREBASE_PROJECT_ID"),
        "storageBucket": _secret("FIREBASE_STORAGE_BUCKET"),
        "messagingSenderId": _secret("FIREBASE_MESSAGING_SENDER_ID"),
        "appId": _secret("FIREBASE_APP_ID"),
    }


def firebase_web_is_configured() -> bool:
    """Return whether the browser-side Firebase Auth settings are complete."""
    return all(get_web_config().values())


<<<<<<< HEAD
<<<<<<< HEAD
=======
>>>>>>> d660f16 (Fix Firebase component loading)
def firebase_browser_auth_enabled() -> bool:
    """Return whether the external browser auth component is explicitly enabled.

    The Google/phone UI loads third-party browser assets. Keep it opt-in so a
    deployment with a restrictive proxy still has a working native login page.
    """
    return _secret("FIREBASE_BROWSER_AUTH_ENABLED", "false").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


<<<<<<< HEAD
=======
>>>>>>> 07983e5 (Update system features)
=======
>>>>>>> d660f16 (Fix Firebase component loading)
def firebase_is_configured() -> bool:
    """Return whether the required Firebase service-account settings exist."""
    return all(
        _secret(name)
        for name in (
            "FIREBASE_PROJECT_ID",
            "FIREBASE_CLIENT_EMAIL",
            "FIREBASE_PRIVATE_KEY",
        )
    )


@lru_cache(maxsize=1)
def get_firebase_app():
    """Initialize and cache the Firebase Admin application."""
    if not firebase_is_configured():
        raise RuntimeError(
            "Firebase is not configured. Add FIREBASE_PROJECT_ID, "
            "FIREBASE_CLIENT_EMAIL, and FIREBASE_PRIVATE_KEY to "
            ".streamlit/secrets.toml."
        )

    import firebase_admin
    from firebase_admin import credentials

    if firebase_admin._apps:
        return firebase_admin.get_app()

    private_key = _secret("FIREBASE_PRIVATE_KEY").replace("\\n", "\n")
    credential = credentials.Certificate(
        {
            "type": "service_account",
            "project_id": _secret("FIREBASE_PROJECT_ID"),
            "private_key": private_key,
            "client_email": _secret("FIREBASE_CLIENT_EMAIL"),
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    )
    return firebase_admin.initialize_app(credential)


def get_firestore_client():
    """Return the authenticated Firestore client."""
    from firebase_admin import firestore

    return firestore.client(get_firebase_app())


def verify_firebase_id_token(id_token: str) -> dict:
    """Verify a Firebase Authentication ID token and return its claims."""
    from firebase_admin import auth

    return auth.verify_id_token(id_token, app=get_firebase_app())


def create_firebase_user(email: str, password: str, display_name: str = "") -> dict:
    """Create an Email/Password Firebase Authentication user."""
    from firebase_admin import auth

    return auth.create_user(
        email=email.strip(),
        password=password,
        display_name=display_name.strip() or None,
        app=get_firebase_app(),
    )

def sign_in_with_password(email: str, password: str) -> dict:
    """Sign in through Firebase's documented Identity Toolkit REST endpoint."""
    api_key = _secret("FIREBASE_WEB_API_KEY")
    if not api_key:
        raise RuntimeError("FIREBASE_WEB_API_KEY is not configured.")

    response = requests.post(
        "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword",
        params={"key": api_key},
        json={"email": email.strip(), "password": password, "returnSecureToken": True},
        timeout=15,
    )
    if response.status_code >= 400:
        error = response.json().get("error", {}).get("message", "Firebase sign-in failed.")
        raise ValueError(error.replace("EMAIL_NOT_FOUND", "Invalid email or password").replace("INVALID_PASSWORD", "Invalid email or password"))
    return response.json()

<<<<<<< HEAD
<<<<<<< HEAD
=======
    def sign_in_with_password(email: str, password: str) -> dict:
        """Sign in through Firebase's documented Identity Toolkit REST endpoint."""
        api_key = _secret("FIREBASE_WEB_API_KEY")

    if not api_key:
        raise RuntimeError("FIREBASE_WEB_API_KEY is not configured.")

    response = requests.post(
        "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword",
        params={"key": api_key},
        json={
            "email": email.strip(),
            "password": password,
            "returnSecureToken": True
        },
        timeout=15,
    )

    if response.status_code >= 400:
        error = response.json().get(
            "error", {}
        ).get("message", "Firebase sign-in failed.")

        raise ValueError(
            error.replace(
                "EMAIL_NOT_FOUND", "Invalid email or password"
            ).replace(
                "INVALID_PASSWORD", "Invalid email or password"
            )
        )

    return response.json()

>>>>>>> 07983e5 (Update system features)
=======
>>>>>>> d660f16 (Fix Firebase component loading)

def send_firebase_password_reset(email: str) -> tuple[bool, str]:
    """Send a Firebase password reset email."""
    api_key = _secret("FIREBASE_WEB_API_KEY")

    if not api_key:
        return False, "Firebase API key is not configured."

    if not email.strip():
        return False, "Please enter your email address."

    try:
        response = requests.post(
            "https://identitytoolkit.googleapis.com/v1/accounts:sendOobCode",
            params={"key": api_key},
            json={
                "requestType": "PASSWORD_RESET",
                "email": email.strip()
            },
            timeout=15
        )

        data = response.json()

        if response.ok:
            return True, "Password reset email sent. Please check your inbox."

        error = data.get("error", {}).get("message", "")

        if error == "INVALID_EMAIL":
            return False, "Please enter a valid email address."

        return False, "Unable to send password reset email. Please try again."

    except requests.RequestException:
<<<<<<< HEAD
<<<<<<< HEAD
        return False, "Unable to connect to Firebase."
=======
        return False, "Unable to connect to Firebase."
>>>>>>> 07983e5 (Update system features)
=======
        return False, "Unable to connect to Firebase."
>>>>>>> d660f16 (Fix Firebase component loading)
