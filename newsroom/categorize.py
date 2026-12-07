"""Keyword-based category and region detection (English + Bengali).

This is deliberately simple and transparent so editors can understand and
extend it: just add words to the lists below.
"""
from __future__ import annotations

from .textutils import contains_any

CATEGORY_LABELS_BN = {
    "politics": "রাজনীতি",
    "sports": "খেলা",
    "entertainment": "বিনোদন",
    "education": "শিক্ষা",
    "business": "ব্যবসা-বাণিজ্য",
    "science": "বিজ্ঞান",
    "technology": "প্রযুক্তি",
    "health": "স্বাস্থ্য",
    "crime": "অপরাধ",
    "weather": "আবহাওয়া",
    "general": "সাধারণ",
}

REGION_LABELS_BN = {
    "west_bengal": "পশ্চিমবঙ্গ",
    "india": "ভারত",
    "international": "আন্তর্জাতিক",
}

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "politics": ["election", "minister", "chief minister", "parliament", "assembly", "bjp", "tmc",
                 "trinamool", "congress", "cpi(m)", "party", "lok sabha", "rajya sabha", "governor",
                 "policy", "নির্বাচন", "ভোট", "মন্ত্রী", "মুখ্যমন্ত্রী", "বিধানসভা", "সংসদ", "তৃণমূল",
                 "বিজেপি", "কংগ্রেস", "সিপিএম", "রাজ্যপাল", "নবান্ন", "রাজনীতি", "পঞ্চায়েত"],
    "sports": ["cricket", "football", "ipl", "match", "tournament", "olympic", "mohun bagan",
               "east bengal", "world cup", "goal", "wicket", "ক্রিকেট", "ফুটবল", "ম্যাচ", "মোহনবাগান",
               "ইস্টবেঙ্গল", "বিশ্বকাপ", "গোল", "উইকেট", "খেলা", "টুর্নামেন্ট", "অলিম্পিক"],
    "entertainment": ["film", "movie", "actor", "actress", "bollywood", "tollywood", "music", "song",
                      "web series", "box office", "ছবি মুক্তি", "সিনেমা", "অভিনেতা", "অভিনেত্রী", "টলিউড",
                      "বলিউড", "গান", "সিরিজ", "বিনোদন", "চলচ্চিত্র"],
    "education": ["exam", "result", "school", "college", "university", "student", "admission",
                  "board", "neet", "jee", "wbjee", "পরীক্ষা", "ফল প্রকাশ", "স্কুল", "কলেজ", "বিশ্ববিদ্যালয়",
                  "ছাত্র", "পড়ুয়া", "মাধ্যমিক", "উচ্চমাধ্যমিক", "ভর্তি", "শিক্ষা", "শিক্ষক"],
    "business": ["market", "sensex", "nifty", "rupee", "economy", "gdp", "inflation", "bank", "company",
                 "shares", "stock", "price", "budget", "বাজার", "শেয়ার", "অর্থনীতি", "দাম", "ব্যাঙ্ক",
                 "মূল্যবৃদ্ধি", "বাজেট", "সেনসেক্স", "ব্যবসা", "শিল্প"],
    "science": ["isro", "nasa", "space", "research", "scientist", "study finds", "satellite", "climate",
                "ইসরো", "মহাকাশ", "গবেষণা", "বিজ্ঞানী", "উপগ্রহ", "বিজ্ঞান", "জলবায়ু"],
    "technology": ["ai ", "artificial intelligence", "smartphone", "mobile app", "internet", "cyber", "tech",
                   "software", "startup", "5g", "কৃত্রিম বুদ্ধিমত্তা", "স্মার্টফোন", "অ্যাপ", "ইন্টারনেট",
                   "প্রযুক্তি", "সাইবার"],
    "health": ["hospital", "doctor", "disease", "vaccine", "dengue", "virus", "health", "covid",
               "cancer", "হাসপাতাল", "ক্যান্সার", "চিকিৎসা", "চিকিৎসক", "ডাক্তার", "রোগ", "ডেঙ্গি", "টিকা", "স্বাস্থ্য", "ভাইরাস"],
    "crime": ["police", "arrest", "murder", "theft", "robbery", "fraud", "court", "cbi", "ed raid",
              "পুলিশ", "গ্রেফতার", "খুন", "চুরি", "ডাকাতি", "প্রতারণা", "আদালত", "সিবিআই", "ইডি"],
    "weather": ["rainfall", "heavy rain", "cyclone", "storm", "heatwave", "weather", "imd", "flood", "temperature",
                "বৃষ্টি", "ঘূর্ণিঝড়", "ঝড়", "তাপপ্রবাহ", "আবহাওয়া", "বন্যা", "তাপমাত্রা", "শীত"],
}

WEST_BENGAL_KEYWORDS = [
    "west bengal", "kolkata", "calcutta", "howrah", "siliguri", "darjeeling", "durgapur", "asansol",
    "medinipur", "midnapore", "bardhaman", "burdwan", "nadia", "hooghly", "malda", "murshidabad",
    "cooch behar", "jalpaiguri", "sundarban", "digha", "nabanna", "bengal government",
    "পশ্চিমবঙ্গ", "কলকাতা", "হাওড়া", "শিলিগুড়ি", "দার্জিলিং", "দুর্গাপুর", "আসানসোল", "মেদিনীপুর",
    "বর্ধমান", "নদিয়া", "হুগলি", "মালদা", "মুর্শিদাবাদ", "কোচবিহার", "জলপাইগুড়ি", "সুন্দরবন",
    "দিঘা", "নবান্ন", "রাজ্য সরকার", "বাংলার",
]

