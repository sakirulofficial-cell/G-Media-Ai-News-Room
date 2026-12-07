"""নেতাদের বক্তব্য — highlighted verbatim quotes, West Bengal first."""
from datetime import timedelta

import streamlit as st

from app import ui
from newsroom.priorities import analyze, load_priorities
from newsroom.quotes import extract_quotes, speaker_label_bn
from newsroom.textutils import bn_datetime, to_bn_digits, utcnow

s, db = ui.settings(), ui.db()
st.title("💬 নেতাদের বক্তব্য")
st.caption("পশ্চিমবঙ্গের মুখ্যমন্ত্রী, বিধানসভা, নেতা-মন্ত্রীদের বক্তব্য সবার আগে, তারপর জাতীয় নেতারা। "
           "প্রতিটি উদ্ধৃতি সূত্রের লেখা থেকে হুবহু নেওয়া — কিছুই বানানো বা বদলানো হয় না।")
ui.mode_banner()

SECTIONS = {"west_bengal": "🟥 পশ্চিমবঙ্গ", "india": "🇮🇳 জাতীয়", "international": "🌍 আন্তর্জাতিক"}
c1, c2 = st.columns(2)
area = c1.radio("এলাকা", ["all", "west_bengal", "india"], horizontal=True,
                format_func={"all": "সব", "west_bengal": "পশ্চিমবঙ্গ", "india": "জাতীয়"}.get)
hours = c2.selectbox("সময়", [6, 24, 48], index=1, format_func=lambda h: f"গত {to_bn_digits(h)} ঘণ্টা")
only_leaders = st.checkbox("শুধু তালিকাভুক্ত নেতা-মন্ত্রীদের বক্তব্য", value=False,
                           help="তালিকা বদলাতে: সিস্টেম → নেতা-মন্ত্রীর তালিকা")

priorities = load_priorities(s)
since = (utcnow() - timedelta(hours=hours)).isoformat()
rows = []
for story in db.list_stories(status=["new", "draft", "approved"], limit=300):
    if (story.get("first_seen_at") or "") < since:
        continue
    if area != "all" and story["region"] != area:
        continue
    articles = db.story_articles(story["id"])
    quotes = extract_quotes(articles, priorities)
    if only_leaders:
        quotes = [q for q in quotes if q["level"]]
    if not quotes:
        continue
    text = " ".join(f"{a['title']} {a.get('summary', '')}" for a in articles)
    prio = analyze(text, story["region"], priorities)
    rows.append((story, quotes, prio))

region_rank = {"west_bengal": 0, "india": 1}
rows.sort(key=lambda r: (region_rank.get(r[0]["region"], 2), -r[2].points, -r[0]["score"]))
if not rows:
    st.info("এই সময়ের মধ্যে কোনো উদ্ধৃতি পাওয়া যায়নি। ড্যাশবোর্ড থেকে 'এখনই নিউজ চেক করুন' চাপুন।")

current = None
for story, quotes, prio in rows:
    section = SECTIONS.get(story["region"], SECTIONS["international"])
    if section != current:
        st.markdown(ui.section_html(section), unsafe_allow_html=True)
        current = section
    with st.container(border=True):
        st.markdown(f"**{story['title']}**")
        if prio.level:
            st.markdown(ui.highlight_html(prio.label_bn, prio.people), unsafe_allow_html=True)
        for k, q in enumerate(quotes):
            st.markdown(ui.quote_html(q["text"], speaker_label_bn(q),
                                      f"{q['source_name']} — {bn_datetime(q['published_at'], s.timezone)}"),
                        unsafe_allow_html=True)
            b1, b2, b3 = st.columns([2, 2, 1])
            b1.markdown(f"[🔗 মূল সূত্র খুলুন]({q['url']})")
            if b2.button("🖼️ উদ্ধৃতি কার্ড বানান", key=f"qc_{story['id']}_{k}"):
                st.session_state["quote_card_story"] = story["id"]
                st.session_state["quote_card_text"] = q["text"]
                ui.open_story(story["id"])
            if b3.button("রিভিউ →", key=f"qr_{story['id']}_{k}"):
                ui.open_story(story["id"])
st.caption("⚠️ বক্তার নাম স্বয়ংক্রিয়ভাবে সূত্রের লেখা থেকে নেওয়া। 'যাচাই করুন' লেখা থাকলে মূল সূত্র দেখে নিশ্চিত হোন। "
           "প্রকাশের আগে রিভিউ পেজে অনুমোদন বাধ্যতামূলক।")
