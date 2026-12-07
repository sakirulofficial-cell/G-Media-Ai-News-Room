"""Verification ASSISTANCE (not automatic fact-checking).

Produces a status + a list of human-readable flags (in Bengali) that tell the
editor what to double-check. Final verification is always the editor's job.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta

from .textutils import contains_any, parse_iso, utcnow

STATUS_LABELS_BN = {
    "confirmed": "একাধিক নির্ভরযোগ্য সূত্রে পাওয়া গেছে",
    "single_source": "একটি মাত্র সূত্র — যাচাই প্রয়োজন",
    "unverified": "অসমর্থিত দাবি — সতর্কতা",
    "high_risk": "উচ্চ ঝুঁকি — প্রকাশের আগে বিশেষ যাচাই",
}
STATUS_ICONS = {"confirmed": "🟢", "single_source": "🟡", "unverified": "🟠", "high_risk": "🔴"}

DISCLAIMER_BN = ("⚠️ এটি স্বয়ংক্রিয় যাচাই-সহায়তা মাত্র। মূল সূত্র খুলে তথ্য, নাম, সংখ্যা ও উদ্ধৃতি "
                 "মিলিয়ে নেওয়া এবং চূড়ান্ত সিদ্ধান্ত নেওয়া সম্পাদকের দায়িত্ব।")

CLAIM_WORDS = [
    "allegedly", "reportedly", "rumour", "rumor", "unconfirmed", "purportedly", "sources said",
    "claimed", "claims", "it is being said", "viral video", "viral post", "viral message",
    "অভিযোগ", "দাবি", "সূত্রের খবর", "গুজব", "অসমর্থিত", "শোনা যাচ্ছে", "বলে খবর", "ভাইরাল",
    "বলে দাবি", "জল্পনা",
]
MISINFO_PATTERNS = [
    "forwarded", "whatsapp message", "miracle", "100% cure", "cures cancer", "secret cure",
    "deepfake", "morphed", "doctored", "hoax", "fake news",
    "অলৌকিক", "সারিয়ে দেয়", "একশো শতাংশ", "ফরোয়ার্ড", "হোয়াটসঅ্যাপে ছড়ানো", "ভুয়ো", "বিকৃত ছবি",
]
POLICY_RULES = [
    # code, severity, keywords, Bengali guidance
    ("health", "warn",
     ["cure", "vaccine", "cancer", "treatment", "medicine", "covid", "চিকিৎসা", "ওষুধ", "টিকা",
      "ক্যান্সার", "রোগ সারা", "নিরাময়"],
     "স্বাস্থ্য-সংক্রান্ত দাবি: সরকারি/বিশেষজ্ঞ সূত্রে যাচাই করুন। ভুল স্বাস্থ্য-তথ্য Meta-র "
     "misinformation নীতির পরিপন্থী।"),
    ("election", "warn",
     ["election", "voting", "evm", "ballot", "polling", "নির্বাচন", "ভোটগ্রহণ", "ইভিএম", "ব্যালট", "ভোটার"],
     "নির্বাচন-সংক্রান্ত: ভোটের তারিখ/পদ্ধতি নিয়ে বিভ্রান্তিকর কিছু যেন না থাকে। প্রয়োজনে Meta-র "
     "রাজনৈতিক/সামাজিক বিষয়ের বিজ্ঞাপন ও election integrity নিয়ম দেখুন।"),
    ("violence", "warn",
     ["killed", "murder", "dead", "death", "blast", "attack", "shot", "lynch", "খুন", "মৃত্যু", "নিহত",
      "বিস্ফোরণ", "হামলা", "গুলি", "মৃতদেহ", "প্রাণ হারান"],
     "সহিংসতা/মৃত্যু: রক্তাক্ত বা গ্রাফিক ছবি ব্যবহার করবেন না; সংবেদনশীল ভাষা ব্যবহার করুন "
     "(Meta violent & graphic content নীতি)।"),
    ("sexual_violence", "high",
     ["rape", "sexual assault", "molest", "ধর্ষণ", "যৌন নির্যাতন", "শ্লীলতাহানি"],
     "যৌন হিংসা: ভারতীয় আইনে নির্যাতিতার নাম, ছবি, ঠিকানা বা পরিচয় প্রকাশ নিষিদ্ধ। কোনো ইঙ্গিতও দেবেন না।"),
    ("suicide", "high",
     ["suicide", "আত্মহত্যা", "আত্মঘাতী"],
     "আত্মহত্যা: পদ্ধতির বিবরণ দেবেন না, সংবেদনশীল ভাষা ব্যবহার করুন এবং হেল্পলাইন নম্বর যোগ করুন "
     "(Tele-MANAS ১৪৪১৬)।"),
    ("minors", "warn",
     ["minor", "child", "juvenile", "নাবালক", "নাবালিকা", "শিশু", "কিশোর"],
     "নাবালক জড়িত: শিশুর নাম/ছবি/পরিচয় গোপন রাখুন (Juvenile Justice Act ও Meta child safety নীতি)।"),
    ("communal", "high",
     ["communal", "riot", "religious tension", "সাম্প্রদায়িক", "দাঙ্গা", "ধর্মীয় উত্তেজনা"],
     "সাম্প্রদায়িক সংবেদনশীলতা: কোনো সম্প্রদায়কে দোষারোপ বা উস্কানিমূলক ভাষা নয় "
     "(Meta hate speech/violence incitement নীতি)।"),
    ("legal", "info",
     ["arrested", "accused", "court", "chargesheet", "fir", "গ্রেফতার", "অভিযুক্ত", "আদালত", "চার্জশিট",
      "এফআইআর", "মামলা"],
     "আইনি বিষয়: আদালতে প্রমাণিত না হলে 'অভিযুক্ত' লিখুন, 'দোষী' নয়। মানহানির ঝুঁকি এড়ান।"),
    ("clickbait", "warn",
     ["shocking", "you won't believe", "must watch", "চমকে যাবেন", "দেখলে অবাক", "না দেখলে মিস"],
     "Clickbait শব্দ: Meta engagement-bait/clickbait কনটেন্টের রিচ কমিয়ে দেয়। স্বাভাবিক শিরোনাম লিখুন।"),
]


@dataclass
class Flag:
    code: str
    severity: str  # info | warn | high
    message_bn: str


@dataclass
class VerificationResult:
    status: str
    confidence: int
    source_count: int
    reliable_source_count: int
    fact_flags: list[Flag] = field(default_factory=list)
    policy_flags: list[Flag] = field(default_factory=list)

    @property
    def label_bn(self) -> str:
        return STATUS_LABELS_BN[self.status]

    def to_dict(self) -> dict:
        d = asdict(self)
        d["label_bn"] = self.label_bn
        d["disclaimer_bn"] = DISCLAIMER_BN
        return d


def verify_story(articles: list[dict], now: datetime | None = None) -> VerificationResult:
    """Assess a story (cluster of articles) and return flags for the editor."""
    now = now or utcnow()
    text = " ".join(f"{a['title']} {a.get('summary', '')}" for a in articles)
    sources = {a["source_name"] for a in articles}
    reliable = {a["source_name"] for a in articles if int(a.get("source_reliability", 3)) <= 2}
    official = any(int(a.get("source_reliability", 3)) == 1 for a in articles)
    fact: list[Flag] = []
    policy: list[Flag] = []

    claims = contains_any(text, CLAIM_WORDS)
    misinfo = contains_any(text, MISINFO_PATTERNS)

    if len(sources) == 1:
        fact.append(Flag("single_source", "warn",
                         f"শুধুমাত্র একটি সূত্র ({next(iter(sources))})। অন্য নির্ভরযোগ্য সূত্রে খবরটি মিলিয়ে নিন।"))
    if not reliable:
        fact.append(Flag("low_reliability", "high",
                         "কোনো উচ্চ-নির্ভরযোগ্য সূত্র নেই (শুধু অ্যাগ্রিগেটর/অযাচাইকৃত সূত্র)। মূল প্রতিবেদন খুঁজুন।"))
    if claims:
        fact.append(Flag("claim_language", "warn",
                         "অসমর্থিত দাবি/অভিযোগ-সূচক শব্দ পাওয়া গেছে: " + ", ".join(claims[:5]) +
                         "। শিরোনামে 'অভিযোগ'/'দাবি' স্পষ্ট রাখুন, তথ্য হিসেবে উপস্থাপন করবেন না।"))
    if misinfo:
        fact.append(Flag("misinfo_pattern", "high",
                         "ভুয়ো/বিভ্রান্তিকর তথ্যের সম্ভাব্য লক্ষণ: " + ", ".join(misinfo[:5]) +
                         "। ফ্যাক্ট-চেক না করে প্রকাশ করবেন না।"))
    if any(q in text for q in ('"', "“", "”", "‘", "’")):
        fact.append(Flag("quotes", "info",
                         "উদ্ধৃতি আছে: মূল সূত্রের সঙ্গে হুবহু মিলিয়ে নিন। নিজে থেকে কোনো উক্তি যোগ করবেন না।"))

    times = [parse_iso(a.get("published_at")) for a in articles]
    if all(t is None for t in times):
        fact.append(Flag("no_timestamp", "warn", "প্রকাশের সময় পাওয়া যায়নি — খবরটি পুরনো কি না যাচাই করুন।"))
    else:
        newest = max(t for t in times if t)
        if now - newest > timedelta(hours=24):
            fact.append(Flag("stale", "info", "খবরটি ২৪ ঘণ্টার বেশি পুরনো — নতুন আপডেট আছে কি না দেখুন।"))
    if any(a.get("is_sample") for a in articles):
        fact.append(Flag("sample_data", "info", "এটি টেস্ট মোডের নমুনা ডেটা — আসল খবর নয়, প্রকাশ করবেন না।"))

    for code, severity, keywords, message in POLICY_RULES:
        if contains_any(text, keywords):
            policy.append(Flag(code, severity, message))

    # ---- status
    if misinfo or (not reliable and claims):
        status = "high_risk"
    elif claims and len(reliable) < 2:
        status = "unverified"
    elif len(sources) >= 2 and len(reliable) >= 1:
        status = "confirmed"
    else:
        status = "single_source"

    confidence = 35 + 20 * min(len(reliable), 3) + (10 if official else 0)
    confidence -= 15 * len(claims[:2]) + 25 * bool(misinfo) + (15 if not reliable else 0)
    confidence = max(5, min(95, confidence))  # never claim 100% certainty

    return VerificationResult(status, confidence, len(sources), len(reliable), fact, policy)
