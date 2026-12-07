from newsroom.categorize import detect_category, detect_region
from newsroom.scoring import score_story
from newsroom.verification import verify_story

from conftest import NOW, article


def codes(flags):
    return {f.code for f in flags}


def test_multi_source_story_is_confirmed():
    arts = [article("বৃষ্টির সতর্কতা", "A", 1), article("বৃষ্টির সতর্কতা জারি", "B", 2)]
    r = verify_story(arts, NOW)
    assert r.status == "confirmed"
    assert r.confidence < 100  # never claims certainty


def test_single_source_flagged():
    r = verify_story([article("মেট্রোর নতুন সময়সূচি", "A", 2)], NOW)
    assert r.status == "single_source"
    assert "single_source" in codes(r.fact_flags)


def test_viral_health_claim_is_high_risk_with_policy_flag():
    a = article("ভাইরাল ভিডিওতে দাবি, অলৌকিক ভেষজে ক্যান্সার সারে", "Social", 3,
                summary="হোয়াটসঅ্যাপে ছড়ানো ভিডিও")
    r = verify_story([a], NOW)
    assert r.status == "high_risk"
    assert {"misinfo_pattern", "claim_language", "low_reliability"} <= codes(r.fact_flags)
    assert "health" in codes(r.policy_flags)


def test_allegation_marked_unverified_and_legal_flag():
    r = verify_story([article("প্রতারণার অভিযোগে গ্রেফতার দুই", "A", 2)], NOW)
    assert r.status == "unverified"
    assert "legal" in codes(r.policy_flags)


def test_sensitive_topics_flagged():
    r = verify_story([article("নাবালিকাকে ধর্ষণের অভিযোগ", "A", 2)], NOW)
    assert {"sexual_violence", "minors"} <= codes(r.policy_flags)


def test_stale_and_sample_flags():
    r = verify_story([article("পুরনো খবর", "A", 1, minutes_ago=60 * 30, sample=True)], NOW)
    assert {"stale", "sample_data"} <= codes(r.fact_flags)


def test_score_range_and_ordering():
    wb = {"category": "weather", "region": "west_bengal"}
    intl = {"category": "science", "region": "international"}
    fresh = [article("ভারী বৃষ্টির সতর্কতা", "A", 1, minutes_ago=10), article("বৃষ্টির সতর্কতা", "B", 2, minutes_ago=5)]
    old = [article("A study on monsoon", "X", 2, minutes_ago=60 * 30, lang="en")]
    s1, breakdown = score_story(wb, fresh, "confirmed", NOW)
    s2, _ = score_story(intl, old, "single_source", NOW)
    assert 0 <= s2 < s1 <= 100
    assert breakdown["region"]["points"] == 20


def test_risk_penalty_lowers_score():
    story = {"category": "health", "region": "west_bengal"}
    arts = [article("দাবি", "A", 3)]
    ok, _ = score_story(story, arts, "single_source", NOW)
    risky, _ = score_story(story, arts, "high_risk", NOW)
    assert risky < ok


def test_category_and_region_detection():
    assert detect_category("মোহনবাগানের জয়, ফুটবল লিগে শীর্ষে") == "sports"
    assert detect_category("মাধ্যমিক পরীক্ষার রুটিন") == "education"
    assert detect_region("কলকাতায় মেট্রো") == "west_bengal"
    assert detect_region("Supreme Court verdict in Delhi") == "india"
    assert detect_region("Monsoon study over the Bay of Bengal", hint="international") == "international"
