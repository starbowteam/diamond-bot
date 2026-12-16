# clan/render.py
# -*- coding: utf-8 -*-
"""
Pillow-рендер 6 панелей клановой лиги Diamond.
Стиль 1:1 с modules/shop/render.py — стек-панели, FA-иконки, палитра Diamond.
"""
import io
import os
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Tuple

from PIL import Image, ImageDraw, ImageFont

from core.utils import ADD_DIR, logger


# ============================================================
# ШРИФТЫ
# ============================================================
FONT_BOLD = os.path.join(ADD_DIR, "Fredoka_One.ttf")
FONT_FA   = os.path.join(ADD_DIR, "fa-solid-900.ttf")

_FONT_CACHE: dict = {}
_FA_CACHE: dict = {}


def _font(size: int):
    if size in _FONT_CACHE:
        return _FONT_CACHE[size]
    try:
        f = ImageFont.truetype(FONT_BOLD, size)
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
BG        = (10, 10, 12)
CARD_TOP  = (16, 16, 20)
STACK_BG  = (21, 21, 26)
STACK_BRD = (58, 58, 64)
STACK_HDR = (36, 36, 42)
INNER_BG  = (18, 18, 23)
INNER_BRD = (40, 40, 47)
TEXT      = (255, 255, 255)
TEXT_TEXT_SOFT = (232, 232, 236)
MUTED     = (136, 136, 136)
DIM       = (102, 102, 102)
DARK      = (85, 85, 85)

SILVER     = (198, 208, 224)
SILVER_HI  = (224, 232, 245)
SILVER_DIM = (120, 132, 155)
SILVER_BG  = (34, 38, 48)

GREEN     = (46, 204, 113)
RED       = (255, 107, 107)
BLUE      = (106, 155, 209)
PURPLE    = (179, 157, 219)
GOLD      = (247, 201, 145)
BRONZE    = (209, 146, 96)

GREEN_BG  = (18, 44, 28)
RED_BG    = (44, 20, 20)
BLUE_BG   = (20, 30, 44)
PURPLE_BG = (32, 26, 48)
GOLD_BG   = (40, 32, 21)

CARD_BRD  = (74, 74, 79)

EMBED_COLOR = 0x2b2d31


# ============================================================
# ЦВЕТА КЛАНОВ (жёстко, независимо от БД)
# ============================================================
CLAN_COLORS_DARK = {
    1: (0x74, 0x94, 0x72),   # Окаменелости — тёмно-зелёный
    2: (0xaa, 0x8a, 0xe7),   # Сияние — фиолетовый
    3: (0x87, 0x99, 0xae),   # Кристализация — светло-голубой
}

CLAN_COLORS_LIGHT = {
    1: (0xb3, 0xe1, 0xb9),   # Окаменелости — светлый зелёный
    2: (0xcb, 0xb8, 0xf0),   # Сияние — светлый фиолетовый
    3: (0xa8, 0xc4, 0xd8),   # Кристализация — светлый голубой
}


def _clan_color(clan: Optional[dict]) -> Tuple[int, int, int]:
    """Тёмный акцентный цвет клана."""
    if not clan:
        return SILVER
    cid = int(clan.get("id", 0))
    return CLAN_COLORS_DARK.get(cid, SILVER)


def _clan_light(clan: Optional[dict]) -> Tuple[int, int, int]:
    """Светлый цвет клана — для текста."""
    if not clan:
        return SILVER_HI
    cid = int(clan.get("id", 0))
    return CLAN_COLORS_LIGHT.get(cid, SILVER_HI)


def _lighten(c, amount: float = 0.4):
    amount = max(0.0, min(1.0, amount))
    return (
        min(int(c[0] + (255 - c[0]) * amount), 255),
        min(int(c[1] + (255 - c[1]) * amount), 255),
        min(int(c[2] + (255 - c[2]) * amount), 255),
    )


def _darken(c, amount: float = 0.4):
    amount = max(0.0, min(1.0, amount))
    return (
        max(int(c[0] * (1 - amount)), 0),
        max(int(c[1] * (1 - amount)), 0),
        max(int(c[2] * (1 - amount)), 0),
    )


# ============================================================
# FA5-ИКОНКИ
# ============================================================
I_GEM        = 0xf3a5
I_STAR       = 0xf005
I_CROWN      = 0xf521
I_TROPHY     = 0xf091
I_MEDAL      = 0xf5a2
I_COINS      = 0xf51e
I_WARN       = 0xf071
I_USERS      = 0xf0c0
I_USER       = 0xf007
I_HAND       = 0xf4c0
I_CHART      = 0xf201
I_CLOCK      = 0xf017
I_LIST       = 0xf03a
I_INFO       = 0xf05a
I_CHECK      = 0xf00c
I_PERCENT    = 0xf295
I_HISTORY    = 0xf1da
I_FIRE       = 0xf06d
I_GIFT       = 0xf06b
I_DICE       = 0xf522
I_MESSAGE    = 0xf075
I_GAUGE      = 0xf624
I_GAMEPAD    = 0xf11b
I_CUBE       = 0xf1b2
I_CALENDAR   = 0xf133
I_SHIELD     = 0xf3ed
I_BOLT       = 0xf0e7
I_LOCK       = 0xf023


REASON_FA = [
    ("рулетк",    I_TROPHY),
    ("блэкдж",    I_DICE),
    ("монет",     I_COINS),
    ("квест",     I_STAR),
    ("отзыв",     I_STAR),
    ("зарплат",   I_HAND),
    ("аванс",     I_HAND),
    ("покупк",    I_GIFT),
    ("акци",      I_FIRE),
    ("подарок",   I_GIFT),
    ("ежеднев",   I_GIFT),
    ("клан",      I_GEM),
    ("копилк",    I_GEM),
    ("сообщен",   I_MESSAGE),
    ("голос",     I_MESSAGE),
    ("актив",     I_MESSAGE),
]


def _reason_icon(reason: str) -> int:
    r = (reason or "").lower()
    for key, code in REASON_FA:
        if key in r:
            return code
    return I_COINS


CLAN_FA = {
    1: I_GAMEPAD,
    2: I_STAR,
    3: I_GEM,
}


def _clan_icon(clan: Optional[dict]) -> int:
    if not clan:
        return I_GEM
    return CLAN_FA.get(int(clan.get("id", 0)), I_GEM)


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
    words = str(text or "").split()
    if not words:
        return [""]
    lines = []
    cur = words[0]
    for w in words[1:]:
        test = cur + " " + w
        if _tw(d, test, font) <= max_w:
            cur = test
        else:
            lines.append(cur)
            cur = w
            if len(lines) >= max_lines - 1:
                break
    else:
        lines.append(cur)
        return lines[:max_lines]
    # last line may need ellipsis
    rest = cur
    remaining = words[words.index(cur.split()[-1]) + 1:] if False else []
    # rebuild remainder simply
    # compute remainder from original
    used = " ".join(lines).split()
    rem_words = words[len(used):]
    if rem_words:
        last = " ".join(rem_words)
        last = _ellipsis(d, last, font, max_w)
        lines.append(last)
    else:
        lines.append(_ellipsis(d, cur, font, max_w))
    return lines[:max_lines]


def _fmt(n) -> str:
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
    # cleaner panel: single subtle shadow + crisp border
    _alpha_fill(base, (x1 + 8, y1 + 10, x2 + 8, y2 + 10), (0, 0, 0), alpha=90, radius=radius)
    d.rounded_rectangle(box, radius=radius,
                        fill=STACK_BG + (255,),
                        outline=STACK_BRD + (255,), width=2)
    d.rounded_rectangle((x1 + 1, y1 + 1, x2 - 1, y2 - 1), radius=max(radius - 1, 0),
                        outline=(255, 255, 255, 18), width=1)


def _draw_dashed_rect(d, box, radius, color, dash=10, gap=8, width=2):
    x1, y1, x2, y2 = box
    r = radius

    def dash_line(p1, p2):
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        length = (dx * dx + dy * dy) ** 0.5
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


# ============================================================
# КАРКАС 1800×1000
# ============================================================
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
                        fill=(58, 58, 64) + (255,),
                        outline=(94, 94, 100) + (255,), width=2)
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


