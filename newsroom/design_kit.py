"""Design kit ("ডিজাইন কিট") for editors who design posters themselves (Canva, Photoshop …).

For one story it collects everything a designer needs, without making the poster:
  * theme  — mood, colours (brand + topic), layout idea, what kind of picture is allowed
  * texts  — headline, main poster line, small line, quote + speaker, tags, date, source line
  * news   — short news text, caption and hashtags
  * sources — original links and times
  * warnings — verification and policy flags the designer must respect

All text comes from the story's saved content and its source articles (verbatim quotes only).
Theme rules are simple tables below so editors can read and change them.
"""
from __future__ import annotations

from .brands import get_brand
from .categorize import CATEGORY_LABELS_BN, REGION_LABELS_BN, place_label_bn
from .content import AI_IMAGE_DISCLOSURE, assemble_caption_from_content, primary_article
from .dedup import strip_tracking
from .poster import AI_LABEL, SIZE_LABELS_BN
from .priorities import analyze, load_priorities
from .quotes import extract_quotes
from .telegram import esc
from .textutils import bn_datetime, first_sentences
from .verification import STATUS_LABELS_BN

URGENT_SCORE = 80
FONTS_BN = ("Hind Siliguri (শিরোনামে Bold, লেখায় Regular) বা Noto Serif Bengali — দুটিই বিনামূল্যে ও "
            "বাণিজ্যিক ব্যবহারে অনুমোদিত (Google Fonts)")

# topic -> (mood, [(colour name, hex)], picture advice, icon ideas)
TOPIC_THEMES: dict[str, dict] = {
    "politics": {"mood": "গম্ভীর ও তথ্যনির্ভর", "colors": [("গাঢ় নেভি", "#0A1628"), ("সাদা", "#FFFFFF")],
                 "image": "বক্তা/অনুষ্ঠানের নিজস্ব বা লাইসেন্সপ্রাপ্ত ছবি (ক্রেডিটসহ)। কোনো নেতার AI-ছবি বা "
                          "অন্য অনুষ্ঠানের পুরনো ছবি নয়।",
                 "icons": "মাইক্রোফোন, বিধানসভা ভবনের রেখাচিত্র, উদ্ধৃতি-চিহ্ন"},
    "weather": {"mood": "সতর্কতা ও পরিষ্কার তথ্য", "colors": [("ঝড়ো নীল", "#2B4C7E"), ("সতর্ক হলুদ", "#FFC72C")],
                "image": "নিজস্ব ছবি বা আইকন/ম্যাপ-গ্রাফিক। অন্য বছরের বন্যা/ঝড়ের ছবি এবারের বলে দেখাবেন না।",
                "icons": "মেঘ, বৃষ্টি, বিদ্যুৎ, সতর্কতা-ত্রিভুজ"},
    "crime": {"mood": "সংযত — উত্তেজনা নয়", "colors": [("গাঢ় কালো", "#1B1B1B"), ("ম্লান লাল", "#8E2B2B")],
              "image": "রক্ত/হিংসার ছবি নয়; নির্যাতিত বা নাবালকের মুখ নয়। পুলিশ/আদালতের সাধারণ ছবি (ক্রেডিটসহ)।",
              "icons": "দাঁড়িপাল্লা, হাতকড়া (প্রতীকী), পুলিশ ব্যাজ"},
    "health": {"mood": "শান্ত ও বিশ্বাসযোগ্য", "colors": [("টিল", "#0E7C7B"), ("হালকা সাদা", "#F5FAFA")],
               "image": "হাসপাতাল/চিকিৎসকের লাইসেন্সপ্রাপ্ত ছবি বা আইকন। রোগীর পরিচয় দেখা যাবে না।",
               "icons": "স্টেথোস্কোপ, হৃদ্‌স্পন্দন রেখা, প্লাস চিহ্ন"},
    "sports": {"mood": "উদ্দীপনাময়", "colors": [("মাঠের সবুজ", "#0B8A3E"), ("সোনালি", "#F4B400")],
               "image": "এজেন্সি/নিজস্ব লাইসেন্সপ্রাপ্ত ম্যাচের ছবি। টিভি সম্প্রচারের স্ক্রিনশট নয়।",
               "icons": "বল, ট্রফি, স্কোরবোর্ড"},
    "entertainment": {"mood": "রঙিন ও প্রাণবন্ত", "colors": [("ম্যাজেন্টা", "#B5179E"), ("গাঢ় বেগুনি", "#3A0CA3")],
                      "image": "প্রযোজনা সংস্থার অফিশিয়াল পোস্টার/স্টিল — অনুমতি থাকলে, ক্রেডিটসহ।",
                      "icons": "ক্ল্যাপারবোর্ড, ফিল্ম রিল, তারা"},
    "education": {"mood": "পরিষ্কার ও কাজের তথ্য", "colors": [("নীল", "#1565C0"), ("সাদা", "#FFFFFF")],
                  "image": "আইকন বা নিজস্ব ছবি; তারিখ/রুটিন থাকলে ছোট টেবিল আকারে দিন।",
                  "icons": "বই, ক্যালেন্ডার, পেন্সিল"},
    "business": {"mood": "পেশাদার", "colors": [("গাঢ় সবুজ", "#1B4332"), ("সোনালি", "#D4A017")],
                 "image": "সংখ্যাটাই মূল আকর্ষণ — বড় করে লিখুন (সূত্রে যেমন আছে)। চার্ট আইকন।",
                 "icons": "টাকার চিহ্ন, ঊর্ধ্ব/নিম্নমুখী তীর, চার্ট"},
    "science": {"mood": "আধুনিক ও কৌতূহলী", "colors": [("সায়ান", "#00B4D8"), ("গাঢ় নেভি", "#03045E")],
                "image": "সংস্থার অফিশিয়াল ছবি (ক্রেডিটসহ) অথবা লেবেলসহ AI চিত্র (বাস্তব ঘটনার ছবি হিসেবে নয়)।",
                "icons": "অণু, রকেট, মাইক্রোস্কোপ"},
    "technology": {"mood": "আধুনিক", "colors": [("ইলেকট্রিক নীল", "#3A86FF"), ("কালো", "#111111")],
                   "image": "পণ্য/সংস্থার অফিশিয়াল ছবি বা লেবেলসহ AI চিত্র।",
                   "icons": "চিপ, মোবাইল, ওয়াই-ফাই"},
    "general": {"mood": "সরল ও পরিষ্কার", "colors": [],
                "image": "নিজস্ব বা লাইসেন্সপ্রাপ্ত ছবি (ক্রেডিটসহ), না থাকলে শুধু লেখা ও আইকন।",
                "icons": "স্থানের আইকন (📍), সংবাদপত্র"},
}


