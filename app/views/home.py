import streamlit as st

from app import ui
from newsroom.pipeline import run_cycle
from newsroom.textutils import age_text_bn, to_bn_digits

s, db = ui.settings(), ui.db()
st.title("📰 G Media AI Newsroom")
st.caption("G Eye ও G Bangla-র জন্য নিউজ মনিটরিং, যাচাই-সহায়তা ও কনটেন্ট স্টুডিও")
ui.mode_banner()

counts = db.story_counts()
high_risk = len(db.list_stories(status=["new", "draft"], verification="high_risk"))
ui.stat_row([("🆕 নতুন", counts.get("new", 0)), ("✏️ খসড়া", counts.get("draft", 0)),
             ("✅ অনুমোদিত", counts.get("approved", 0)), ("🔴 উচ্চ ঝুঁকি", high_risk)])

col_a, col_b = st.columns([1, 2])
with col_a:
    if st.button("🔄 এখনই নিউজ চেক করুন", type="primary", width="stretch"):
        with st.spinner("সূত্রগুলো দেখা হচ্ছে…"):
            report = run_cycle(s, db)
        st.success(report.summary_bn())
        for err in report.errors:
            st.warning(err)
with col_b:
    runs = db.recent_runs(1)
    if runs:
        r = runs[0]
        st.info(f"শেষ চেক: {age_text_bn(r['started_at'])} · নতুন {to_bn_digits(r['new_articles'])}টি · "
                f"ডুপ্লিকেট {to_bn_digits(r['duplicates'])}টি · স্বয়ংক্রিয় চেক প্রতি "
                f"{to_bn_digits(s.fetch_interval_minutes)} মিনিটে (worker চালু থাকলে)")
    else:
        st.info("এখনও কোনো চেক হয়নি। উপরের বোতাম চাপুন বা worker চালু করুন।")

st.subheader("🔥 শীর্ষ খবর (রিভিউ বাকি)")
stories = db.list_stories(status=["new", "draft"], limit=8)
if not stories:
    st.write("কোনো খবর নেই।")
for story in stories:
    with st.container(border=True):
        st.markdown(f"**{story['title']}**")
        st.markdown(ui.story_meta_html(story), unsafe_allow_html=True)
        if st.button("রিভিউ করুন →", key=f"home_open_{story['id']}"):
            ui.open_story(story["id"])

st.caption("স্কোর শুধু সম্পাদকীয় অগ্রাধিকার; ভাইরাল বা মনিটাইজেশনের নিশ্চয়তা নয়। "
           "এই সিস্টেম কখনও Facebook/Instagram/YouTube-এ নিজে থেকে পোস্ট করে না।")
