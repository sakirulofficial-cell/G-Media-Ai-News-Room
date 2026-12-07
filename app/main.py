"""G Media AI Newsroom — dashboard entry point.

Run:  streamlit run app/main.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

st.set_page_config(page_title="G Media AI Newsroom", page_icon="📰", layout="wide",
                   initial_sidebar_state="collapsed")

from app import ui  # noqa: E402

ui.setup_page()
if not ui.password_gate():
    st.stop()

pages = [
    st.Page("views/home.py", title="ড্যাশবোর্ড", icon="🏠", default=True),
    st.Page("views/live.py", title="লাইভ আপডেট", icon="⏱️"),
    st.Page("views/quotes.py", title="নেতাদের বক্তব্য", icon="💬"),
    st.Page("views/queue.py", title="নিউজ কিউ", icon="📰"),
    st.Page("views/review.py", title="রিভিউ ও কনটেন্ট", icon="✍️"),
    st.Page("views/kit.py", title="ডিজাইন কিট", icon="🎨"),
    st.Page("views/brands.py", title="ব্র্যান্ড", icon="🎨"),
    st.Page("views/telegram_page.py", title="টেলিগ্রাম", icon="📨"),
    st.Page("views/system.py", title="সিস্টেম", icon="⚙️"),
]
st.navigation(pages, position="top").run()