def _draw_left_panel(img, d, box, balance, extra_blocks=None):
    _draw_stack_panel(img, d, box, radius=22)
    x1, y1, x2, y2 = box
    pad = 28

    # ── БАЛАНС ──
    bal_icon_size = 84
    ib_x = x1 + pad
    ib_y = y1 + pad

    _gradient_box(img, (ib_x, ib_y, ib_x + bal_icon_size, ib_y + bal_icon_size),
                  SILVER, SILVER_DIM, alpha=42, radius=22)
    d.rounded_rectangle((ib_x, ib_y, ib_x + bal_icon_size, ib_y + bal_icon_size),
                        radius=22, outline=SILVER + (200,), width=3)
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

    if extra_blocks:
        bb_h = 92
        bb_gap = 12
        bottom_y = y2 - pad - bb_h

        for i, blk in enumerate(reversed(extra_blocks)):
            by1 = bottom_y - i * (bb_h + bb_gap)
            by2 = by1 + bb_h
            bx1 = x1 + pad
            bx2 = x2 - pad

            base_color = blk.get("color", SILVER)
            text_color = blk.get("text_color", _lighten(base_color, 0.45))
            border_color = _lighten(base_color, 0.25)

            # фон
            _gradient_box(img, (bx1, by1, bx2, by2),
                          base_color, base_color, alpha=30, radius=15)

            # жирная рамка
            d.rounded_rectangle((bx1, by1, bx2, by2),
                                radius=15, outline=border_color + (255,), width=3)

            # цветная полоса слева
            d.rounded_rectangle((bx1 + 4, by1 + 12, bx1 + 8, by2 - 12),
                                radius=2, fill=base_color + (255,))

            icon_size = 50
            ib2_x = bx1 + 20
            ib2_y = by1 + (bb_h - icon_size) // 2
            _alpha_fill(img, (ib2_x, ib2_y, ib2_x + icon_size, ib2_y + icon_size),
                        base_color, alpha=70, radius=13)
            d.rounded_rectangle((ib2_x, ib2_y, ib2_x + icon_size, ib2_y + icon_size),
                                radius=13, outline=border_color + (200,), width=2)
            _draw_icon(d, ib2_x + icon_size // 2, ib2_y + icon_size // 2 + 1,
                       blk.get("icon", I_INFO), 24, base_color)

            tx = ib2_x + icon_size + 16
            d.text((tx, by1 + 14), blk.get("label", "").upper(),
                   font=_font(13), fill=text_color)
            bv = blk.get("value", "—")
            val_font = _font(24)
            max_w2 = bx2 - 18 - tx
            bv_shown = _ellipsis(d, bv, val_font, max_w2)
            d.text((tx, by1 + 42), bv_shown, font=val_font, fill=base_color)


def _draw_right_head(d, x1, y1, x2, title: str, sub: str):
    d.rounded_rectangle((x1, y1 + 6, x1 + 6, y1 + 48), radius=3,
                        fill=SILVER + (255,))
    d.text((x1 + 22, y1), title.upper(), font=_font(30), fill=TEXT)
    sub_txt = (sub or "").upper()
    sub_w = _tw(d, sub_txt, _font(13))
    d.text((x2 - sub_w, y1 + 24), sub_txt, font=_font(13), fill=MUTED)
    d.line((x1, y1 + 66, x2, y1 + 66), fill=STACK_HDR + (255,), width=2)
    d.line((x1, y1 + 66, x1 + 180, y1 + 66), fill=SILVER_DIM + (255,), width=2)


