"""Settings: read from Streamlit secrets (.streamlit/secrets.toml or the
Streamlit Cloud "Secrets" box), falling back to environment variables.

In PUBLIC_MODE, personal settings (Gemini key, Outlook link, PhD sheet) come ONLY from the signed-in
person's own saved settings — never from the app owner's secrets.
"""
import os


def get(key, default=None):
    from . import session

    if session.public_mode():
        if key in session.USER_SETTING_KEYS:
            return session.get(key, default)
        if key in ("GOOGLE_REFRESH_TOKEN", "MS_REFRESH_TOKEN", "APP_PASSWORD", "contacts"):
            return default  # owner-only settings are never used for other people
    try:
        import streamlit as st

        if key in st.secrets:
            return st.secrets[key]
    except Exception:
        pass
    return os.environ.get(key, default)


def timezone_name():
    return get("TIMEZONE", "Asia/Kolkata")
