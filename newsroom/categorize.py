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
    "prime minister", "union government", "centre", "rbi", "isro", "modi",
    "ভারত", "দিল্লি", "মুম্বই", "সুপ্রিম কোর্ট", "প্রধানমন্ত্রী", "কেন্দ্র", "কেন্দ্রীয়", "লোকসভা",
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
