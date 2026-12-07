import io
import json
import zipfile

import pytest

from newsroom.ai.base import GeneratedContent, StoryInput
from newsroom.ai.guards import check_against_source
from newsroom.ai.mock import TRANSLATION_TAG, TemplateProvider
from newsroom.content import (AI_IMAGE_DISCLOSURE, WorkflowError, approve_story, assemble_caption, build_package_zip,
                              generate_content, make_posters, save_edited_content)
from newsroom.pipeline import run_cycle

ALL_CHECKS = {"source_checked": True, "no_fabrication": True, "images_ok": True, "policy_reviewed": True}


@pytest.fixture
def loaded(settings, db):
    settings.digest_enabled = False  # keep stories without pre-written bulletin text
    run_cycle(settings, db)
    return db


def top_story(db, **kw):
    return db.list_stories(**kw)[0]


def test_mock_provider_never_adds_facts():
    story = StoryInput(title="মেট্রোর নতুন সময়সূচি", summary="সোমবার থেকে পরিষেবা বাড়ছে।", category="general",
                       region="west_bengal", language="bn")
    out = TemplateProvider().generate(story)
    assert out.headline == "মেট্রোর নতুন সময়সূচি"
    assert out.ai_generated is False
    assert check_against_source([out.headline, out.summary, out.caption_body], story.title + story.summary) == []


def test_mock_provider_marks_english_for_translation():
    story = StoryInput(title="Centre approves roads scheme", summary="Officials said.", category="politics",
                       region="india", language="en")
    out = TemplateProvider().generate(story)
    assert out.headline.startswith(TRANSLATION_TAG)
    assert any("অনুবাদ" in n for n in out.notes)


def test_guard_catches_fabricated_quote_and_number():
    src = "মুখ্যমন্ত্রী বৈঠক করেন। ১০টি জেলায় সতর্কতা।"
    warnings = check_against_source(['তিনি বলেন, "সব ঠিক আছে এবং কোনো ভয় নেই"', "২৫টি জেলায় সতর্কতা"], src)
    assert any("উদ্ধৃতি" in w for w in warnings)
    assert any("25" in w for w in warnings)
    assert check_against_source(["১০টি জেলায় সতর্কতা"], src) == []


def test_generated_content_includes_source_links_and_times(settings, loaded):
    story = top_story(loaded)
    generate_content(settings, loaded, story["id"])
    c = loaded.latest_content(story["id"])
    for a in loaded.story_articles(story["id"]):
        assert a["url"].split("?")[0] in c["caption"]
    assert "📌 সূত্র:" in c["caption"] and "২০২৬" in c["caption"]
    assert "utm_source" not in c["caption"]
    assert loaded.get_story(story["id"])["status"] == "draft"


def test_approval_requires_full_checklist_and_editor(settings, loaded):
    sid = top_story(loaded)["id"]
    with pytest.raises(WorkflowError):
        approve_story(loaded, sid, "সম্পাদক", ALL_CHECKS)  # no content yet
    generate_content(settings, loaded, sid)
    with pytest.raises(WorkflowError):
        approve_story(loaded, sid, "", ALL_CHECKS)
    with pytest.raises(WorkflowError):
        approve_story(loaded, sid, "সম্পাদক", {**ALL_CHECKS, "source_checked": False})
    approve_story(loaded, sid, "সম্পাদক", ALL_CHECKS)
    assert loaded.get_story(sid)["status"] == "approved"


def test_high_risk_needs_extra_acknowledgement(settings, loaded):
    sid = top_story(loaded, verification="high_risk")["id"]
    generate_content(settings, loaded, sid)
    with pytest.raises(WorkflowError):
        approve_story(loaded, sid, "সম্পাদক", ALL_CHECKS)
    approve_story(loaded, sid, "সম্পাদক", {**ALL_CHECKS, "high_risk_ack": True})


def test_edit_after_approval_resets_to_draft(settings, loaded):
    sid = top_story(loaded)["id"]
    generate_content(settings, loaded, sid)
    approve_story(loaded, sid, "সম্পাদক", ALL_CHECKS)
    c = loaded.latest_content(sid)
    save_edited_content(settings, loaded, sid, c["headline"] + " (আপডেট)", c["poster_text"], c["summary"],
                        c["caption"], c["hashtags"])
    s = loaded.get_story(sid)
    assert s["status"] == "draft" and s["approved_by"] is None
    assert loaded.latest_content(sid)["human_edited"] == 1


def test_package_only_after_approval_and_contains_record(settings, loaded):
    sid = top_story(loaded)["id"]
    generate_content(settings, loaded, sid)
    with pytest.raises(WorkflowError):
        build_package_zip(settings, loaded, sid, "geye")
    approve_story(loaded, sid, "সম্পাদক", ALL_CHECKS)
    make_posters(settings, loaded, sid, "geye", "classic", ["feed"])
    z = zipfile.ZipFile(io.BytesIO(build_package_zip(settings, loaded, sid, "geye")))
    names = z.namelist()
    assert "caption.txt" in names and "sources.txt" in names and any(n.startswith("posters/") for n in names)
    record = json.loads(z.read("approval_record.json"))
    assert record["approved_by"] == "সম্পাদক" and record["sample_data"] is True
    assert "#GEye" in z.read("caption.txt").decode()


def test_ai_image_disclosure_in_caption():
    art = {"source_name": "A", "url": "https://example.com/x", "published_at": None, "source_reliability": 1}
    cap = assemble_caption("body", ["#খবর"], [art], image_is_ai=True)
    assert AI_IMAGE_DISCLOSURE in cap


def test_photo_requires_credit_unless_ai(settings, loaded, tmp_path):
    from PIL import Image
    sid = top_story(loaded)["id"]
    generate_content(settings, loaded, sid)
    photo = tmp_path / "p.jpg"
    Image.new("RGB", (800, 600), (10, 20, 30)).save(photo)
    with pytest.raises(WorkflowError):
        make_posters(settings, loaded, sid, "geye", "photo", ["feed"], photo_path=str(photo), photo_credit="")
    paths = make_posters(settings, loaded, sid, "geye", "photo", ["feed"], photo_path=str(photo),
                         photo_credit="G Media নিজস্ব")
    assert paths[0].exists()


class FakeProvider:
    name, is_paid = "fake", False

    def generate(self, story, story_id=None):
        return GeneratedContent(headline="শিরোনাম", poster_text="পোস্টার",
                                summary='মন্ত্রী বললেন "আমরা ১০০ শতাংশ প্রস্তুত"', caption_body="বডি",
                                hashtags=["#x"], provider="fake", ai_generated=True)


def test_guard_warnings_saved_with_content(settings, loaded):
    sid = top_story(loaded)["id"]
    generate_content(settings, loaded, sid, provider=FakeProvider())
    warnings = loaded.latest_content(sid)["warnings"]
    assert any("উদ্ধৃতি" in w for w in warnings)
