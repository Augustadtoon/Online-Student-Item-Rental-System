"""Streamlit wrapper for the local Firebase browser authentication component."""

from pathlib import Path

import streamlit.components.v1 as components


firebase_auth_component = components.declare_component(
    "firebase_auth",
    path=str(Path(__file__).resolve().parents[1] / "components" / "firebase_auth"),
)
