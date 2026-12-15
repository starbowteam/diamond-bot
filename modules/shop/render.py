# -*- coding: utf-8 -*-
"""Pillow-рендер витрины DC-Shop."""
import io
import os
import math
from typing import Optional, List, Dict, Tuple

from PIL import Image, ImageDraw, ImageFont

from core.utils import ADD_DIR, logger


# ============================================================
# ШРИФТЫ
# ============================================================
# Cyrillic-capable primary font (предпочитаем Fredoka Cyrillic)
FONT_BOLD_CANDIDATES = [
    os.path.join(ADD_DIR, "FredokaOneCyrillic-Regular.ttf"),
    os.path.join(ADD_DIR, "Fredoka_One.ttf"),
    os.path.join(ADD_DIR, "ProximaNova-ExtraBold.ttf"),
    os.path.join(ADD_DIR, "NotoSans-Bold.ttf"),
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/arial.ttf",
]
FONT_FA   = os.path.join(ADD_DIR, "fa-solid-900.ttf")

_FONT_CACHE: dict = {}
_FA_CACHE: dict = {}
_FONT_PATH: str | None = None


def _font_supports_cyrillic(path: str) -> bool:
    # Verify font actually renders Cyrillic, not '?' tofu.
    try:
        font = ImageFont.truetype(path, 32)
    except Exception:
        return False
    probe = "\u0411"  # Cyrillic Be
    q = "?"
    try:
        m1 = font.getmask(probe)
        m2 = font.getmask(q)
        b1, b2 = m1.getbbox(), m2.getbbox()
        if b1 is None:
            return False
        if b2 is None:
            return True
        if m1.size == m2.size and bytes(m1) == bytes(m2):
            return False
        return True
    except Exception:
        return False


def _resolve_font_path() -> str | None:
    global _FONT_PATH
    if _FONT_PATH is not None:
        return _FONT_PATH or None
    for path in FONT_BOLD_CANDIDATES:
        if not path or not os.path.exists(path):
            continue
        if _font_supports_cyrillic(path):
            _FONT_PATH = path
            logger.info("shop font: %s", path)
            return path
    for path in FONT_BOLD_CANDIDATES:
        if path and os.path.exists(path):
            _FONT_PATH = path
            logger.warning("shop font fallback (no Cyrillic probe match): %s", path)
            return path
    _FONT_PATH = ""
    return None


def _font(size: int):
    if size in _FONT_CACHE:
        return _FONT_CACHE[size]
    path = _resolve_font_path()
    try:
        f = ImageFont.truetype(path, size) if path else ImageFont.load_default()
    except Exception:
        f = ImageFont.load_default()
    _FONT_CACHE[size] = f
    return f


def _fa(size: int):
    if size in _FA_CACHE:
        return _FA_CACHE[size]
    f = None
    if os.path.exists(FONT_FA):
        try:
            f = ImageFont.truetype(FONT_FA, size)
        except Exception:
            pass
    _FA_CACHE[size] = f
    return f


# ============================================================
# ПАЛИТРА
# ============================================================
BG        = (8, 9, 11)
CARD_TOP  = (14, 15, 18)
STACK_BG  = (19, 20, 24)
STACK_BRD = (52, 56, 64)
STACK_HDR = (34, 36, 42)
INNER_BG  = (16, 17, 21)
INNER_BRD = (44, 48, 56)
TEXT      = (244, 246, 248)
TEXT_SOFT = (224, 228, 234)
MUTED     = (146, 151, 161)
DIM       = (108, 114, 124)
DARK      = (82, 88, 98)

SILVER       = (198, 208, 224)
SILVER_HI    = (232, 238, 246)
SILVER_DIM   = (120, 132, 155)
SILVER_BG    = (30, 34, 42)

GREEN     = (76, 183, 130)
RED       = (235, 98, 98)
BLUE      = (112, 165, 235)
PURPLE    = (168, 145, 230)

GREEN_BG  = (18, 40, 30)
RED_BG    = (46, 22, 24)
BLUE_BG   = (20, 30, 44)
PURPLE_BG = (34, 28, 50)

CARD_BRD  = (66, 70, 80)

EMBED_COLOR = 0x1a1b1e


# ============================================================
# FA5 ИКОНКИ
# ============================================================
I_GEM        = 0xf3a5
I_STAR       = 0xf005
I_CART       = 0xf07a
I_BULLHORN   = 0xf0a1
I_BOLT       = 0xf0e7
I_GIFT       = 0xf06b
I_DICE       = 0xf522
I_USER       = 0xf007
I_ARROW_L    = 0xf060
I_FIRE       = 0xf06d
I_CHECK      = 0xf00c
I_XMARK      = 0xf00d
I_INFO       = 0xf05a
I_COINS      = 0xf51e
I_BAG        = 0xf290
I_CLOCK      = 0xf017
I_ELLIPSIS   = 0xf141
I_CIRCLE_M   = 0xf056
I_LIST       = 0xf03a
I_TROPHY     = 0xf091
I_HISTORY    = 0xf1da
I_PALETTE    = 0xf53f
I_TICKET     = 0xf145
I_CUBE       = 0xf1b2
I_SHOP       = 0xf54f
I_TAG        = 0xf02b
I_MASKS      = 0xf630
I_CROWN      = 0xf521
I_IMAGE      = 0xf03e
I_SMILE      = 0xf118
I_PEN_NIB    = 0xf5ad
I_LAYERS     = 0xf5fd
I_CLIPBOARD  = 0xf46d
I_HOURGLASS  = 0xf252
I_SACK       = 0xf81d
I_WALLET     = 0xf555
I_SEARCH     = 0xf002


# 👇 ОБНОВЛЕНО: Добавлены иконки для рекламы (Рупор)
CATEGORY_FA = {
    "discounts":    I_TAG,
    "design":       I_PALETTE,
    "roles_auto":   I_MASKS,
    "roles_custom": I_CROWN,
    "ads_forever":  I_BULLHORN,
    "ads_24h":      I_BULLHORN,
    "ads_personal": I_BULLHORN,
    "gifts":        I_GIFT,
}


# ============================================================
# УТИЛИТЫ
# ============================================================
def _tw(d, text, font):
    b = d.textbbox((0, 0), text, font=font)
    return b[2] - b[0]


def _ellipsis(d, text, font, max_w):
    if _tw(d, text, font) <= max_w:
        return text
    t = text
    while t and _tw(d, t + "…", font) > max_w:
        t = t[:-1]
    return t + "…"


def _wrap(d, text, font, max_w, max_lines=3):
    words = (text or "").split()
    lines = []
    cur = ""
    for w in words:
        test = (cur + " " + w).strip()
        if _tw(d, test, font) <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
                if len(lines) >= max_lines:
                    cur = ""
                    break
            cur = w
    if cur and len(lines) < max_lines:
        lines.append(cur)
    return lines or [""]


def _wrap_ellipsis(d, text, font, max_w, max_lines=2):
    lines = _wrap(d, text, font, max_w, max_lines + 1)
    if len(lines) <= max_lines:
        return lines
    lines = lines[:max_lines]
    last = lines[-1]
    while last and _tw(d, last + "…", font) > max_w:
        last = last[:-1]
    lines[-1] = last + "…"
    return lines


def _fmt(n: int) -> str:
    try:
        return f"{int(n):,}".replace(",", " ")
    except Exception:
        return str(n)


def _draw_icon(d, cx, cy, code, size, color):
    f = _fa(size)
    if f is None:
        return
    try:
        d.text((cx, cy), chr(code), font=f, fill=color, anchor="mm")
    except Exception:
        pass


def _alpha_fill(base, box, color, alpha=30, radius=0):
    x1, y1, x2, y2 = box
    w, h = x2 - x1, y2 - y1
    if w <= 0 or h <= 0:
        return
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    if radius > 0:
        ld.rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=color + (alpha,))
    else:
        ld.rectangle((0, 0, w - 1, h - 1), fill=color + (alpha,))
    base.paste(layer, (x1, y1), layer)


