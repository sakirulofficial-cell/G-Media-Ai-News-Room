"""Branded Bengali news poster generator (Pillow + libraqm text shaping).

Sizes:   feed  = 1080 x 1350 (4:5, Facebook/Instagram feed)
         story = 1080 x 1920 (9:16, Reels/Stories)
Templates: classic, bold, photo, quote (highlighted verbatim quotation card)

Compliance built in:
* Unapproved posters always carry a "খসড়া / DRAFT" watermark.
* Posters made from sample data carry a "নমুনা / SAMPLE" watermark.
* Quote cards show the quotation IN FULL (never shortened) with the speaker and source; a quote
  that does not fit is refused rather than cut.
* Photos must have a credit line; AI-made images get a visible
  "AI-generated illustration" label so they are never mistaken for real photos.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps, features

from .brands import load_font, logo_path
from .config import Settings

SIZES = {"feed": (1080, 1350), "story": (1080, 1920)}
SIZE_LABELS_BN = {"feed": "ফিড পোস্ট 1080×1350", "story": "স্টোরি/রিল 1080×1920"}
AI_LABEL = "AI দিয়ে তৈরি প্রতীকী ছবি • AI-generated illustration"


@dataclass
class PosterSpec:
    headline: str
    brand: dict
    size: str = "feed"
    template: str = "classic"
    category_label: str = ""
    subtext: str = ""
    source_line: str = ""
    date_line: str = ""
    photo_path: str | None = None
    photo_credit: str = ""
    photo_is_ai: bool = False
    breaking: bool = False
    draft: bool = True
    sample: bool = False
    quote_text: str = ""
    quote_speaker: str = ""


def bengali_shaping_available() -> bool:
    """Bengali conjuncts (যুক্তাক্ষর) render correctly only with libraqm."""
    return bool(features.check("raqm"))


# ------------------------------------------------------------- helpers ----
def _rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _mix(c1, c2, t: float):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def _line_height(font) -> int:
    # Bengali needs room for vowel signs above/below the letters.
    return int(font.size * 1.36)


def wrap_text(text: str, font, max_width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in (text or "").split("\n"):
        words, line = paragraph.split(), ""
        for word in words:
            trial = f"{line} {word}".strip()
            if not line or font.getlength(trial) <= max_width:
                line = trial
            else:
                lines.append(line)
                line = word
        if line:
            lines.append(line)
    return lines


def fit_text(text: str, family: str, weight: str, max_width: int, max_height: int,
             max_size: int, min_size: int, settings: Settings | None = None, max_lines: int | None = None):
    """Largest font size at which ``text`` fits the box. Returns (font, lines)."""
    size = max_size
    while True:
        font = load_font(family, weight, size, settings)
        lines = wrap_text(text, font, max_width)
        fits = len(lines) * _line_height(font) <= max_height and (max_lines is None or len(lines) <= max_lines)
        if fits or size <= min_size:
            break
        size -= 3
    allowed = max(1, max_height // _line_height(font))
    if max_lines:
        allowed = min(allowed, max_lines)
    if len(lines) > allowed:
        lines = lines[:allowed]
        lines[-1] = lines[-1].rstrip(" ,।") + "…"
    return font, lines


def _draw_lines(draw, lines, font, x, y, fill, align="left", width=0) -> int:
    lh = _line_height(font)
    for line in lines:
        lx = x
        if align == "center":
            lx = x + (width - font.getlength(line)) / 2
        draw.text((lx, y), line, font=font, fill=fill)
        y += lh
    return y


def _pill(draw, x, y, text, font, bg, fg, pad_x=26, pad_y=10) -> tuple[int, int]:
    w = int(font.getlength(text)) + pad_x * 2
    h = _line_height(font) + pad_y * 2
    draw.rounded_rectangle((x, y, x + w, y + h), radius=h // 2, fill=bg)
    draw.text((x + pad_x, y + pad_y), text, font=font, fill=fg)
    return x + w, y + h


def _vertical_gradient(size, top, bottom) -> Image.Image:
    w, h = size
    grad = Image.new("RGB", (1, h))
    for yy in range(h):
        grad.putpixel((0, yy), _mix(top, bottom, yy / max(1, h - 1)))
    return grad.resize((w, h))


def _placeholder_logo(brand: dict, size: int, settings) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((0, 0, size - 1, size - 1), fill=_rgb(brand["accent_color"]))
    initials = "".join(w[0] for w in brand["name"].split()[:2]).upper() or "G"
    font = load_font("Hind Siliguri", "bold", int(size * 0.42), settings)
    tw = font.getlength(initials)
    d.text(((size - tw) / 2, size * 0.18), initials, font=font, fill=_rgb(brand["secondary_color"]))
    return img


def _paste_logo(canvas: Image.Image, brand: dict, settings, x: int, y: int, max_h: int, max_w: int) -> int:
    path = logo_path(settings, brand) if settings else None
    logo = Image.open(path).convert("RGBA") if path else _placeholder_logo(brand, max_h, settings)
    logo.thumbnail((max_w, max_h))
    canvas.paste(logo, (x, y + (max_h - logo.height) // 2), logo)
    return x + logo.width


def _watermark(canvas: Image.Image, text: str, color=(255, 255, 255), alpha=70) -> Image.Image:
    w, h = canvas.size
    layer = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    font = load_font("Hind Siliguri", "bold", 64)
    step_y = 260
    for row, yy in enumerate(range(0, h * 2, step_y)):
        offset = (row % 2) * 300
        for xx in range(-offset, w * 2, int(font.getlength(text)) + 160):
            d.text((xx, yy), text, font=font, fill=(*color, alpha))
    layer = layer.rotate(28, resample=Image.BICUBIC)
    layer = layer.crop((w // 2, h // 2, w // 2 + w, h // 2 + h))
    out = canvas.convert("RGBA")
    out.alpha_composite(layer)
    return out.convert("RGB")


QUOTE_TOO_LONG_BN = ("উদ্ধৃতিটি পোস্টারে পুরোটা ধরছে না। উদ্ধৃতি কখনও কেটে ছোট করা হয় না — "
                     "অন্য (ছোট) উদ্ধৃতি বেছে নিন বা সাধারণ টেমপ্লেট ব্যবহার করুন।")


def _fit_full(text: str, family: str, weight: str, max_width: int, max_height: int, max_size: int,
              min_size: int, settings):
    """Like fit_text but never truncates: raises ValueError when the text cannot fit in full."""
    size = max_size
    while size >= min_size:
        font = load_font(family, weight, size, settings)
        lines = wrap_text(text, font, max_width)
        if len(lines) * _line_height(font) <= max_height and all(font.getlength(x) <= max_width for x in lines):
            return font, lines
        size -= 3
    raise ValueError(QUOTE_TOO_LONG_BN)


def _draw_quote(d, spec: PosterSpec, family, settings, W, H, pad, top, bottom, story, accent, text_c,
                secondary) -> None:
    """Quote card body: category pill, big quote mark, the verbatim quote, '— speaker'."""
    y = top + (60 if story else 44)
    pill_font = load_font(family, "bold", 36 if story else 32, settings)
    if spec.category_label:
        _pill(d, pad, y, spec.category_label, pill_font, accent, secondary)
    y += _line_height(pill_font) + 20 + (40 if story else 24)
    mark_font = load_font("Noto Serif Bengali", "bold", 260 if story else 210, settings)
    mark_h = 150 if story else 120

    speaker_font = load_font(family, "bold", 46 if story else 40, settings)
    speaker = f"— {spec.quote_speaker}" if spec.quote_speaker else ""
    sp_font, sp_lines = (_fit_full(speaker, family, "bold", W - 2 * pad, _line_height(speaker_font) * 2,
                                   46 if story else 40, 28, settings) if speaker else (speaker_font, []))
    speaker_block = len(sp_lines) * _line_height(sp_font) + 56
    room = bottom - 50 - y - mark_h - speaker_block
    q_font, q_lines = _fit_full(spec.quote_text, family, "semibold", W - 2 * pad, room,
                                92 if story else 76, 34, settings)
    # centre quote mark + quote + speaker as one block in the space that is left
    used = mark_h + len(q_lines) * _line_height(q_font) + speaker_block
    y += max(0, (bottom - 50 - y - used) * 2 // 5)
    d.text((pad - 10, y - (70 if story else 56)), "“", font=mark_font, fill=accent)
    y += mark_h
    y = _draw_lines(d, q_lines, q_font, pad, y, text_c)
    d.rectangle((pad, y + 18, pad + 120, y + 26), fill=accent)
    y += 56
    _draw_lines(d, sp_lines, sp_font, pad, y, accent)


# --------------------------------------------------------------- render ----
def render_poster(spec: PosterSpec, settings: Settings | None = None) -> Image.Image:
    W, H = SIZES[spec.size]
    b = spec.brand
    primary, secondary = _rgb(b["primary_color"]), _rgb(b["secondary_color"])
    accent, text_c = _rgb(b["accent_color"]), _rgb(b["text_color"])
    family = b.get("font_family", "Hind Siliguri")
    story = spec.size == "story"
    pad = 64
    template = spec.template if (spec.template != "photo" or spec.photo_path) else "classic"
    if template == "quote" and not spec.quote_text.strip():
        raise ValueError("উদ্ধৃতি কার্ডের জন্য উদ্ধৃতির লেখা দরকার")

    # ---- background
    if template == "bold":
        canvas = _vertical_gradient((W, H), _mix(primary, (255, 255, 255), 0.08), _mix(primary, (0, 0, 0), 0.35))
        d = ImageDraw.Draw(canvas)
        d.polygon([(0, H * 0.78), (W, H * 0.62), (W, H), (0, H)], fill=_mix(secondary, primary, 0.15))
        d.polygon([(0, H * 0.80), (W, H * 0.64), (W, H * 0.655), (0, H * 0.815)], fill=accent)
    else:
        canvas = _vertical_gradient((W, H), _mix(secondary, (255, 255, 255), 0.06), _mix(secondary, (0, 0, 0), 0.4))
    d = ImageDraw.Draw(canvas)

    # ---- header
    header_h = 170 if story else 150
    if template != "bold":
        d.rectangle((0, 0, W, header_h), fill=primary)
        d.rectangle((0, header_h, W, header_h + 8), fill=accent)
    logo_right = _paste_logo(canvas, b, settings, pad, (header_h - 104) // 2, 104, 300)
    name_font = load_font(family, "bold", 46, settings)
    d.text((logo_right + 24, header_h / 2 - _line_height(name_font) / 2), b["name"], font=name_font, fill=text_c)
    if spec.date_line:
        date_font = load_font(family, "regular", 28, settings)
        dw = date_font.getlength(spec.date_line)
        d.text((W - pad - dw, header_h / 2 - _line_height(date_font) / 2), spec.date_line, font=date_font,
               fill=_mix(text_c, primary, 0.15))

    footer_h = 150 if story else 130
    y = header_h + 8

    # ---- photo block
    if template == "photo":
        photo_h = 860 if story else 600
        photo = Image.open(spec.photo_path).convert("RGB")
        photo = ImageOps.fit(photo, (W, photo_h), method=Image.LANCZOS)
        canvas.paste(photo, (0, y))
        fade = Image.new("L", (1, 220))
        for yy in range(220):
            fade.putpixel((0, yy), int(255 * (yy / 219) ** 1.6))
        fade = fade.resize((W, 220))
        bottom_color = Image.new("RGB", (W, 220), _mix(secondary, (255, 255, 255), 0.03))
        canvas.paste(bottom_color, (0, y + photo_h - 220), fade)
        d = ImageDraw.Draw(canvas)
        small = load_font(family, "regular", 24, settings)
        credit = f"ছবি: {spec.photo_credit}" if spec.photo_credit else "ছবি: সূত্র উল্লেখ করুন"
        cw = small.getlength(credit)
        d.rounded_rectangle((W - pad - cw - 24, y + photo_h - 70, W - pad, y + photo_h - 28), radius=8,
                            fill=(0, 0, 0))
        d.text((W - pad - cw - 12, y + photo_h - 67), credit, font=small, fill=(235, 235, 235))
        if spec.photo_is_ai:
            ai_font = load_font(family, "semibold", 28, settings)
            _pill(d, pad, y + 24, AI_LABEL, ai_font, (255, 214, 0), (0, 0, 0), pad_x=18, pad_y=6)
        y += photo_h - 40

    if template == "quote":
        _draw_quote(d, spec, family, settings, W, H, pad, header_h + 8, H - footer_h, story, accent, text_c,
                    secondary)
    else:
        # ---- layout: pills, headline, subtext
        pill_font = load_font(family, "bold", 36 if story else 32, settings)
        pill_h = _line_height(pill_font) + 20
        y += 40 if template != "photo" else 0
        if template == "bold":
            y = header_h + 30
        bottom_limit = H - footer_h - 40
        if template == "bold":
            bottom_limit = int(H * (0.60 if not story else 0.62))

        sub_font, sub_lines, sub_block = None, [], 0
        if spec.subtext:
            sub_max_lines = 4 if story else 3
            if template == "photo" and not story:
                sub_max_lines = 2
            sub_font, sub_lines = fit_text(spec.subtext, family, "regular", W - 2 * pad, 10_000,
                                           40 if story else 34, 28, settings, max_lines=sub_max_lines)
            sub_block = len(sub_lines) * _line_height(sub_font)
        head_max = (116 if story else 96) if template != "photo" else (90 if story else 68)
        head_room = bottom_limit - y - (pill_h + 36) - sub_block - 50
        head_font, head_lines = fit_text(spec.headline, family, "bold", W - 2 * pad, head_room,
                                         head_max, 40, settings)
        if template == "bold":  # centre the whole text block vertically
            block = pill_h + 36 + len(head_lines) * _line_height(head_font) + 50 + sub_block
            y += max(0, (bottom_limit - y - block) // 2)

        x = pad
        if spec.breaking:
            x, _ = _pill(d, x, y, "ব্রেকিং", pill_font, (220, 20, 20), (255, 255, 255))
            x += 16
        if spec.category_label:
            bg = accent if template != "bold" else secondary
            fg = secondary if template != "bold" else accent
            _pill(d, x, y, spec.category_label, pill_font, bg, fg)
        y += pill_h + 36

        y = _draw_lines(d, head_lines, head_font, pad, y, text_c)
        d.rectangle((pad, y + 12, pad + 140, y + 22), fill=accent)
        y += 50
        if sub_lines:
            _draw_lines(d, sub_lines, sub_font, pad, y, _mix(text_c, secondary, 0.22))

    # ---- footer
    d.rectangle((0, H - footer_h, W, H), fill=primary if template != "bold" else secondary)
    foot_font = load_font(family, "semibold", 30 if story else 28, settings)
    lines = [spec.source_line] if spec.source_line else []
    handle = b.get("handle") or b.get("hashtag") or ""
    fy = H - footer_h + (footer_h - _line_height(foot_font) * max(1, len(lines))) / 2
    for line in lines:
        max_w = W - 2 * pad - (foot_font.getlength(handle) + 30 if handle else 0)
        _, fl = fit_text(line, family, "semibold", int(max_w), _line_height(foot_font), 30 if story else 28,
                         20, settings, max_lines=1)
        d.text((pad, fy), fl[0] if fl else line, font=foot_font, fill=text_c)
    if handle:
        hw = foot_font.getlength(handle)
        d.text((W - pad - hw, H - footer_h + (footer_h - _line_height(foot_font)) / 2), handle,
               font=foot_font, fill=accent)

    # ---- watermarks
    if spec.sample and spec.draft:
        canvas = _watermark(canvas, "নমুনা • খসড়া • SAMPLE • DRAFT", color=(255, 230, 0), alpha=60)
    elif spec.sample:
        canvas = _watermark(canvas, "নমুনা • SAMPLE • আসল খবর নয়", color=(255, 230, 0), alpha=60)
    elif spec.draft:
        canvas = _watermark(canvas, "খসড়া • DRAFT • অনুমোদিত নয়", alpha=55)
    return canvas


def save_poster(img: Image.Image, settings: Settings, story_id: int, brand_key: str, template: str,
                size: str, final: bool) -> Path:
    folder = settings.posters_dir / f"story_{story_id}"
    folder.mkdir(parents=True, exist_ok=True)
    kind = "final" if final else "draft"
    n = len(list(folder.glob(f"{brand_key}_{template}_{size}_{kind}_*.png"))) + 1
    path = folder / f"{brand_key}_{template}_{size}_{kind}_{n}.png"
    img.save(path, "PNG", optimize=True)
    return path
