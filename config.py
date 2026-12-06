import os

from dotenv import load_dotenv

load_dotenv()

# 1) environment variable / .env (local, Render, Docker)
API_KEY = os.getenv("GEMINI_API_KEY")

# 2) Streamlit Cloud secrets (only if the Streamlit app is used and streamlit is installed)
if not API_KEY:
    try:
        import streamlit as st
        API_KEY = st.secrets["GEMINI_API_KEY"]
    except Exception:
        API_KEY = None

# Model configuration
CHAT_MODEL = os.getenv("CHAT_MODEL", "gemini-2.5-flash")
EMBED_MODEL = os.getenv("EMBED_MODEL", "gemini-embedding-001")