def build_theme(story: dict, brand: dict, has_quote: bool, priority_label: str = "") -> dict:
    topic = TOPIC_THEMES.get(story["category"], TOPIC_THEMES["general"])
    colors = [("ব্র্যান্ডের মূল রং", brand["primary_color"]), ("ব্র্যান্ডের পটভূমি", brand["secondary_color"]),
              ("ব্র্যান্ডের হাইলাইট", brand["accent_color"])] + topic["colors"]
    status = story.get("verification_status")
    urgent = story["score"] >= URGENT_SCORE

    if has_quote and story["category"] == "politics":
        layout = ("উদ্ধৃতি কার্ড: উপরে লোগো ও তারিখ, মাঝখানে বড় উদ্ধৃতি-চিহ্ন (“) হাইলাইট রঙে, তার নিচে বড় "
                  "করে উদ্ধৃতি, নিচে '— বক্তার নাম', একদম নিচে সূত্র। উদ্ধৃতি কেটে ছোট করবেন না।")
    elif urgent:
        layout = ("ব্রেকিং: উপরে বাঁ দিকে লাল 'ব্রেকিং' ট্যাগ, বড় শিরোনাম (২–৩ লাইন), নিচে এক লাইনের তথ্য ও সূত্র।")
    else:
        layout = ("ক্লাসিক: উপরে লোগো ও তারিখ, বিষয়ের ট্যাগ, বড় শিরোনাম (২–৩ লাইন), নিচে ছোট লাইন, "
                  "একদম নিচে সূত্র ও হ্যাশট্যাগ।")

    notes = []
    if urgent:
        notes.append("🔥 উচ্চ অগ্রাধিকার — 'ব্রেকিং' ট্যাগ দিতে পারেন (খবরটি সত্যিই নতুন হলে)।")
    if priority_label:
        notes.append(f"{priority_label} — পশ্চিমবঙ্গের/জাতীয় রাজনীতির খবর; নিরপেক্ষ রং ও ভাষা রাখুন, "
                     "কোনো দলের প্রতীক/রং আলাদা করে ব্যবহার করবেন না।")
    if status in ("unverified", "high_risk"):
        notes.append("⚠️ যাচাই হয়নি/উচ্চ-ঝুঁকি — পোস্টারে 'দাবি'/'অভিযোগ' শব্দ স্পষ্ট রাখুন, উত্তেজক রং ও "
                     "ছবি এড়িয়ে চলুন। নিশ্চিত না হলে পোস্টার না বানানোই ভালো।")
    elif status == "single_source":
        notes.append("একটি মাত্র সূত্র — পোস্টারে সূত্রের নাম স্পষ্ট করে দিন।")
    return {
        "mood": topic["mood"], "colors": colors, "layout": layout, "image": topic["image"],
        "icons": topic["icons"], "fonts": FONTS_BN, "notes": notes,
        "sizes": [SIZE_LABELS_BN["feed"], SIZE_LABELS_BN["story"]],
        "ai_label": AI_LABEL,
    }


