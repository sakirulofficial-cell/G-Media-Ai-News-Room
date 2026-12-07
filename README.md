# G Media AI Newsroom 📰

**G Eye** ও **G Bangla**-র জন্য AI-সহায়ক নিউজরুম: খবর নজরদারি, যাচাই-সহায়তা, বাংলা কনটেন্ট, ব্র্যান্ডেড পোস্টার
ও টেলিগ্রাম অ্যালার্ট — সবকিছু **মানুষের অনুমোদনের** পরে, এবং **প্রকাশ সবসময় আপনি নিজে হাতে করবেন**।

<p>
<img src="docs/images/dashboard_mobile.png" width="220" alt="মোবাইলে ড্যাশবোর্ড">
<img src="docs/images/example_geye_feed.png" width="260" alt="G Eye ফিড পোস্টার (নমুনা)">
<img src="docs/images/example_gbangla_story.png" width="180" alt="G Bangla স্টোরি পোস্টার (নমুনা)">
</p>

> এখন এটি **Phase 1** — টেস্ট মোডে নমুনা (কাল্পনিক) খবর দিয়ে চলে। পেইড AI বন্ধ। পরের ধাপগুলো:
> [docs/PHASES.md](docs/PHASES.md)

---

## এই সিস্টেম কী করে

| | কাজ |
|---|---|
| 🔎 | প্রতি ৫ মিনিটে খবরের সূত্র দেখে (২৪ ঘণ্টা) — পশ্চিমবঙ্গ, ভারত, আন্তর্জাতিক, রাজনীতি, খেলা, বিনোদন, শিক্ষা, ব্যবসা, বিজ্ঞান, প্রযুক্তি |
| 🧹 | একই খবর বারবার এলে ডুপ্লিকেট চিনে একসঙ্গে রাখে; কতগুলো সূত্রে খবরটি এসেছে দেখায় |
| ✅ | যাচাই-সহায়তা: একক সূত্র, অসমর্থিত দাবি, ভুয়ো খবরের লক্ষণ, Meta নীতি ও আইনি ঝুঁকি চিহ্নিত করে |
| 📊 | ১০০-র মধ্যে সম্পাদকীয় অগ্রাধিকার স্কোর, কেন এই স্কোর তার ব্যাখ্যাসহ |
| ✍️ | বাংলা শিরোনাম, পোস্টারের লেখা, Facebook ক্যাপশন (সূত্রের লিঙ্ক ও সময়সহ), হ্যাশট্যাগ, সারাংশ |
| 🖼️ | ব্র্যান্ডেড পোস্টার: 1080×1350 (ফিড) ও 1080×1920 (স্টোরি/রিল), ৩টি টেমপ্লেট, আপনার লোগো/রং/ফন্ট |
| 📨 | টেলিগ্রামে গুরুত্বপূর্ণ খবরের অ্যালার্ট, অনুমোদিত পোস্টার ও ক্যাপশন |
| 📱 | মোবাইলে ব্যবহারযোগ্য ড্যাশবোর্ড: দেখা, সম্পাদনা, অনুমোদন, ডাউনলোড |

## এই সিস্টেম কী **করে না** (ইচ্ছাকৃতভাবে)

- ❌ Facebook / Instagram / YouTube-এ নিজে থেকে কিছু পোস্ট করে না। কোনো পাসওয়ার্ড বা পাবলিশিং টোকেন চায় না।
- ❌ খবর, উদ্ধৃতি বা সংখ্যা বানায় না। সূত্রে নেই এমন কিছু লেখায় এলে সতর্ক করে।
- ❌ AI ছবিকে আসল ছবি হিসেবে দেখায় না — AI ছবিতে স্পষ্ট লেবেল বসে।
- ❌ ভাইরাল হওয়া বা মনিটাইজেশনের নিশ্চয়তা দেয় না।
- ❌ আপনার অনুমতি ছাড়া কোনো পেইড API চালু বা ইন্টারনেটে পাবলিক করা হয় না।

---

## ধাপে ধাপে চালানো (কোডিং জানার দরকার নেই)

### উপায় ১: নিজের কম্পিউটারে (Windows / Mac)

1. **Python ইনস্টল করুন** (৩.১১ বা নতুন): https://www.python.org/downloads/
   Windows-এ ইনস্টলের সময় **"Add Python to PATH"** টিক দিতে ভুলবেন না।
2. GitHub পেজে সবুজ **Code → Download ZIP** চেপে প্রজেক্ট ডাউনলোড করে আনজিপ করুন।
3. ফোল্ডারটির ভেতরে টার্মিনাল খুলুন
   (Windows: ফোল্ডারে ঠিকানার ঘরে `cmd` লিখে Enter; Mac: ফোল্ডারে ডান-ক্লিক → *New Terminal at Folder*)।
