import streamlit as st

from app import ui
from newsroom.security import mask_secret
from newsroom.telegram import TelegramNotifier
from newsroom.textutils import bn_datetime

s, db = ui.settings(), ui.db()
st.title("📨 টেলিগ্রাম নোটিফিকেশন")
st.caption("টেলিগ্রাম শুধু আপনার টিমের ভেতরের অ্যালার্টের জন্য। এটি সোশ্যাল মিডিয়ায় কিছু প্রকাশ করে না।")

c1, c2, c3 = st.columns(3)
c1.metric("অবস্থা", "চালু ✅" if s.telegram_live else "ড্রাই-রান 🧪")
c2.metric("বট টোকেন", mask_secret(s.telegram_bot_token))
c3.metric("চ্যাট আইডি", s.telegram_chat_id or "(নেই)")
st.write(f"অ্যালার্ট পাঠানো হবে যখন স্কোর ≥ **{s.alert_min_score}**")

if st.button("🧪 টেস্ট মেসেজ পাঠান", type="primary"):
    res = TelegramNotifier(s, db).send_test()
    if res.get("ok"):
        st.success("পাঠানো হয়েছে" + (" (ড্রাই-রান: শুধু লগ হয়েছে)" if res.get("dry_run") else "। টেলিগ্রাম দেখুন।"))
    else:
        st.error(f"ব্যর্থ: {res.get('error')}")

with st.expander("📘 কীভাবে টেলিগ্রাম চালু করবেন (ধাপে ধাপে)", expanded=not s.telegram_live):
    st.markdown("""
1. টেলিগ্রামে **@BotFather** খুঁজে খুলুন → `/newbot` লিখুন → নাম দিন → একটি **বট টোকেন** পাবেন।
2. আপনার টিমের জন্য একটি **প্রাইভেট গ্রুপ** বানান এবং বটটিকে সেই গ্রুপে যোগ করুন।
3. গ্রুপে যেকোনো একটি মেসেজ লিখুন। তারপর ব্রাউজারে খুলুন:
   `https://api.telegram.org/bot<আপনার-টোকেন>/getUpdates` — সেখানে `"chat":{"id":-100...}` সংখ্যাটি হলো **চ্যাট আইডি**।
4. প্রজেক্ট ফোল্ডারের `.env` ফাইলে লিখুন:
   ```
   TELEGRAM_ENABLED=true
   TELEGRAM_BOT_TOKEN=আপনার-টোকেন
   TELEGRAM_CHAT_ID=আপনার-চ্যাট-আইডি
   ```
5. ড্যাশবোর্ড ও worker বন্ধ করে আবার চালু করুন, তারপর এখানে **টেস্ট মেসেজ** পাঠান।

🔐 টোকেন কখনও কাউকে বা কোনো চ্যাটে শেয়ার করবেন না, GitHub-এ আপলোড করবেন না। `.env` ফাইল git-এ যায় না।
""")

st.subheader("সাম্প্রতিক লগ")
for row in db.telegram_log(30):
    icon = {"sent": "✅", "dry_run": "🧪", "error": "❌"}.get(row["status"], "•")
    st.markdown(f"{icon} `{row['kind']}` · {bn_datetime(row['created_at'], s.timezone)}")
    st.caption(row["detail"][:200])