def _gradient_box(base, box, c1, c2, alpha=30, radius=0, horizontal=True):
    x1, y1, x2, y2 = box
    w, h = x2 - x1, y2 - y1
    if w <= 0 or h <= 0:
        return
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    steps = w if horizontal else h
    for i in range(steps):
        t = i / max(steps - 1, 1)
        r = int(c1[0] * (1 - t) + c2[0] * t)
        g = int(c1[1] * (1 - t) + c2[1] * t)
        b = int(c1[2] * (1 - t) + c2[2] * t)
        if horizontal:
            ld.line([(i, 0), (i, h)], fill=(r, g, b, alpha))
        else:
            ld.line([(0, i), (w, i)], fill=(r, g, b, alpha))
    if radius > 0:
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
        alpha_ch = layer.split()[3]
        alpha_ch = Image.composite(alpha_ch, Image.new("L", (w, h), 0), mask)
        layer.putalpha(alpha_ch)
    base.paste(layer, (x1, y1), layer)


def _draw_stack_panel(base, d, box, radius=22):
    x1, y1, x2, y2 = box
    _alpha_fill(base, (x1 + 12, y1 + 12, x2 + 12, y2 + 12),
                (46, 46, 52), alpha=110, radius=radius)
    _alpha_fill(base, (x1 + 6, y1 + 6, x2 + 6, y2 + 6),
                (46, 46, 52), alpha=180, radius=radius)
    d.rounded_rectangle(box, radius=radius,
                        fill=STACK_BG + (255,),
                        outline=STACK_BRD + (255,), width=2)


def _draw_dashed_rect(d, box, radius, color, dash=8, gap=6, width=2):
    x1, y1, x2, y2 = box
    r = radius

    def dash_line(p1, p2):
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        length = math.hypot(dx, dy)
        if length == 0:
            return
        ux, uy = dx / length, dy / length
        pos = 0.0
        while pos < length:
            seg_end = min(pos + dash, length)
            a = (p1[0] + ux * pos, p1[1] + uy * pos)
            b = (p1[0] + ux * seg_end, p1[1] + uy * seg_end)
            d.line([a, b], fill=color, width=width)
            pos = seg_end + gap

    dash_line((x1 + r, y1), (x2 - r, y1))
    dash_line((x2 - r, y2), (x1 + r, y2))
    dash_line((x1, y1 + r), (x1, y2 - r))
    dash_line((x2, y1 + r), (x2, y2 - r))
    d.arc((x1, y1, x1 + 2 * r, y1 + 2 * r), 180, 270, fill=color, width=width)
    d.arc((x2 - 2 * r, y1, x2, y1 + 2 * r), 270, 360, fill=color, width=width)
    d.arc((x1, y2 - 2 * r, x1 + 2 * r, y2), 90, 180, fill=color, width=width)
    d.arc((x2 - 2 * r, y2 - 2 * r, x2, y2), 0, 90, fill=color, width=width)


CANVAS_W, CANVAS_H = 1800, 1000
M = 14
PAD_X = 40
PAD_Y = 40


