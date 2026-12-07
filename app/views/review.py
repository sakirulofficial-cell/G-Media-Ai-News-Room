from pathlib import Path

import streamlit as st

from app import ui
from newsroom.ai import provider_status_bn
from newsroom.brands import TEMPLATES, all_brands, save_photo
from newsroom.content import (WorkflowError, approve_story, assemble_caption_from_content, build_package_zip,
                              generate_content, make_posters, reject_story, reopen_story, required_checks,
                              save_edited_content)
from newsroom.poster import SIZE_LABELS_BN
from newsroom.priorities import analyze, load_priorities
from newsroom.quotes import UNKNOWN_SPEAKER_BN, extract_quotes, speaker_label_bn
from newsroom.scoring import SCORE_DISCLAIMER_BN
from newsroom.telegram import TelegramNotifier, esc
from newsroom.textutils import bn_datetime, to_bn_digits
from newsroom.verification import DISCLAIMER_BN, STATUS_ICONS

s, db = ui.settings(), ui.db()
st.title("✍️ রিভিউ ও কনটেন্ট")
ui.mode_banner()

stories = db.list_stories(status=["new", "draft", "approved"], limit=300)
if not stories:
    st.info("রিভিউয়ের জন্য কোনো খবর নেই। ড্যাশবোর্ড থেকে 'এখনই নিউজ চেক করুন' চাপুন।")
    st.stop()
ids = [x["id"] for x in stories]
current = st.session_state.get("story_id")
index = ids.index(current) if current in ids else 0
story_id = st.selectbox("খবর বেছে নিন", ids, index=index,
                        format_func=lambda i: next(f"[{x['score']}] {x['title'][:80]}" for x in stories if x["id"] == i))
st.session_state["story_id"] = story_id
story = db.get_story(story_id)
articles = db.story_articles(story_id)
content = db.latest_content(story_id)
priorities = load_priorities(s)
quotes = extract_quotes(articles, priorities)
prio = analyze(" ".join(f"{a['title']} {a.get('summary', '')}" for a in articles), story["region"], priorities)

st.markdown(f"### {story['title']}")
st.markdown(ui.story_meta_html(story), unsafe_allow_html=True)
if prio.level:
    st.markdown(ui.highlight_html(prio.label_bn, prio.people), unsafe_allow_html=True)

tab_verify, tab_content, tab_kit, tab_approve, tab_poster = st.tabs(
    ["১. যাচাই", "২. কনটেন্ট", "৩. ডিজাইন কিট", "৪. অনুমোদন ও ডাউনলোড", "৫. পোস্টার (ঐচ্ছিক)"])

# -------------------------------------------------------------- design kit --
with tab_kit:
    st.caption("পোস্টার নিজে ডিজাইন করুন: থিম, লেখা, খবর ও সূত্র এখানে। লেখা বদলাতে '২. কনটেন্ট' ট্যাব।")
    ui.render_kit(s, db, story_id, key="review_kit")

# ------------------------------------------------------------------ verify --
with tab_verify:
    v = story["verification"] or {}
    st.markdown(f"#### {STATUS_ICONS.get(story['verification_status'], '')} {v.get('label_bn', '')}")
    st.progress(min(100, v.get("confidence", 0)) / 100,
                text=f"স্বয়ংক্রিয় আস্থা-সূচক: {to_bn_digits(v.get('confidence', 0))}% (নিশ্চয়তা নয়)")
    st.warning(DISCLAIMER_BN)
    st.markdown("**তথ্য যাচাইয়ের সতর্কতা**")
    for f in v.get("fact_flags", []) or [{"severity": "info", "message_bn": "বিশেষ কোনো সতর্কতা নেই।"}]:
        ui.show_flag(f)
    st.markdown("**নীতি ও আইনি ঝুঁকি**")
    for f in v.get("policy_flags", []) or [{"severity": "info", "message_bn": "নির্দিষ্ট নীতিগত ঝুঁকি শনাক্ত হয়নি।"}]:
        ui.show_flag(f)

    st.markdown("**💬 উদ্ধৃতি (সূত্রে যেমন লেখা, হুবহু)**")
    if quotes:
        for q in quotes:
            st.markdown(ui.quote_html(q["text"], speaker_label_bn(q),
                                      f"{q['source_name']} — {bn_datetime(q['published_at'], s.timezone)}"),
                        unsafe_allow_html=True)
        st.caption("উদ্ধৃতি কখনও বানানো বা বদলানো হয় না। বক্তার নাম স্বয়ংক্রিয়ভাবে সূত্রের লেখা থেকে নেওয়া — "
                   "ব্যবহারের আগে মূল সূত্রে বক্তা ও প্রতিটি শব্দ মিলিয়ে নিন।")
    else:
        st.caption("এই খবরের সূত্রে উদ্ধৃতি-চিহ্নের মধ্যে কোনো বক্তব্য পাওয়া যায়নি।")

    st.markdown("**মূল সূত্র (খুলে মিলিয়ে নিন)**")
    for a in articles:
        st.markdown(f"- [{a['source_name']}]({a['url']}) — {bn_datetime(a.get('published_at'), s.timezone)} "
                    f"· নির্ভরযোগ্যতা স্তর {to_bn_digits(a['source_reliability'])}\n\n  _{a['title']}_")

    with st.expander("📊 স্কোরের বিশ্লেষণ"):
        for part in (story["score_breakdown"] or {}).values():
            mx = f"/{to_bn_digits(part['max'])}" if part["max"] else ""
            st.write(f"{part['label_bn']}: **{to_bn_digits(part['points'])}{mx}**")
        st.caption(SCORE_DISCLAIMER_BN)

