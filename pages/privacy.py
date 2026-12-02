"""Public privacy policy page (Google requires one to publish the sign-in app)."""
import streamlit as st

st.set_page_config(page_title="KPS Agent - Privacy", page_icon="🔒")
st.title("KPS Agent — Privacy policy")
st.markdown(
    """
**KPS Agent** is a personal assistant used only by its owner. It is not offered to the public.

**What it accesses**
- Google Calendar: to show, create, move and cancel the owner's events.
- Google Drive (only files this app creates): to keep the owner's "PhD Progress Log" sheet.
- A published Outlook calendar link (read-only), if the owner adds one.

**How data is used**
- Calendar data is used only to answer the owner's requests inside this app.
- Requests are processed by the Google Gemini API to understand what the owner asked.
- No data is sold, shared with third parties, or used for advertising.
- Nothing is stored except the owner's PhD log sheet in the owner's own Google Drive.

**Removing access**
The owner can remove access at any time at https://myaccount.google.com/permissions.

**Contact**: the app owner, via the support email shown on the Google sign-in screen.
"""
)