4. এই কমান্ডগুলো একে একে লিখুন:
   ```bash
   python -m pip install -r requirements.txt
   ```
   তারপর সেটিংস ফাইল বানান — Windows: `copy .env.example .env` · Mac: `cp .env.example .env`
5. **ড্যাশবোর্ড চালু করুন:**
   ```bash
   python -m streamlit run app/main.py
   ```
   ব্রাউজারে খুলুন: **http://localhost:8501**
   (অথবা `scripts` ফোল্ডারের `start_dashboard.bat` (Windows) / `start_dashboard.sh` (Mac) ডাবল-ক্লিক করুন)
6. **২৪ ঘণ্টা খবর নজরদারি** চালাতে আরেকটি টার্মিনালে:
   ```bash
   python -m newsroom.worker
   ```
   এই জানালা খোলা রাখুন — প্রতি ৫ মিনিটে খবর দেখা হবে। (বা `scripts/start_worker.bat`)

### উপায় ২: Docker দিয়ে (সার্ভারে বা স্থায়ীভাবে চালাতে)

```bash
cp .env.example .env
docker compose up -d --build
```
ড্যাশবোর্ড: http://localhost:8501 · worker আলাদাভাবে ২৪ ঘণ্টা চলবে। ডেটা থাকবে `data/` ফোল্ডারে।
নিরাপত্তার জন্য ড্যাশবোর্ড শুধু ওই কম্পিউটার থেকেই খোলা যায় (ইন্টারনেটে খোলা নয়)।

---

## ড্যাশবোর্ড ব্যবহার — দৈনন্দিন কাজ

1. **🏠 ড্যাশবোর্ড** → *এখনই নিউজ চেক করুন* (অথবা worker নিজেই প্রতি ৫ মিনিটে চেক করবে)।
2. **📰 নিউজ কিউ** → স্কোর অনুযায়ী সাজানো খবর। ফিল্টার করুন, অপ্রয়োজনীয় খবর *বাতিল* করুন।
3. **✍️ রিভিউ ও কনটেন্ট** — চারটি ধাপ:
   - **১. যাচাই** — সতর্কতাগুলো পড়ুন, মূল সূত্রের লিঙ্ক খুলে তথ্য মিলিয়ে নিন।
   - **২. কনটেন্ট** — *বাংলা কনটেন্ট তৈরি করুন* → শিরোনাম/ক্যাপশন সম্পাদনা করে সংরক্ষণ করুন।
   - **৩. পোস্টার** — ব্র্যান্ড, টেমপ্লেট ও সাইজ বেছে পোস্টার বানান (অনুমোদনের আগে "খসড়া" জলছাপ থাকবে)।
   - **৪. অনুমোদন** — চেকলিস্টের সব টিক দিন, নিজের নাম লিখে *অনুমোদন করুন*। তারপর ৩ নম্বর ট্যাবে
     **চূড়ান্ত পোস্টার** বানান, এবং এখান থেকে ZIP ডাউনলোড বা টেলিগ্রামে পাঠান।
4. ডাউনলোড করা পোস্টার ও ক্যাপশন দিয়ে **আপনি নিজে** Facebook/Instagram/YouTube-এ পোস্ট করুন।

## ব্র্যান্ড সেটআপ (🎨 ব্র্যান্ড পেজ)

- G Eye ও G Bangla-র **লোগো আপলোড** করুন (স্বচ্ছ ব্যাকগ্রাউন্ডের PNG সবচেয়ে ভালো)।
- প্রধান রং, পটভূমির রং, অ্যাকসেন্ট রং, ফন্ট, ডিফল্ট টেমপ্লেট, পেজের নাম/লিঙ্ক ও হ্যাশট্যাগ বদলান — পাশে প্রিভিউ দেখাবে।
- নিজের বাংলা ফন্ট (.ttf/.otf) যোগ করা যায় — ফন্টের ব্যবহার-লাইসেন্স আছে কি না দেখে নিন।
- অন্তর্ভুক্ত ফন্ট: **Hind Siliguri** ও **Noto Serif Bengali** (SIL Open Font License, বাণিজ্যিক ব্যবহারে বিনামূল্যে)।

## টেলিগ্রাম চালু করা (বিনামূল্যে)

ড্যাশবোর্ডের **📨 টেলিগ্রাম** পেজে বাংলায় ধাপে ধাপে নির্দেশ আছে। সংক্ষেপে: @BotFather থেকে বট টোকেন নিন,
টিমের প্রাইভেট গ্রুপে বট যোগ করে চ্যাট আইডি বের করুন, তারপর `.env` ফাইলে লিখুন:
```
TELEGRAM_ENABLED=true
TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...
```
ড্যাশবোর্ড ও worker আবার চালু করে *টেস্ট মেসেজ* পাঠান। টেলিগ্রাম বন্ধ থাকলে সব মেসেজ শুধু লগে থাকে (ড্রাই-রান)।