# ----------------------------------------------------------------- content --
with tab_content:
    st.caption(provider_status_bn(s))
    if st.button("🪄 বাংলা কনটেন্ট তৈরি করুন" if not content else "🔁 নতুন করে তৈরি করুন", type="primary"):
        try:
            generate_content(s, db, story_id)
            st.success("কনটেন্ট তৈরি হয়েছে।")
            st.rerun()
        except WorkflowError as exc:
            st.error(str(exc))
    if content:
        for w in content["warnings"]:
            ui.show_flag({"severity": "warn" if w.startswith("⚠️") else "info", "message_bn": w})
        if story["status"] == "approved":
            st.info("এই খবরটি অনুমোদিত। কিছু বদলালে আবার অনুমোদন লাগবে।")
        with st.form("edit_content"):
            headline = st.text_input("শিরোনাম", content["headline"])
            poster_text = st.text_area("পোস্টারের লেখা (ছোট রাখুন)", content["poster_text"], height=90)
            summary = st.text_area("সংক্ষিপ্ত সারাংশ", content["summary"], height=120)
            caption = st.text_area("Facebook ক্যাপশন (সূত্রের লিঙ্ক ও সময় সহ)", content["caption"], height=260)
            hashtags = st.text_input("হ্যাশট্যাগ (স্পেস দিয়ে আলাদা)", " ".join(content["hashtags"]))
            if st.form_submit_button("💾 সম্পাদনা সংরক্ষণ করুন", type="primary"):
                try:
                    save_edited_content(s, db, story_id, headline, poster_text, summary, caption, hashtags.split())
                    st.success("সংরক্ষিত হয়েছে (নতুন সংস্করণ)।")
                    st.rerun()
                except WorkflowError as exc:
                    st.error(str(exc))
        st.caption(f"সংস্করণ {to_bn_digits(content['version'])} · উৎস: {content['provider']} "
                   f"{'· AI-লিখিত' if content['ai_generated'] else ''} {'· সম্পাদিত' if content['human_edited'] else ''}")

