from PIL import Image

from newsroom.brands import DEFAULT_BRANDS, get_brand, save_brand, save_logo
from newsroom.pipeline import run_cycle
from newsroom.poster import PosterSpec, render_poster

from conftest import NOW


def test_cycle_groups_duplicates_and_is_idempotent(settings, db):
    r1 = run_cycle(settings, db, now=NOW)
    assert r1.fetched == 21 and r1.new_articles == 21
    assert r1.new_stories < r1.new_articles  # near-duplicates were grouped
    rain = [s for s in db.list_stories() if "বৃষ্টির" in s["title"]][0]
    assert rain["source_count"] == 3 and rain["verification_status"] == "confirmed"
    r2 = run_cycle(settings, db, now=NOW)
    assert r2.new_articles == 0 and r2.duplicates == 21 and r2.alerts == 0


def test_alerts_go_to_dry_run_log_by_default(settings, db):
    settings.digest_enabled = False  # classic one-message-per-story alerts
    r = run_cycle(settings, db, now=NOW)
    assert r.alerts >= 1
    log = db.telegram_log()
    assert all(row["status"] == "dry_run" for row in log)
    assert "প্রকাশের আগে" in log[0]["detail"] or "টেস্ট" in log[0]["detail"]


def test_rss_feed_failure_does_not_stop_cycle(settings, db, monkeypatch, tmp_path):
    srcs = tmp_path / "sources.yaml"
    srcs.write_text("sources:\n  - {id: bad, name: Bad, url: 'https://invalid.example/rss'}\n", encoding="utf-8")
    settings.news_source_mode, settings.sources_file = "rss", srcs

    def boom(*a, **k):
        raise ConnectionError("network down")
    monkeypatch.setattr("requests.Session.get", boom)
    r = run_cycle(settings, db, now=NOW)
    assert r.errors and "Bad" in r.errors[0]
    assert db.get_feed_state("bad")["last_error"]


def test_rss_parsing(settings, db, monkeypatch, tmp_path):
    rss = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>T</title>
    <item><title>Kolkata metro extends service hours</title><link>https://news.example/a</link>
    <description>&lt;p&gt;Metro will run longer.&lt;/p&gt;</description><pubDate>Mon, 07 Dec 2026 05:00:00 GMT</pubDate></item>
    </channel></rss>"""

    class Resp:
        status_code, content, headers = 200, rss, {"ETag": "abc"}

        def raise_for_status(self):
            pass
    monkeypatch.setattr("requests.Session.get", lambda *a, **k: Resp())
    srcs = tmp_path / "sources.yaml"
    srcs.write_text("sources:\n  - {id: t, name: Test Feed, url: 'https://news.example/rss', reliability: 2}\n",
                    encoding="utf-8")
    settings.news_source_mode, settings.sources_file = "rss", srcs
    r = run_cycle(settings, db, now=NOW)
    assert r.new_articles == 1 and not r.errors
    art = db.story_articles(db.list_stories()[0]["id"])[0]
    assert art["summary"] == "Metro will run longer." and art["region"] == "west_bengal"
    assert db.get_feed_state("t")["etag"] == "abc"


def test_poster_sizes_and_templates(settings):
    for size, dims in (("feed", (1080, 1350)), ("story", (1080, 1920))):
        for template in ("classic", "bold"):
            img = render_poster(PosterSpec(headline="কলকাতায় ভারী বৃষ্টির সতর্কতা " * 3, brand=DEFAULT_BRANDS["geye"],
                                           size=size, template=template, category_label="আবহাওয়া",
                                           subtext="সারাংশ " * 30, source_line="সূত্র: নমুনা"), settings)
            assert img.size == dims


def test_draft_watermark_changes_pixels(settings):
    spec = dict(headline="শিরোনাম", brand=DEFAULT_BRANDS["gbangla"], category_label="খেলা")
    clean = render_poster(PosterSpec(**spec, draft=False), settings)
    draft = render_poster(PosterSpec(**spec, draft=True), settings)
    assert clean.tobytes() != draft.tobytes()


def test_brand_validation_and_logo_upload(settings, db, tmp_path):
    bad = {**DEFAULT_BRANDS["geye"], "primary_color": "red"}
    assert save_brand(db, "geye", bad)
    good = {**DEFAULT_BRANDS["geye"], "primary_color": "#112233", "handle": "fb.com/test"}
    assert save_brand(db, "geye", good) == []
    assert get_brand(db, "geye")["primary_color"] == "#112233"
    buf = tmp_path / "logo.png"
    Image.new("RGBA", (300, 300), (255, 0, 0, 128)).save(buf)
    path = save_logo(settings, db, "geye", buf.read_bytes())
    assert path.exists() and get_brand(db, "geye")["logo_file"] == "logo.png"


def test_invalid_upload_rejected(settings, db):
    import pytest
    with pytest.raises(ValueError):
        save_logo(settings, db, "geye", b"not an image")
