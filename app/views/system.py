import streamlit as st

from app import ui
from newsroom.ai import provider_status_bn
from newsroom.ai.cost import check_budget
from newsroom.fetcher import fetch_feed, load_sources
from newsroom.poster import bengali_shaping_available
from newsroom.priorities import Priorities, load_priorities, save_priorities
from newsroom.security import mask_secret
from newsroom.textutils import age_text_bn, bn_datetime

s, db = ui.settings(), ui.db()
st.title("⚙️ সিস্টেম")
ui.mode_banner()

st.subheader("মোড ও নিরাপত্তা")
st.write(f"- অ্যাপ মোড: **{s.app_mode}** · খবরের উৎস: **{s.news_source_mode}** · "
         f"প্রতি **{s.fetch_interval_minutes}** মিনিটে চেক")
st.write(f"- AI: {provider_status_bn(s)}")
st.write(f"- Anthropic API key: {mask_secret(s.anthropic_api_key)}")
st.write(f"- ড্যাশবোর্ড পাসওয়ার্ড: {'সেট করা আছে ✅' if s.dashboard_password else 'নেই ⚠️ (অনলাইনে চালানোর আগে অবশ্যই দিন)'}")
if not bengali_shaping_available():
    st.error("⚠️ libraqm পাওয়া যায়নি — পোস্টারে বাংলা যুক্তাক্ষর ভেঙে যেতে পারে। README-র 'সমস্যা সমাধান' অংশ দেখুন।")
st.caption("সব সেটিং `.env` ফাইল থেকে আসে। API key কখনও ডেটাবেসে বা লগে রাখা হয় না।")

st.subheader("💰 AI খরচ নিয়ন্ত্রণ")
b = check_budget(db, s)
c1, c2, c3 = st.columns(3)
c1.metric("আজকের খরচ", f"${b.spent_today:.3f}", help=f"দৈনিক সীমা ${s.ai_daily_budget_usd:.2f}")
c2.metric("এই মাসের খরচ", f"${b.spent_month:.3f}", help=f"মাসিক সীমা ${s.ai_monthly_budget_usd:.2f}")
c3.metric("আজকের AI কল", f"{b.calls_today}/{s.ai_max_calls_per_day}")
st.caption("বাজেট শেষ হলে পেইড AI কল স্বয়ংক্রিয়ভাবে বন্ধ হয়ে যায়। কনটেন্ট শুধু আপনি বোতাম চাপলে তৈরি হয় — স্বয়ংক্রিয় নয়।")

st.subheader("🕒 সাম্প্রতিক চেক")
for r in db.recent_runs(10):
    errs = r["errors"] or []
    st.write(f"{'⚠️' if errs else '✅'} {bn_datetime(r['started_at'], s.timezone)} · {r['mode']} · "
             f"নতুন {r['new_articles']} · ডুপ্লিকেট {r['duplicates']} · নতুন খবর {r['new_stories']} · অ্যালার্ট {r['alerts']}")
    for e in errs[:3]:
        st.caption(e)

st.subheader("👥 নেতা-মন্ত্রীর তালিকা (অগ্রাধিকার)")
st.caption("এই তালিকার নাম বা শব্দ থাকলে খবরটি আগে আসে: পশ্চিমবঙ্গের নেতা-মন্ত্রী ও রাজনীতি সবার আগে, তারপর জাতীয়। "
           "পদ বদলায় — তাই শুধু নাম রাখুন এবং তালিকা নিয়মিত হালনাগাদ করুন।")
pr = load_priorities(s)


def _people_text(people):
    return "\n".join(" | ".join([p["name"]] + [a for a in p["aliases"] if a != p["name"]]) for p in people)


def _parse_people(text):
    out = []
    for line in text.splitlines():
        parts = [x.strip() for x in line.split("|") if x.strip()]
        if parts:
            out.append({"name": parts[0], "aliases": list(dict.fromkeys(parts))})
    return out