# ------------------------------------------------------------------ poster --
with tab_poster:
    st.caption("ঐচ্ছিক — নিজে ডিজাইন করলে এই ট্যাব লাগবে না। দ্রুত খসড়া/নমুনা দেখতে চাইলে ব্যবহার করুন।")
    if not content:
        st.info("আগে '২. কনটেন্ট' ট্যাবে কনটেন্ট তৈরি করুন।")
    else:
        brands = all_brands(db)
        brand_key = st.selectbox("ব্র্যান্ড", [b["key"] for b in brands],
                                 format_func=lambda k: next(b["name"] for b in brands if b["key"] == k))
        brand = next(b for b in brands if b["key"] == brand_key)
        c1, c2 = st.columns(2)
        default_template = brand.get("default_template", "classic")
        if st.session_state.get("quote_card_story") == story_id:
            default_template = "quote"  # opened from the "নেতাদের বক্তব্য" page
        template = c1.selectbox("টেমপ্লেট", list(TEMPLATES), format_func=TEMPLATES.get,
                                index=list(TEMPLATES).index(default_template))
        sizes = c2.multiselect("সাইজ", list(SIZE_LABELS_BN), default=["feed", "story"],
                               format_func=SIZE_LABELS_BN.get)
        c3, c4 = st.columns(2)
        breaking = c3.checkbox("'ব্রেকিং' লেবেল দিন")
        include_summary = c4.checkbox("সারাংশ দেখান", value=True)

        photo_path, credit, is_ai = None, "", False
        quote_text, quote_speaker, quote_ok, quote_confirmed = "", "", True, False
        if template == "quote":
            st.markdown("**💬 উদ্ধৃতি কার্ড** — উদ্ধৃতি সবসময় মূল সূত্র থেকে হুবহু; কখনও বানানো, ছোট বা বদলানো নয়।")
            CUSTOM = -1
            options = list(range(len(quotes))) + [CUSTOM]
            picked = st.session_state.get("quote_card_text")
            idx = next((i for i, q in enumerate(quotes) if q["text"] == picked), 0)
            choice = st.selectbox("উদ্ধৃতি বেছে নিন", options, index=idx if quotes else len(options) - 1,
                                  format_func=lambda i: "✍️ অন্য উদ্ধৃতি (মূল প্রতিবেদন/ভিডিও থেকে হুবহু লিখব)"
                                  if i == CUSTOM else f"“{quotes[i]['text'][:70]}” — {speaker_label_bn(quotes[i])}")
            if choice == CUSTOM:
                quote_text = st.text_area("উদ্ধৃতি (হুবহু, উদ্ধৃতি-চিহ্ন ছাড়া)", key=f"q_custom_{story_id}")
                quote_confirmed = st.checkbox("আমি নিশ্চিত, এই কথাগুলো বক্তা হুবহু বলেছেন — মূল প্রতিবেদন/ভিডিও "
                                              "নিজে দেখে মিলিয়েছি", key=f"q_conf_{story_id}")
                st.warning("সংগৃহীত সূত্রে না থাকা উদ্ধৃতি ব্যবহার করলে দায় সম্পাদকের। অনিশ্চিত হলে ব্যবহার করবেন না।")
                default_speaker = ""
            else:
                q = quotes[choice]
                quote_text = q["text"]
                default_speaker = q["speaker"] if q["speaker_basis"] == "pattern" else ""
                if q["speaker_basis"] == "nearby":
                    st.warning(f"বক্তা সম্ভবত {q['speaker']} — সূত্রে স্পষ্ট লেখা নেই। মূল সূত্র দেখে নাম লিখুন।")
                elif not q["speaker"]:
                    st.warning(f"{UNKNOWN_SPEAKER_BN}: সূত্রে বক্তার নাম স্পষ্ট নয়।")
                if q.get("language") == "en":
                    st.info("এটি মূল ইংরেজি উদ্ধৃতি। অনুবাদ করলে অর্থ বদলাতে পারে — তাই কার্ডে মূল ভাষাতেই থাকবে।")
            quote_speaker = st.text_input("বক্তার নাম ও পরিচয় (মূল সূত্র অনুযায়ী)", default_speaker,
                                          key=f"q_speaker_{story_id}_{choice}")
            quote_ok = st.checkbox("মূল সূত্রে বক্তার নাম ও উদ্ধৃতির প্রতিটি শব্দ মিলিয়ে দেখেছি",
                                   key=f"q_ok_{story_id}")
            if not quote_ok:
                st.caption("উদ্ধৃতি কার্ড বানাতে উপরের বাক্সে টিক দিন।")
        if template == "photo":
            st.markdown("**ছবি** — শুধু নিজস্ব, লাইসেন্সপ্রাপ্ত বা স্পষ্টভাবে লেবেল করা AI ছবি ব্যবহার করুন।")
            up = st.file_uploader("ছবি আপলোড (JPG/PNG)", type=["jpg", "jpeg", "png"])
            is_ai = st.checkbox("এটি AI দিয়ে তৈরি ছবি (পোস্টারে 'AI-generated illustration' লেবেল বসবে)")
            credit = st.text_input("ছবির ক্রেডিট / লাইসেন্স (যেমন: 'G Media নিজস্ব', 'PTI — লাইসেন্সপ্রাপ্ত')")
            licensed = st.checkbox("আমি নিশ্চিত, এই ছবি ব্যবহারের অধিকার আমাদের আছে এবং এটি অন্য ঘটনার ছবি নয়")
            if up is not None:
                if not licensed:
                    st.warning("ছবি ব্যবহারের অধিকার নিশ্চিত করুন।")
                else:
                    try:
                        photo_path = str(save_photo(s, story_id, up.getvalue()))
                    except ValueError as exc:
                        st.error(str(exc))

        draft = story["status"] != "approved"
        label = "🖼️ খসড়া পোস্টার তৈরি করুন" if draft else "🖼️ চূড়ান্ত পোস্টার তৈরি করুন"
        if draft:
            st.caption("অনুমোদনের আগে পোস্টারে 'খসড়া/DRAFT' জলছাপ থাকবে। অনুমোদনের পরে চূড়ান্ত পোস্টার তৈরি করুন।")
        blocked = not sizes or (template == "photo" and not photo_path) or (template == "quote" and not quote_ok)
        if st.button(label, type="primary", disabled=blocked):
            try:
                paths = make_posters(s, db, story_id, brand_key, template, sizes, photo_path=photo_path,
                                     photo_credit=credit, photo_is_ai=is_ai, breaking=breaking,
                                     include_summary=include_summary, quote_text=quote_text,
                                     quote_speaker=quote_speaker, quote_confirmed=quote_confirmed)
                st.session_state["last_posters"] = [str(p) for p in paths]
            except WorkflowError as exc:
                st.error(str(exc))
        for p in st.session_state.get("last_posters", []):
            if Path(p).exists() and f"story_{story_id}" in p:
                st.image(p, caption=Path(p).name, width=360)