INDIA_KEYWORDS = [
    "india", "indian", "delhi", "mumbai", "chennai", "bengaluru", "supreme court", "lok sabha",
    "prime minister", "union government", "centre", "rbi", "isro", "modi", "uttar pradesh", "lucknow",
    "parliament", "rajya sabha",
    "ভারত", "দিল্লি", "মুম্বই", "সুপ্রিম কোর্ট", "প্রধানমন্ত্রী", "কেন্দ্র", "কেন্দ্রীয়", "লোকসভা",
    "উত্তরপ্রদেশ", "লখনউ", "সংসদ", "রাজ্যসভা",
]


def detect_category(text: str, hint: str | None = None) -> str:
    scores = {cat: len(contains_any(text, kws)) for cat, kws in CATEGORY_KEYWORDS.items()}
    best = max(scores, key=scores.get)
    if scores[best] == 0:
        return hint if hint in CATEGORY_LABELS_BN else "general"
    return best


def detect_region(text: str, hint: str | None = None) -> str:
    if contains_any(text, WEST_BENGAL_KEYWORDS):
        return "west_bengal"
    if contains_any(text, INDIA_KEYWORDS):
        return "india"
    if hint in REGION_LABELS_BN:
        return hint
    return "international"


# Place names for "where is it happening" (📍). Order matters: more specific places first.
# Each entry: (Bengali display name, keywords in English/Bengali)
PLACES: list[tuple[str, list[str]]] = [
    ("কলকাতা", ["kolkata", "calcutta", "কলকাতা"]),
    ("হাওড়া", ["howrah", "হাওড়া"]),
    ("শিলিগুড়ি", ["siliguri", "শিলিগুড়ি"]),
    ("দার্জিলিং", ["darjeeling", "দার্জিলিং"]),
    ("দুর্গাপুর", ["durgapur", "দুর্গাপুর"]),
    ("আসানসোল", ["asansol", "আসানসোল"]),
    ("মেদিনীপুর", ["medinipur", "midnapore", "মেদিনীপুর"]),
    ("বর্ধমান", ["bardhaman", "burdwan", "বর্ধমান"]),
    ("নদিয়া", ["nadia", "নদিয়া"]),
    ("হুগলি", ["hooghly", "হুগলি"]),
    ("মালদা", ["malda", "মালদা"]),
    ("মুর্শিদাবাদ", ["murshidabad", "মুর্শিদাবাদ"]),
    ("কোচবিহার", ["cooch behar", "কোচবিহার"]),
    ("জলপাইগুড়ি", ["jalpaiguri", "জলপাইগুড়ি"]),
    ("সুন্দরবন", ["sundarban", "সুন্দরবন"]),
    ("দিঘা", ["digha", "দিঘা"]),
    ("দক্ষিণবঙ্গ", ["south bengal", "দক্ষিণবঙ্গ"]),
    ("উত্তরবঙ্গ", ["north bengal", "উত্তরবঙ্গ"]),
    ("পশ্চিমবঙ্গ", ["west bengal", "পশ্চিমবঙ্গ", "নবান্ন", "nabanna"]),
    ("দিল্লি", ["delhi", "দিল্লি"]),
    ("মুম্বই", ["mumbai", "মুম্বই"]),
    ("চেন্নাই", ["chennai", "চেন্নাই"]),
    ("বেঙ্গালুরু", ["bengaluru", "bangalore", "বেঙ্গালুরু"]),
    ("হায়দরাবাদ", ["hyderabad", "হায়দরাবাদ"]),
    ("অসম", ["assam", "guwahati", "অসম", "গুয়াহাটি"]),
    ("উত্তরপ্রদেশ", ["uttar pradesh", "lucknow", "উত্তরপ্রদেশ", "লখনউ"]),
    ("বিহার", ["bihar", "patna", "বিহার", "পটনা"]),
    ("ওড়িশা", ["odisha", "bhubaneswar", "ওড়িশা"]),
    ("ঝাড়খণ্ড", ["jharkhand", "ranchi", "ঝাড়খণ্ড"]),
    ("বাংলাদেশ", ["bangladesh", "dhaka", "বাংলাদেশ", "ঢাকা"]),
    ("নেপাল", ["nepal", "kathmandu", "নেপাল"]),
    ("পাকিস্তান", ["pakistan", "islamabad", "পাকিস্তান"]),
    ("চিন", ["china", "beijing", "চিন", "চীন"]),
    ("আমেরিকা", ["united states", "washington", "america", "আমেরিকা", "মার্কিন"]),
    ("ব্রিটেন", ["britain", "london", "british", "ব্রিটেন", "লন্ডন"]),
    ("রাশিয়া", ["russia", "moscow", "রাশিয়া"]),
    ("ইউক্রেন", ["ukraine", "kyiv", "ইউক্রেন"]),
    ("ইজরায়েল", ["israel", "ইজরায়েল"]),
    ("গাজা", ["gaza", "গাজা"]),
    ("ইরান", ["iran", "tehran", "ইরান"]),
    ("জাপান", ["japan", "tokyo", "জাপান"]),
]


def detect_place(text: str) -> str | None:
    """Most specific place mentioned in the text (Bengali name), or None."""
    for name, keywords in PLACES:
        if contains_any(text, keywords):
            return name
    return None


def place_label_bn(text: str, region: str) -> str:
    """e.g. 'কলকাতা, পশ্চিমবঙ্গ' or 'ভারত' — where the story is happening."""
    place = detect_place(text)
    region_bn = REGION_LABELS_BN.get(region, "")
    if place and place != region_bn:
        return f"{place}, {region_bn}" if region_bn else place
    return region_bn or "অজানা স্থান"