with st.expander("✏️ তালিকা দেখুন / বদলান"):
    st.markdown("প্রতি লাইনে একজন: **নাম | অন্য বানান | English spelling**  \n"
                "যেমন: `মমতা বন্দ্যোপাধ্যায় | মমতা ব্যানার্জি | Mamata Banerjee`  \n"
                "শুধু 'মমতা', 'রাহুল'-এর মতো ছোট নাম দেবেন না — অন্য খবরেও মিলে যাবে।")
    with st.form("priorities_form"):
        wb_people = st.text_area("🟥 পশ্চিমবঙ্গের নেতা-মন্ত্রী", _people_text(pr.west_bengal_people), height=220)
        wb_words = st.text_area("🟥 পশ্চিমবঙ্গের রাজনীতির শব্দ (প্রতি লাইনে একটি)",
                                "\n".join(pr.west_bengal_politics_keywords), height=150)
        nat_people = st.text_area("🇮🇳 জাতীয় নেতা", _people_text(pr.national_people), height=200)
        nat_words = st.text_area("🇮🇳 জাতীয় রাজনীতির শব্দ — যখন যেটা গুরুত্বপূর্ণ (যেমন কোনো রাজ্যের নির্বাচন)",
                                 "\n".join(pr.national_politics_keywords), height=150)
        if st.form_submit_button("💾 তালিকা সংরক্ষণ করুন", type="primary"):
            new = Priorities.from_dict({
                "points": pr.points,
                "west_bengal_people": _parse_people(wb_people),
                "national_people": _parse_people(nat_people),
                "west_bengal_politics_keywords": [w.strip() for w in wb_words.splitlines() if w.strip()],
                "west_bengal_only_keywords": pr.west_bengal_only_keywords,
                "national_politics_keywords": [w.strip() for w in nat_words.splitlines() if w.strip()],
            })
            save_priorities(s, new)
            st.success("সংরক্ষিত হয়েছে। নতুন খবরে এখন থেকে এই তালিকা ব্যবহার হবে।")
    st.caption(f"এখন ব্যবহৃত ফাইল: {pr.source_file}")

st.subheader("📡 খবরের সূত্র (RSS)")
sources = load_sources(s.sources_file)
states = {x["source_id"]: x for x in db.all_feed_states()}
for src in sources:
    st_ = states.get(src.id, {})
    status = "❌ " + st_["last_error"][:80] if st_.get("last_error") else (
        "✅ " + age_text_bn(st_["last_ok_at"]) if st_.get("last_ok_at") else "— পরীক্ষা হয়নি")
    st.write(f"{'🟢' if src.enabled else '⚪'} **{src.name}** (স্তর {src.reliability}) · {status}")
if st.button("🔌 সব ফিড পরীক্ষা করুন (ইন্টারনেট লাগবে, বিনামূল্যে)"):
    for src in sources:
        try:
            items = fetch_feed(src, db)
            st.success(f"{src.name}: {len(items)}টি আইটেম")
        except Exception as exc:
            db.save_feed_state(src.id, last_error=f"{type(exc).__name__}: {str(exc)[:150]}")
            st.error(f"{src.name}: {type(exc).__name__}")
st.caption("ফিডের তালিকা বদলাতে `config/sources.yaml` ফাইল এডিট করুন। লাইভ RSS চালু করতে `.env`-এ NEWS_SOURCE_MODE=rss দিন।")

st.subheader("📜 নীতিমালা (প্রকাশের আগে মিলিয়ে নিন)")
st.markdown("""
- Meta Community Standards: https://transparency.meta.com/policies/community-standards/
- Meta-র মনিটাইজেশন ও কনটেন্ট নীতি: Meta Business Help Center-এ "Partner Monetization Policies" ও "Content Monetization Policies"
- AI কনটেন্ট লেবেলিং: Meta-র "AI info" লেবেল সংক্রান্ত নির্দেশিকা (বাস্তবসম্মত AI ছবি/ভিডিওতে প্রকাশ বাধ্যতামূলক)
- বিস্তারিত চেকলিস্ট: প্রজেক্টের `docs/COMPLIANCE.md`

নীতিগুলো সময়ের সঙ্গে বদলায় — সর্বশেষ সংস্করণ Meta-র অফিসিয়াল সাইটে দেখে নিন।
""")
