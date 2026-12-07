"""ডিজাইন কিট — theme, text, news and sources for designers (West Bengal first)."""
import streamlit as st

from app import ui
from newsroom.textutils import to_bn_digits

s, db = ui.settings(), ui.db()
st.title("🎨 ডিজাইন কিট")
st.caption("পোস্টার আপনি নিজে ডিজাইন করবেন — এখানে প্রতিটি খবরের থিম (রং, লেআউট, ছবির নিয়ম), পোস্টারের লেখা, "
           "খবর ও সূত্র একসঙ্গে পাবেন। পশ্চিমবঙ্গের খবর আগে।")
ui.mode_banner()

stories = db.list_stories(status=["new", "draft", "approved"], limit=300)
if not stories:
    st.info("কোনো খবর নেই। ড্যাশবোর্ড থেকে 'এখনই নিউজ চেক করুন' চাপুন।")
    st.stop()


def _prio(x):
    return int(((x.get("score_breakdown") or {}).get("priority") or {}).get("points", 0))


rank = {"west_bengal": 0, "india": 1}
stories.sort(key=lambda x: (rank.get(x["region"], 2), -_prio(x), -x["score"]))
REGION_ICON = {"west_bengal": "🟥", "india": "🇮🇳"}
ids = [x["id"] for x in stories]
current = st.session_state.get("story_id")
story_id = st.selectbox(
    "খবর বেছে নিন", ids, index=ids.index(current) if current in ids else 0,
    format_func=lambda i: next(f"{REGION_ICON.get(x['region'], '🌍')} [{to_bn_digits(x['score'])}] {x['title'][:70]}"
                               + (" ✅" if x["status"] == "approved" else "") for x in stories if x["id"] == i))
st.session_state["story_id"] = story_id
story = db.get_story(story_id)
st.markdown(f"### {story['title']}")
st.markdown(ui.story_meta_html(story), unsafe_allow_html=True)
if st.button("✍️ লেখা বদলাতে / অনুমোদন করতে রিভিউ পেজে যান →"):
    ui.open_story(story_id)
ui.render_kit(s, db, story_id, key="kitpage")
