"""Free, offline 'template' provider used in test mode.

It never invents anything: it only re-uses sentences from the source title and
summary. For English sources it cannot translate, so it clearly marks the text
as needing translation by the editor (or by a real AI provider in live mode).
"""
from __future__ import annotations

from ..categorize import CATEGORY_LABELS_BN, REGION_LABELS_BN
from ..textutils import first_sentences, truncate_words
from .base import GeneratedContent, StoryInput

CATEGORY_HASHTAGS = {
    "politics": ["#রাজনীতি", "#Politics"],
    "sports": ["#খেলা", "#Sports"],
    "entertainment": ["#বিনোদন", "#Entertainment"],
    "education": ["#শিক্ষা", "#Education"],
    "business": ["#ব্যবসা", "#Business"],
    "science": ["#বিজ্ঞান", "#Science"],
    "technology": ["#প্রযুক্তি", "#Technology"],
    "health": ["#স্বাস্থ্য", "#Health"],
    "crime": ["#অপরাধ", "#Crime"],
    "weather": ["#আবহাওয়া", "#Weather"],
    "general": ["#খবর", "#News"],
}
REGION_HASHTAGS = {
    "west_bengal": ["#পশ্চিমবঙ্গ", "#WestBengal"],
    "india": ["#ভারত", "#India"],
    "international": ["#আন্তর্জাতিক", "#WorldNews"],
}
TRANSLATION_TAG = "[অনুবাদ প্রয়োজন]"


def build_hashtags(category: str, region: str, title: str) -> list[str]:
    tags = ["#বাংলা_খবর"] + CATEGORY_HASHTAGS.get(category, []) + REGION_HASHTAGS.get(region, [])
    if "কলকাতা" in title or "kolkata" in title.lower():
        tags.append("#Kolkata")
    seen, out = set(), []
    for t in tags:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out[:8]


class TemplateProvider:
    name = "mock"
    is_paid = False

    def generate(self, story: StoryInput, story_id: int | None = None) -> GeneratedContent:
        notes = ["টেস্ট মোড: টেমপ্লেট-ভিত্তিক খসড়া (কোনো AI ব্যবহার হয়নি)। ভাষা ও তথ্য সম্পাদক দেখে নিন।"]
        if story.language == "bn":
            headline = truncate_words(story.title, 90)
            poster_text = truncate_words(story.title, 70)
            summary = first_sentences((story.summary or story.title).split("\n")[0], 320)
        else:
            notes.append("ইংরেজি সূত্র: টেস্ট মোডে স্বয়ংক্রিয় অনুবাদ হয় না। নিচের লেখা বাংলায় অনুবাদ করে নিন।")
            headline = f"{TRANSLATION_TAG} {truncate_words(story.title, 90)}"
            poster_text = truncate_words(story.title, 70)
            first_para = (story.summary or story.title).split("\n")[0]
            summary = f"{TRANSLATION_TAG} {first_sentences(first_para, 320)}"

        region = REGION_LABELS_BN.get(story.region, "")
        category = CATEGORY_LABELS_BN.get(story.category, "")
        caption_body = f"📰 {headline}\n\n{summary}\n\n🏷️ {category} | {region}"
        return GeneratedContent(
            headline=headline, poster_text=poster_text, summary=summary, caption_body=caption_body,
            hashtags=build_hashtags(story.category, story.region, story.title),
            provider=self.name, model="template-v1", ai_generated=False, notes=notes,
        )
