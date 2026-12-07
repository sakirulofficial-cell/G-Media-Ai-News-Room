import sqlite3

from newsroom.categorize import detect_place, place_label_bn
from newsroom.db import Database
from newsroom.digest import FOOTER, format_messages, format_plain, run_digest
from newsroom.pipeline import run_cycle

from conftest import NOW


def test_place_detection():
    assert detect_place("কলকাতা মেট্রোর নতুন সময়সূচি") == "কলকাতা"
    assert detect_place("Heavy rain in Siliguri") == "শিলিগুড়ি"
    assert detect_place("No place here") is None
    assert place_label_bn("কলকাতায় বৃষ্টি", "west_bengal") == "কলকাতা, পশ্চিমবঙ্গ"
    assert place_label_bn("Stock market news", "india") == "ভারত"


def test_bulletin_contains_important_new_stories_once(settings, db):
    settings.digest_max_items = 50
    r = run_cycle(settings, db, now=NOW)
    assert r.digest_items >= 1 and r.alerts == 0  # bulletin replaces one-by-one alerts
    digest = db.recent_digests()[0]
    assert digest["status"] == "dry_run"
    assert all(item["score"] >= settings.digest_min_score for item in digest["items"])
    item = digest["items"][0]
    for key in ("title", "short", "place", "source_url", "published_at"):
        assert item[key]
    assert len(item["short"]) <= 210
    # second cycle: nothing new -> no new bulletin, no message
    log_before = len(db.telegram_log(500))
    r2 = run_cycle(settings, db, now=NOW)
    assert r2.digest_items == 0 and len(db.recent_digests()) == 1
    assert len(db.telegram_log(500)) == log_before


def test_bulletin_skips_low_score_rejected_and_keeps_stories_new(settings, db):
    settings.digest_enabled = False
    run_cycle(settings, db, now=NOW)
    top = db.list_stories()[0]
    db.update_story(top["id"], status="rejected")
    settings.digest_enabled = True
    result = run_digest(settings, db, now=NOW)
    ids = {i["story_id"] for i in result.items}
    assert top["id"] not in ids
    low = [s for s in db.list_stories() if s["score"] < settings.digest_min_score]
    assert low and not ids & {s["id"] for s in low}
    # bulletin text is saved for the editor, but stories stay in the "new" queue
    assert all(db.get_story(i)["status"] == "new" for i in ids)
    assert all(db.latest_content(i) for i in ids)


def test_max_items(settings, db):
    settings.digest_max_items = 2
    run_cycle(settings, db, now=NOW)
    assert len(db.recent_digests()[0]["items"]) == 2


def test_message_format_and_split(settings):
    item = {"story_id": 1, "title": "শিরোনাম <b>", "short": "বিবরণ " * 30, "place": "কলকাতা, পশ্চিমবঙ্গ",
            "category": "আবহাওয়া", "score": 85, "urgent": True, "verification": "confirmed", "source_count": 2,
            "source_name": "Src", "source_url": "https://example.com/a", "published_at": NOW.isoformat(),
            "is_sample": True, "needs_translation": False}
    msgs = format_messages([item] * 30, settings.timezone, test_mode=True, now=NOW)
    assert len(msgs) > 1 and all(len(m) <= 4096 for m in msgs)
    assert "টেস্ট" in msgs[0] and msgs[-1].endswith(FOOTER)
    assert "&lt;b&gt;" in msgs[0]  # titles are HTML-escaped
    plain = format_plain([item], settings.timezone)
    assert "📍 কলকাতা, পশ্চিমবঙ্গ" in plain and "<" not in plain.split("\n")[2]


def test_telegram_error_is_reported(settings, db):
    class Failing:
        def send_message(self, *a, **k):
            return {"ok": False, "error": "chat not found"}
    run_cycle(settings, db, now=NOW, notifier=Failing())
    assert db.recent_digests()[0]["status"] == "error"


def test_old_database_is_upgraded(tmp_path):
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE stories (id INTEGER PRIMARY KEY, title TEXT NOT NULL, category TEXT, region TEXT,"
                " language TEXT, score INTEGER DEFAULT 0, score_breakdown TEXT DEFAULT '{}', verification_status"
                " TEXT, verification TEXT, source_count INTEGER, status TEXT DEFAULT 'new', is_sample INTEGER,"
                " alerted INTEGER, editor_notes TEXT, approved_by TEXT, approved_at TEXT, approval_checklist TEXT,"
                " first_seen_at TEXT, updated_at TEXT)")
    con.commit()
    con.close()
    db = Database(path)
    cols = {r["name"] for r in db.conn.execute("PRAGMA table_info(stories)")}
    assert "digested_at" in cols
    db.close()