# ----------------------------------------------------------------- approve --
with tab_approve:
    if story["status"] == "approved":
        st.success(f"✅ অনুমোদন করেছেন {story['approved_by']} — {bn_datetime(story['approved_at'], s.timezone)}")
        brands = all_brands(db)
        bkey = st.selectbox("কোন ব্র্যান্ডের প্যাকেজ?", [b["key"] for b in brands], key="pkg_brand",
                            format_func=lambda k: next(b["name"] for b in brands if b["key"] == k))
        finals = [p for p in db.story_posters(story_id, final_only=True)
                  if p["brand_key"] == bkey and p["content_id"] == content["id"] and Path(p["path"]).exists()]
        if not finals:
            st.info("প্যাকেজে ক্যাপশন, সূত্র ও ডিজাইন কিট আছে। নিজে ডিজাইন করলে পোস্টার এখানে দরকার নেই; "
                    "স্বয়ংক্রিয় পোস্টার চাইলে '৫. পোস্টার (ঐচ্ছিক)' ট্যাব।")
        for p in finals:
            st.image(p["path"], width=240)
            st.download_button(f"⬇️ {Path(p['path']).name}", Path(p["path"]).read_bytes(),
                               file_name=Path(p["path"]).name, mime="image/png", key=f"dl_{p['id']}")
        image_is_ai = any(p["image_is_ai"] for p in finals)
        brand = next(b for b in brands if b["key"] == bkey)
        final_caption = assemble_caption_from_content(content, articles, s.timezone, brand, image_is_ai)
        st.markdown("**চূড়ান্ত ক্যাপশন** (কপি করে নিজে পোস্ট করুন)")
        st.code(final_caption, language=None, wrap_lines=True)
        zip_bytes = build_package_zip(s, db, story_id, bkey)
        st.download_button("📦 পুরো প্যাকেজ ডাউনলোড (ZIP)", zip_bytes, file_name=f"gmedia_story_{story_id}_{bkey}.zip",
                           mime="application/zip", type="primary")
        if st.button("📨 টেলিগ্রামে পাঠান (পোস্টার + ক্যাপশন)"):
            tg = TelegramNotifier(s, db)
            res = tg.send_message(f"✅ <b>অনুমোদিত</b>: {esc(content['headline'])}\n\n{esc(final_caption)}",
                                  kind="approved", story_id=story_id)
            for p in finals:
                res = tg.send_photo(p["path"], f"{esc(content['headline'])}", kind="poster", story_id=story_id)
            if res.get("ok"):
                st.success("পাঠানো হয়েছে" + (" (ড্রাই-রান: টেলিগ্রাম বন্ধ, শুধু লগ হয়েছে)" if res.get("dry_run") else ""))
            else:
                st.error(f"পাঠানো যায়নি: {res.get('error')}")
        st.caption("মনে রাখবেন: এই সিস্টেম Facebook/Instagram/YouTube-এ নিজে পোস্ট করে না। আপনি নিজে হাতে প্রকাশ করবেন।")
        if st.button("↩️ অনুমোদন প্রত্যাহার করুন"):
            reopen_story(db, story_id)
            st.rerun()
    else:
        if not content:
            st.info("অনুমোদনের আগে কনটেন্ট তৈরি করুন।")
        st.markdown("**প্রকাশের আগে চেকলিস্ট** (সবগুলো টিক দিতে হবে)")
        checks = {key: st.checkbox(label, key=f"chk_{story_id}_{key}")
                  for key, label in required_checks(story).items()}
        editor = st.text_input("অনুমোদনকারী সম্পাদকের নাম", key="editor_name")
        a1, a2 = st.columns(2)
        if a1.button("✅ অনুমোদন করুন", type="primary", disabled=not content, width="stretch"):
            try:
                approve_story(db, story_id, editor, checks)
                st.success("অনুমোদিত! '৩. ডিজাইন কিট' থেকে থিম ও লেখা নিয়ে পোস্টার ডিজাইন করুন।")
                st.rerun()
            except WorkflowError as exc:
                st.error(str(exc))
        reason = st.text_input("বাতিলের কারণ (ঐচ্ছিক)")
        if a2.button("❌ বাতিল করুন", width="stretch"):
            reject_story(db, story_id, editor, reason)
            st.warning("বাতিল করা হয়েছে।")
            st.rerun()
