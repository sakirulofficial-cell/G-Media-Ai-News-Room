import streamlit as st

from app import ui
from newsroom.brands import (TEMPLATES, all_brands, font_families, logo_path, save_brand, save_font, save_logo)
from newsroom.poster import PosterSpec, render_poster

s, db = ui.settings(), ui.db()
st.title("🎨 ব্র্যান্ড সেটিংস")
st.caption("G Eye ও G Bangla-র লোগো, রং, ফন্ট ও ডিফল্ট টেমপ্লেট এখানে ঠিক করুন।")

brands = all_brands(db)
tabs = st.tabs([b["name"] for b in brands])
for tab, brand in zip(tabs, brands):
    key = brand["key"]
    with tab:
        left, right = st.columns([1, 1])
        with left:
            st.markdown("**লোগো**")
            lp = logo_path(s, brand)
            if lp:
                st.image(str(lp), width=140)
            else:
                st.caption("এখনও লোগো আপলোড হয়নি — পোস্টারে নামের আদ্যক্ষর দেখানো হচ্ছে।")
            up = st.file_uploader("লোগো আপলোড (PNG, স্বচ্ছ ব্যাকগ্রাউন্ড হলে ভালো)", type=["png", "jpg", "jpeg"],
                                  key=f"logo_{key}")
            if up is not None and st.button("লোগো সংরক্ষণ করুন", key=f"savelogo_{key}"):
                try:
                    save_logo(s, db, key, up.getvalue())
                    st.success("লোগো সংরক্ষিত হয়েছে")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

            with st.form(f"brand_form_{key}"):
                name = st.text_input("ব্র্যান্ডের নাম", brand["name"])
                tagline = st.text_input("ট্যাগলাইন", brand.get("tagline", ""))
                c1, c2 = st.columns(2)
                primary = c1.color_picker("প্রধান রং", brand["primary_color"])
                secondary = c2.color_picker("পটভূমির রং", brand["secondary_color"])
                c3, c4 = st.columns(2)
                accent = c3.color_picker("অ্যাকসেন্ট রং", brand["accent_color"])
                text_color = c4.color_picker("লেখার রং", brand["text_color"])
                fams = list(font_families(s))
                font = st.selectbox("ফন্ট", fams, index=fams.index(brand["font_family"]) if brand["font_family"] in fams else 0)
                template = st.selectbox("ডিফল্ট টেমপ্লেট", list(TEMPLATES), format_func=TEMPLATES.get,
                                        index=list(TEMPLATES).index(brand.get("default_template", "classic")))
                handle = st.text_input("পেজের নাম/লিঙ্ক (পোস্টারের নিচে দেখাবে, যেমন fb.com/yourpage)",
                                       brand.get("handle", ""))
                hashtag = st.text_input("ব্র্যান্ড হ্যাশট্যাগ", brand.get("hashtag", ""))
                if st.form_submit_button("💾 সংরক্ষণ করুন", type="primary"):
                    data = {**brand, "name": name, "tagline": tagline, "primary_color": primary,
                            "secondary_color": secondary, "accent_color": accent, "text_color": text_color,
                            "font_family": font, "default_template": template, "handle": handle.strip(),
                            "hashtag": hashtag.strip()}
                    errors = save_brand(db, key, data)
                    if errors:
                        for e in errors:
                            st.error(e)
                    else:
                        st.success("সংরক্ষিত হয়েছে")
                        st.rerun()
        with right:
            st.markdown("**প্রিভিউ**")
            spec = PosterSpec(headline="এখানে খবরের শিরোনাম দেখাবে — ব্র্যান্ড প্রিভিউ", brand=brand,
                              template=brand.get("default_template", "classic") if brand.get("default_template") != "photo" else "classic",
                              quote_text="এখানে সূত্র থেকে নেওয়া হুবহু উদ্ধৃতি দেখাবে", quote_speaker="বক্তার নাম",
                              category_label="নমুনা", subtext="এটি শুধু ডিজাইন দেখার জন্য একটি নমুনা লেখা।",
                              source_line="সূত্র: নমুনা", date_line="", draft=False, sample=False)
            st.image(render_poster(spec, s), width=320)

st.divider()
st.markdown("**নতুন ফন্ট যোগ করুন** (.ttf/.otf — অবশ্যই বাংলা অক্ষর সমর্থন করতে হবে এবং ব্যবহারের লাইসেন্স থাকতে হবে)")
fup = st.file_uploader("ফন্ট ফাইল", type=["ttf", "otf"], key="font_upload")
if fup is not None and st.button("ফন্ট সংরক্ষণ করুন"):
    try:
        st.success(f"ফন্ট যোগ হয়েছে: {save_font(s, fup.name, fup.getvalue())}")
    except ValueError as exc:
        st.error(str(exc))
st.caption("অন্তর্ভুক্ত ফন্ট: Hind Siliguri ও Noto Serif Bengali (SIL Open Font License — বাণিজ্যিক ব্যবহারে অনুমোদিত)।")
