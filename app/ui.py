"""Shared helpers for the Streamlit dashboard."""
from __future__ import annotations

import html

import streamlit as st

from newsroom.categorize import CATEGORY_LABELS_BN, REGION_LABELS_BN
from newsroom.config import load_settings
from newsroom.db import Database
from newsroom.scoring import priority_label_bn
from newsroom.security import check_password
from newsroom.textutils import age_text_bn, to_bn_digits
from newsroom.verification import STATUS_ICONS, STATUS_LABELS_BN

STORY_STATUS_BN = {
    "new": "🆕 নতুন", "draft": "✏️ খসড়া", "approved": "✅ অনুমোদিত",
    "rejected": "❌ বাতিল", "archived": "🗄️ আর্কাইভ",
}

CSS = """
<style>
/* Mobile-friendly tweaks */
.block-container {padding-top: 1.2rem; padding-bottom: 4rem; max-width: 1100px;}
div.stButton > button, div.stDownloadButton > button {min-height: 2.8rem; font-weight: 600;}
@media (max-width: 640px) {
  .block-container {padding-left: 0.7rem; padding-right: 0.7rem;}
  div.stButton > button, div.stDownloadButton > button {width: 100%;}
  h1 {font-size: 1.5rem !important;} h2 {font-size: 1.25rem !important;} h3 {font-size: 1.1rem !important;}
}
.gm-badge {display:inline-block; padding:2px 10px; border-radius:999px; font-size:0.85rem;
           font-weight:600; margin:2px 4px 2px 0; white-space:nowrap;}
.gm-score-hi {background:#c8102e; color:#fff;} .gm-score-mid {background:#f4b400; color:#111;}
.gm-score-lo {background:#e0e0e0; color:#111;} .gm-muted {color:#777; font-size:0.85rem;}
.gm-banner {padding:10px 14px; border-radius:10px; background:#fff4cc; color:#5a4500;
            border:1px solid #f0d27a; margin-bottom:12px; font-size:0.95rem;}
.gm-quote {border-left:5px solid #c8102e; background:#fff5f5; padding:10px 14px; border-radius:8px;
            margin:6px 0 10px; font-size:1.08rem; font-weight:600; color:#1d1d1f; line-height:1.55;}
.gm-quote .gm-who {display:block; margin-top:4px; font-weight:700; color:#c8102e; font-size:0.92rem;}
.gm-quote .gm-src {display:block; font-weight:400; color:#777; font-size:0.8rem;}
.gm-section {margin:14px 0 4px; padding:6px 12px; border-radius:8px; background:#1d1d1f; color:#fff;
             font-weight:700; font-size:1.02rem;}
.gm-hl {display:inline-block; padding:2px 10px; border-radius:999px; background:#ffe3e3; color:#8a0016;
        font-size:0.85rem; font-weight:700; margin:2px 0;}
</style>
"""


def setup_page() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def settings():
    s = load_settings()
    s.ensure_dirs()
    return s


def db() -> Database:
    s = settings()
    key = f"_db_{s.db_path}"
    if key not in st.session_state:
        st.session_state[key] = Database(s.db_path)
    return st.session_state[key]


def password_gate() -> bool:
    expected = settings().dashboard_password
    if not expected or st.session_state.get("_auth_ok"):
        return True
    st.title("🔒 G Media AI Newsroom")
    pw = st.text_input("ড্যাশবোর্ড পাসওয়ার্ড", type="password")
    if st.button("প্রবেশ করুন"):
        if check_password(pw, expected):
            st.session_state["_auth_ok"] = True
            st.rerun()
        else:
            st.error("পাসওয়ার্ড ভুল")
    return False


def mode_banner() -> None:
    s = settings()
    if s.is_test_mode:
        src = "নমুনা ডেটা (আসল খবর নয়)" if s.news_source_mode != "rss" else "RSS ফিড"
        st.markdown(f"<div class='gm-banner'>🧪 <b>টেস্ট মোড</b> — উৎস: {src} · পেইড AI বন্ধ · "
                    "কিছুই স্বয়ংক্রিয়ভাবে সোশ্যাল মিডিয়ায় প্রকাশ হয় না।</div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='gm-banner'>🟢 <b>লাইভ মোড</b> — প্রতিটি কনটেন্ট প্রকাশের আগে মানব-অনুমোদন "
                    "বাধ্যতামূলক। প্রকাশ আপনি নিজে হাতে করবেন।</div>", unsafe_allow_html=True)


def score_badge(score: int) -> str:
    cls = "gm-score-hi" if score >= 70 else "gm-score-mid" if score >= 45 else "gm-score-lo"
    return f"<span class='gm-badge {cls}'>{to_bn_digits(score)}/১০০</span>"


def story_meta_html(story: dict) -> str:
    status = story["verification_status"]
    return (
        score_badge(story["score"])
        + f"<span class='gm-badge' style='background:#eef'>{STATUS_ICONS.get(status, '')} "
          f"{STATUS_LABELS_BN.get(status, status)}</span>"
        + f"<span class='gm-badge' style='background:#f3f3f3'>{CATEGORY_LABELS_BN.get(story['category'], '')}</span>"
        + f"<span class='gm-badge' style='background:#f3f3f3'>{REGION_LABELS_BN.get(story['region'], '')}</span>"
        + f"<span class='gm-badge' style='background:#f3f3f3'>{STORY_STATUS_BN.get(story['status'], '')}</span>"
        + ("<span class='gm-badge' style='background:#ffe08a'>নমুনা</span>" if story.get("is_sample") else "")
        + f"<br><span class='gm-muted'>{priority_label_bn(story['score'])} · "
          f"{to_bn_digits(story['source_count'])}টি সূত্র · প্রথম দেখা {age_text_bn(story['first_seen_at'])}</span>"
    )


def open_story(story_id: int) -> None:
    st.session_state["story_id"] = story_id
    st.switch_page("views/review.py")


def show_flag(flag: dict) -> None:
    severity, msg = flag.get("severity"), flag.get("message_bn", "")
    if severity == "high":
        st.error(msg, icon="🔴")
    elif severity == "warn":
        st.warning(msg, icon="⚠️")
    else:
        st.info(msg, icon="ℹ️")


def stat_row(items: list[tuple[str, int | str]]) -> None:
    """Compact stat tiles that stay in one row on phones."""
    cells = "".join(
        f"<div style='flex:1;min-width:70px;background:#f6f6f8;border-radius:10px;padding:8px 6px;"
        f"text-align:center'><div style='font-size:1.4rem;font-weight:700'>{to_bn_digits(v)}</div>"
        f"<div style='font-size:0.8rem;color:#555'>{label}</div></div>"
        for label, v in items)
    st.markdown(f"<div style='display:flex;gap:8px;flex-wrap:wrap;margin:6px 0 14px'>{cells}</div>",
                unsafe_allow_html=True)


def quote_html(text: str, speaker: str, source: str = "") -> str:
    """Highlighted verbatim quote card (all values escaped)."""
    src = f"<span class='gm-src'>সূত্র: {html.escape(source)}</span>" if source else ""
    return (f"<div class='gm-quote'>“{html.escape(text)}”"
            f"<span class='gm-who'>— {html.escape(speaker)}</span>{src}</div>")


def section_html(title: str) -> str:
    return f"<div class='gm-section'>{html.escape(title)}</div>"


def highlight_html(label: str, people: list[str] | None = None) -> str:
    who = f": {html.escape(', '.join(people))}" if people else ""
    return f"<span class='gm-hl'>{html.escape(label)}{who}</span>"
