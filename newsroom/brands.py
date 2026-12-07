"""Brand settings for G Eye and G Bangla: logo, colours, fonts, templates.

Brand data lives in the database (table ``brands``); uploaded logos and fonts
live in ``data/brands`` and ``data/fonts``.
"""
from __future__ import annotations

import hashlib
import io
import re
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageFont

from .config import FONTS_DIR, Settings

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
TEMPLATES = {"classic": "ক্লাসিক", "bold": "বোল্ড", "photo": "ছবি সহ", "quote": "উদ্ধৃতি কার্ড"}

DEFAULT_BRANDS: dict[str, dict] = {
    "geye": {
        "key": "geye", "name": "G Eye", "tagline": "খবরের চোখ",
        "primary_color": "#C8102E", "secondary_color": "#111418", "accent_color": "#FFC72C",
        "text_color": "#FFFFFF", "font_family": "Hind Siliguri", "default_template": "classic",
        "handle": "", "hashtag": "#GEye", "logo_file": "",
    },
    "gbangla": {
        "key": "gbangla", "name": "G Bangla", "tagline": "বাংলার খবর",
        "primary_color": "#0B4F9C", "secondary_color": "#0A1628", "accent_color": "#F4B400",
        "text_color": "#FFFFFF", "font_family": "Hind Siliguri", "default_template": "classic",
        "handle": "", "hashtag": "#GBangla", "logo_file": "",
    },
}

BUILTIN_FONTS = {
    "Hind Siliguri": {"regular": "HindSiliguri-Regular.ttf", "semibold": "HindSiliguri-SemiBold.ttf",
                      "bold": "HindSiliguri-Bold.ttf"},
    "Noto Serif Bengali": {"variable": "NotoSerifBengali-Variable.ttf"},
}
WEIGHT_VALUES = {"regular": 400, "semibold": 600, "bold": 700}


# ------------------------------------------------------------------ brands --
def get_brand(db, key: str) -> dict:
    data = dict(DEFAULT_BRANDS.get(key, DEFAULT_BRANDS["geye"]))
    stored = db.get_brand(key)
    if stored:
        data.update(stored)
    return data


def all_brands(db) -> list[dict]:
    keys = list(DEFAULT_BRANDS) + [k for k in db.list_brand_keys() if k not in DEFAULT_BRANDS]
    return [get_brand(db, k) for k in keys]


def validate_brand(data: dict) -> list[str]:
    errors = []
    for field in ("primary_color", "secondary_color", "accent_color", "text_color"):
        if not HEX_RE.match(str(data.get(field, ""))):
            errors.append(f"{field}: সঠিক রঙের কোড দিন (যেমন #C8102E)")
    if not str(data.get("name", "")).strip():
        errors.append("ব্র্যান্ডের নাম খালি রাখা যাবে না")
    if data.get("default_template") not in TEMPLATES:
        errors.append("টেমপ্লেট সঠিক নয়")
    if data.get("hashtag") and not str(data["hashtag"]).startswith("#"):
        errors.append("হ্যাশট্যাগ # দিয়ে শুরু হবে")
    return errors


def save_brand(db, key: str, data: dict) -> list[str]:
    errors = validate_brand(data)
    if not errors:
        db.save_brand(key, data)
    return errors


def logo_path(settings: Settings, brand: dict) -> Path | None:
    if brand.get("logo_file"):
        p = settings.brands_dir / brand["key"] / brand["logo_file"]
        if p.exists():
            return p
    return None


def save_logo(settings: Settings, db, key: str, raw: bytes) -> Path:
    """Validate an uploaded logo, store it as PNG (keeps transparency)."""
    img = _open_image(raw)
    img = img.convert("RGBA")
    img.thumbnail((800, 800))
    folder = settings.brands_dir / key
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "logo.png"
    img.save(path, "PNG")
    brand = get_brand(db, key)
    brand["logo_file"] = "logo.png"
    db.save_brand(key, brand)
    return path


def save_photo(settings: Settings, story_id: int, raw: bytes) -> Path:
    """Re-encode an uploaded photo (strips EXIF/GPS metadata)."""
    folder = settings.uploads_dir / f"story_{story_id}"
    path = folder / f"photo_{hashlib.sha256(raw).hexdigest()[:16]}.jpg"
    if path.exists():  # same upload seen again (dashboard re-run)
        return path
    img = _open_image(raw).convert("RGB")
    img.thumbnail((2400, 2400))
    folder.mkdir(parents=True, exist_ok=True)
    img.save(path, "JPEG", quality=92)
    return path


def _open_image(raw: bytes) -> Image.Image:
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("ফাইল খুব বড় (সর্বোচ্চ ৮ MB)")
    try:
        probe = Image.open(io.BytesIO(raw))
        probe.verify()
        img = Image.open(io.BytesIO(raw))
        img.load()
    except Exception as exc:
        raise ValueError("ছবির ফাইলটি পড়া যায়নি (PNG/JPG দিন)") from exc
    if img.width * img.height > 40_000_000:
        raise ValueError("ছবির রেজোলিউশন খুব বেশি")
    return img


# ------------------------------------------------------------------- fonts --
def font_families(settings: Settings | None = None) -> dict[str, dict[str, Path]]:
    fams = {name: {w: FONTS_DIR / f for w, f in files.items()} for name, files in BUILTIN_FONTS.items()}
    if settings and settings.user_fonts_dir.exists():
        for p in sorted(settings.user_fonts_dir.glob("*.[ot]tf")):
            fams[p.stem] = {"variable": p}
    return fams


def save_font(settings: Settings, filename: str, raw: bytes) -> str:
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("ফন্ট ফাইল খুব বড়")
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", Path(filename).stem)[:60] or "font"
    ext = Path(filename).suffix.lower()
    if ext not in (".ttf", ".otf"):
        raise ValueError("শুধু .ttf বা .otf ফন্ট দিন")
    try:
        ImageFont.truetype(io.BytesIO(raw), 40)
    except Exception as exc:
        raise ValueError("ফন্ট ফাইলটি সঠিক নয়") from exc
    settings.user_fonts_dir.mkdir(parents=True, exist_ok=True)
    (settings.user_fonts_dir / f"{stem}{ext}").write_bytes(raw)
    return stem


@lru_cache(maxsize=256)
def _load_font_cached(path: str, size: int, weight: str, variable: bool) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)
    if variable:
        try:
            axes = font.get_variation_axes()
            values = []
            for axis in axes:
                name = axis.get("name", b"")
                name = name.decode() if isinstance(name, bytes) else str(name)
                if "eight" in name:  # "Weight"
                    values.append(max(axis["minimum"], min(axis["maximum"], WEIGHT_VALUES[weight])))
                else:
                    values.append(axis.get("default", axis["minimum"]))
            font.set_variation_by_axes(values)
        except Exception:
            pass  # not a variable font or unsupported — use default instance
    return font


def load_font(family: str, weight: str, size: int, settings: Settings | None = None) -> ImageFont.FreeTypeFont:
    fams = font_families(settings)
    files = fams.get(family) or fams["Hind Siliguri"]
    if weight in files:
        return _load_font_cached(str(files[weight]), size, weight, False)
    if "variable" in files:
        return _load_font_cached(str(files["variable"]), size, weight, True)
    fallback = files.get("bold") or files.get("regular") or next(iter(files.values()))
    return _load_font_cached(str(fallback), size, weight, False)