def build_kit(settings, db, story_id: int, brand_key: str = "geye") -> dict:
    """Everything a designer needs for one story. Needs saved content (generate it first)."""
    story = db.get_story(story_id)
    content = db.latest_content(story_id)
    if not story or not content:
        raise ValueError("আগে কনটেন্ট তৈরি করুন")
    articles = db.story_articles(story_id)
    main = primary_article(articles)
    brand = get_brand(db, brand_key)
    text = " ".join(f"{a['title']} {a.get('summary', '')}" for a in articles)
    priorities = load_priorities(settings)
    prio = analyze(text, story["region"], priorities)
    quotes = [q for q in extract_quotes(articles, priorities) if q["speaker"]]
    names = []
    for a in sorted(articles, key=lambda a: int(a.get("source_reliability", 3))):
        if a["source_name"] not in names:
            names.append(a["source_name"])
    v = story.get("verification") or {}
    return {
        "story_id": story_id,
        "brand": brand["name"],
        "approved": story["status"] == "approved",
        "approved_by": story.get("approved_by"),
        "is_sample": bool(story["is_sample"]),
        "needs_translation": content["headline"].startswith("[অনুবাদ"),
        "theme": build_theme(story, brand, bool(quotes), prio.label_bn),
        "texts": {
            "headline": content["headline"],
            "poster_text": content["poster_text"],
            "sub_line": first_sentences(content["summary"], 120),
            "category": CATEGORY_LABELS_BN.get(story["category"], ""),
            "place": place_label_bn(text, story["region"]),
            "region": REGION_LABELS_BN.get(story["region"], ""),
            "date_line": bn_datetime(main.get("published_at"), settings.timezone, with_time=False),
            "source_line": "সূত্র: " + ", ".join(names[:2]),
            "photo_credit": "ছবি: __________ (ছবি ব্যবহার করলে ক্রেডিট অবশ্যই লিখুন)",
            "quotes": [{"text": q["text"], "speaker": q["speaker"], "probable": q["speaker_basis"] == "nearby",
                        "language": q["language"]} for q in quotes[:2]],
        },
        "news": content["summary"],
        "caption": assemble_caption_from_content(content, articles, settings.timezone, brand, False),
        "ai_caption_note": AI_IMAGE_DISCLOSURE,
        "hashtags": content["hashtags"],
        "sources": [{"name": a["source_name"], "url": strip_tracking(a["url"]),
                     "time": bn_datetime(a.get("published_at"), settings.timezone)} for a in articles],
        "verification": STATUS_LABELS_BN.get(story.get("verification_status"), ""),
        "warnings": [f["message_bn"] for f in (v.get("fact_flags") or []) + (v.get("policy_flags") or [])],
        "score": story["score"],
    }


def status_line(kit: dict) -> str:
    if kit["is_sample"]:
        return "🧪 নমুনা (কাল্পনিক) খবর — প্রকাশযোগ্য নয়"
    if kit["approved"]:
        return f"✅ অনুমোদিত ({kit['approved_by']}) — ডিজাইন করে নিজে প্রকাশ করতে পারেন"
    return "✏️ খসড়া — প্রকাশের আগে ড্যাশবোর্ডে অনুমোদন প্রয়োজন"


def _quote_lines(kit: dict) -> list[str]:
    out = []
    for q in kit["texts"]["quotes"]:
        who = q["speaker"] + (" (সম্ভাব্য — মূল সূত্রে যাচাই করুন)" if q["probable"] else "")
        lang = " [মূল ইংরেজি — অনুবাদ করলে 'অনূদিত' লিখুন]" if q["language"] == "en" else ""
        out.append(f"“{q['text']}” — {who}{lang}")
    return out