def _base_canvas(user_id: int, uid_label: str):
    img = Image.new("RGBA", (CANVAS_W, CANVAS_H), BG + (255,))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(
        (M, M, CANVAS_W - 1 - M, CANVAS_H - 1 - M),
        radius=28, fill=CARD_TOP + (255,),
        outline=CARD_BRD + (255,), width=3,
    )

    hx = PAD_X
    hy = PAD_Y

    logo_size = 64
    d.rounded_rectangle((hx, hy, hx + logo_size, hy + logo_size), radius=16,
                        fill=(58, 58, 64) + (255,))
    _draw_icon(d, hx + logo_size // 2, hy + logo_size // 2 + 1, I_GEM, 30, SILVER_HI)

    brand_x = hx + logo_size + 20
    d.text((brand_x, hy + 4), "DIAMOND", font=_font(34), fill=TEXT)
    d.text((brand_x + 4, hy + 46), "SHOP & ECOSYSTEM", font=_font(15), fill=MUTED)

    meta_r = CANVAS_W - M - PAD_X
    lbl = uid_label.upper()
    uid = f"UID · {user_id}"
    w1 = _tw(d, lbl, _font(15))
    w2 = _tw(d, uid, _font(24))
    d.text((meta_r - w1, hy + 14), lbl, font=_font(15), fill=MUTED)
    d.text((meta_r - w2, hy + 38), uid, font=_font(24), fill=TEXT)

    sep_y = hy + logo_size + 20
    d.line((PAD_X, sep_y, CANVAS_W - M - PAD_X, sep_y),
           fill=STACK_HDR + (255,), width=2)

    return img, d


def _draw_footer(d, left_text: str, page: str):
    y = CANVAS_H - M - PAD_Y + 6
    d.line((PAD_X, y - 10, CANVAS_W - M - PAD_X, y - 10),
           fill=STACK_HDR + (255,), width=2)
    _draw_icon(d, PAD_X + 12, y + 10, I_INFO, 16, DIM)
    d.text((PAD_X + 38, y), left_text, font=_font(15), fill=DIM)
    pw = _tw(d, page, _font(15))
    d.text((CANVAS_W - M - PAD_X - pw, y), page, font=_font(15), fill=DIM)


def _draw_left_panel(img, d, box, user_id, balance, total_spent,
                     extra_blocks: List[Dict] = None):
    _draw_stack_panel(img, d, box, radius=22)
    x1, y1, x2, y2 = box
    pad = 28

    bal_icon_size = 84
    ib_x = x1 + pad
    ib_y = y1 + pad

    _gradient_box(img, (ib_x, ib_y, ib_x + bal_icon_size, ib_y + bal_icon_size),
                  SILVER, SILVER_DIM, alpha=42, radius=22)
    d.rounded_rectangle((ib_x, ib_y, ib_x + bal_icon_size, ib_y + bal_icon_size),
                        radius=22, outline=SILVER + (140,), width=3)
    _draw_icon(d, ib_x + bal_icon_size // 2, ib_y + bal_icon_size // 2 + 1,
               I_GEM, 34, SILVER_HI)

    lbl_x = ib_x + bal_icon_size + 20
    d.text((lbl_x, ib_y + 8), "ТВОЙ БАЛАНС", font=_font(14), fill=MUTED)

    bal_str = _fmt(balance)
    val_font = _font(46)
    max_w = x2 - pad - lbl_x - 16
    while _tw(d, bal_str + " DC", val_font) > max_w and val_font.size > 24:
        val_font = _font(val_font.size - 2)
    d.text((lbl_x, ib_y + 30), bal_str, font=val_font, fill=TEXT)
    bw = _tw(d, bal_str, val_font)
    d.text((lbl_x + bw + 8, ib_y + 30 + val_font.size - 26),
           "DC", font=_font(22), fill=SILVER)

    sep_y = ib_y + bal_icon_size + 26
    d.line((x1 + pad, sep_y, x2 - pad, sep_y),
           fill=STACK_HDR + (255,), width=2)

    sp_icon_size = 64
    sp_x = x1 + pad
    sp_y = sep_y + 26
    _gradient_box(img, (sp_x, sp_y, sp_x + sp_icon_size, sp_y + sp_icon_size),
                  GREEN, GREEN, alpha=26, radius=16)
    d.rounded_rectangle((sp_x, sp_y, sp_x + sp_icon_size, sp_y + sp_icon_size),
                        radius=16, outline=GREEN + (100,), width=3)
    _draw_icon(d, sp_x + sp_icon_size // 2, sp_y + sp_icon_size // 2 + 1,
               I_COINS, 26, GREEN)

    sp_lbl_x = sp_x + sp_icon_size + 18
    d.text((sp_lbl_x, sp_y + 6), "ВСЕГО ПОТРАЧЕНО", font=_font(14), fill=MUTED)
    sp_str = f"{_fmt(total_spent)} DC"
    sp_font = _font(24)
    while _tw(d, sp_str, sp_font) > x2 - pad - sp_lbl_x - 10 and sp_font.size > 16:
        sp_font = _font(sp_font.size - 2)
    d.text((sp_lbl_x, sp_y + 30), sp_str, font=sp_font, fill=GREEN)

    if extra_blocks:
        bb_h = 92
        bb_gap = 10
        bottom_y = y2 - pad - bb_h

        for i, blk in enumerate(reversed(extra_blocks)):
            by1 = bottom_y - i * (bb_h + bb_gap)
            by2 = by1 + bb_h
            bx1 = x1 + pad
            bx2 = x2 - pad

            bcolor = blk.get("color", SILVER)
            _gradient_box(img, (bx1, by1, bx2, by2),
                          bcolor, bcolor, alpha=18, radius=15)
            d.rounded_rectangle((bx1, by1, bx2, by2),
                                radius=15, outline=bcolor + (150,), width=2)

            icon_size = 50
            ib2_x = bx1 + 16
            ib2_y = by1 + (bb_h - icon_size) // 2
            _alpha_fill(img, (ib2_x, ib2_y, ib2_x + icon_size, ib2_y + icon_size),
                        bcolor, alpha=50, radius=13)
            _draw_icon(d, ib2_x + icon_size // 2, ib2_y + icon_size // 2 + 1,
                       blk.get("icon", I_CIRCLE_M), 24, bcolor)

            tx = ib2_x + icon_size + 14
            d.text((tx, by1 + 14), blk.get("label", "").upper(),
                   font=_font(13), fill=bcolor)
            bv = blk.get("value", "—")
            val_font = _font(20)
            max_w2 = bx2 - 16 - tx
            bv_shown = _ellipsis(d, bv, val_font, max_w2)
            d.text((tx, by1 + 40), bv_shown, font=val_font, fill=bcolor)


def _draw_right_head(d, x1, y1, x2, title: str, sub: str):
    d.rounded_rectangle((x1, y1 + 4, x1 + 6, y1 + 46), radius=3,
                        fill=SILVER + (255,))
    d.text((x1 + 22, y1 + 2), title.upper(), font=_font(30), fill=TEXT)
    sub_w = _tw(d, sub.upper(), _font(15))
    d.text((x2 - sub_w, y1 + 18), sub.upper(), font=_font(15), fill=MUTED)
    d.line((x1, y1 + 62, x2, y1 + 62), fill=STACK_HDR + (255,), width=2)


def _draw_category_tile(d, img, x, y, w, h,
                        cat_key, label, count, min_price, description,
                        active=False):
    if active:
        _gradient_box(img, (x, y, x + w, y + h), SILVER, SILVER_DIM, alpha=18, radius=18)
        d.rounded_rectangle((x, y, x + w, y + h), radius=18,
                            outline=SILVER + (200,), width=3)
    else:
        d.rounded_rectangle((x, y, x + w, y + h), radius=18,
                            fill=INNER_BG + (255,),
                            outline=INNER_BRD + (255,), width=2)

    pad = 22
    icon_size = 64
    ib_x = x + pad
    ib_y = y + pad

    icon_code = CATEGORY_FA.get(cat_key, I_CUBE)
    if active:
        _gradient_box(img, (ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                      SILVER, SILVER_DIM, alpha=60, radius=15)
        d.rounded_rectangle((ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                            radius=15, outline=SILVER + (180,), width=3)
        _draw_icon(d, ib_x + icon_size // 2, ib_y + icon_size // 2 + 1,
                   icon_code, 30, SILVER_HI)
    else:
        _alpha_fill(img, (ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                    SILVER, alpha=25, radius=15)
        d.rounded_rectangle((ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                            radius=15, outline=SILVER + (100,), width=3)
        _draw_icon(d, ib_x + icon_size // 2, ib_y + icon_size // 2 + 1,
                   icon_code, 30, SILVER)

    name_x = ib_x + icon_size + 14
    name_w = w - (name_x - x) - pad
    name_font = _font(22)

    name_lines = _wrap_ellipsis(d, label, name_font, name_w, max_lines=2)
    name_color = SILVER_HI if active else TEXT
    for i, line in enumerate(name_lines):
        d.text((name_x, ib_y + i * 28), line, font=name_font, fill=name_color)

    cnt_str = f"{count} {'товар' if count == 1 else 'товара' if 2 <= count <= 4 else 'товаров'}"
    cnt_y = ib_y + len(name_lines) * 28 + 4
    d.text((name_x, cnt_y), cnt_str, font=_font(13), fill=MUTED)

    desc_y = ib_y + icon_size + 18
    desc_font = _font(14)
    max_desc_w = w - pad * 2
    lines = _wrap_ellipsis(d, description or "Категория товаров",
                           desc_font, max_desc_w, max_lines=4)
    for i, line in enumerate(lines):
        d.text((x + pad, desc_y + i * 20), line, font=desc_font, fill=MUTED)

    foot_y = y + h - 42
    d.line((x + pad, foot_y - 12, x + w - pad, foot_y - 12),
           fill=INNER_BRD + (255,), width=2)

    if min_price > 0:
        ot_w = _tw(d, "от ", _font(14))
        d.text((x + pad, foot_y + 2), "от", font=_font(14), fill=DIM)
        price_str = _fmt(min_price)
        pf = _font(24)
        d.text((x + pad + ot_w + 4, foot_y - 4), price_str, font=pf,
               fill=SILVER_HI if active else SILVER)
        pw = _tw(d, price_str, pf)
        d.text((x + pad + ot_w + pw + 8, foot_y + 2), "DC",
               font=_font(14), fill=SILVER)
    else:
        d.text((x + pad, foot_y + 2), "Пусто", font=_font(14), fill=DIM)

    _draw_icon(d, x + w - pad - 12, foot_y + 10, I_ARROW_L, 18, DIM)


def _draw_item_tile(d, img, x, y, w, h, item, balance, active=False):
    owned = bool(item.get("owned"))
    pad = 22

    if owned:
        _gradient_box(img, (x, y, x + w, y + h), RED, RED, alpha=8, radius=18)
        d.rounded_rectangle((x, y, x + w, y + h), radius=18,
                            outline=RED + (170,), width=3)
    elif active:
        _gradient_box(img, (x, y, x + w, y + h), SILVER, SILVER_DIM, alpha=14, radius=18)
        d.rounded_rectangle((x, y, x + w, y + h), radius=18,
                            outline=SILVER + (180,), width=3)
    else:
        d.rounded_rectangle((x, y, x + w, y + h), radius=18,
                            fill=INNER_BG + (255,),
                            outline=INNER_BRD + (255,), width=2)

    icon_size = 64
    ib_x = x + pad
    ib_y = y + pad

    if owned:
        _alpha_fill(img, (ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                    RED, alpha=40, radius=15)
        d.rounded_rectangle((ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                            radius=15, outline=RED + (180,), width=3)
        _draw_icon(d, ib_x + icon_size // 2, ib_y + icon_size // 2 + 1,
                   item.get("fa", I_CUBE), 30, RED)
    else:
        _alpha_fill(img, (ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                    SILVER, alpha=25, radius=15)
        d.rounded_rectangle((ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                            radius=15, outline=SILVER + (110,), width=3)
        _draw_icon(d, ib_x + icon_size // 2, ib_y + icon_size // 2 + 1,
                   item.get("fa", I_CUBE), 30, SILVER)

    name_x = ib_x + icon_size + 14
    name_w = w - (name_x - x) - pad
    name_font = _font(20)
    name_lines = _wrap_ellipsis(d, item["name"], name_font, name_w, max_lines=2)
    name_color = RED if owned else TEXT
    for i, line in enumerate(name_lines):
        d.text((name_x, ib_y + i * 26), line, font=name_font, fill=name_color)

    desc_y = ib_y + icon_size + 16
    desc_font = _font(14)
    max_w = w - pad * 2
    desc = item.get("description") or "Описание товара появится здесь."
    lines = _wrap_ellipsis(d, desc, desc_font, max_w, max_lines=3)
    for i, line in enumerate(lines):
        d.text((x + pad, desc_y + i * 20), line, font=desc_font, fill=MUTED)

    foot_y = y + h - 54
    d.line((x + pad, foot_y - 14, x + w - pad, foot_y - 14),
           fill=INNER_BRD + (255,), width=2)

    price = item["price"]
    price_str = f"{_fmt(price)}"
    pf = _font(32)
    price_color = (74, 74, 82) if owned else SILVER_HI
    d.text((x + pad, foot_y), price_str, font=pf, fill=price_color)
    pw = _tw(d, price_str, pf)
    d.text((x + pad + pw + 8, foot_y + pf.size - 22),
           "DC", font=_font(15), fill=(74, 74, 82) if owned else SILVER)

    if owned:
        badge_text = "???????"
        badge_color = RED
        badge_bg = RED_BG
    else:
        can_afford = balance >= price
        if can_afford:
            badge_text = "????????"
            badge_color = GREEN
            badge_bg = GREEN_BG
        else:
            miss = max(price - balance, 0)
            badge_text = f"????? +{_fmt(miss)}"
            badge_color = RED
            badge_bg = RED_BG

    bf = _font(12)
    max_badge_w = w - pad * 2 - min(pw + 60, 180)
    badge_text = _ellipsis(d, badge_text, bf, max(80, max_badge_w - 20))
    btw = _tw(d, badge_text, bf)
    bpad = 12
    bx = x + w - pad - btw - bpad * 2
    by = foot_y + 8
    d.rounded_rectangle((bx, by, bx + btw + bpad * 2, by + 30),
                        radius=8, fill=badge_bg + (255,),
                        outline=badge_color + (170,), width=2)
    d.text((bx + bpad, by + 8), badge_text, font=bf, fill=badge_color)


def _draw_operation_row(d, img, x, y, w, h, op):
    d.rounded_rectangle((x, y, x + w, y + h), radius=14,
                        fill=INNER_BG + (255,),
                        outline=INNER_BRD + (255,), width=2)

    if not op:
        _draw_icon(d, x + 52, y + h // 2, I_CIRCLE_M, 22, DARK)
        d.text((x + 88, y + h // 2), "—", font=_font(20),
               fill=DARK, anchor="lm")
        return

    amt = op.get("amount", 0)
    reason = (op.get("reason", "") or "—")[:90]
    is_plus = amt >= 0
    accent = GREEN if is_plus else RED
    sign = "+" if is_plus else "−"

    d.rounded_rectangle((x, y, x + 6, y + h), radius=6, fill=accent + (255,))

    op_icon_size = 52
    ib_x = x + 22
    ib_y = y + (h - op_icon_size) // 2
    _alpha_fill(img, (ib_x, ib_y, ib_x + op_icon_size, ib_y + op_icon_size),
                accent, alpha=40, radius=13)
    _draw_icon(d, ib_x + op_icon_size // 2, ib_y + op_icon_size // 2 + 1,
               I_CART, 24, accent)

    tx = ib_x + op_icon_size + 18
    name_f = _font(20)
    time_f = _font(14)

    amt_str = f"{sign}{abs(int(amt))} DC"
    amt_f = _font(26)
    amt_w = _tw(d, amt_str, amt_f)
    rx = x + w - 26 - amt_w

    max_name_w = rx - 24 - tx
    name_shown = _ellipsis(d, reason, name_f, max_name_w)
    name_y = y + h // 2 - 20
    d.text((tx, name_y), name_shown, font=name_f, fill=TEXT_SOFT)

    try:
        from datetime import datetime, timezone
        dt = datetime.fromtimestamp(op.get("date", 0), timezone.utc)
        now = datetime.now(timezone.utc)
        if dt.date() == now.date():
            time_str = f"Сегодня · {dt.strftime('%H:%M')}"
        elif (now.date() - dt.date()).days == 1:
            time_str = f"Вчера · {dt.strftime('%H:%M')}"
        else:
            time_str = dt.strftime("%d.%m.%Y · %H:%M")
    except Exception:
        time_str = "—"
    d.text((tx, name_y + 26), time_str.upper(), font=time_f, fill=DIM)

    d.text((rx, y + h // 2 - 18), amt_str, font=amt_f, fill=accent)


def _draw_purchase_row(d, img, x, y, w, h, p):
    used = bool(p.get("used"))
    d.rounded_rectangle((x, y, x + w, y + h), radius=14,
                        fill=((18, 18, 20, 255) if used else INNER_BG + (255,)),
                        outline=((70, 50, 50, 255) if used else INNER_BRD + (255,)), width=2)

    icon_size = 52
    ib_x = x + 22
    ib_y = y + (h - icon_size) // 2
    icon_color = (145, 145, 150) if used else SILVER
    _alpha_fill(img, (ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                icon_color, alpha=20 if used else 32, radius=13)
    _draw_icon(d, ib_x + icon_size // 2, ib_y + icon_size // 2 + 1,
               I_TICKET, 24, icon_color)

    ptype = p.get("type", "—")
    pval = p.get("value", "—")
    tx = ib_x + icon_size + 18
    max_w = w - (tx - x) - 260
    name_shown = _ellipsis(d, pval, _font(21), max_w)
    name_fill = DIM if used else TEXT
    d.text((tx, y + h // 2 - 20), name_shown, font=_font(21), fill=name_fill)
    if used:
        nw = _tw(d, name_shown, _font(21))
        ly = y + h // 2 - 20 + 14
        d.line((tx, ly, tx + nw, ly), fill=(150, 90, 90), width=2)

    try:
        from datetime import datetime, timezone
        dt = datetime.fromtimestamp(p.get("date", 0), timezone.utc)
        date_str = dt.strftime("%d.%m.%Y · %H:%M")
    except Exception:
        date_str = "—"
    suffix = " · ИСПОЛЬЗОВАН" if used else ""
    d.text((tx, y + h // 2 + 8), f"{ptype.upper()} · {date_str}{suffix}",
           font=_font(14), fill=(180, 110, 110) if used else DIM)

    badge_text = "ИСПОЛЬЗОВАН" if used else "АКТИВЕН"
    bf = _font(14)
    btw = _tw(d, badge_text, bf)
    bx = x + w - 26 - btw - 32
    by = y + h // 2 - 17
    if used:
        bfill = (60, 35, 35, 255)
        bout = (180, 90, 90, 170)
        btxt = (235, 140, 140)
    else:
        bfill = GREEN_BG + (255,)
        bout = GREEN + (170,)
        btxt = GREEN
    d.rounded_rectangle((bx, by, bx + btw + 32, by + 34),
                        radius=8, fill=bfill,
                        outline=bout, width=2)
    d.text((bx + 16, by + 10), badge_text, font=bf, fill=btxt)


def render_categories(user_id, balance, total_spent, categories, total_items=0):
    img, d = _base_canvas(user_id, "витрина · dc")

    body_y = 140
    body_h = CANVAS_H - M - PAD_Y - body_y - 26

    left_w = 460
    gap = 30
    left_x1 = PAD_X
    left_x2 = left_x1 + left_w
    right_x1 = left_x2 + gap
    right_x2 = CANVAS_W - M - PAD_X

    _draw_left_panel(
        img, d, (left_x1, body_y, left_x2, body_y + body_h),
        user_id, balance, total_spent,
        extra_blocks=[
            {
                "label": "Категорий в магазине",
                "value": f"{len(categories)} шт.",
                "icon": I_LIST,
                "color": SILVER,
            },
            {
                "label": "Всего товаров",
                "value": f"{total_items} позиций",
                "icon": I_BAG,
                "color": BLUE,
            },
        ],
    )

    _draw_stack_panel(img, d, (right_x1, body_y, right_x2, body_y + body_h), radius=22)
    rx1 = right_x1 + 30
    rx2 = right_x2 - 30

    _draw_right_head(d, rx1, body_y + 22, rx2,
                     "Каталог магазина",
                     "выбери категорию в меню ниже")

    grid_y1 = body_y + 110
    grid_y2 = body_y + body_h - 22
    grid_h = grid_y2 - grid_y1
    cell_gap = 14
    cols, rows = 4, 2
    cell_w = (rx2 - rx1 - cell_gap * (cols - 1)) // cols
    cell_h = (grid_h - cell_gap * (rows - 1)) // rows

    for idx in range(cols * rows):
        r = idx // cols
        c = idx % cols
        cx = rx1 + c * (cell_w + cell_gap)
        cy = grid_y1 + r * (cell_h + cell_gap)
        if idx < len(categories):
            cat = categories[idx]
            _draw_category_tile(
                d, img, cx, cy, cell_w, cell_h,
                cat["key"], cat["label"], cat["count"],
                cat.get("min_price", 0),
                cat.get("description", ""),
                active=False,
            )
        else:
            _draw_dashed_rect(d, (cx, cy, cx + cell_w, cy + cell_h), 18,
                              (36, 36, 42), dash=12, gap=8, width=2)
            _draw_icon(d, cx + cell_w // 2, cy + cell_h // 2, I_ELLIPSIS, 28, DARK)

    _draw_footer(d, "Выбери категорию в меню ниже", "стр. 1 / 6")

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


def render_products(user_id, balance, total_spent,
                    category_key, category_label, items,
                    page: int = 0, total_pages: int = 1,
                    owned_count: int = 0, available_count: int = 0,
                    is_roles_category: bool = False,
                    only_available: bool = False,
                    affordable_count: int = 0,
                    total_count: int = 0):
    img, d = _base_canvas(user_id, "витрина · dc")

    body_y = 140
    body_h = CANVAS_H - M - PAD_Y - body_y - 26

    left_w = 460
    gap = 30
    left_x1 = PAD_X
    left_x2 = left_x1 + left_w
    right_x1 = left_x2 + gap
    right_x2 = CANVAS_W - M - PAD_X

    shown = items
    total_all = total_count or len(items)
    aff = affordable_count or sum(1 for it in items if balance >= it["price"] and not it.get("owned"))
    min_price = min((it["price"] for it in shown), default=0)

    if is_roles_category and owned_count > 0:
        left_blocks = [
            {"label": "???????? ????", "value": f"{available_count} ?? {total_all}", "icon": I_CHECK, "color": GREEN},
            {"label": "??????? ?????", "value": f"{owned_count}", "icon": I_MASKS, "color": PURPLE},
        ]
    else:
        left_blocks = [
            {"label": "???????? ??????", "value": f"{aff} ?? {total_all}", "icon": I_CHECK, "color": GREEN},
            {"label": "???. ???? (???.)", "value": f"{_fmt(min_price)} DC" if shown else "?", "icon": I_TAG, "color": SILVER},
        ]

    left_blocks.append({
        "label": "??????",
        "value": "?????? ?????????" if only_available else "??? ??????",
        "icon": I_SEARCH,
        "color": BLUE if only_available else SILVER,
    })

    _draw_left_panel(
        img, d, (left_x1, body_y, left_x2, body_y + body_h),
        user_id, balance, total_spent,
        extra_blocks=left_blocks,
    )

    _draw_stack_panel(img, d, (right_x1, body_y, right_x2, body_y + body_h), radius=22)
    rx1 = right_x1 + 30
    rx2 = right_x2 - 30

    sub_parts = [f"{len(items)} ???????"]
    if only_available:
        sub_parts.append("??????: ?????? ?????????")
    if total_pages > 1:
        sub_parts.append(f"???. {page + 1}/{total_pages}")
    sub_text = " ? ".join(sub_parts)

    _draw_right_head(d, rx1, body_y + 22, rx2,
                     f"{category_label} ? ??????",
                     sub_text)

    grid_y1 = body_y + 110
    grid_y2 = body_y + body_h - 22
    grid_h = grid_y2 - grid_y1
    cell_gap = 14
    cols, rows = 3, 2
    cell_w = (rx2 - rx1 - cell_gap * (cols - 1)) // cols
    cell_h = (grid_h - cell_gap * (rows - 1)) // rows

    if not items:
        box = (rx1, grid_y1, rx2, grid_y1 + 280)
        _draw_dashed_rect(d, box, 18, (58, 58, 64), dash=12, gap=8, width=2)
        icon_cx = (rx1 + rx2) // 2
        _alpha_fill(img, (icon_cx - 44, grid_y1 + 36, icon_cx + 44, grid_y1 + 124), SILVER, alpha=24, radius=20)
        _draw_icon(d, icon_cx, grid_y1 + 80, I_SEARCH, 40, SILVER)
        d.text((icon_cx, grid_y1 + 165), "??? ??????? ?? ????? ???????", font=_font(24), fill=TEXT, anchor="mm")
        d.text((icon_cx, grid_y1 + 202), "??????? ?????? ??????? ?????????? ? ???? ????.", font=_font(16), fill=MUTED, anchor="mm")
    else:
        for idx in range(cols * rows):
            r = idx // cols
            c = idx % cols
            cx = rx1 + c * (cell_w + cell_gap)
            cy = grid_y1 + r * (cell_h + cell_gap)
            if idx < len(items):
                _draw_item_tile(d, img, cx, cy, cell_w, cell_h,
                                items[idx], balance, active=False)
            else:
                _draw_dashed_rect(d, (cx, cy, cx + cell_w, cy + cell_h), 18,
                                  (36, 36, 42), dash=12, gap=8, width=2)
                _draw_icon(d, cx + cell_w // 2, cy + cell_h // 2, I_ELLIPSIS, 28, DARK)

    footer_page = "стр. 2 / 6"
    if total_pages > 1:
        footer_page = f"стр. 2 / 6 · {page + 1} / {total_pages}"

    _draw_footer(d, "Выбери товар в меню ниже", footer_page)

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


def render_detail(user_id, balance, total_spent,
                  category_key, category_label, item,
                  lootbox_info=None, pity_state=None):
    img, d = _base_canvas(user_id, "??????? ? dc")

    body_y = 140
    body_h = CANVAS_H - M - PAD_Y - body_y - 26

    left_w = 460
    gap = 30
    left_x1 = PAD_X
    left_x2 = left_x1 + left_w
    right_x1 = left_x2 + gap
    right_x2 = CANVAS_W - M - PAD_X

    price = item["price"]
    owned = bool(item.get("owned"))
    can_afford = balance >= price
    missing = max(price - balance, 0)

    blocks = [
        {"label": "?????????", "value": "? ? ???????", "icon": I_ARROW_L, "color": BLUE},
    ]
    if owned:
        blocks.append({"label": "??????", "value": "??? ? ????", "icon": I_CHECK, "color": RED})
    elif not can_afford:
        blocks.append({"label": "?? ???????", "value": f"{_fmt(missing)} DC", "icon": I_COINS, "color": RED})
    if lootbox_info and pity_state:
        blocks.append({
            "label": "??????",
            "value": f"{pity_state.get('count',0)}/{pity_state.get('target',5)} ?? ????????",
            "icon": I_STAR,
            "color": PURPLE,
        })

    _draw_left_panel(
        img, d, (left_x1, body_y, left_x2, body_y + body_h),
        user_id, balance, total_spent, extra_blocks=blocks,
    )

    _draw_stack_panel(img, d, (right_x1, body_y, right_x2, body_y + body_h), radius=22)
    rx1 = right_x1 + 30
    rx2 = right_x2 - 30

    if owned:
        head_sub = "??? ?? ????????"
    elif can_afford:
        head_sub = "?????? ? ???????"
    else:
        head_sub = "???????????? dc"

    _draw_right_head(d, rx1, body_y + 22, rx2, "?????????? ? ??????", head_sub)

    top_y = body_y + 110
    icon_size = 200
    ix = rx1
    iy = top_y

    icon_color = RED if owned else SILVER_HI
    icon_code = item.get("fa", I_CUBE)
    _gradient_box(img, (ix, iy, ix + icon_size, iy + icon_size),
                  (RED if owned else SILVER), (RED if owned else SILVER_DIM), alpha=34, radius=22)
    d.rounded_rectangle((ix, iy, ix + icon_size, iy + icon_size),
                        radius=22, outline=(RED if owned else SILVER) + (190,), width=3)
    _draw_icon(d, ix + icon_size // 2, iy + icon_size // 2 + 1, icon_code, 84, icon_color)

    tx = ix + icon_size + 30
    tx_max = rx2 - tx

    d.text((tx, iy + 4), category_label.upper(), font=_font(14), fill=RED if owned else SILVER)

    name = item["name"]
    name_font = _font(40)
    name_lines = _wrap_ellipsis(d, name, name_font, tx_max, max_lines=2)
    for i, line in enumerate(name_lines):
        d.text((tx, iy + 28 + i * 48), line, font=name_font, fill=RED if owned else TEXT)

    desc = item.get("description") or "???????? ?? ???????."
    desc_font = _font(16)
    desc_top = iy + 28 + len(name_lines) * 48 + 10
    lines = _wrap(d, desc, desc_font, tx_max, max_lines=4)
    for i, line in enumerate(lines):
        d.text((tx, desc_top + i * 24), line, font=desc_font, fill=TEXT_SOFT)

    spec_y = iy + icon_size + 24
    spec_h = 96
    spec_x1 = rx1
    spec_x2 = rx2
    d.rounded_rectangle((spec_x1, spec_y, spec_x2, spec_y + spec_h),
                        radius=15, fill=INNER_BG + (255,), outline=INNER_BRD + (255,), width=2)

    cols_count = 3
    cell_w = (spec_x2 - spec_x1) // cols_count
    if owned:
        availability_text, availability_color = "??? ? ????", RED
    elif can_afford:
        availability_text, availability_color = "??????? DC", GREEN
    else:
        availability_text, availability_color = f"?? ??????? {_fmt(missing)}", RED

    specs = [
        ("????", f"{_fmt(price)} DC", (74, 74, 82) if owned else SILVER_HI),
        ("???????", availability_text, availability_color),
        ("?????????", "????? / ?????", BLUE),
    ]
    for i, (k, v, color) in enumerate(specs):
        cx = spec_x1 + 28 + i * cell_w
        d.text((cx, spec_y + 16), k, font=_font(12), fill=MUTED)
        v_font = _font(22) if len(str(v)) < 18 else _font(18)
        d.text((cx, spec_y + 40), _ellipsis(d, str(v), v_font, cell_w - 40), font=v_font, fill=color)
        if i < cols_count - 1:
            d.line((spec_x1 + (i + 1) * cell_w, spec_y + 18,
                    spec_x1 + (i + 1) * cell_w, spec_y + spec_h - 18),
                   fill=INNER_BRD + (255,), width=2)

    foot_y = spec_y + spec_h + 18
    foot_h = 92

    # A1: ???? ?????? ???????? (???????????? ?????)
    if lootbox_info:
        box_h = 176
        d.rounded_rectangle((rx1, foot_y, rx2, foot_y + box_h),
                            radius=15, fill=(26, 22, 38, 255),
                            outline=PURPLE + (180,), width=2)
        _draw_icon(d, rx1 + 32, foot_y + 28, I_GIFT, 20, PURPLE)
        d.text((rx1 + 58, foot_y + 16), "??? ????? ???????", font=_font(16), fill=PURPLE)
        d.text((rx2 - 28 - _tw(d, f"??????: {pity_state.get('count',0)}/{pity_state.get('target',5)}" if pity_state else "", _font(14)),
                foot_y + 18),
               (f"??????: {pity_state.get('count',0)}/{pity_state.get('target',5)}" if pity_state else ""),
               font=_font(14), fill=SILVER)

        rows = [
            ("DC", f"{_fmt(lootbox_info['dc_min'])}?{_fmt(lootbox_info['dc_max'])} DC", GREEN),
            ("??????", f"{lootbox_info['eligible_discounts']}  (??? { _fmt(lootbox_info['discount_cap']) } DC)", BLUE),
            ("??????/????", f"?? {_fmt(lootbox_info['item_cap'])} DC ????????", SILVER),
            ("??????", f"?? {lootbox_info.get('pity',5)}-? ???????? ???? ?? ???? ???? ?????", PURPLE),
        ]
        for i, (k, v, color) in enumerate(rows):
            yy = foot_y + 52 + i * 28
            d.text((rx1 + 28, yy), k.upper(), font=_font(12), fill=MUTED)
            d.text((rx1 + 170, yy), _ellipsis(d, str(v), _font(14), rx2 - rx1 - 210), font=_font(14), fill=color)
        note_y = foot_y + box_h + 10
    else:
        note_y = foot_y
        box_h = 0

    # ??????/CTA
    cta_y = note_y
    cta_h = 88
    if cta_y + cta_h <= body_y + body_h - 40:
        if owned:
            d.rounded_rectangle((rx1, cta_y, rx2, cta_y + cta_h), radius=15, fill=RED_BG + (210,), outline=RED + (170,), width=2)
            _draw_icon(d, rx1 + 38, cta_y + cta_h // 2, I_CHECK, 24, RED)
            d.text((rx1 + 72, cta_y + 18), "??? ? ???? ?? ????????", font=_font(20), fill=RED)
            d.text((rx1 + 72, cta_y + 48), "????????? ??????? ??????????.", font=_font(14), fill=RED)
        elif can_afford:
            d.rounded_rectangle((rx1, cta_y, rx2, cta_y + cta_h), radius=15, fill=GREEN_BG + (210,), outline=GREEN + (170,), width=2)
            _draw_icon(d, rx1 + 38, cta_y + cta_h // 2, I_CHECK, 24, GREEN)
            d.text((rx1 + 72, cta_y + 18), "?????? ? ???????", font=_font(20), fill=GREEN)
            hint = "????? ???????? ? ???? ????. ??????? ????????? ????? ????? ???????." if lootbox_info else "????? ???????? ? ???? ???? ? ????? ???????? ? ????????? / ???? ???????? ?????????????."
            d.text((rx1 + 72, cta_y + 48), _ellipsis(d, hint, _font(14), rx2 - rx1 - 100), font=_font(14), fill=GREEN)
        else:
            d.rounded_rectangle((rx1, cta_y, rx2, cta_y + cta_h), radius=15, fill=RED_BG + (210,), outline=RED + (170,), width=2)
            _draw_icon(d, rx1 + 38, cta_y + cta_h // 2, I_XMARK, 24, RED)
            d.text((rx1 + 72, cta_y + 18), f"?? ??????? {_fmt(missing)} DC", font=_font(20), fill=RED)
            d.text((rx1 + 72, cta_y + 48), "????????? DC ??????????? ??? ?????? ?????? ?????.", font=_font(14), fill=RED)

    footer_text = "????? ???????? ? ???? ????" if not owned else "???? ????? ??? ? ????"
    _draw_footer(d, footer_text, "???. 3 / 6")

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


def render_purchases(user_id, balance, total_spent, purchases):
    img, d = _base_canvas(user_id, "витрина · dc")

    body_y = 140
    body_h = CANVAS_H - M - PAD_Y - body_y - 26

    left_w = 460
    gap = 30
    left_x1 = PAD_X
    left_x2 = left_x1 + left_w
    right_x1 = left_x2 + gap
    right_x2 = CANVAS_W - M - PAD_X

    _draw_left_panel(
        img, d, (left_x1, body_y, left_x2, body_y + body_h),
        user_id, balance, total_spent,
        extra_blocks=[
            {
                "label": "Активных покупок",
                "value": f"{len(purchases)} шт.",
                "icon": I_BAG,
                "color": GREEN,
            },
            {
                "label": "Что дальше",
                "value": "Оформить тикет",
                "icon": I_TICKET,
                "color": BLUE,
            },
        ],
    )

    _draw_stack_panel(img, d, (right_x1, body_y, right_x2, body_y + body_h), radius=22)
    rx1 = right_x1 + 30
    rx2 = right_x2 - 30

    _draw_right_head(d, rx1, body_y + 22, rx2,
                     "Мои покупки",
                     "активные · можно оформить в тикет")

    list_y = body_y + 110
    row_h = 76
    gap_row = 10

    if not purchases:
        box = (rx1, list_y, rx2, list_y + 280)
        _draw_dashed_rect(d, box, 18, (58, 58, 64), dash=12, gap=8, width=2)

        icon_cx = (rx1 + rx2) // 2
        icon_cy = list_y + 80
        _alpha_fill(img, (icon_cx - 50, icon_cy - 50, icon_cx + 50, icon_cy + 50),
                    SILVER, alpha=25, radius=22)
        _draw_icon(d, icon_cx, icon_cy, I_BAG, 44, SILVER)

        d.text((icon_cx, list_y + 165), "У тебя пока нет активных покупок",
               font=_font(24), fill=TEXT, anchor="mm")
        d.text((icon_cx, list_y + 200),
               "Загляни в каталог — там есть из чего выбрать.",
               font=_font(17), fill=MUTED, anchor="mm")
        d.text((icon_cx, list_y + 232),
               "После покупки товар появится здесь и его можно оформить в тикет.",
               font=_font(15), fill=DIM, anchor="mm")
    else:
        for idx, p in enumerate(purchases[:7]):
            y = list_y + idx * (row_h + gap_row)
            _draw_purchase_row(d, img, rx1, y, rx2 - rx1, row_h, p)

    _draw_footer(d, "Выбери покупку чтобы оформить тикет", "стр. 4 / 6")

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


def render_daily_deal(user_id, balance, total_spent, deal, hours_left):
    img, d = _base_canvas(user_id, "акция дня")

    body_y = 140
    body_h = CANVAS_H - M - PAD_Y - body_y - 26

    left_w = 460
    gap = 30
    left_x1 = PAD_X
    left_x2 = left_x1 + left_w
    right_x1 = left_x2 + gap
    right_x2 = CANVAS_W - M - PAD_X

    _draw_left_panel(
        img, d, (left_x1, body_y, left_x2, body_y + body_h),
        user_id, balance, total_spent,
        extra_blocks=[
            {
                "label": "Обновится через",
                "value": f"{hours_left} ч.",
                "icon": I_CLOCK,
                "color": RED,
            },
            {
                "label": "Скидка сегодня",
                "value": f"{deal.get('discount', 0)}%" if deal else "—",
                "icon": I_TAG,
                "color": SILVER,
            },
        ],
    )

    _draw_stack_panel(img, d, (right_x1, body_y, right_x2, body_y + body_h), radius=22)
    rx1 = right_x1 + 30
    rx2 = right_x2 - 30

    _draw_right_head(d, rx1, body_y + 22, rx2,
                     "Акция дня",
                     "сегодня только · обновляется ежедневно")

    if not deal:
        box = (rx1, body_y + 100, rx2, body_y + 220)
        _draw_dashed_rect(d, box, 16, (58, 58, 64), dash=12, gap=8, width=2)

        icon_cx = (rx1 + rx2) // 2
        icon_cy = box[1] + 60
        _alpha_fill(img, (icon_cx - 40, icon_cy - 40, icon_cx + 40, icon_cy + 40),
                    RED, alpha=25, radius=20)
        _draw_icon(d, icon_cx, icon_cy, I_FIRE, 40, RED)

        d.text((icon_cx, box[1] + 130), "Акции сегодня пока нет",
               font=_font(20), fill=TEXT, anchor="mm")
        d.text((icon_cx, box[1] + 156),
               "Каждый день выбираем один товар и даём скидку 15%.",
               font=_font(14), fill=MUTED, anchor="mm")
        extra_y = body_y + 240
    else:
        deal_h = 330
        _draw_deal_card(d, img, rx1, body_y + 100,
                        rx2 - rx1, deal_h, deal, balance)
        extra_y = body_y + 100 + deal_h + 20

    d.text((rx1, extra_y), "КАК РАБОТАЕТ АКЦИЯ", font=_font(15), fill=MUTED)
    d.line((rx1, extra_y + 28, rx2, extra_y + 28),
           fill=STACK_HDR + (255,), width=2)

    tiles_y = extra_y + 40
    tile_h = 76
    cols = 3
    tile_gap = 14
    tile_w = (rx2 - rx1 - tile_gap * (cols - 1)) // cols

    tiles = [
        ("ОБНОВЛЕНИЕ", "Каждый день", I_CLOCK, BLUE),
        ("Скидка", "15%", I_TAG, SILVER),
        ("ОДИН ТОВАР", "На выбор", I_CUBE, PURPLE),
    ]
    for i, (k, v, icon, color) in enumerate(tiles):
        tx1 = rx1 + i * (tile_w + tile_gap)
        tx2 = tx1 + tile_w
        _alpha_fill(img, (tx1, tiles_y, tx2, tiles_y + tile_h),
                    color, alpha=18, radius=14)
        d.rounded_rectangle((tx1, tiles_y, tx2, tiles_y + tile_h),
                            radius=14, outline=color + (140,), width=2)

        icon_size = 40
        ib_x = tx1 + 14
        ib_y = tiles_y + (tile_h - icon_size) // 2
        _alpha_fill(img, (ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                    color, alpha=45, radius=11)
        _draw_icon(d, ib_x + icon_size // 2, ib_y + icon_size // 2 + 1,
                   icon, 20, color)

        d.text((ib_x + icon_size + 12, tiles_y + 14),
               k, font=_font(11), fill=color)
        d.text((ib_x + icon_size + 12, tiles_y + 36),
               v, font=_font(20), fill=TEXT)

    note_y = tiles_y + tile_h + 14
    note_h = body_y + body_h - 30 - note_y
    if note_h >= 70:
        d.rounded_rectangle((rx1, note_y, rx2, note_y + note_h),
                            radius=14, fill=INNER_BG + (255,),
                            outline=RED + (100,), width=2)

        note_icon_size = 44
        ib_x = rx1 + 18
        ib_y = note_y + 16
        _alpha_fill(img, (ib_x, ib_y, ib_x + note_icon_size, ib_y + note_icon_size),
                    RED, alpha=45, radius=11)
        _draw_icon(d, ib_x + note_icon_size // 2, ib_y + note_icon_size // 2 + 1,
                   I_INFO, 22, RED)

        d.text((ib_x + note_icon_size + 14, note_y + 18),
               "УСЛОВИЯ АКЦИИ", font=_font(13), fill=RED)

        note_text = (
            "Товар дня выбирается автоматически и меняется каждый день. "
            "Купить по акции можно неограниченное количество раз. После покупки "
            "товар попадает в инвентарь и оформляется через тикет. Возврат скидки невозможен."
        )
        nf = _font(13)
        note_lines = _wrap(d, note_text, nf, rx2 - rx1 - 40, max_lines=4)
        for i, line in enumerate(note_lines):
            d.text((ib_x, note_y + 66 + i * 18), line, font=nf, fill=MUTED)

    _draw_footer(d, "Нажми «Купить» чтобы забрать по акции", "стр. 5 / 6")

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


def _draw_deal_card(d, img, x, y, w, h, deal, balance):
    item_data = deal.get("item_data", {})
    name = item_data.get("name", "—")
    cat_label = deal.get("category_label", "—")
    orig = deal.get("original_price", 0)
    new = deal.get("new_price", 0)
    discount = deal.get("discount", 0)
    cat_key = deal.get("cat_key", "misc")

    d.rounded_rectangle((x, y, x + w, y + h), radius=18,
                        fill=INNER_BG + (255,),
                        outline=RED + (140,), width=2)

    badge_h = 40
    _gradient_box(img, (x, y, x + w, y + badge_h), RED, RED,
                  alpha=220, radius=18)
    d.rectangle((x, y + badge_h - 16, x + w, y + badge_h), fill=RED + (220,))
    _draw_icon(d, x + 28, y + badge_h // 2, I_FIRE, 18, (255, 255, 255))
    d.text((x + 54, y + badge_h // 2 - 12),
           f"СКИДКА {discount}% · ТОЛЬКО СЕГОДНЯ",
           font=_font(15), fill=(255, 255, 255))

    icon_size = 160
    ix = x + 26
    iy = y + badge_h + 22
    _gradient_box(img, (ix, iy, ix + icon_size, iy + icon_size),
                  SILVER, SILVER_DIM, alpha=35, radius=20)
    d.rounded_rectangle((ix, iy, ix + icon_size, iy + icon_size),
                        radius=20, outline=SILVER + (160,), width=3)
    _draw_icon(d, ix + icon_size // 2, iy + icon_size // 2 + 1,
               CATEGORY_FA.get(cat_key, I_CUBE), 68, SILVER_HI)

    tx = ix + icon_size + 28
    tx_max = x + w - 28 - tx

    d.text((tx, iy + 4), cat_label.upper(), font=_font(13), fill=SILVER)

    name_font = _font(32)
    name_lines = _wrap_ellipsis(d, name, name_font, tx_max, max_lines=2)
    for i, line in enumerate(name_lines):
        d.text((tx, iy + 26 + i * 40), line, font=name_font, fill=TEXT)

    desc = item_data.get("description") or "Товар по акции со скидкой."
    desc_font = _font(13)
    desc_y = iy + 26 + len(name_lines) * 40 + 8
    lines = _wrap_ellipsis(d, desc, desc_font, tx_max, max_lines=2)
    for i, line in enumerate(lines):
        d.text((tx, desc_y + i * 18), line, font=desc_font, fill=MUTED)

    orig_str = f"{_fmt(orig)} DC"
    of = _font(17)
    ow = _tw(d, orig_str, of)
    orig_y = iy + icon_size - 60
    d.text((tx, orig_y), orig_str, font=of, fill=DIM)
    d.line((tx, orig_y + 12, tx + ow, orig_y + 12), fill=DIM, width=2)

    new_str = _fmt(new)
    nf = _font(46)
    d.text((tx, orig_y + 22), new_str, font=nf, fill=RED)
    nw = _tw(d, new_str, nf)
    d.text((tx + nw + 8, orig_y + 22 + nf.size - 24), "DC",
           font=_font(20), fill=RED)

    can_afford = balance >= new
    status_color = GREEN if can_afford else RED
    status_text = "ХВАТАЕТ DC" if can_afford else f"НЕ ХВАТАЕТ {_fmt(new - balance)} DC"
    sf = _font(13)
    stw = _tw(d, status_text, sf)
    sx = x + w - 30 - stw - 28
    sy = iy + icon_size - 36
    d.ellipse((sx, sy + 5, sx + 11, sy + 16), fill=status_color + (255,))
    d.text((sx + 20, sy + 3), status_text, font=sf, fill=status_color)

    hint_y = y + h - 40
    d.line((x + 30, hint_y - 10, x + w - 30, hint_y - 10),
           fill=INNER_BRD + (255,), width=2)
    _draw_icon(d, x + 44, hint_y + 9, I_INFO, 15, DIM)
    d.text((x + 66, hint_y),
           "Акционный товар нельзя вернуть — проверь перед покупкой.",
           font=_font(13), fill=DIM)


def render_history(user_id, balance, total_spent, history):
    img, d = _base_canvas(user_id, "история dc")

    body_y = 140
    body_h = CANVAS_H - M - PAD_Y - body_y - 26

    left_w = 460
    gap = 30
    left_x1 = PAD_X
    left_x2 = left_x1 + left_w
    right_x1 = left_x2 + gap
    right_x2 = CANVAS_W - M - PAD_X

    spent_total = sum(-o["amount"] for o in history if o and o.get("amount", 0) < 0)

    _draw_left_panel(
        img, d, (left_x1, body_y, left_x2, body_y + body_h),
        user_id, balance, total_spent,
        extra_blocks=[
            {
                "label": "Всего покупок",
                "value": f"{len(history)}",
                "icon": I_HISTORY,
                "color": SILVER,
            },
            {
                "label": "Потрачено",
                "value": f"{_fmt(spent_total)} DC",
                "icon": I_COINS,
                "color": RED,
            },
        ],
    )

    _draw_stack_panel(img, d, (right_x1, body_y, right_x2, body_y + body_h), radius=22)
    rx1 = right_x1 + 30
    rx2 = right_x2 - 30

    _draw_right_head(d, rx1, body_y + 22, rx2,
                     "История покупок",
                     "последние операции за dc")

    list_y = body_y + 110
    rows = 7
    row_h = 68
    gap_row = 10

    ops = list(history[:rows])

    if not ops:
        box = (rx1, list_y, rx2, list_y + 280)
        _draw_dashed_rect(d, box, 18, (58, 58, 64), dash=12, gap=8, width=2)
        icon_cx = (rx1 + rx2) // 2
        icon_cy = list_y + 80
        _alpha_fill(img, (icon_cx - 50, icon_cy - 50, icon_cx + 50, icon_cy + 50),
                    SILVER, alpha=25, radius=22)
        _draw_icon(d, icon_cx, icon_cy, I_HISTORY, 44, SILVER)
        d.text((icon_cx, list_y + 175), "Покупок пока не было",
               font=_font(24), fill=TEXT, anchor="mm")
        d.text((icon_cx, list_y + 210),
               "После первой покупки здесь появится история операций.",
               font=_font(17), fill=MUTED, anchor="mm")
    else:
        while len(ops) < rows:
            ops.append(None)
        for idx, op in enumerate(ops):
            y = list_y + idx * (row_h + gap_row)
            _draw_operation_row(d, img, rx1, y, rx2 - rx1, row_h, op)

    _draw_footer(d, "Показаны последние покупки за DC", "стр. 6 / 6")

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


def render_success(user_id, balance, total_spent, outcome):
    img, d = _base_canvas(user_id, outcome.get("uid_label", "???????"))

    body_y = 140
    body_h = CANVAS_H - M - PAD_Y - body_y - 26

    left_w = 460
    gap = 30
    left_x1 = PAD_X
    left_x2 = left_x1 + left_w
    right_x1 = left_x2 + gap
    right_x2 = CANVAS_W - M - PAD_X

    _draw_left_panel(
        img, d, (left_x1, body_y, left_x2, body_y + body_h),
        user_id, balance, total_spent,
        extra_blocks=outcome.get("left_blocks", []),
    )

    _draw_stack_panel(img, d, (right_x1, body_y, right_x2, body_y + body_h), radius=22)
    rx1 = right_x1 + 30
    rx2 = right_x2 - 30

    accent = outcome.get("color", GREEN)

    _draw_right_head(d, rx1, body_y + 22, rx2,
                     outcome.get("head_title", "??????? ?????????"),
                     outcome.get("head_sub", "??? ??????"))

    top_y = body_y + 110
    icon_size = 150
    ix = rx1 + 6
    iy = top_y + 6

    _gradient_box(img, (ix, iy, ix + icon_size, iy + icon_size),
                  accent, accent, alpha=42, radius=22)
    d.rounded_rectangle((ix, iy, ix + icon_size, iy + icon_size),
                        radius=22, outline=accent + (210,), width=3)
    _draw_icon(d, ix + icon_size // 2, iy + icon_size // 2 + 1,
               outcome.get("icon", I_CHECK), 68, accent)

    tx = ix + icon_size + 28
    tx_max = rx2 - tx

    title = outcome.get("title", "??????? ?????????")
    tfont = _font(34)
    title_lines = _wrap_ellipsis(d, title, tfont, tx_max, max_lines=2)
    for i, line in enumerate(title_lines):
        d.text((tx, iy + 10 + i * 42), line, font=tfont, fill=TEXT)

    subtitle = outcome.get("subtitle", "")
    sfont = _font(16)
    sub_lines = _wrap(d, subtitle, sfont, tx_max, max_lines=3)
    sub_y = iy + 10 + len(title_lines) * 42 + 10
    for i, line in enumerate(sub_lines):
        d.text((tx, sub_y + i * 24), line, font=sfont, fill=TEXT_SOFT)

    item_line = outcome.get("item_line", "")
    if item_line and not outcome.get("big_prize"):
        d.text((tx, iy + icon_size - 24), _ellipsis(d, item_line, _font(18), tx_max), font=_font(18), fill=accent)

    # A2: ???????? ???? (???????) + ???? ??? ???
    cursor_y = top_y + icon_size + 34
    if outcome.get("big_prize"):
        prize_name = outcome.get("prize_name") or item_line or outcome.get("title", "????")
        box_y = cursor_y
        box_h = 170
        _gradient_box(img, (rx1, box_y, rx2, box_y + box_h), accent, SILVER_DIM, alpha=34, radius=20)
        d.rounded_rectangle((rx1, box_y, rx2, box_y + box_h), radius=20, outline=accent + (210,), width=3)
        d.text((rx1 + 26, box_y + 20), "??? ????", font=_font(15), fill=MUTED)
        pfont = _font(40)
        prize_lines = _wrap_ellipsis(d, str(prize_name), pfont, rx2 - rx1 - 56, max_lines=2)
        py = box_y + 56
        for i, line in enumerate(prize_lines):
            d.text((rx1 + 26, py + i * 48), line, font=pfont, fill=TEXT)
        note = outcome.get("prize_note") or "???? ??? ????????? ?????????????"
        d.text((rx1 + 26, box_y + box_h - 36), _ellipsis(d, str(note), _font(16), rx2 - rx1 - 56), font=_font(16), fill=accent)
        cursor_y = box_y + box_h + 18

    steps = outcome.get("steps", [])
    if steps:
        d.text((rx1, cursor_y), "??? ??????", font=_font(14), fill=MUTED)
        d.line((rx1, cursor_y + 24, rx2, cursor_y + 24), fill=STACK_HDR + (255,), width=2)
        step_h = 58
        step_gap = 8
        max_steps = 4 if not outcome.get("big_prize") else 3
        for i, step in enumerate(steps[:max_steps]):
            sy = cursor_y + 38 + i * (step_h + step_gap)
            if sy + step_h > body_y + body_h - 50:
                break
            d.rounded_rectangle((rx1, sy, rx2, sy + step_h),
                                radius=13, fill=INNER_BG + (255,),
                                outline=INNER_BRD + (255,), width=2)
            num_cx = rx1 + 36
            num_cy = sy + step_h // 2
            d.ellipse((num_cx - 17, num_cy - 17, num_cx + 17, num_cy + 17),
                      fill=accent + (40,), outline=accent + (190,), width=2)
            d.text((num_cx, num_cy), str(i + 1), font=_font(16), fill=accent, anchor="mm")
            txf = _font(16)
            step_shown = _ellipsis(d, str(step), txf, rx2 - rx1 - 100)
            d.text((rx1 + 72, num_cy), step_shown, font=txf, fill=TEXT_SOFT, anchor="lm")

    hint_y = body_y + body_h - 30
    d.line((rx1, hint_y - 12, rx2, hint_y - 12), fill=STACK_HDR + (255,), width=2)
    _draw_icon(d, rx1 + 14, hint_y + 10, I_INFO, 15, DIM)
    d.text((rx1 + 38, hint_y),
           _ellipsis(d, outcome.get("hint", "????????? ?????? ?????"), _font(14), rx2 - rx1 - 60),
           font=_font(14), fill=DIM)

    _draw_footer(d, "???????? ?????????", "??????")

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf
