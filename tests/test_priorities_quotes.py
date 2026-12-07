"""West Bengal-first priorities and verbatim quote highlighting.

Tests use invented names (নমুনা নেতা ...) so no statement is ever attributed to a real person.
"""
import pytest

from newsroom.content import WorkflowError, build_poster_spec, generate_content, make_posters
from newsroom.digest import FOOTER, QUOTE_NOTE, format_messages, format_plain, run_digest, select_stories
from newsroom.pipeline import run_cycle
from newsroom.priorities import Priorities, analyze, load_priorities, refine, save_priorities
from newsroom.quotes import extract_from_text, extract_quotes, quote_in_source, speaker_label_bn
from newsroom.scoring import score_story

from conftest import NOW, article

PR = Priorities.from_dict({
    "west_bengal_people": [{"name": "নমুনা নেতা ক", "aliases": ["নমুনা নেতা ক", "Namuna Neta Ka"]}],
    "national_people": [{"name": "কাল্পনিক জাতীয় নেতা", "aliases": ["কাল্পনিক জাতীয় নেতা", "Kalponik Neta"]}],
    "west_bengal_politics_keywords": ["বিধানসভা", "মন্ত্রী", "assembly"],
    "west_bengal_only_keywords": ["নবান্ন"],
    "national_politics_keywords": ["লোকসভা", "UP election"],
})


# ------------------------------------------------------------ priorities --
def test_bundled_list_loads_with_wb_and_national_leaders():
    pr = load_priorities()
    assert len(pr.west_bengal_people) >= 5 and len(pr.national_people) >= 5
    assert pr.points["west_bengal_person"] > pr.points["national_person"]
    # no bare common first names that would match unrelated news
    for p in pr.west_bengal_people + pr.national_people:
        for alias in p["aliases"]:
            assert alias.isascii() or len(alias.split()) >= 2 or len(alias) >= 5, alias


def test_wb_leader_beats_national_and_sets_region():
    wb = analyze("বিধানসভায় নমুনা নেতা কের বক্তব্য", "india", PR)
    nat = analyze("Kalponik Neta in Lucknow", "international", PR)
    assert wb.level == "west_bengal_person" and wb.region == "west_bengal" and wb.points == 20
    assert nat.level == "national_person" and nat.region == "india" and nat.points == 10
    assert analyze("কলকাতায় বৃষ্টি", "west_bengal", PR).points == 0


def test_wb_politics_keywords_only_count_for_wb_stories():
    assert analyze("রাজ্যের মন্ত্রী বললেন", "west_bengal", PR).level == "west_bengal_politics"
    assert analyze("Some minister abroad", "international", PR).level == ""
    only = analyze("নবান্নে বৈঠক", "india", PR)
    assert only.level == "west_bengal_politics" and only.region == "west_bengal"
    assert analyze("UP election campaign heats up", "india", PR).level == "national_politics"


def test_english_names_match_whole_words_only():
    assert analyze("Namuna Neta Ka said", "india", PR).level == "west_bengal_person"
    assert analyze("Namuna Neta Kafeteria opened", "india", PR).level != "west_bengal_person"


def test_refine_category_and_region():
    assert refine("নমুনা নেতা ক মিছিলে হাঁটলেন", "general", "india", PR) == ("politics", "west_bengal")
    assert refine("নমুনা নেতা ক ক্রিকেট ম্যাচ দেখলেন", "sports", "india", PR) == ("sports", "west_bengal")


def test_priority_component_in_score():
    arts = [article("বিধানসভায় নমুনা নেতা ক-এর ভাষণ")]
    score, parts = score_story({"region": "west_bengal", "category": "politics"}, arts, "single_source", NOW, PR)
    plain, plain_parts = score_story({"region": "west_bengal", "category": "politics"},
                                     [article("শহরে নতুন উড়ালপুল")], "single_source", NOW, PR)
    assert parts["priority"]["points"] == 20 and plain_parts["priority"]["points"] == 0
    assert score > plain


def test_dashboard_saved_list_overrides_bundled(settings):
    assert load_priorities(settings).source_file.endswith("config/priorities.yaml")
    save_priorities(settings, PR)
    pr = load_priorities(settings)
    assert str(settings.data_dir) in pr.source_file
    assert pr.west_bengal_people[0]["name"] == "নমুনা নেতা ক"


# ---------------------------------------------------------------- quotes --
def q1(text):
    found = extract_from_text(text, PR)
    assert found, text
    return found[0]


def test_bengali_speaker_patterns():
    q = q1("বিধানসভায় নমুনা নেতা ক বলেন, “রাস্তার কাজ এই মাসেই শুরু হবে।”")
    assert q["text"] == "রাস্তার কাজ এই মাসেই শুরু হবে।"
    assert q["speaker"] == "নমুনা নেতা ক" and q["speaker_basis"] == "pattern" and q["level"] == "west_bengal"
    q = q1("“কাজ চলছে দ্রুত গতিতে,” বলেন কাল্পনিক বিধায়ক খ।")
    assert q["text"] == "কাজ চলছে দ্রুত গতিতে" and q["speaker"] == "কাল্পনিক বিধায়ক খ"
    q = q1("“এটা মানুষের জয়” বলে মন্তব্য করেন কাল্পনিক বিধায়ক খ।")
    assert q["speaker"] == "কাল্পনিক বিধায়ক খ"
    q = q1("বাজেট অধিবেশনে কাল্পনিক মন্ত্রী গ বলেন, “বরাদ্দ বাড়ানো হয়েছে।”")
    assert q["speaker"] == "কাল্পনিক মন্ত্রী গ"


def test_english_speaker_patterns():
    assert q1('"We will win this seat," said Sample Leader D.')["speaker"] == "Sample Leader D"
    assert q1('Sample Leader D said: "Jobs come first for us."')["speaker"] == "Sample Leader D"
    assert q1('"Jobs come first for us," Sample Leader D said.')["speaker"] == "Sample Leader D"


def test_never_guesses_the_wrong_speaker():
    # The listed leader is the one being criticised (genitive "-এর"/"-র"), not the speaker.
    q = q1("এদিন নমুনা নেতা কের সমালোচনা করে তিনি বলেন, “এই অভিযোগ ভিত্তিহীন।”")
    assert q["speaker"] == "" and speaker_label_bn(q) == "বক্তা যাচাই করুন"
    q = q1('"We will win," he said.')
    assert q["speaker"] == ""
    # A name inside the quote is not the speaker.
    q = q1("সভায় স্লোগান ওঠে, “নমুনা নেতা ক ফিরে যাও” ।")
    assert q["speaker"] != "নমুনা নেতা ক"


def test_nearby_leader_is_marked_probable():
    q = q1("নমুনা নেতা ক আজ মিছিলে হাঁটলেন। মঞ্চে উঠে: “লড়াই চলবে শেষ পর্যন্ত”")
    assert q["speaker"] in ("", "নমুনা নেতা ক")
    if q["speaker"]:
        assert q["speaker_basis"] == "nearby" and "যাচাই" in speaker_label_bn(q)


def test_quote_text_is_verbatim_and_filtered():
    assert extract_from_text("তিনি বলেন “হ্যাঁ”।", PR) == []  # too short
    text = "কাল্পনিক বিধায়ক খ বলেন, “আমাদের প্রশ্নের উত্তর দেওয়া হয়নি, তাই আমরা ওয়াকআউট করেছি।”"
    q = q1(text)
    assert q["text"] in text


def test_extract_quotes_dedupes_orders_and_keeps_sources():
    arts = [
        article("কাল্পনিক খবর", source="Src B", rel=2, summary="কাল্পনিক বিধায়ক খ বলেন, “আমরা পথে নামব আবার।”"),
        article("কাল্পনিক খবর ২", source="Src A", rel=1,
                summary="নমুনা নেতা ক বলেন, “উন্নয়নের কাজ থামবে না।” কাল্পনিক বিধায়ক খ বলেন, “আমরা পথে নামব আবার।”"),
    ]
    qs = extract_quotes(arts, PR)
    assert [q["text"] for q in qs] == ["উন্নয়নের কাজ থামবে না।", "আমরা পথে নামব আবার।"]  # leader first, no dupes
    assert all(q["url"].startswith("https://example.com") and q["source_name"] and q["published_at"] for q in qs)


def test_quote_in_source():
    arts = [article("শিরোনাম", summary="নমুনা নেতা ক বলেন, “উন্নয়নের কাজ থামবে না।”")]
    assert quote_in_source("উন্নয়নের কাজ থামবে না।", arts)
    assert not quote_in_source("উন্নয়নের কাজ থামবে না, বিরোধীরা হারবে।", arts)


# ------------------------------------------------------- bulletin & content --
def test_bulletin_puts_west_bengal_first_and_keeps_national_slots(settings, db):
    settings.digest_enabled = False
    run_cycle(settings, db, now=NOW)
    settings.digest_max_items, settings.digest_national_slots = 6, 2
    chosen = select_stories(settings, db)
    regions = [s["region"] for s in chosen]
    assert regions[:4] == ["west_bengal"] * 4 and set(regions[4:]) <= {"india", "international"}
    # inside West Bengal, political stories (assembly) come before others
    assert "বিধানসভা" in chosen[0]["title"]
    assert chosen[0]["score_breakdown"]["priority"]["points"] > 0


def test_bulletin_has_sections_and_highlighted_verbatim_quotes(settings, db):
    settings.digest_max_items = 50
    run_cycle(settings, db, now=NOW)
    items = db.recent_digests()[0]["items"]
    first_non_wb = next(i for i, x in enumerate(items) if x["region"] != "west_bengal")
    assert all(x["region"] == "west_bengal" for x in items[:first_non_wb])
    quoted = [x for x in items if x["quotes"]]
    assert quoted and quoted[0]["region"] == "west_bengal"
    for item in quoted:
        story_text = " ".join(f"{a['title']} {a['summary']}" for a in db.story_articles(item["story_id"]))
        for q in item["quotes"]:
            assert q["text"] in story_text  # never fabricated
        assert item["short"].count("“") == item["short"].count("”")
    msg = "\n".join(format_messages(items, settings.timezone, True, NOW))
    assert msg.index("পশ্চিমবঙ্গ") < msg.index("জাতীয়")
    assert "💬 <b><i>“" in msg and QUOTE_NOTE in msg and FOOTER in msg
    plain = format_plain(items, settings.timezone)
    assert "━━ 🟥 পশ্চিমবঙ্গ ━━" in plain and "💬 “" in plain


def test_old_bulletins_without_region_still_render(settings):
    item = {"story_id": 1, "title": "শিরোনাম", "short": "বিবরণ", "place": "ভারত", "category": "সাধারণ",
            "score": 60, "urgent": False, "verification": "single_source", "source_count": 1,
            "source_name": "Src", "source_url": "https://example.com/a", "published_at": NOW.isoformat(),
            "is_sample": True}
    assert "শিরোনাম" in format_plain([item], settings.timezone)
    assert "শিরোনাম" in format_messages([item], settings.timezone, True, NOW)[0]


@pytest.fixture
def assembly_story(settings, db):
    settings.digest_enabled = False
    run_cycle(settings, db, now=NOW)
    story = next(s for s in db.list_stories() if "বিধানসভায় বাজেট" in s["title"])
    generate_content(settings, db, story["id"])
    return story


def test_caption_gets_verbatim_quote_with_speaker(settings, db, assembly_story):
    content = db.latest_content(assembly_story["id"])
    assert "💬 “" in content["caption"] and "নমুনা মন্ত্রী ক" in content["caption"]
    assert any("উদ্ধৃতি" in w for w in content["warnings"])


def test_quote_card_poster(settings, db, assembly_story):
    sid = assembly_story["id"]
    quote = extract_quotes(db.story_articles(sid))[0]
    paths = make_posters(settings, db, sid, "geye", "quote", ["feed", "story"], quote_text=quote["text"],
                         quote_speaker="নমুনা মন্ত্রী ক (কাল্পনিক)")
    assert len(paths) == 2 and all(p.exists() for p in paths)
    spec = build_poster_spec(settings, db, sid, "geye", "quote", "feed", quote_text=quote["text"],
                             quote_speaker="নমুনা মন্ত্রী ক")
    assert spec.draft and spec.sample and spec.quote_text == quote["text"]


def test_quote_card_refuses_unsafe_input(settings, db, assembly_story):
    sid = assembly_story["id"]
    real = extract_quotes(db.story_articles(sid))[0]["text"]
    with pytest.raises(WorkflowError, match="বক্তার নাম"):
        build_poster_spec(settings, db, sid, "geye", "quote", "feed", quote_text=real, quote_speaker="")
    with pytest.raises(WorkflowError, match="বক্তার নাম"):
        build_poster_spec(settings, db, sid, "geye", "quote", "feed", quote_text=real,
                          quote_speaker="বক্তা যাচাই করুন")
    with pytest.raises(WorkflowError, match="হুবহু পাওয়া যায়নি"):
        build_poster_spec(settings, db, sid, "geye", "quote", "feed", quote_text="একটি বানানো কথা যা সূত্রে নেই",
                          quote_speaker="নমুনা মন্ত্রী ক")
    # an editor may use a quote from the full report/video only after confirming it word for word
    build_poster_spec(settings, db, sid, "geye", "quote", "feed", quote_text="মূল ভিডিওতে বলা অন্য একটি কথা",
                      quote_speaker="নমুনা মন্ত্রী ক", quote_confirmed=True)
    with pytest.raises(WorkflowError, match="কেটে ছোট করা হয় না"):
        make_posters(settings, db, sid, "geye", "quote", ["feed"], quote_text="খুব লম্বা উদ্ধৃতি " * 120,
                     quote_speaker="নমুনা মন্ত্রী ক", quote_confirmed=True)


def test_digest_quotes_flow_through_run_digest(settings, db):
    settings.digest_enabled = False
    run_cycle(settings, db, now=NOW)
    settings.digest_enabled = True
    result = run_digest(settings, db, now=NOW)
    assert any(i["quotes"] for i in result.items)
