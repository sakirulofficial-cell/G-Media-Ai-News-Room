import streamlit as st

from app import ui
from newsroom.categorize import CATEGORY_LABELS_BN, REGION_LABELS_BN
from newsroom.verification import STATUS_LABELS_BN

s, db = ui.settings(), ui.db()
st.title("📰 নিউজ কিউ")
ui.mode_banner()

with st.expander("🔎 ফিল্টার", expanded=False):
    f1, f2 = st.columns(2)
    status = f1.multiselect("অবস্থা", list(ui.STORY_STATUS_BN), default=["new", "draft"],
                            format_func=ui.STORY_STATUS_BN.get)
    min_score = f2.slider("ন্যূনতম স্কোর", 0, 100, 0, step=5)
    f3, f4, f5 = st.columns(3)
    category = f3.selectbox("বিষয়", [None, *CATEGORY_LABELS_BN],
                            format_func=lambda k: "সব" if k is None else CATEGORY_LABELS_BN[k])
    region = f4.selectbox("অঞ্চল", [None, *REGION_LABELS_BN],
                          format_func=lambda k: "সব" if k is None else REGION_LABELS_BN[k])
    verification = f5.selectbox("যাচাই", [None, *STATUS_LABELS_BN],
                                format_func=lambda k: "সব" if k is None else STATUS_LABELS_BN[k])

stories = db.list_stories(status=status or None, min_score=min_score, category=category,
                          region=region, verification=verification)
st.caption(f"{len(stories)}টি খবর · স্কোর অনুযায়ী সাজানো")

for story in stories:
    with st.container(border=True):
        st.markdown(f"**{story['title']}**")
        st.markdown(ui.story_meta_html(story), unsafe_allow_html=True)
        articles = db.story_articles(story["id"])
        links = " · ".join(f"[{a['source_name']}]({a['url']})" for a in articles[:4])
        st.markdown(f"<span class='gm-muted'>সূত্র:</span> {links}", unsafe_allow_html=True)
        b1, b2 = st.columns(2)
        if b1.button("✍️ রিভিউ / কনটেন্ট", key=f"q_open_{story['id']}", width="stretch"):
            ui.open_story(story["id"])
        if story["status"] != "rejected":
            if b2.button("❌ বাতিল", key=f"q_rej_{story['id']}", width="stretch"):
                db.update_story(story["id"], status="rejected", editor_notes="কিউ থেকে বাতিল")
                st.rerun()
        elif b2.button("↩️ ফিরিয়ে আনুন", key=f"q_back_{story['id']}", width="stretch"):
            db.update_story(story["id"], status="new")
            st.rerun()