# ============================================================
# SCREEN 1: ВКЛАДЫ
# ============================================================
def _draw_clan_card(img, d, x, y, w, h, clan: dict,
                    bank: int, members: int, leader: str,
                    max_bank: int = 1):
    dark = _clan_color(clan)
    light = _clan_light(clan)
    border = _lighten(dark, 0.3)

    # Общий фон карточки
    d.rounded_rectangle((x, y, x + w, y + h), radius=18,
                        fill=INNER_BG + (255,),
                        outline=border + (200,), width=3)

    # Внутренний градиент — тонкий, чтобы дать глубину
    _gradient_box(img, (x + 2, y + 2, x + w - 2, y + h - 2),
                  dark, dark, alpha=22, radius=17)

    # Цветная полоса слева (толстая)
    d.rounded_rectangle((x + 4, y + 16, x + 10, y + h - 16), radius=3,
                        fill=dark + (255,))

    pad = 22
    icon_size = 62
    ib_x = x + pad + 14
    ib_y = y + pad

    _alpha_fill(img, (ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                dark, alpha=70, radius=15)
    d.rounded_rectangle((ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                        radius=15, outline=light + (220,), width=3)
    _draw_icon(d, ib_x + icon_size // 2, ib_y + icon_size // 2 + 1,
               _clan_icon(clan), 28, light)

    # Название клана
    name_x = ib_x + icon_size + 18
    name_max_w = x + w - pad - name_x - 140
    name_font = _font(30)
    name_shown = _ellipsis(d, clan.get("name", "—").upper(),
                           name_font, name_max_w)
    d.text((name_x, ib_y + 6), name_shown, font=name_font, fill=light)

    # Участников справа — в плашке
    members_text = f"{members} чел."
    members_font = _font(17)
    mw = _tw(d, members_text, members_font)
    mpl_w = mw + 24
    mpl_h = 32
    mpl_x = x + w - pad - mpl_w
    mpl_y = ib_y + 12
    _alpha_fill(img, (mpl_x, mpl_y, mpl_x + mpl_w, mpl_y + mpl_h),
                SILVER, alpha=40, radius=10)
    d.rounded_rectangle((mpl_x, mpl_y, mpl_x + mpl_w, mpl_y + mpl_h),
                        radius=10, outline=SILVER + (140,), width=2)
    d.text((mpl_x + 12, mpl_y + 8), members_text,
           font=members_font, fill=SILVER_HI)

    # Банк
    stats_y = ib_y + icon_size + 16

    d.text((x + pad + 14, stats_y), "БАНК КЛАНА",
           font=_font(12), fill=_lighten(dark, 0.35))

    bank_str = _fmt(bank)
    bank_font = _font(44)
    d.text((x + pad + 14, stats_y + 22), bank_str,
           font=bank_font, fill=light)
    bvw = _tw(d, bank_str, bank_font)
    d.text((x + pad + 14 + bvw + 8, stats_y + 22 + 44 - 22), "DC",
           font=_font(18), fill=SILVER)

    # Лидер — в правом нижнем углу
    ldr_x = x + w - pad - 14
    ldr_lbl = "ЛИДЕР ВКЛАДА"
    llbl_w = _tw(d, ldr_lbl, _font(11))
    d.text((ldr_x - llbl_w, stats_y + 6), ldr_lbl,
           font=_font(11), fill=MUTED)
    leader_font = _font(19)
    leader_shown = _ellipsis(d, leader, leader_font, 300)
    lw = _tw(d, leader_shown, leader_font)
    d.text((ldr_x - lw, stats_y + 26), leader_shown,
           font=leader_font, fill=TEXT_TEXT_SOFT)

    # Прогресс-бар — с явной рамкой
    bar_y = y + h - pad - 14
    bar_x1 = x + pad + 14
    bar_x2 = x + w - pad - 14
    bar_h = 12

    d.rounded_rectangle((bar_x1 - 2, bar_y - 2, bar_x2 + 2, bar_y + bar_h + 2),
                        radius=(bar_h + 4) // 2, fill=(10, 10, 12) + (255,))
    d.rounded_rectangle((bar_x1, bar_y, bar_x2, bar_y + bar_h),
                        radius=bar_h // 2, fill=(32, 32, 38) + (255,))

    if max_bank > 0 and bank > 0:
        ratio = min(bank / max_bank, 1.0)
        fill_w = int((bar_x2 - bar_x1) * ratio)
        if fill_w > 0:
            d.rounded_rectangle((bar_x1, bar_y, bar_x1 + fill_w, bar_y + bar_h),
                                radius=bar_h // 2, fill=dark + (255,))
            d.rounded_rectangle((bar_x1, bar_y, bar_x1 + fill_w, bar_y + bar_h),
                                radius=bar_h // 2, outline=light + (150,), width=1)


def render_clan_deposits(
    user_id: int, balance: int,
    clans_data: List[Dict],
) -> io.BytesIO:
    img, d = _base_canvas(user_id, "кланы · вклады")

    body_y = 140
    body_h = CANVAS_H - M - PAD_Y - body_y - 26

    left_w = 460
    gap = 30
    left_x1 = PAD_X
    left_x2 = left_x1 + left_w
    right_x1 = left_x2 + gap
    right_x2 = CANVAS_W - M - PAD_X

    total_bank = sum(c["bank"] for c in clans_data)
    total_members = sum(c["members"] for c in clans_data)

    _draw_left_panel(
        img, d, (left_x1, body_y, left_x2, body_y + body_h),
        balance,
        extra_blocks=[
            {
                "label": "Кланов в лиге",
                "value": f"{len(clans_data)}",
                "icon": I_SHIELD,
                "color": SILVER,
            },
            {
                "label": "Участников",
                "value": f"{total_members}",
                "icon": I_USERS,
                "color": BLUE,
            },
            {
                "label": "Общий банк",
                "value": f"{_fmt(total_bank)} DC",
                "icon": I_COINS,
                "color": GREEN,
            },
        ],
    )

    _draw_stack_panel(img, d, (right_x1, body_y, right_x2, body_y + body_h), radius=22)
    rx1 = right_x1 + 30
    rx2 = right_x2 - 30

    _draw_right_head(d, rx1, body_y + 22, rx2,
                     "Вклады кланов",
                     f"{len(clans_data)} клана · идёт сезон")

    list_y = body_y + 118
    list_bottom = body_y + body_h - 22
    gap_card = 16

    n = max(len(clans_data), 1)
    card_h = (list_bottom - list_y - gap_card * (n - 1)) // n
    card_h = max(card_h, 110)

    max_bank = max((c["bank"] for c in clans_data), default=1)

    for i, cdata in enumerate(clans_data):
        cy = list_y + i * (card_h + gap_card)
        _draw_clan_card(
            img, d, rx1, cy, rx2 - rx1, card_h,
            cdata["clan"], cdata["bank"], cdata["members"], cdata["leader"],
            max_bank=max_bank,
        )

    _draw_footer(d, "Данные обновляются в реальном времени", "стр. 1 / 6")

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


# ============================================================
# SCREEN 2: ПОСЛЕДНЕЕ
# ============================================================
def _draw_feed_row(img, d, x, y, w, h, item: dict):
    amount = item.get("amount", 0)
    reason = item.get("reason", "—") or "—"
    time_str = item.get("time_str", "—")
    clan = item.get("clan")
    user_id = item.get("user_id", 0)

    is_plus = amount >= 0
    accent = GREEN if is_plus else RED
    sign = "+" if is_plus else "−"

    d.rounded_rectangle((x, y, x + w, y + h), radius=14,
                        fill=INNER_BG + (255,),
                        outline=INNER_BRD + (255,), width=2)

    d.rounded_rectangle((x, y + 10, x + 5, y + h - 10), radius=3,
                        fill=accent + (255,))

    ic_size = 52
    ib_x = x + 20
    ib_y = y + (h - ic_size) // 2

    _alpha_fill(img, (ib_x, ib_y, ib_x + ic_size, ib_y + ic_size),
                accent, alpha=70, radius=13)
    d.rounded_rectangle((ib_x, ib_y, ib_x + ic_size, ib_y + ic_size),
                        radius=13, outline=accent + (200,), width=2)
    _draw_icon(d, ib_x + ic_size // 2, ib_y + ic_size // 2 + 1,
               _reason_icon(reason), 24, accent)

    tx = ib_x + ic_size + 18

    user_text = f"@{item.get('user_name', user_id)}"
    user_font = _font(21)
    max_user_w = w - (tx - x) - 260
    user_shown = _ellipsis(d, user_text, user_font, max_user_w)
    d.text((tx, y + h // 2 - 26), user_shown, font=user_font, fill=TEXT)

    clan_name = clan.get("name", "") if clan else ""
    sub_text = f"{clan_name}  ·  {time_str}" if clan_name else time_str
    sub_font = _font(14)
    sub_shown = _ellipsis(d, sub_text, sub_font, max_user_w)
    d.text((tx, y + h // 2 + 4), sub_shown, font=sub_font, fill=MUTED)

    amt_str = f"{sign}{_fmt(abs(amount))} DC"
    amt_font = _font(30)
    aw = _tw(d, amt_str, amt_font)
    d.text((x + w - 22 - aw, y + h // 2 - 18), amt_str,
           font=amt_font, fill=accent)

    tag = item.get("tag", "")
    if tag:
        tag_font = _font(11)
        tag_w = _tw(d, tag, tag_font)
        d.text((x + w - 22 - tag_w, y + h // 2 + 12),
               tag, font=tag_font, fill=_darken(accent, 0.2))


def render_clan_last(
    user_id: int, balance: int,
    feed: List[Dict],
    today_count: int = 0,
    today_sum: int = 0,
    daily_limit: int = 2500,
    daily_used: int = 0,
) -> io.BytesIO:
    img, d = _base_canvas(user_id, "кланы · лента")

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
        balance,
        extra_blocks=[
            {
                "label": "Вкладов сегодня",
                "value": f"{today_count}",
                "icon": I_HISTORY,
                "color": SILVER,
            },
            {
                "label": "Сумма за сегодня",
                "value": f"{_fmt(today_sum)} DC",
                "icon": I_COINS,
                "color": GREEN,
            },

        ],
    )

    _draw_stack_panel(img, d, (right_x1, body_y, right_x2, body_y + body_h), radius=22)
    rx1 = right_x1 + 30
    rx2 = right_x2 - 30

    _draw_right_head(d, rx1, body_y + 22, rx2,
                     "Последние вклады",
                     "обновляется в реальном времени")

    list_y = body_y + 118
    list_bottom = body_y + body_h - 22
    gap_row = 10

    rows = 5
    row_h = (list_bottom - list_y - gap_row * (rows - 1)) // rows
    row_h = max(row_h, 68)

    if not feed:
        box = (rx1, list_y, rx2, list_bottom)
        _draw_dashed_rect(d, box, 16, (58, 58, 64), dash=12, gap=8, width=2)

        icon_cx = (rx1 + rx2) // 2
        icon_cy = (list_y + list_bottom) // 2 - 40
        _alpha_fill(img, (icon_cx - 50, icon_cy - 50, icon_cx + 50, icon_cy + 50),
                    SILVER, alpha=25, radius=22)
        _draw_icon(d, icon_cx, icon_cy, I_HISTORY, 44, SILVER)
        d.text((icon_cx, list_y + (list_bottom - list_y) // 2 + 50),
               "Пока нет вкладов", font=_font(26), fill=TEXT, anchor="mm")
        d.text((icon_cx, list_y + (list_bottom - list_y) // 2 + 88),
               "Как только кто-то внесёт DC в копилку — появится здесь.",
               font=_font(15), fill=MUTED, anchor="mm")
    else:
        for i, item in enumerate(feed[:rows]):
            cy = list_y + i * (row_h + gap_row)
            _draw_feed_row(img, d, rx1, cy, rx2 - rx1, row_h, item)

    _draw_footer(d, f"Показаны последние {min(len(feed), rows)} вкладов", "стр. 2 / 6")

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


# ============================================================
# SCREEN 3: ОБЩИЙ ПУЛ (ФИКС)
# ============================================================
def _draw_vs_swords(d, cx, cy, color=(160,165,175,220)):
    # crossed swords (simple)
    d.line((cx-26, cy+22, cx+22, cy-22), fill=color, width=4)
    d.line((cx+26, cy+22, cx-22, cy-22), fill=color, width=4)
    d.line((cx-18, cy+10, cx-6, cy+18), fill=(120,124,132,220), width=4)
    d.line((cx+18, cy+10, cx+6, cy+18), fill=(120,124,132,220), width=4)
    d.rectangle([cx-24, cy+16, cx-14, cy+26], outline=color, width=2)
    d.rectangle([cx+14, cy+16, cx+24, cy+26], outline=color, width=2)
    d.polygon([(cx+20, cy-28), (cx+30, cy-24), (cx+24, cy-14)], fill=(120,126,140,220))
    d.polygon([(cx-20, cy-28), (cx-30, cy-24), (cx-24, cy-14)], fill=(120,126,140,220))


def _draw_clan_avatar_placeholder(d, img, box, name, accent, side="left"):
    x1,y1,x2,y2 = box
    _gradient_box(img, (x1, y1, x2, y2), accent, accent, alpha=20, radius=18)
    d.rounded_rectangle((x1, y1, x2, y2), radius=18, outline=_lighten(accent, 0.25) + (170,), width=2)
    cx = (x1+x2)//2
    head_r = 18
    head_cy = y1 + 46
    body_color = (42,45,54)
    stroke = _lighten(accent, 0.25)
    d.ellipse([cx-head_r, head_cy-head_r, cx+head_r, head_cy+head_r], fill=body_color, outline=stroke, width=2)
    d.rounded_rectangle([cx-34, head_cy+16, cx+34, head_cy+78], radius=10, fill=body_color, outline=stroke, width=2)
    d.rounded_rectangle([cx-28, head_cy+74, cx-6, head_cy+122], radius=8, fill=(34,36,44), outline=stroke, width=2)
    d.rounded_rectangle([cx+6, head_cy+74, cx+28, head_cy+122], radius=8, fill=(34,36,44), outline=stroke, width=2)
    if side == "left":
        d.line((cx+30, head_cy+36, cx+78, head_cy-10), fill=_lighten(accent,0.35), width=4)
        d.line((cx+66, head_cy-18, cx+84, head_cy-12), fill=_lighten(accent,0.35), width=3)
        d.line((cx+68, head_cy-14, cx+60, head_cy+2), fill=_lighten(accent,0.35), width=2)
        d.line((cx-30, head_cy+40, cx-58, head_cy+70), fill=_lighten(accent,0.15), width=3)
        ex = cx-4
    else:
        d.line((cx-30, head_cy+36, cx-78, head_cy-10), fill=_lighten(accent,0.35), width=4)
        d.line((cx-66, head_cy-18, cx-84, head_cy-12), fill=_lighten(accent,0.35), width=3)
        d.line((cx-68, head_cy-14, cx-60, head_cy+2), fill=_lighten(accent,0.35), width=2)
        d.line((cx+30, head_cy+40, cx+58, head_cy+70), fill=_lighten(accent,0.15), width=3)
        ex = cx+4
    d.ellipse([ex-2, head_cy-4, ex+2, head_cy], fill=_lighten(accent,0.5))
    initial = (name or "?")[:1].upper()
    d.text((x1+14, y2-34), initial, font=_font(20), fill=_lighten(accent,0.35))


def render_clan_total_pool(user_id, balance, total_bank, clans_data, total_members, top_clan):
    # League 2.0 VS render (2 clans)
    try:
        from clan.core import get_current_cycle, get_season_title, _is_clutch_day, get_clan_score, get_clan_bonus_points
    except Exception:
        get_current_cycle = lambda: None
        get_season_title = lambda n: f"Сезон {n}"
        _is_clutch_day = lambda c=None: False
        get_clan_score = None
        get_clan_bonus_points = None

    cycle = get_current_cycle()
    season_num = cycle["number"] if cycle else 1
    season_title = get_season_title(season_num)
    clutch = False
    try:
        clutch = bool(_is_clutch_day(cycle))
    except Exception:
        clutch = False

    normalized = []
    for c in (clans_data or []):
        clan = c.get("clan", c)
        bank = int(c.get("bank", 0) or 0)
        members = int(c.get("members", c.get("members_count", 0)) or 0)
        score = bank
        bonus = 0
        if cycle and get_clan_score:
            try:
                score = int(get_clan_score(clan["id"], cycle["id"]))
                bonus = int(get_clan_bonus_points(clan["id"], cycle["id"])) if get_clan_bonus_points else max(0, score-bank)
            except Exception:
                score = bank
                bonus = 0
        normalized.append({"clan": clan, "bank": score, "bonus": bonus, "members": members})
    while len(normalized) < 2:
        normalized.append({"clan": {"name": "—", "emoji": "◇", "color": 0x888888}, "bank": 0, "bonus": 0, "members": 0})
    left, right = normalized[0], normalized[1]
    total_score = max(1, left["bank"] + right["bank"])
    left_pct = left["bank"] / total_score * 100
    right_pct = 100 - left_pct
    gap = abs(left["bank"] - right["bank"])
    leader = left if left["bank"] >= right["bank"] else right
    leader_name = str(leader["clan"].get("name", "—"))

    img, d = _base_canvas(user_id, "клан / общий пул")
    body_y = 140
    body_h = CANVAS_H - M - PAD_Y - body_y - 26
    left_w = 430
    gap_x = 28
    left_x1 = PAD_X
    left_x2 = left_x1 + left_w
    right_x1 = left_x2 + gap_x
    right_x2 = CANVAS_W - M - PAD_X

    # Левая панель (сводка сезона)
    _draw_stack_panel(img, d, (left_x1, body_y, left_x2, body_y + body_h), radius=22)
    lx1, ly1, lx2, ly2 = left_x1, body_y, left_x2, body_y + body_h
    pad = 28

    d.text((lx1 + pad, ly1 + pad), "СЕЗОН", font=_font(14), fill=MUTED)
    d.text((lx1 + pad, ly1 + pad + 24), season_title, font=_font(28), fill=SILVER_HI)

    status_y = ly1 + 102
    status_h = 126
    st_color = GOLD if clutch else GREEN
    _gradient_box(img, (lx1 + pad, status_y, lx2 - pad, status_y + status_h), st_color, st_color, alpha=24, radius=18)
    d.rounded_rectangle((lx1 + pad, status_y, lx2 - pad, status_y + status_h), radius=18, outline=_lighten(st_color,0.2) + (180,), width=2)
    d.rounded_rectangle((lx1 + pad + 4, status_y + 14, lx1 + pad + 8, status_y + status_h - 14), radius=2, fill=st_color + (255,))
    _draw_icon(d, lx1 + pad + 34, status_y + 34, I_TROPHY, 20, st_color)
    d.text((lx1 + pad + 58, status_y + 22), "СТАТУС СЕЗОНА", font=_font(13), fill=MUTED)
    d.text((lx1 + pad + 58, status_y + 46), ("КЛАТЧ-ДЕНЬ x1.5" if clutch else "СЕЗОН АКТИВЕН"), font=_font(28), fill=SILVER_HI)
    d.text((lx1 + pad + 24, status_y + 92), f"Лидер: {leader_name} · разрыв {_fmt(gap)}", font=_font(16), fill=SILVER)

    blocks = [
        {"label": "Общий счёт", "value": f"{_fmt(left['bank'] + right['bank'])} DC", "icon": I_COINS, "color": GOLD},
        {"label": "Участников", "value": f"{total_members}", "icon": I_USERS, "color": BLUE},
        {"label": "Награды", "value": "65/35 + топ-3", "icon": I_GIFT, "color": GREEN},
    ]
    bb_h = 92
    bb_gap = 12
    bottom_y = ly2 - pad - bb_h
    for i, blk in enumerate(reversed(blocks)):
        by1 = bottom_y - i * (bb_h + bb_gap)
        by2 = by1 + bb_h
        bx1 = lx1 + pad
        bx2 = lx2 - pad
        base_color = blk.get("color", SILVER)
        text_color = _lighten(base_color, 0.45)
        border_color2 = _lighten(base_color, 0.25)
        _gradient_box(img, (bx1, by1, bx2, by2), base_color, base_color, alpha=30, radius=15)
        d.rounded_rectangle((bx1, by1, bx2, by2), radius=15, outline=border_color2 + (255,), width=3)
        d.rounded_rectangle((bx1 + 4, by1 + 12, bx1 + 8, by2 - 12), radius=2, fill=base_color + (255,))
        icon_size = 50
        ib2_x = bx1 + 20
        ib2_y = by1 + (bb_h - icon_size) // 2
        _alpha_fill(img, (ib2_x, ib2_y, ib2_x + icon_size, ib2_y + icon_size), base_color, alpha=70, radius=13)
        d.rounded_rectangle((ib2_x, ib2_y, ib2_x + icon_size, ib2_y + icon_size), radius=13, outline=border_color2 + (200,), width=2)
        _draw_icon(d, ib2_x + icon_size // 2, ib2_y + icon_size // 2 + 1, blk.get("icon", I_INFO), 24, base_color)
        d.text((ib2_x + icon_size + 18, by1 + 18), blk["label"], font=_font(14), fill=MUTED)
        d.text((ib2_x + icon_size + 18, by1 + 44), str(blk["value"]), font=_font(24), fill=text_color)

    # Правая панель: VS
    _draw_stack_panel(img, d, (right_x1, body_y, right_x2, body_y + body_h), radius=22)
    rx1 = right_x1 + 30
    rx2 = right_x2 - 30
    _draw_right_head(d, rx1, body_y + 22, rx2, "Клановая битва 1v1", f"{left['clan'].get('name','—')} vs {right['clan'].get('name','—')}")

    vs_y = body_y + 118
    vs_h = 320
    mid_w = 120
    card_w = (rx2 - rx1 - mid_w) // 2
    left_box = (rx1, vs_y, rx1 + card_w, vs_y + vs_h)
    right_box = (rx2 - card_w, vs_y, rx2, vs_y + vs_h)
    mid_x = rx1 + card_w + mid_w // 2

    def draw_side(side, box, align_right=False):
        x1,y1,x2,y2 = box
        clan = side["clan"]
        name = str(clan.get("name", "Клан"))
        color = _clan_color(clan) if isinstance(clan.get("color"), int) else (136,136,136)
        light = _lighten(color, 0.35)
        border = _lighten(color, 0.25)
        score = int(side["bank"])
        members = int(side["members"])
        bonus = int(side.get("bonus", 0))
        _gradient_box(img, (x1,y1,x2,y2), color, color, alpha=24, radius=20)
        d.rounded_rectangle((x1,y1,x2,y2), radius=20, outline=border + (180,), width=2)
        d.text((x1+20, y1+18), ("КЛАН B" if align_right else "КЛАН A"), font=_font(14), fill=MUTED)
        avatar = (x2-154, y1+48, x2-20, y1+214) if align_right else (x1+20, y1+48, x1+154, y1+214)
        _draw_clan_avatar_placeholder(d, img, avatar, name, color, side="right" if align_right else "left")
        text_x = x1+20 if align_right else x1+176
        name_font = _font(34)
        while _tw(d, name, name_font) > (card_w - 196) and name_font.size > 20:
            name_font = _font(name_font.size - 2)
        d.text((text_x, y1+72), name, font=name_font, fill=light)
        d.text((text_x, y1+118), ("Лидер сезона" if side is leader else "В борьбе"), font=_font(18), fill=SILVER)
        score_text = f"{_fmt(score)} DC"
        d.text((x1+20, y1+236), score_text, font=_font(40), fill=SILVER_HI)
        d.text((x1+20, y1+286), f"Участников: {members} · Бонусы: +{_fmt(bonus)}", font=_font(16), fill=MUTED)

    draw_side(left, left_box, align_right=False)
    draw_side(right, right_box, align_right=True)

    # VS center
    _draw_vs_swords(d, mid_x, vs_y + 150)
    d.text((mid_x - _tw(d, "VS", _font(28))//2, vs_y + 190), "VS", font=_font(28), fill=SILVER)
    gap_txt = f"разрыв {_fmt(gap)}"
    d.text((mid_x - _tw(d, gap_txt, _font(16))//2, vs_y + 226), gap_txt, font=_font(16), fill=MUTED)

    # Progress bar
    bar_y = vs_y + vs_h + 28
    bar_h = 22
    d.rounded_rectangle((rx1, bar_y, rx2, bar_y+bar_h), radius=11, fill=(28,28,34))
    d.rounded_rectangle((rx1, bar_y, rx2, bar_y+bar_h), radius=11, outline=STACK_BRD, width=2)
    split = rx1 + int((rx2-rx1) * (left_pct/100))
    lc = _clan_color(left["clan"]) if isinstance(left["clan"].get("color"), int) else BLUE
    rc = _clan_color(right["clan"]) if isinstance(right["clan"].get("color"), int) else GOLD
    if split > rx1+4:
        d.rounded_rectangle((rx1, bar_y, split, bar_y+bar_h), radius=11, fill=lc)
    if split < rx2-4:
        d.rounded_rectangle((split, bar_y, rx2, bar_y+bar_h), radius=11, fill=rc)
    ltxt = f"{left['clan'].get('name','—')} {left_pct:.1f}%"
    rtxt = f"{right_pct:.1f}% {right['clan'].get('name','—')}"
    d.text((rx1, bar_y-26), ltxt, font=_font(16), fill=_lighten(lc,0.35))
    d.text((rx2-_tw(d, rtxt, _font(16)), bar_y-26), rtxt, font=_font(16), fill=_lighten(rc,0.35))

    # Bottom reward info
    info_y = bar_y + 46
    info_h = body_y + body_h - info_y - 10
    _gradient_box(img, (rx1, info_y, rx2, info_y+info_h), BLUE, BLUE, alpha=18, radius=16)
    d.rounded_rectangle((rx1, info_y, rx2, info_y+info_h), radius=16, outline=_lighten(BLUE,0.2)+(150,), width=2)
    d.text((rx1+20, info_y+16), "НАГРАДЫ ЛИГИ 2.0", font=_font(14), fill=MUTED)
    d.text((rx1+20, info_y+42), "Победитель: 65% банка + роль сезона всему клану. Проигравший: 35%.", font=_font(18), fill=SILVER_HI)
    d.text((rx1+20, info_y+72), "Внутри клана: 85% по вкладу + 15% топ-3 (50/30/20), буст лидера +10%. Бонусы: клатч x1.5, цель дня +100, серия +10%.", font=_font(16), fill=TEXT_SOFT)

    _draw_footer(d, "Счёт = банк DC + бонусные очки сезона", "стр. 1 / 6")
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


def render_clan_bank(
    user_id: int, balance: int,
    clan: dict,
    bank: int,
    members: int,
    my_contrib: int,
    my_rank: Optional[int],
    to_top3: int,
    top3: List[Dict],
) -> io.BytesIO:
    img, d = _base_canvas(user_id, "клан / банк")

    body_y = 140
    body_h = CANVAS_H - M - PAD_Y - body_y - 26

    left_w = 430
    gap = 28
    left_x1 = PAD_X
    left_x2 = left_x1 + left_w
    right_x1 = left_x2 + gap
    right_x2 = CANVAS_W - M - PAD_X

    dark = _clan_color(clan)
    light = _clan_light(clan)
    border = _lighten(dark, 0.3)

    # Левая панель: без "Твой баланс"
    _draw_stack_panel(img, d, (left_x1, body_y, left_x2, body_y + body_h), radius=22)
    lx1, ly1, lx2, ly2 = left_x1, body_y, left_x2, body_y + body_h
    pad = 28

    d.text((lx1 + pad, ly1 + pad), "ТВОЙ КЛАН", font=_font(14), fill=MUTED)
    clan_name = str(clan.get("name", "-")).upper()
    name_font = _font(30)
    while _tw(d, clan_name, name_font) > (lx2 - lx1 - pad * 2) and name_font.size > 20:
        name_font = _font(name_font.size - 2)
    d.text((lx1 + pad, ly1 + pad + 24), clan_name, font=name_font, fill=light)

    status_y = ly1 + 102
    status_h = 126
    _gradient_box(img, (lx1 + pad, status_y, lx2 - pad, status_y + status_h), dark, dark, alpha=28, radius=18)
    d.rounded_rectangle((lx1 + pad, status_y, lx2 - pad, status_y + status_h), radius=18, outline=border + (190,), width=2)
    d.rounded_rectangle((lx1 + pad + 4, status_y + 14, lx1 + pad + 8, status_y + status_h - 14), radius=2, fill=dark + (255,))
    _draw_icon(d, lx1 + pad + 34, status_y + 34, I_TROPHY, 20, light)
    d.text((lx1 + pad + 58, status_y + 22), "ТВОЁ МЕСТО В КЛАНЕ", font=_font(13), fill=MUTED)
    rank_text = f"#{my_rank}" if my_rank else "—"
    d.text((lx1 + pad + 58, status_y + 46), rank_text, font=_font(34), fill=SILVER_HI)
    d.text((lx1 + pad + 24, status_y + 92), f"Твой вклад: {_fmt(my_contrib)} DC", font=_font(16), fill=SILVER)

    blocks = [
        {"label": "Мой вклад", "value": f"{_fmt(my_contrib)} DC", "icon": I_HAND, "color": GREEN},
        {"label": "До топ-3", "value": (f"+{_fmt(to_top3)} DC" if to_top3 else "Уже в топ-3"), "icon": I_CHART, "color": BLUE if to_top3 else GOLD},
        {"label": "Участников", "value": f"{members}", "icon": I_USERS, "color": SILVER},
    ]
    bb_h = 92
    bb_gap = 12
    bottom_y = ly2 - pad - bb_h
    for i, blk in enumerate(reversed(blocks)):
        by1 = bottom_y - i * (bb_h + bb_gap)
        by2 = by1 + bb_h
        bx1 = lx1 + pad
        bx2 = lx2 - pad
        base_color = blk.get("color", SILVER)
        text_color = _lighten(base_color, 0.45)
        border_color2 = _lighten(base_color, 0.25)
        _gradient_box(img, (bx1, by1, bx2, by2), base_color, base_color, alpha=30, radius=15)
        d.rounded_rectangle((bx1, by1, bx2, by2), radius=15, outline=border_color2 + (255,), width=3)
        d.rounded_rectangle((bx1 + 4, by1 + 12, bx1 + 8, by2 - 12), radius=2, fill=base_color + (255,))
        icon_size = 50
        ib2_x = bx1 + 20
        ib2_y = by1 + (bb_h - icon_size) // 2
        _alpha_fill(img, (ib2_x, ib2_y, ib2_x + icon_size, ib2_y + icon_size), base_color, alpha=70, radius=13)
        d.rounded_rectangle((ib2_x, ib2_y, ib2_x + icon_size, ib2_y + icon_size), radius=13, outline=border_color2 + (200,), width=2)
        _draw_icon(d, ib2_x + icon_size // 2, ib2_y + icon_size // 2 + 1, blk.get("icon", I_INFO), 24, base_color)
        d.text((ib2_x + icon_size + 18, by1 + 18), blk["label"], font=_font(14), fill=MUTED)
        d.text((ib2_x + icon_size + 18, by1 + 44), str(blk["value"]), font=_font(24), fill=text_color)

    # Правая панель
    _draw_stack_panel(img, d, (right_x1, body_y, right_x2, body_y + body_h), radius=22)
    rx1 = right_x1 + 30
    rx2 = right_x2 - 30

    _draw_right_head(d, rx1, body_y + 22, rx2,
                     "Банк клана",
                     "Твой вклад и текущий сезон")

    hero_y = body_y + 112
    hero_h = 196
    _gradient_box(img, (rx1, hero_y, rx2, hero_y + hero_h), dark, dark, alpha=24, radius=20)
    d.rounded_rectangle((rx1, hero_y, rx2, hero_y + hero_h), radius=20, outline=border + (170,), width=2)

    icon_size = 104
    ib_x = rx1 + 24
    ib_y = hero_y + (hero_h - icon_size) // 2
    _gradient_box(img, (ib_x, ib_y, ib_x + icon_size, ib_y + icon_size), dark, dark, alpha=80, radius=22)
    d.rounded_rectangle((ib_x, ib_y, ib_x + icon_size, ib_y + icon_size), radius=22, outline=light + (210,), width=2)
    _draw_icon(d, ib_x + icon_size // 2, ib_y + icon_size // 2 + 1, _clan_icon(clan), 48, light)

    tx = ib_x + icon_size + 24
    d.text((tx, hero_y + 24), clan_name, font=_font(34), fill=light)

    desc = clan.get("description", "") or ""
    if desc:
        desc_font = _font(14)
        d.text((tx, hero_y + 72), _ellipsis(d, desc, desc_font, rx2 - 28 - tx), font=desc_font, fill=MUTED)

    bank_str = _fmt(bank)
    bank_font = _font(54)
    while _tw(d, bank_str + " DC", bank_font) > (rx2 - 28 - tx) and bank_font.size > 30:
        bank_font = _font(bank_font.size - 2)
    d.text((tx, hero_y + 104), bank_str, font=bank_font, fill=SILVER_HI)
    bw = _tw(d, bank_str, bank_font)
    d.text((tx + bw + 10, hero_y + 104 + bank_font.size - 30), "DC", font=_font(24), fill=SILVER)

    stats_y = hero_y + hero_h + 24
    stats_h = 92
    cols = 3
    col_gap = 14
    col_w = (rx2 - rx1 - col_gap * (cols - 1)) // cols
    stats = [
        ("Участников",    f"{members}",                            I_USERS, SILVER),
        ("Средний вклад", f"{_fmt(bank // max(members, 1))} DC",   I_CHART, GREEN),
        ("Итоги сезона",  "28.10 в 20:00",                         I_CLOCK, BLUE),
    ]
    for i, (lbl, val, icon, color) in enumerate(stats):
        cx1 = rx1 + i * (col_w + col_gap)
        cx2 = cx1 + col_w
        _gradient_box(img, (cx1, stats_y, cx2, stats_y + stats_h), color, color, alpha=14, radius=14)
        d.rounded_rectangle((cx1, stats_y, cx2, stats_y + stats_h), radius=14, outline=color + (150,), width=2)
        icon_size2 = 40
        ibx = cx1 + 16
        iby = stats_y + (stats_h - icon_size2) // 2
        _alpha_fill(img, (ibx, iby, ibx + icon_size2, iby + icon_size2), color, alpha=60, radius=11)
        d.rounded_rectangle((ibx, iby, ibx + icon_size2, iby + icon_size2), radius=11, outline=color + (180,), width=2)
        _draw_icon(d, ibx + icon_size2 // 2, iby + icon_size2 // 2 + 1, icon, 18, color)
        tx2 = ibx + icon_size2 + 14
        d.text((tx2, stats_y + 16), lbl, font=_font(12), fill=MUTED)
        d.text((tx2, stats_y + 42), _ellipsis(d, val, _font(22), cx2 - 14 - tx2), font=_font(22), fill=color)

    top_y = stats_y + stats_h + 26
    top_bottom = body_y + body_h - 22
    _gradient_box(img, (rx1, top_y, rx2, top_bottom), SILVER, SILVER, alpha=8, radius=16)
    d.rounded_rectangle((rx1, top_y, rx2, top_bottom), radius=16, outline=SILVER_DIM + (120,), width=2)

    d.text((rx1 + 24, top_y + 18), "ТОП-3 ВКЛАДА В КЛАН", font=_font(15), fill=SILVER)
    d.text((rx2 - 24, top_y + 20), "по сумме DC", font=_font(13), fill=MUTED, anchor="ra")

    medals = [(GOLD, GOLD_BG), (SILVER, SILVER_BG), (BRONZE, (40, 28, 20))]
    row_y = top_y + 58
    row_h = 54
    row_gap = 10

    if not top3:
        d.text((rx1 + (rx2 - rx1) // 2, top_y + (top_bottom - top_y) // 2 + 10),
               "Пока нет вкладов в этом сезоне",
               font=_font(18), fill=DIM, anchor="mm")
    else:
        for i, t in enumerate(top3[:3]):
            cy = row_y + i * (row_h + row_gap)
            if cy + row_h > top_bottom - 14:
                break
            medal_color, medal_bg = medals[i]
            is_me = (t.get("user_id") == user_id)

            if is_me:
                _gradient_box(img, (rx1 + 18, cy, rx2 - 18, cy + row_h), SILVER, SILVER, alpha=24, radius=12)
                d.rounded_rectangle((rx1 + 18, cy, rx2 - 18, cy + row_h), radius=12, outline=SILVER + (200,), width=2)
            else:
                _gradient_box(img, (rx1 + 18, cy, rx2 - 18, cy + row_h), medal_color, medal_color, alpha=12, radius=12)
                d.rounded_rectangle((rx1 + 18, cy, rx2 - 18, cy + row_h), radius=12, outline=medal_color + (120,), width=2)

            badge_size = 38
            bx = rx1 + 30
            by = cy + (row_h - badge_size) // 2
            _alpha_fill(img, (bx, by, bx + badge_size, by + badge_size), medal_color, alpha=70, radius=11)
            d.rounded_rectangle((bx, by, bx + badge_size, by + badge_size), radius=11, outline=medal_color + (200,), width=2)
            _draw_icon(d, bx + badge_size // 2, by + badge_size // 2 + 1, I_MEDAL, 18, medal_color)

            tx2 = bx + badge_size + 16
            name_str = f"@{t.get('user_name', t.get('user_id', '-'))}"
            name_shown = _ellipsis(d, name_str, _font(19), (rx2 - 30) - tx2 - 170)
            d.text((tx2, cy + row_h // 2 - 12), name_shown, font=_font(19), fill=SILVER_HI if is_me else TEXT)

            amt_str = f"{_fmt(t.get('total', 0))} DC"
            aw = _tw(d, amt_str, _font(22))
            d.text((rx2 - 30 - aw, cy + row_h // 2 - 14), amt_str, font=_font(22), fill=medal_color)

    _draw_footer(d, "Банк клана обновляется в реальном времени", "Шаг 4 / 5")

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


def _draw_top_row(img, d, x, y, w, h, rank: int, name: str, amount: int,
                  is_me: bool = False):
    if rank == 1:
        medal_color = GOLD
        medal_bg = GOLD_BG
    elif rank == 2:
        medal_color = SILVER
        medal_bg = SILVER_BG
    elif rank == 3:
        medal_color = BRONZE
        medal_bg = (40, 28, 20)
    else:
        medal_color = DIM
        medal_bg = (28, 28, 34)

    if is_me:
        d.rounded_rectangle((x - 3, y - 3, x + w + 3, y + h + 3),
                            radius=17, fill=(8, 8, 10) + (255,))
        _gradient_box(img, (x, y, x + w, y + h), SILVER, SILVER, alpha=28, radius=14)
        d.rounded_rectangle((x, y, x + w, y + h),
                            radius=14, outline=SILVER_HI + (255,), width=3)
    else:
        _gradient_box(img, (x, y, x + w, y + h), medal_color, medal_color,
                      alpha=12, radius=14)
        d.rounded_rectangle((x, y, x + w, y + h),
                            radius=14, outline=medal_color + (140,), width=2)

    badge_size = 52
    bx = x + 18
    by = y + (h - badge_size) // 2

    _alpha_fill(img, (bx, by, bx + badge_size, by + badge_size),
                medal_color, alpha=70, radius=14)
    d.rounded_rectangle((bx, by, bx + badge_size, by + badge_size),
                        radius=14, outline=medal_color + (220,), width=2)

    if rank <= 3:
        _draw_icon(d, bx + badge_size // 2, by + badge_size // 2 + 1,
                   I_MEDAL, 26, medal_color)
    else:
        num_str = str(rank)
        num_font = _font(22)
        nw = _tw(d, num_str, num_font)
        d.text((bx + badge_size // 2 - nw // 2,
                by + badge_size // 2 - num_font.size // 2 - 2),
               num_str, font=num_font, fill=medal_color)

    tx = bx + badge_size + 18
    name_str = f"@{name}"
    name_font = _font(24)
    max_name_w = (x + w - 30) - tx - 200
    name_shown = _ellipsis(d, name_str, name_font, max_name_w)
    d.text((tx, y + h // 2 - 18), name_shown, font=name_font,
           fill=SILVER_HI if is_me else TEXT)

    # 'Ты' badge removed by request

    amt_str = f"{_fmt(amount)} DC"
    amt_font = _font(26)
    aw = _tw(d, amt_str, amt_font)
    d.text((x + w - 22 - aw, y + h // 2 - 18), amt_str,
           font=amt_font, fill=medal_color if rank <= 3 else SILVER_HI)


def render_clan_top(
    user_id: int, balance: int,
    clan: dict,
    top_list: List[Dict],
    my_rank: Optional[int],
    my_contrib: int,
    to_first: int,
) -> io.BytesIO:
    img, d = _base_canvas(user_id, "клан / топ")

    body_y = 140
    body_h = CANVAS_H - M - PAD_Y - body_y - 26

    left_w = 430
    gap = 28
    left_x1 = PAD_X
    left_x2 = left_x1 + left_w
    right_x1 = left_x2 + gap
    right_x2 = CANVAS_W - M - PAD_X

    dark = _clan_color(clan)
    light = _clan_light(clan)
    border = _lighten(dark, 0.3)

    leader_total = int(top_list[0].get("total", 0) or 0) if top_list else 0
    top3_total = sum(int(t.get("total", 0) or 0) for t in top_list[:3])
    my_share = int(round((my_contrib / leader_total) * 100)) if leader_total > 0 and my_contrib > 0 else 0

    # Левая панель: без баланса
    _draw_stack_panel(img, d, (left_x1, body_y, left_x2, body_y + body_h), radius=22)
    lx1, ly1, lx2, ly2 = left_x1, body_y, left_x2, body_y + body_h
    pad = 28

    d.text((lx1 + pad, ly1 + pad), "РЕЙТИНГ КЛАНА", font=_font(14), fill=MUTED)
    clan_name = str(clan.get("name", "-")).upper()
    name_font = _font(30)
    while _tw(d, clan_name, name_font) > (lx2 - lx1 - pad * 2) and name_font.size > 20:
        name_font = _font(name_font.size - 2)
    d.text((lx1 + pad, ly1 + pad + 24), clan_name, font=name_font, fill=light)

    # Позиция игрока
    pos_y = ly1 + 102
    pos_h = 126
    _gradient_box(img, (lx1 + pad, pos_y, lx2 - pad, pos_y + pos_h), dark, dark, alpha=28, radius=18)
    d.rounded_rectangle((lx1 + pad, pos_y, lx2 - pad, pos_y + pos_h), radius=18, outline=border + (190,), width=2)
    d.rounded_rectangle((lx1 + pad + 4, pos_y + 14, lx1 + pad + 8, pos_y + pos_h - 14), radius=2, fill=dark + (255,))
    _draw_icon(d, lx1 + pad + 34, pos_y + 34, I_TROPHY, 20, light)
    d.text((lx1 + pad + 58, pos_y + 22), "ТВОЯ ПОЗИЦИЯ", font=_font(13), fill=MUTED)
    rank_text = f"#{my_rank}" if my_rank else "—"
    d.text((lx1 + pad + 58, pos_y + 46), rank_text, font=_font(34), fill=SILVER_HI)
    sub = f"До лидера: +{_fmt(to_first)} DC" if to_first else "Ты лидер рейтинга"
    d.text((lx1 + pad + 24, pos_y + 92), sub, font=_font(16), fill=SILVER)

    blocks = [
        {"label": "Мой вклад", "value": f"{_fmt(my_contrib)} DC", "icon": I_HAND, "color": GREEN},
        {"label": "От лидера", "value": (f"{my_share}%" if leader_total > 0 else "—"), "icon": I_CHART, "color": BLUE},
        {"label": "Участников в топе", "value": f"{len(top_list)}", "icon": I_USERS, "color": SILVER},
    ]
    bb_h = 92
    bb_gap = 12
    bottom_y = ly2 - pad - bb_h
    for i, blk in enumerate(reversed(blocks)):
        by1 = bottom_y - i * (bb_h + bb_gap)
        by2 = by1 + bb_h
        bx1 = lx1 + pad
        bx2 = lx2 - pad
        base_color = blk.get("color", SILVER)
        text_color = _lighten(base_color, 0.45)
        border_color2 = _lighten(base_color, 0.25)
        _gradient_box(img, (bx1, by1, bx2, by2), base_color, base_color, alpha=30, radius=15)
        d.rounded_rectangle((bx1, by1, bx2, by2), radius=15, outline=border_color2 + (255,), width=3)
        d.rounded_rectangle((bx1 + 4, by1 + 12, bx1 + 8, by2 - 12), radius=2, fill=base_color + (255,))
        icon_size = 50
        ib2_x = bx1 + 20
        ib2_y = by1 + (bb_h - icon_size) // 2
        _alpha_fill(img, (ib2_x, ib2_y, ib2_x + icon_size, ib2_y + icon_size), base_color, alpha=70, radius=13)
        d.rounded_rectangle((ib2_x, ib2_y, ib2_x + icon_size, ib2_y + icon_size), radius=13, outline=border_color2 + (200,), width=2)
        _draw_icon(d, ib2_x + icon_size // 2, ib2_y + icon_size // 2 + 1, blk.get("icon", I_INFO), 24, base_color)
        d.text((ib2_x + icon_size + 18, by1 + 18), blk["label"], font=_font(14), fill=MUTED)
        d.text((ib2_x + icon_size + 18, by1 + 44), str(blk["value"]), font=_font(24), fill=text_color)

    # Правая панель
    _draw_stack_panel(img, d, (right_x1, body_y, right_x2, body_y + body_h), radius=22)
    rx1 = right_x1 + 30
    rx2 = right_x2 - 30

    _draw_right_head(d, rx1, body_y + 22, rx2,
                     f"Топ участников",
                     f"{clan.get('name', '-')} — рейтинг по вкладу")

    # Сводка сверху (новое)
    summary_y = body_y + 112
    summary_h = 84
    cols = 3
    col_gap = 14
    col_w = (rx2 - rx1 - col_gap * (cols - 1)) // cols
    summary = [
        ("Лидер", (f"{_fmt(leader_total)} DC" if leader_total else "—"), I_CROWN, GOLD),
        ("Сумма топ-3", (f"{_fmt(top3_total)} DC" if top3_total else "—"), I_FIRE, SILVER),
        ("Твоя доля от лидера", (f"{my_share}%" if leader_total > 0 else "—"), I_CHART, GREEN),
    ]
    for i, (lbl, val, icon, color) in enumerate(summary):
        cx1 = rx1 + i * (col_w + col_gap)
        cx2 = cx1 + col_w
        _gradient_box(img, (cx1, summary_y, cx2, summary_y + summary_h), color, color, alpha=14, radius=14)
        d.rounded_rectangle((cx1, summary_y, cx2, summary_y + summary_h), radius=14, outline=color + (150,), width=2)
        icon_size2 = 38
        ibx = cx1 + 14
        iby = summary_y + (summary_h - icon_size2) // 2
        _alpha_fill(img, (ibx, iby, ibx + icon_size2, iby + icon_size2), color, alpha=60, radius=10)
        d.rounded_rectangle((ibx, iby, ibx + icon_size2, iby + icon_size2), radius=10, outline=color + (180,), width=2)
        _draw_icon(d, ibx + icon_size2 // 2, iby + icon_size2 // 2 + 1, icon, 17, color)
        tx2 = ibx + icon_size2 + 12
        d.text((tx2, summary_y + 14), lbl, font=_font(12), fill=MUTED)
        d.text((tx2, summary_y + 38), _ellipsis(d, val, _font(22), cx2 - 14 - tx2), font=_font(22), fill=color)

    list_y = summary_y + summary_h + 22
    list_bottom = body_y + body_h - 22
    gap_row = 10

    rows = 7
    row_h = (list_bottom - list_y - gap_row * (rows - 1)) // rows
    row_h = max(row_h, 58)

    if not top_list:
        box = (rx1, list_y, rx2, list_bottom)
        _draw_dashed_rect(d, box, 16, (58, 58, 64), dash=12, gap=8, width=2)
        icon_cx = (rx1 + rx2) // 2
        icon_cy = (list_y + list_bottom) // 2 - 30
        _alpha_fill(img, (icon_cx - 44, icon_cy - 44, icon_cx + 44, icon_cy + 44), SILVER, alpha=25, radius=20)
        _draw_icon(d, icon_cx, icon_cy, I_TROPHY, 38, SILVER)
        d.text((icon_cx, list_y + (list_bottom - list_y) // 2 + 40), "Пока нет вкладов", font=_font(24), fill=TEXT, anchor="mm")
        d.text((icon_cx, list_y + (list_bottom - list_y) // 2 + 72), "Стань первым — и займёшь первое место.", font=_font(15), fill=MUTED, anchor="mm")
    else:
        for i, t in enumerate(top_list[:rows]):
            cy = list_y + i * (row_h + gap_row)
            is_me = (t.get("user_id") == user_id)
            _draw_top_row(
                img, d, rx1, cy, rx2 - rx1, row_h,
                rank=i + 1,
                name=t.get("user_name", t.get("user_id", "-")),
                amount=t.get("total", 0),
                is_me=is_me,
            )

    _draw_footer(d, "Рейтинг обновляется после каждого вклада", "Шаг 5 / 5")

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


# ============================================================
# SCREEN 6: КАК ЭТО РАБОТАЕТ
# ============================================================
def render_clan_howto(
    user_id: int, balance: int,
) -> io.BytesIO:
    img, d = _base_canvas(user_id, "О наградах лиги")

    body_y = 140
    body_h = CANVAS_H - M - PAD_Y - body_y - 26

    left_w = 460
    gap = 30
    left_x1 = PAD_X
    left_x2 = left_x1 + left_w
    right_x1 = left_x2 + gap
    right_x2 = CANVAS_W - M - PAD_X

    # Левая панель
    _draw_stack_panel(img, d, (left_x1, body_y, left_x2, body_y + body_h), radius=22)
    lx1, ly1, lx2, ly2 = left_x1, body_y, left_x2, body_y + body_h
    pad = 28

    icon_size = 84
    ib_x = lx1 + pad
    ib_y = ly1 + pad
    _gradient_box(img, (ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                  GOLD, BRONZE, alpha=42, radius=22)
    d.rounded_rectangle((ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                        radius=22, outline=GOLD + (200,), width=3)
    _draw_icon(d, ib_x + icon_size // 2, ib_y + icon_size // 2 + 1, I_GEM, 34, _lighten(GOLD, 0.35))

    lbl_x = ib_x + icon_size + 20
    d.text((lbl_x, ib_y + 8), "Клановая лига 2.0", font=_font(14), fill=MUTED)
    d.text((lbl_x, ib_y + 32), "Награды", font=_font(40), fill=TEXT)
    d.text((lbl_x, ib_y + 76), "2 клана · 1v1 · сезон", font=_font(18), fill=GOLD)

    sep_y = ib_y + icon_size + 34
    d.line((lx1 + pad, sep_y, lx2 - pad, sep_y), fill=STACK_HDR + (255,), width=2)

    intro = "В Лиге 2.0 соревнуются два клана: Кристализация и Аметистизация. Счёт сезона = вклад DC + бонусные очки. В конце сезона общий банк двух кланов делится между кланами."
    iy = sep_y + 18
    for line in _wrap(d, intro, _font(16), lx2 - lx1 - pad * 2, 4):
        d.text((lx1 + pad, iy), line, font=_font(16), fill=TEXT_SOFT)
        iy += 26

    info_blocks = [
        {"label": "Победитель", "value": "65% общего банка + роль сезона", "icon": I_TROPHY, "color": GOLD},
        {"label": "Проигравший", "value": "35% общего банка (утешение)", "icon": I_COINS, "color": BLUE},
        {"label": "Как начисляются очки", "value": "Вклад DC + бонусы сезона", "icon": I_GEM, "color": GREEN},
    ]
    bb_h = 86
    bb_gap = 10
    bottom_y = ly2 - pad - bb_h
    for i, blk in enumerate(reversed(info_blocks)):
        by1 = bottom_y - i * (bb_h + bb_gap)
        by2 = by1 + bb_h
        bx1 = lx1 + pad
        bx2 = lx2 - pad
        base_color = blk.get("color", SILVER)
        text_color = _lighten(base_color, 0.45)
        border_color = _lighten(base_color, 0.25)
        _gradient_box(img, (bx1, by1, bx2, by2), base_color, base_color, alpha=30, radius=15)
        d.rounded_rectangle((bx1, by1, bx2, by2), radius=15, outline=border_color + (210,), width=2)
        icon_size_b = 42
        ibx = bx1 + 18
        iby = by1 + (bb_h - icon_size_b) // 2
        _alpha_fill(img, (ibx, iby, ibx + icon_size_b, iby + icon_size_b), base_color, alpha=55, radius=12)
        d.rounded_rectangle((ibx, iby, ibx + icon_size_b, iby + icon_size_b), radius=12,
                            outline=base_color + (180,), width=2)
        _draw_icon(d, ibx + icon_size_b // 2, iby + icon_size_b // 2 + 1, blk["icon"], 20, text_color)
        d.text((bx1 + 76, by1 + 16), blk["label"], font=_font(14), fill=MUTED)
        d.text((bx1 + 76, by1 + 42), blk["value"], font=_font(20), fill=TEXT)

    # Правая панель
    _draw_stack_panel(img, d, (right_x1, body_y, right_x2, body_y + body_h), radius=22)
    rx1 = right_x1 + 30
    rx2 = right_x2 - 30

    _draw_right_head(d, rx1, body_y + 22, rx2,
                     "Как делятся награды",
                     "Актуальные правила Клановой лиги 2.0")

    cards = [
        {
            "icon": I_TROPHY,
            "title": "Победа клана (65/35)",
            "text": "Общий реальный банк двух кланов делится 65% победителю и 35% проигравшему. Весь клан-победитель получает роль победителя сезона.",
            "color": GOLD,
            "bg": GOLD_BG,
        },
        {
            "icon": I_COINS,
            "title": "Топ-3 внутри клана",
            "text": "85% доли клана делится пропорционально вкладу. 15% — бонус топ-3: 50/30/20. Лидер клана (топ-1) получает буст +10% к своей выплате.",
            "color": SILVER,
            "bg": SILVER_BG,
        },
        {
            "icon": I_CHART,
            "title": "Бонусы сезона",
            "text": "Клатч-день (последний день): x1.5 к сезонным очкам. Цель дня: 500 DC за день = +100 очков. Серия лидерства 3 дня: +10% к очкам (кап 10%).",
            "color": GREEN,
            "bg": GREEN_BG,
        },
    ]

    cards_y = body_y + 112
    gap_cards = 18
    cards_h = body_h - 130
    card_h = (cards_h - gap_cards * (len(cards) - 1)) // len(cards)

    for i, card in enumerate(cards):
        cy = cards_y + i * (card_h + gap_cards)
        color = card["color"]
        bg = card["bg"]

        _alpha_fill(img, (rx1, cy, rx2, cy + card_h), bg, alpha=235, radius=16)
        d.rounded_rectangle((rx1, cy, rx2, cy + card_h), radius=16,
                            outline=_lighten(color, 0.25) + (220,), width=2)
        d.rounded_rectangle((rx1, cy, rx1 + 6, cy + card_h), radius=3, fill=color + (255,))

        icon_size_c = 64
        _alpha_fill(img, (rx1 + 24, cy + 20, rx1 + 24 + icon_size_c, cy + 20 + icon_size_c), color, alpha=45, radius=16)
        d.rounded_rectangle((rx1 + 24, cy + 20, rx1 + 24 + icon_size_c, cy + 20 + icon_size_c), radius=16,
                            outline=color + (180,), width=2)
        _draw_icon(d, rx1 + 24 + icon_size_c // 2, cy + 20 + icon_size_c // 2 + 1, card["icon"], 28, _lighten(color, 0.35))

        tx = rx1 + 110
        d.text((tx, cy + 20), card["title"], font=_font(28), fill=TEXT)
        yy = cy + 62
        for line in _wrap(d, card["text"], _font(18), rx2 - tx - 24, 3):
            d.text((tx, yy), line, font=_font(18), fill=TEXT_SOFT)
            yy += 28

    _draw_footer(d, "Актуальные правила Лиги 2.0", "стр. 6 / 6")

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf

