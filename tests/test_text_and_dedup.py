from newsroom.dedup import canonical_url, find_matching_story, strip_tracking, url_hash
from newsroom.textutils import bn_datetime, is_bengali, similarity, to_ascii_digits, to_bn_digits, truncate_words


def test_digit_conversion_roundtrip():
    assert to_bn_digits(2026) == "২০২৬"
    assert to_ascii_digits("৪৮ ঘণ্টা") == "48 ঘণ্টা"


def test_bengali_detection():
    assert is_bengali("কলকাতায় বৃষ্টি")
    assert not is_bengali("Rain in Kolkata")


def test_bn_datetime_uses_ist():
    assert bn_datetime("2026-12-07T06:00:00+00:00") == "৭ ডিসেম্বর ২০২৬, সকাল ১১:৩০"


def test_truncate_words_never_cuts_mid_word():
    out = truncate_words("এক দুই তিন চার পাঁচ ছয়", 12)
    assert out.endswith("…") and "পাঁ…" not in out


def test_tracking_params_ignored_for_duplicates():
    a = "https://www.example.com/news/1?utm_source=fb&id=5"
    b = "https://example.com/news/1/?id=5&fbclid=xyz"
    assert canonical_url(a) == canonical_url(b)
    assert url_hash(a) == url_hash(b)
    assert strip_tracking(a) == "https://www.example.com/news/1?id=5"


def test_similar_bengali_headlines_match():
    a = "দক্ষিণবঙ্গে আগামী ৪৮ ঘণ্টায় ভারী বৃষ্টির সতর্কতা, কলকাতাতেও বৃষ্টির সম্ভাবনা"
    b = "দক্ষিণবঙ্গে ভারী বৃষ্টির সতর্কতা জারি, আগামী ৪৮ ঘণ্টা কলকাতায় বৃষ্টি"
    c = "মাধ্যমিক পরীক্ষার রুটিন প্রকাশ করল পর্ষদ"
    assert similarity(a, b) >= 0.55
    assert similarity(a, c) < 0.3


def test_find_matching_story_respects_language_and_threshold():
    candidates = [
        {"story_id": 1, "title": "Centre approves new rural roads scheme for eastern states", "language": "en"},
        {"story_id": 2, "title": "মাধ্যমিক পরীক্ষার রুটিন প্রকাশ", "language": "bn"},
    ]
    sid, _ = find_matching_story("New rural roads scheme for eastern states approved by Centre", "en", candidates, 0.55)
    assert sid == 1
    sid, _ = find_matching_story("Stock markets close higher", "en", candidates, 0.55)
    assert sid is None
