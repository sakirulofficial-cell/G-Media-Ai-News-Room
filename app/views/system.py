import streamlit as st

from app import ui
from newsroom.ai import provider_status_bn
from newsroom.ai.cost import check_budget
from newsroom.fetcher import fetch_feed, load_sources
from newsroom.poster import bengali_shaping_available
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