## আসল খবরের সূত্র চালু করা (বিনামূল্যে RSS)

1. **⚙️ সিস্টেম** পেজে *সব ফিড পরীক্ষা করুন* চাপুন — কোন ফিড কাজ করছে দেখুন।
2. `config/sources.yaml`-এ যে ফিড কাজ করছে না বা চান না, সেখানে `enabled: false` লিখুন। নতুন সূত্রও যোগ করা যায়।
3. `.env`-এ `NEWS_SOURCE_MODE=rss` দিয়ে আবার চালু করুন।

> RSS থেকে শুধু শিরোনাম, ছোট সারাংশ ও মূল লিঙ্ক রাখা হয়। পুরো লেখা কপি করা হয় না।

## পেইড AI (Claude) — শুধু আপনার অনুমতিতে

টেস্ট মোডে কোনো AI খরচ নেই — বাংলা খবর থেকে টেমপ্লেটে খসড়া তৈরি হয়, ইংরেজি খবরে "[অনুবাদ প্রয়োজন]" লেখা থাকে।
ভালো মানের বাংলা লেখা ও অনুবাদের জন্য Claude চালু করতে **চারটি** জিনিসই লাগবে:
```
APP_MODE=live
AI_PROVIDER=anthropic
ALLOW_PAID_API=true
ANTHROPIC_API_KEY=...        # Claude Console (platform.claude.com) থেকে
```
খরচের সীমা: `AI_DAILY_BUDGET_USD`, `AI_MONTHLY_BUDGET_USD`, `AI_MAX_CALLS_PER_DAY` — সীমা পার হলে AI কল
নিজে থেকেই বন্ধ হয়। কনটেন্ট শুধু আপনি বোতাম চাপলে তৈরি হয়, স্বয়ংক্রিয়ভাবে নয়। খরচ দেখা যাবে **⚙️ সিস্টেম** পেজে।

## নিরাপত্তা

- সব গোপন তথ্য (API key, টেলিগ্রাম টোকেন, পাসওয়ার্ড) থাকে শুধু `.env` ফাইলে। এটি GitHub-এ যায় না
  (`.gitignore`)। **এই রিপোজিটরি পাবলিক — কখনও কোনো key কোডে বা GitHub-এ লিখবেন না।**
- অন্য ডিভাইস থেকে ড্যাশবোর্ড খোলার আগে `.env`-এ `DASHBOARD_PASSWORD` দিন।
- আপলোড করা ছবি থেকে লোকেশন (EXIF/GPS) তথ্য মুছে ফেলা হয়।

## সমস্যা সমাধান

| সমস্যা | সমাধান |
|---|---|
| `python` কমান্ড কাজ করছে না | Windows-এ `py` লিখে দেখুন; Python ইনস্টলে "Add to PATH" টিক দিয়ে আবার ইনস্টল করুন |
| পোস্টারে বাংলা যুক্তাক্ষর ভাঙা | Mac: `brew install libraqm`; Linux: `sudo apt install libraqm0`। সিস্টেম পেজে সতর্কতা দেখাবে |
| টেলিগ্রামে মেসেজ যাচ্ছে না | টেলিগ্রাম পেজের লগে ত্রুটি দেখুন; বট গ্রুপে আছে কি না ও চ্যাট আইডি ঠিক কি না দেখুন |
| নতুন খবর আসছে না | worker চলছে কি না দেখুন; নমুনা মোডে একই নমুনা দ্বিতীয়বার আসে না (ডুপ্লিকেট) — এটা স্বাভাবিক |
| সব আবার শুরু থেকে | ড্যাশবোর্ড/worker বন্ধ করে `data` ফোল্ডার মুছে দিন (সব খবর, পোস্টার, সেটিংস মুছে যাবে) |

---

## For developers (English)

```bash
pip install -r requirements-dev.txt
python -m pytest                                   # 46 tests: dedup, verification, scoring, workflow, safety…
RUN_E2E=1 python -m pytest tests/test_dashboard_e2e.py   # Playwright mobile-viewport browser test
python -m newsroom.worker --once                   # one monitoring cycle
streamlit run app/main.py
```

Architecture: `newsroom/` is a plain Python package (no Streamlit imports) — fetcher → dedup/cluster → verification
→ scoring → SQLite; `content.py` handles generation, editing, approval and packaging; `poster.py` renders posters
with Pillow + libraqm; `ai/` holds providers (free template provider by default, optional Claude provider with JSON
schema output, budget checks and anti-fabrication guards). `app/` is the Streamlit UI. Project rules for AI-assisted
development are in [CLAUDE.md](CLAUDE.md); editorial rules in [docs/COMPLIANCE.md](docs/COMPLIANCE.md).

Sample data in `sample_data/` is fictional and labelled; never publish content generated from it.
Fonts in `assets/fonts/` are licensed under the SIL Open Font License (see the OFL files there).
