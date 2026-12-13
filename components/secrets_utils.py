"""Secret lookup helper supporting .env/environment variables and Streamlit secrets."""

from __future__ import annotations

import os
from dotenv import load_dotenv

load_dotenv()


def get_secret(name: str) -> str | None:
    """Return secret from environment variables or st.secrets without raising on import."""
    value = os.getenv(name)
    if value:
        return value
    try:
        import streamlit as st

        if name in st.secrets:
            secret_val = st.secrets[name]
            return str(secret_val) if secret_val else None
    except Exception:
        pass
    return None
