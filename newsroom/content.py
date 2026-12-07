"""Editorial workflow: content generation, human editing, approval, posters
and downloadable packages.

Rule: nothing is "final" until a named editor approves it with the full
checklist. Any edit after approval sends the story back to draft.
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from .ai import ProviderError, StoryInput, get_provider
from .ai.guards import check_against_source
from .brands import get_brand
from .dedup import strip_tracking
from .categorize import CATEGORY_LABELS_BN
from .poster import PosterSpec, render_poster, save_poster
from .priorities import load_priorities
from .quotes import extract_quotes, quote_in_source, speaker_label_bn
from .textutils import bn_datetime, utcnow

APPROVAL_CHECKLIST = {
    "source_checked": "মূল সূত্র খুলে তথ্য, নাম, সংখ্যা ও সময় মিলিয়ে দেখেছি",
    "no_fabrication": "কোনো বানানো তথ্য বা উদ্ধৃতি নেই; অভিযোগ/দাবি স্পষ্টভাবে চিহ্নিত",
    "images_ok": "ছবি নিজস্ব/লাইসেন্সপ্রাপ্ত ও ক্রেডিট দেওয়া; AI ছবি হলে স্পষ্ট লেবেল আছে (বা ছবি নেই)",
    "policy_reviewed": "নীতিগত ঝুঁকি-সতর্কতা (Meta Community Standards ও আইন) পড়ে দেখেছি",
}
HIGH_RISK_CHECK = ("high_risk_ack", "এটি উচ্চ-ঝুঁকির খবর — আমি স্বাধীনভাবে ফ্যাক্ট-চেক করেছি")
AI_IMAGE_DISCLOSURE = "ℹ️ এই পোস্টের ছবিটি AI দিয়ে তৈরি প্রতীকী চিত্র, আসল ঘটনার ছবি নয়।"


class WorkflowError(ValueError):
    """User-facing workflow error (message is in Bengali)."""


# --------------------------------------------------------------- inputs ----
def primary_article(articles: list[dict]) -> dict:
    return sorted(articles, key=lambda a: (int(a.get("source_reliability", 3)), -len(a.get("summary", ""))))[0]


def story_input(db, story_id: int) -> tuple[StoryInput, list[dict]]:
    story = db.get_story(story_id)
    if not story:
        raise WorkflowError("খবরটি পাওয়া যায়নি")
    articles = db.story_articles(story_id)
    main = primary_article(articles)
    same_lang = [a for a in articles if a["language"] == main["language"]]
    summaries, seen = [], set()
    for a in sorted(same_lang, key=lambda a: int(a.get("source_reliability", 3))):
        s = (a.get("summary") or "").strip()
        if s and s not in seen:
            seen.add(s)
            summaries.append(s)
    inp = StoryInput(
        title=main["title"], summary="\n".join(summaries[:3]) or main["title"],
        category=story["category"], region=story["region"], language=main["language"],
        sources=[{"name": a["source_name"], "url": a["url"], "published_at": a.get("published_at")} for a in articles],
    )
    return inp, articles


def source_text(articles: list[dict]) -> str:
    return "\n".join(f"{a['title']}\n{a.get('summary', '')}" for a in articles)


# -------------------------------------------------------------- caption ----
def assemble_caption(body: str, hashtags: list[str], articles: list[dict], tz: str = "Asia/Kolkata",
                     brand: dict | None = None, image_is_ai: bool = False) -> str:
    parts = [body.strip()]
    src_lines = []
    for a in sorted(articles, key=lambda a: int(a.get("source_reliability", 3)))[:3]:
        src_lines.append(f"📌 সূত্র: {a['source_name']} — {bn_datetime(a.get('published_at'), tz)}\n🔗 {strip_tracking(a['url'])}")
    if src_lines:
        parts.append("\n".join(src_lines))
    if image_is_ai:
        parts.append(AI_IMAGE_DISCLOSURE)
    tags = list(hashtags)
    if brand and brand.get("hashtag") and brand["hashtag"] not in tags:
        tags.insert(0, brand["hashtag"])
    if tags:
        parts.append(" ".join(tags))
    return "\n\n".join(parts)


def quote_line(q: dict) -> str:
    """Highlighted quote line for captions — the quote text is copied verbatim from the source."""
    note = " (মূল ইংরেজি উদ্ধৃতি)" if q.get("language") == "en" else ""
    return f"💬 “{q['text']}” — {speaker_label_bn(q)}{note}"


# ----------------------------------------------------------- generation ----
def _back_to_draft_if_needed(db, story: dict) -> None:
    if story["status"] in ("new", "approved"):
        db.update_story(story["id"], status="draft", approved_by=None, approved_at=None, approval_checklist=None)


def generate_content(settings, db, story_id: int, provider=None, mark_draft: bool = True) -> int:
    """Generate a Bengali content package for a story. Returns content id.

    ``mark_draft=False`` is used by the automatic 5-minute bulletin: the text is saved for the editor
    but the story stays in the "new" queue until someone opens it.
    """
    inp, articles = story_input(db, story_id)
    provider = provider or get_provider(settings, db)
    try:
        gen = provider.generate(inp, story_id=story_id)
    except ProviderError as exc:
        raise WorkflowError(f"কনটেন্ট তৈরি হয়নি: {exc}") from exc
    warnings = list(gen.notes)
    warnings += check_against_source([gen.headline, gen.poster_text, gen.summary, gen.caption_body],
                                     source_text(articles))
    caption_body = gen.caption_body
    quotes = [q for q in extract_quotes(articles, load_priorities(settings)) if q["speaker"]][:1]
    if quotes and quote_line(quotes[0]) not in caption_body:  # highlighted, even if the body quotes it too
        caption_body = caption_body.rstrip() + "\n\n" + quote_line(quotes[0])
        warnings.append("💬 ক্যাপশনে সূত্রের হুবহু উদ্ধৃতি যোগ হয়েছে — বক্তার নাম ও শব্দ মূল সূত্রে মিলিয়ে নিন।")
    caption = assemble_caption(caption_body, gen.hashtags, articles, settings.timezone)
    content_id = db.add_content(story_id, {
        "headline": gen.headline, "poster_text": gen.poster_text, "summary": gen.summary,
        "caption": caption, "hashtags": gen.hashtags, "provider": gen.provider, "model": gen.model,
        "ai_generated": gen.ai_generated, "human_edited": False, "warnings": warnings,
    })
    if mark_draft:
        _back_to_draft_if_needed(db, db.get_story(story_id))
    return content_id


def save_edited_content(settings, db, story_id: int, headline: str, poster_text: str, summary: str,
                        caption: str, hashtags: list[str]) -> int:
    if not headline.strip() or not poster_text.strip():
        raise WorkflowError("শিরোনাম ও পোস্টার টেক্সট খালি রাখা যাবে না")
    previous = db.latest_content(story_id)
    articles = db.story_articles(story_id)
    warnings = ["সম্পাদক দ্বারা সম্পাদিত সংস্করণ।"]
    warnings += check_against_source([headline, poster_text, summary], source_text(articles))
    content_id = db.add_content(story_id, {
        "headline": headline.strip(), "poster_text": poster_text.strip(), "summary": summary.strip(),
        "caption": caption.strip(), "hashtags": [h.strip() for h in hashtags if h.strip()],
        "provider": "editor", "model": "", "human_edited": True,
        "ai_generated": bool(previous and previous.get("ai_generated")), "warnings": warnings,
    })
    _back_to_draft_if_needed(db, db.get_story(story_id))
    return content_id


# ------------------------------------------------------------- approval ----
def required_checks(story: dict) -> dict[str, str]:
    checks = dict(APPROVAL_CHECKLIST)
    if story.get("verification_status") == "high_risk":
        checks[HIGH_RISK_CHECK[0]] = HIGH_RISK_CHECK[1]
    return checks


def approve_story(db, story_id: int, editor_name: str, checklist: dict[str, bool]) -> None:
    story = db.get_story(story_id)
    if not story:
        raise WorkflowError("খবরটি পাওয়া যায়নি")
    if not editor_name.strip():
        raise WorkflowError("অনুমোদনকারী সম্পাদকের নাম লিখুন")
    if not db.latest_content(story_id):
        raise WorkflowError("আগে কনটেন্ট তৈরি/সম্পাদনা করুন")
    missing = [label for key, label in required_checks(story).items() if not checklist.get(key)]
    if missing:
        raise WorkflowError("চেকলিস্ট সম্পূর্ণ হয়নি: " + "; ".join(missing))
    db.update_story(story_id, status="approved", approved_by=editor_name.strip()[:80],
                    approved_at=utcnow().isoformat(), approval_checklist=checklist)


def reject_story(db, story_id: int, editor_name: str, reason: str = "") -> None:
    db.update_story(story_id, status="rejected",
                    editor_notes=f"বাতিল করেছেন {editor_name or 'সম্পাদক'}: {reason}".strip())


def reopen_story(db, story_id: int) -> None:
    db.update_story(story_id, status="draft", approved_by=None, approved_at=None, approval_checklist=None)


# -------------------------------------------------------------- posters ----
def build_poster_spec(settings, db, story_id: int, brand_key: str, template: str, size: str,
                      photo_path: str | None = None, photo_credit: str = "", photo_is_ai: bool = False,
                      breaking: bool = False, include_summary: bool = True, quote_text: str = "",
                      quote_speaker: str = "", quote_confirmed: bool = False) -> PosterSpec:
    story = db.get_story(story_id)
    content = db.latest_content(story_id)
    if not content:
        raise WorkflowError("আগে কনটেন্ট তৈরি করুন")
    articles = db.story_articles(story_id)
    quote_text, quote_speaker = " ".join(quote_text.split()), " ".join(quote_speaker.split())
    if template == "quote":
        if not quote_text:
            raise WorkflowError("উদ্ধৃতি কার্ডের জন্য একটি উদ্ধৃতি বেছে নিন")
        if not quote_speaker or quote_speaker.startswith("বক্তা যাচাই") or "যাচাই করুন" in quote_speaker:
            raise WorkflowError("মূল সূত্র দেখে বক্তার নাম লিখুন (বক্তা নিশ্চিত না হলে উদ্ধৃতি কার্ড বানাবেন না)")
        if not quote_in_source(quote_text, articles) and not quote_confirmed:
            raise WorkflowError("এই উদ্ধৃতিটি সংগৃহীত সূত্রে হুবহু পাওয়া যায়নি। মূল প্রতিবেদন/ভিডিওতে হুবহু "
                                "মিলিয়ে নিশ্চিত করুন, নইলে ব্যবহার করবেন না।")
    if photo_path and not photo_credit.strip() and not photo_is_ai:
        raise WorkflowError("ছবির ক্রেডিট/লাইসেন্স তথ্য লিখুন (যেমন: 'G Media নিজস্ব' বা ফটোগ্রাফারের নাম)")
    main = primary_article(articles)
    names = []
    for a in sorted(articles, key=lambda a: int(a.get("source_reliability", 3))):
        if a["source_name"] not in names:
            names.append(a["source_name"])
    return PosterSpec(
        headline=content["poster_text"], brand=get_brand(db, brand_key), size=size, template=template,
        category_label=CATEGORY_LABELS_BN.get(story["category"], ""),
        subtext=content["summary"] if include_summary else "",
        source_line="সূত্র: " + ", ".join(names[:2]),
        date_line=bn_datetime(main.get("published_at"), settings.timezone, with_time=False),
        photo_path=photo_path, photo_credit=photo_credit.strip(), photo_is_ai=photo_is_ai, breaking=breaking,
        draft=story["status"] != "approved", sample=bool(story["is_sample"]),
        quote_text=quote_text if template == "quote" else "",
        quote_speaker=quote_speaker if template == "quote" else "",
    )


def make_posters(settings, db, story_id: int, brand_key: str, template: str, sizes: list[str],
                 **kwargs) -> list[Path]:
    paths = []
    for size in sizes:
        spec = build_poster_spec(settings, db, story_id, brand_key, template, size, **kwargs)
        try:
            img = render_poster(spec, settings)
        except ValueError as exc:  # e.g. quote too long to show in full
            raise WorkflowError(str(exc)) from exc
        final = not spec.draft
        path = save_poster(img, settings, story_id, brand_key, template, size, final)
        content = db.latest_content(story_id)
        db.add_poster({"story_id": story_id, "content_id": content["id"], "brand_key": brand_key,
                       "template": template, "size": size, "path": str(path), "is_final": final,
                       "image_credit": spec.photo_credit, "image_is_ai": spec.photo_is_ai})
        paths.append(path)
    return paths


def build_package_zip(settings, db, story_id: int, brand_key: str) -> bytes:
    """ZIP with final posters, caption and source list. Approved stories only."""
    story = db.get_story(story_id)
    if not story or story["status"] != "approved":
        raise WorkflowError("শুধুমাত্র অনুমোদিত খবরের প্যাকেজ ডাউনলোড করা যায়")
    content = db.latest_content(story_id)
    articles = db.story_articles(story_id)
    posters = [p for p in db.story_posters(story_id, final_only=True)
               if p["brand_key"] == brand_key and p["content_id"] == content["id"] and Path(p["path"]).exists()]
    image_is_ai = any(p["image_is_ai"] for p in posters)
    brand = get_brand(db, brand_key)
    caption = assemble_caption_from_content(content, articles, settings.timezone, brand, image_is_ai)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in posters:
            z.write(p["path"], f"posters/{Path(p['path']).name}")
        z.writestr("caption.txt", caption)
        z.writestr("headline.txt", content["headline"])
        from .design_kit import build_kit, format_kit_text  # local import: design_kit imports this module
        z.writestr("design_kit.txt", format_kit_text(build_kit(settings, db, story_id, brand_key)))
        z.writestr("sources.txt", "\n\n".join(
            f"{a['source_name']}\n{a['url']}\nপ্রকাশ: {bn_datetime(a.get('published_at'), settings.timezone)}"
            for a in articles))
        record = {
            "story_id": story_id, "approved_by": story["approved_by"], "approved_at": story["approved_at"],
            "checklist": story["approval_checklist"], "verification_status": story["verification_status"],
            "content_provider": content["provider"], "ai_generated_text": bool(content["ai_generated"]),
            "human_edited": bool(content["human_edited"]), "ai_image_used": image_is_ai,
            "sample_data": bool(story["is_sample"]),
            "note": "Publish manually. This system never posts to social media.",
        }
        z.writestr("approval_record.json", json.dumps(record, ensure_ascii=False, indent=2))
    return buf.getvalue()


def assemble_caption_from_content(content: dict, articles: list[dict], tz: str, brand: dict | None,
                                  image_is_ai: bool) -> str:
    """Final caption = stored caption (+ brand hashtag, + AI image disclosure)."""
    caption = content["caption"]
    extra = []
    if image_is_ai and AI_IMAGE_DISCLOSURE not in caption:
        extra.append(AI_IMAGE_DISCLOSURE)
    if brand and brand.get("hashtag") and brand["hashtag"] not in caption:
        extra.append(brand["hashtag"])
    return caption + ("\n\n" + "\n".join(extra) if extra else "")
