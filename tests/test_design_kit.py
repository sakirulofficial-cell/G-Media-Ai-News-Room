"""Design kit: theme + text + news + sources for editors who design posters themselves."""
import io
import zipfile

import pytest

from newsroom.content import approve_story, build_package_zip, generate_content
from newsroom.design_kit import build_kit, build_theme, format_kit_telegram, format_kit_text, short_theme
from newsroom.pipeline import run_cycle

from conftest import NOW

ALL_CHECKS = {"source_checked": True, "no_fabrication": True, "images_ok": True, "policy_reviewed": True}


@pytest.fixture
def stories(settings, db):
    settings.digest_enabled = False
    run_cycle(settings, db, now=NOW)
    return db.list_stories()


def _story(stories, word):
    return next(s for s in stories if word in s["title"])


def test_kit_needs_content_first(settings, db, stories):
    with pytest.raises(ValueError):
        build_kit(settings, db, stories[0]["id"])


def test_kit_has_theme_texts_news_and_sources(settings, db, stories):
    story = _story(stories, "বিধানসভায় বাজেট")
    generate_content(settings, db, story["id"])
    kit = build_kit(settings, db, story["id"], "gbangla")
    content = db.latest_content(story["id"])
    assert kit["brand"] == "G Bangla" and not kit["approved"] and kit["is_sample"]
    assert ("ব্র্যান্ডের মূল রং", "#0B4F9C") in kit["theme"]["colors"]
    assert "উদ্ধৃতি কার্ড" in kit["theme"]["layout"]  # politics + quote
    assert kit["texts"]["headline"] == content["headline"] and kit["news"] == content["summary"]
    assert kit["texts"]["source_line"].startswith("সূত্র: ")
    assert len(kit["sources"]) == 2 and all(s["url"].startswith("https://example.com") for s in kit["sources"])
    source_text = " ".join(f"{a['title']} {a['summary']}" for a in db.story_articles(story["id"]))
    assert kit["texts"]["quotes"] and all(q["text"] in source_text for q in kit["texts"]["quotes"])
    text = format_kit_text(kit)
    for part in ("━━ থিম ━━", "━━ পোস্টারের লেখা ━━", "━━ খবর ━━", "━━ সূত্র ━━", "নমুনা", "#GBangla",
                 "AI-generated illustration", "নিজে প্রকাশ করুন"):
        assert part in text, part
    tg = format_kit_telegram(kit)
    assert "<b>শিরোনাম:</b>" in tg and "<a href=" in tg


def test_risky_story_theme_warns(settings, db, stories):
    story = _story(stories, "ভেষজে")
    generate_content(settings, db, story["id"])
    kit = build_kit(settings, db, story["id"])
    assert any("দাবি" in n for n in kit["theme"]["notes"]) and kit["warnings"]


def test_theme_rules():
    brand = {"primary_color": "#C8102E", "secondary_color": "#111418", "accent_color": "#FFC72C"}
    urgent = build_theme({"category": "weather", "score": 85, "verification_status": "confirmed"}, brand, False)
    assert "ব্রেকিং" in urgent["layout"] and urgent["colors"][0][1] == "#C8102E"
    assert "অন্য বছরের" in urgent["image"]
    calm = build_theme({"category": "crime", "score": 50, "verification_status": "single_source"}, brand, False)
    assert "ক্লাসিক" in calm["layout"] and any("একটি মাত্র সূত্র" in n for n in calm["notes"])
    assert short_theme({"category": "politics", "score": 60}, True).endswith("উদ্ধৃতি কার্ড")


def test_kit_status_after_approval_and_in_zip(settings, db, stories):
    story = _story(stories, "মেট্রো")
    generate_content(settings, db, story["id"])
    approve_story(db, story["id"], "সম্পাদক", ALL_CHECKS)
    kit = build_kit(settings, db, story["id"])
    assert kit["approved"] and kit["approved_by"] == "সম্পাদক"
    z = zipfile.ZipFile(io.BytesIO(build_package_zip(settings, db, story["id"], "geye")))
    assert "design_kit.txt" in z.namelist()  # works without any auto-made poster
    assert "━━ থিম ━━" in z.read("design_kit.txt").decode()


def test_bulletin_items_carry_a_theme_line(settings, db):
    settings.digest_max_items = 50
    run_cycle(settings, db, now=NOW)
    items = db.recent_digests()[0]["items"]
    assert all(i["theme"] for i in items)