def format_kit_text(kit: dict) -> str:
    """Plain text for copying, download (.txt) or sharing with the design team."""
    t, th = kit["texts"], kit["theme"]
    lines = [f"🎨 ডিজাইন কিট — {kit['brand']} (খবর #{kit['story_id']})", status_line(kit), ""]
    if kit["needs_translation"]:
        lines += ["⚠️ ইংরেজি সূত্রের খবর — বাংলা লেখা সম্পাদককে লিখতে হবে।", ""]
    lines += ["━━ থিম ━━", f"মেজাজ: {th['mood']}",
              "রং: " + ", ".join(f"{n} {h}" for n, h in th["colors"]),
              f"লেআউট: {th['layout']}", f"ছবি: {th['image']}", f"আইকন: {th['icons']}", f"ফন্ট: {th['fonts']}",
              "সাইজ: " + " / ".join(th["sizes"])]
    lines += [f"• {n}" for n in th["notes"]]
    lines += ["", "━━ পোস্টারের লেখা ━━", f"শিরোনাম: {t['headline']}", f"মূল লেখা: {t['poster_text']}",
              f"ছোট লাইন: {t['sub_line']}", f"ট্যাগ: {t['category']} · 📍 {t['place']}", f"তারিখ: {t['date_line']}",
              f"সূত্র লাইন: {t['source_line']}", f"ছবির ক্রেডিট: {t['photo_credit']}",
              f"AI চিত্র ব্যবহার করলে পোস্টারে লিখুন: {th['ai_label']}"]
    q = _quote_lines(kit)
    if q:
        lines += ["উদ্ধৃতি (হুবহু, বদলাবেন না):"] + [f"  💬 {x}" for x in q]
    lines += ["", "━━ খবর ━━", kit["news"], "", "━━ ক্যাপশন (Facebook) ━━", kit["caption"],
              f"(AI চিত্র ব্যবহার করলে ক্যাপশনে যোগ করুন: {kit['ai_caption_note']})", "", "━━ সূত্র ━━"]
    lines += [f"• {s['name']} — {s['time']}\n  {s['url']}" for s in kit["sources"]]
    lines += ["", f"যাচাই: {kit['verification']}"]
    lines += [f"⚠️ {w}" for w in kit["warnings"]]
    lines += ["", "নিজে প্রকাশ করুন — এই সিস্টেম কোথাও নিজে থেকে পোস্ট করে না।"]
    return "\n".join(lines)


def format_kit_telegram(kit: dict) -> str:
    """Shorter HTML version for the internal Telegram group."""
    t, th = kit["texts"], kit["theme"]
    parts = [f"🎨 <b>ডিজাইন কিট — {esc(kit['brand'])}</b>", esc(status_line(kit)), "",
             f"<b>শিরোনাম:</b> {esc(t['headline'])}", f"<b>মূল লেখা:</b> {esc(t['poster_text'])}",
             f"<b>ছোট লাইন:</b> {esc(t['sub_line'])}"]
    parts += [f"💬 <b><i>{esc(x)}</i></b>" for x in _quote_lines(kit)]
    parts += [f"🏷️ {esc(t['category'])} · 📍 {esc(t['place'])} · {esc(t['date_line'])}", "",
              f"<b>থিম:</b> {esc(th['mood'])}", "<b>রং:</b> " + esc(", ".join(f"{n} {h}" for n, h in th["colors"])),
              f"<b>লেআউট:</b> {esc(th['layout'])}", f"<b>ছবি:</b> {esc(th['image'])}"]
    parts += [esc(n) for n in th["notes"]]
    parts += ["", f"<b>খবর:</b> {esc(kit['news'])}", "", "<b>সূত্র:</b>"]
    parts += [f"• <a href=\"{esc(s['url'])}\">{esc(s['name'])}</a> — {esc(s['time'])}" for s in kit["sources"]]
    parts += [f"⚠️ {esc(w)}" for w in kit["warnings"][:3]]
    return "\n".join(parts)


def short_theme(story: dict, has_quote: bool) -> str:
    """One line for the bulletin: mood · layout."""
    topic = TOPIC_THEMES.get(story["category"], TOPIC_THEMES["general"])
    if has_quote and story["category"] == "politics":
        layout = "উদ্ধৃতি কার্ড"
    elif story["score"] >= URGENT_SCORE:
        layout = "ব্রেকিং"
    else:
        layout = "ক্লাসিক"
    colors = " + ".join(n for n, _ in topic["colors"]) or "ব্র্যান্ডের রং"
    return f"{topic['mood']} · {colors} · {layout}"
