import streamlit as st

from app import ui
from newsroom.digest import QUOTE_NOTE, format_plain, grouped
from newsroom.pipeline import run_cycle
from newsroom.textutils import age_text_bn, bn_datetime, to_bn_digits
from newsroom.verification import STATUS_ICONS, STATUS_LABELS_BN

s, db = ui.settings(), ui.db()
st.title("⏱️ লাইভ আপডেট")
st.caption(f"প্রতি {to_bn_digits(s.fetch_interval_minutes)} মিনিটে নতুন গুরুত্বপূর্ণ খবরের (স্কোর ≥ "
           f"{to_bn_digits(s.digest_min_score)}) শিরোনাম ও ছোট বিবরণ — টেলিগ্রামেও যায়। নতুন কিছু না থাকলে চুপ থাকে।")
ui.mode_banner()

if not s.digest_enabled:
    st.warning("আপডেট বুলেটিন বন্ধ আছে (.env-এ DIGEST_ENABLED=false)।")
if st.button("🔄 এখনই নতুন আপডেট দেখুন", type="primary"):
    with st.spinner("খবর দেখা হচ্ছে…"):
        report = run_cycle(s, db)
    if report.digest_items:
        st.success(f"{to_bn_digits(report.digest_items)}টি নতুন গুরুত্বপূর্ণ খবর পাওয়া গেছে।")
    else:
        st.info("গত চেকের পর নতুন গুরুত্বপূর্ণ খবর নেই।")

STATUS_BN = {"sent": "✅ টেলিগ্রামে পাঠানো হয়েছে", "dry_run": "🧪 টেলিগ্রাম বন্ধ (শুধু এখানে দেখা যাচ্ছে)",
             "error": "❌ টেলিগ্রামে পাঠানো যায়নি"}
digests = db.recent_digests(20)
if not digests:
    st.info("এখনও কোনো আপডেট তৈরি হয়নি। উপরের বোতাম চাপুন বা worker চালু রাখুন।")
for d in digests:
    with st.container(border=True):
        st.markdown(f"#### 🗞️ {bn_datetime(d['created_at'], s.timezone)} "
                    f"<span class='gm-muted'>({age_text_bn(d['created_at'])})</span>", unsafe_allow_html=True)
        st.caption(f"{STATUS_BN.get(d['status'], d['status'])} · {to_bn_digits(len(d['items']))}টি খবর"
                   + (f" · {d['detail']}" if d["detail"] else ""))
        for section, numbered in grouped(d["items"]):
            st.markdown(ui.section_html(section), unsafe_allow_html=True)
            for n, item in numbered:
                icon = "🔥" if item.get("urgent") else "🔹"
                st.markdown(f"{icon} **{to_bn_digits(n)}. {item['title']}**")
                if item.get("highlight"):
                    st.markdown(ui.highlight_html(item["highlight"], item.get("people")), unsafe_allow_html=True)
                st.markdown(
                    f"<span class='gm-muted'>📍 {item['place']} · 🏷️ {item['category']} · "
                    f"{STATUS_ICONS.get(item['verification'], '')} {STATUS_LABELS_BN.get(item['verification'], '')}"
                    f"</span>", unsafe_allow_html=True)
                st.write(item["short"])
                for q in item.get("quotes") or []:
                    st.markdown(ui.quote_html(q["text"], q["speaker"], q.get("source_name", "")), unsafe_allow_html=True)
                if item.get("theme"):
                    st.caption(f"🎨 থিম: {item['theme']}")
                c1, c2, c3 = st.columns([3, 1, 1])
                c1.markdown(f"🔗 [{item['source_name']}]({item['source_url']}) — "
                            f"{bn_datetime(item['published_at'], s.timezone)}")
                if c2.button("🎨 কিট", key=f"live_kit_{d['id']}_{item['story_id']}"):
                    st.session_state["story_id"] = item["story_id"]
                    st.switch_page("views/kit.py")
                if c3.button("রিভিউ →", key=f"live_{d['id']}_{item['story_id']}"):
                    ui.open_story(item["story_id"])
        if any(i.get("quotes") for i in d["items"]):
            st.caption(QUOTE_NOTE)
        with st.expander("📋 কপি করার জন্য পুরো লেখা"):
            st.code(format_plain(d["items"], s.timezone, d["created_at"]), language=None, wrap_lines=True)
st.caption("⚠️ এগুলো দলের ভেতরের খসড়া আপডেট। প্রকাশের আগে মূল সূত্রে যাচাই করে রিভিউ পেজে অনুমোদন করুন।")
