# -*- coding: utf-8 -*-
"""
Единый модуль тикетов и счётов.
Объединяет:
  · генерацию счёта на оплату (Pillow, 1800×1000)
  · Discord-View с селектом реквизитов
  · Pillow-рендеры политики
"""
import asyncio
import io
import os
import random
import time
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict

import disnake
from disnake import ButtonStyle, PartialEmoji, SelectOption
from disnake.ui import View, Button, Modal, Select, TextInput

from PIL import Image, ImageDraw, ImageFont

from core.utils import (
    ADD_DIR, CONFIG, logger, log_discord,
    get_ticket_owner,
    remove_ticket_owner,
    cur, db,
)

# ============================================================
# ШРИФТЫ
# ============================================================
FONT_BOLD_CANDIDATES = [
    os.path.join(ADD_DIR, "NotoSans-Bold.ttf"),
    os.path.join(ADD_DIR, "FredokaOneCyrillic-Regular.ttf"),
    os.path.join(ADD_DIR, "Fredoka_One.ttf"),
    os.path.join(ADD_DIR, "ProximaNova-ExtraBold.ttf"),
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
            return path
    for path in FONT_BOLD_CANDIDATES:
        if path and os.path.exists(path):
            _FONT_PATH = path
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
BG        = (10, 10, 12)
CARD_TOP  = (16, 16, 20)
STACK_BG  = (21, 21, 26)
STACK_BRD = (58, 58, 64)
STACK_HDR = (36, 36, 42)
INNER_BG  = (18, 18, 23)
INNER_BRD = (40, 40, 47)
TEXT      = (255, 255, 255)
TEXT_SOFT = (232, 232, 236)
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

# Внешняя ссылка-страйп (используется в ReceiptSelect)
IMG_STRIPE = (
    "https://cdn.discordapp.com/attachments/1527006158282555412/"
    "1537851307757539390/image.png?ex=6abdd8e3&is=6abc8763&"
    "hm=103c4a69ce7a0e770b41ad99b7b1fcfab93163979bbe3f15b435645bcbb7e098&"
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
I_USERS      = 0xf0c0
I_USER       = 0xf007
I_USER_TIE   = 0xf508
I_HAND       = 0xf4c0
I_CHART      = 0xf201
I_CLOCK      = 0xf017
I_LIST       = 0xf03a
I_INFO       = 0xf05a
I_CHECK      = 0xf00c
I_XMARK      = 0xf00d
I_PERCENT    = 0xf295
I_HISTORY    = 0xf1da
I_FIRE       = 0xf06d
I_GIFT       = 0xf06b
I_MESSAGE    = 0xf075
I_COMMENT    = 0xf075
I_GAUGE      = 0xf624
I_SHIELD     = 0xf3ed
I_WARNING    = 0xf071
I_PEN        = 0xf304
I_SEARCH     = 0xf002
I_BRIEFCASE  = 0xf0b1
I_CALENDAR   = 0xf133
I_BOOK       = 0xf02d
I_GAVEL      = 0xf0e3
I_RECEIPT    = 0xf543
I_BUILDING   = 0xf19c
I_MOBILE     = 0xf3cd
I_CREDIT     = 0xf09d
I_BAN        = 0xf05e
I_ROTATE     = 0xf2ea
I_BOX        = 0xf466
I_HEAD       = 0xf590
I_COMMENTS   = 0xf086
I_MIC        = 0xf130
I_DICE       = 0xf522
I_MOUSE      = 0xf8cc
I_CART       = 0xf07a
I_HEADSET    = 0xf025
I_DICE5      = 0xf523
I_SACK       = 0xf81d
I_MONEY      = 0xf53a

# ============================================================
# ОБЩИЕ УТИЛИТЫ
# ============================================================
MSK = timezone(timedelta(hours=3))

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

def _wrap(d, text, font, max_w, max_lines=4):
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
    _alpha_fill(base, (x1 + 12, y1 + 12, x2 + 12, y2 + 12),
                (46, 46, 52), alpha=110, radius=radius)
    _alpha_fill(base, (x1 + 6, y1 + 6, x2 + 6, y2 + 6),
                (46, 46, 52), alpha=180, radius=radius)
    d.rounded_rectangle(box, radius=radius,
                        fill=STACK_BG + (255,),
                        outline=STACK_BRD + (255,), width=3)

def _lighten(c, amount: float = 0.4):
    amount = max(0.0, min(1.0, amount))
    return (
        min(int(c[0] + (255 - c[0]) * amount), 255),
        min(int(c[1] + (255 - c[1]) * amount), 255),
        min(int(c[2] + (255 - c[2]) * amount), 255),
    )

_ALLOWED_SPECIAL = set("—–‑‒―“”«»„‘’…№·•▪●◆◇■□")

def _sanitize(text: str, fallback: str = "") -> str:
    if not text:
        return fallback
    out = []
    for ch in text:
        cp = ord(ch)
        if 0x20 <= cp <= 0x7E:
            out.append(ch); continue
        if 0x0400 <= cp <= 0x04FF:
            out.append(ch); continue
        if 0x00C0 <= cp <= 0x017F:
            out.append(ch); continue
        if ch in _ALLOWED_SPECIAL:
            out.append(ch); continue
    result = "".join(out).strip()
    while "  " in result:
        result = result.replace("  ", " ")
    return result or fallback

def _now_msk_str() -> str:
    return datetime.now(MSK).strftime("%d.%m.%Y %H:%M")

# ============================================================
# КАРКАС
# ============================================================
CANVAS_W, CANVAS_H = 1800, 860
M = 14
PAD_X = 40
PAD_Y = 40

def _base_canvas(user_id: int, uid_label: str, status_label: Optional[str] = None):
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
    w1 = _tw(d, lbl, _font(15))
    d.text((meta_r - w1, hy + 12), lbl, font=_font(15), fill=MUTED)

    if status_label is None:
        meta_text = f"UID · {user_id}"
        meta_font = _font(24)
        w2 = _tw(d, meta_text, meta_font)
        d.text((meta_r - w2, hy + 38), meta_text, font=meta_font, fill=TEXT)
    else:
        meta_text = status_label.upper()
        meta_font = _font(22)
        w2 = _tw(d, meta_text, meta_font)
        d.text((meta_r - w2, hy + 36), meta_text, font=meta_font, fill=TEXT)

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

def _draw_right_head(d, x1, y1, x2, title: str, sub: str):
    d.rounded_rectangle((x1, y1 + 4, x1 + 6, y1 + 50), radius=3,
                        fill=SILVER + (255,))
    d.text((x1 + 22, y1 + 2), title.upper(), font=_font(32), fill=TEXT)
    sub_w = _tw(d, sub.upper(), _font(15))
    d.text((x2 - sub_w, y1 + 20), sub.upper(), font=_font(15), fill=MUTED)
    d.line((x1, y1 + 66, x2, y1 + 66), fill=STACK_HDR + (255,), width=2)

# ============================================================
# БЛОК 1: СЧЁТ (Pillow)
# ============================================================
REQUISITES = [
    ("Т-Банк",     "2200 7020 8029 9345", I_BUILDING),
    ("ОзонБанк",   "2204 3204 4881 5151", I_BUILDING),
    ("СБП",        "+7 983 694 76 41",    I_MOBILE),
]

def generate_receipt_png(
    manager_name: str,
    customer_name: str,
    product_name: str,
    amount: int,
    discount_percent: int = 0,
    order_id: Optional[str] = None,
) -> io.BytesIO:
    """1800x1000 — платёжный чек."""
    manager_name  = _sanitize(manager_name,  fallback="Продавец")
    customer_name = _sanitize(customer_name, fallback="Покупатель")
    product_name  = _sanitize(product_name,  fallback="Товар")

    if order_id is None:
        order_id = f"D-{int(time.time())}-{random.randint(100, 999)}"

    now = datetime.now(MSK)

    discount_rub = int(amount * discount_percent / 100)
    total = max(amount - discount_rub, 0)

    img = Image.new("RGBA", (CANVAS_W, CANVAS_H), BG + (255,))
    d = ImageDraw.Draw(img)

    d.rounded_rectangle(
        (M, M, CANVAS_W - 1 - M, CANVAS_H - 1 - M),
        radius=28, fill=CARD_TOP + (255,),
        outline=CARD_BRD + (255,), width=3,
    )

    # HEADER
    hx = PAD_X
    hy = PAD_Y
    logo_size = 68

    _gradient_box(img, (hx, hy, hx + logo_size, hy + logo_size),
                  (74, 74, 82), (42, 42, 48), alpha=255, radius=18)
    d.rounded_rectangle((hx, hy, hx + logo_size, hy + logo_size),
                        radius=18, outline=(90, 90, 98) + (255,), width=2)
    _draw_icon(d, hx + logo_size // 2, hy + logo_size // 2 + 1,
               I_RECEIPT, 32, SILVER_HI)

    bx = hx + logo_size + 20
    d.text((bx, hy + 6), "DIAMOND", font=_font(34), fill=TEXT)
    d.text((bx + 4, hy + 48), "SHOP & ECOSYSTEM", font=_font(15), fill=MUTED)

    meta_r = CANVAS_W - M - PAD_X
    lbl = "ЧЕК НА ОПЛАТУ"
    lbl_w = _tw(d, lbl, _font(14))
    d.text((meta_r - lbl_w, hy + 8), lbl, font=_font(14), fill=MUTED)

    num_str = f"№ {order_id}"
    num_w = _tw(d, num_str, _font(24))
    d.text((meta_r - num_w, hy + 34), num_str, font=_font(24), fill=TEXT)

    sep_y = hy + logo_size + 22
    d.line((PAD_X, sep_y, CANVAS_W - M - PAD_X, sep_y),
           fill=STACK_HDR + (255,), width=2)

    # HERO + INFO
    body_y = sep_y + 10
    top_h = 200
    info_w = 500
    gap_top = 24

    top_y1 = body_y
    top_y2 = top_y1 + top_h

    hero_x1 = PAD_X
    hero_x2 = CANVAS_W - PAD_X - info_w - gap_top
    info_x1 = hero_x2 + gap_top
    info_x2 = CANVAS_W - PAD_X

    _gradient_box(img, (hero_x1, top_y1, hero_x2, top_y2),
                  GREEN, GREEN, alpha=18, radius=22)
    d.rounded_rectangle((hero_x1, top_y1, hero_x2, top_y2),
                        radius=22, outline=GREEN + (150,), width=2)

    # Аккуратная галочка
    icon_size = 96
    icon_x1 = hero_x1 + 40
    icon_y1 = top_y1 + (top_h - icon_size) // 2
    icon_x2 = icon_x1 + icon_size
    icon_y2 = icon_y1 + icon_size
    _alpha_fill(img, (icon_x1 - 10, icon_y1 - 10, icon_x2 + 10, icon_y2 + 10), GREEN, alpha=28, radius=30)
    _alpha_fill(img, (icon_x1, icon_y1, icon_x2, icon_y2), GREEN, alpha=62, radius=26)
    d.rounded_rectangle((icon_x1, icon_y1, icon_x2, icon_y2), radius=26, outline=GREEN + (210,), width=2)
    _draw_icon(d, (icon_x1 + icon_x2) // 2, (icon_y1 + icon_y2) // 2 + 1, I_CHECK, 46, GREEN)

    tx = icon_x2 + 34
    d.text((tx, top_y1 + 28), "СУММА К ОПЛАТЕ", font=_font(15), fill=GREEN)

    sum_str = _fmt(total)
    sum_font = _font(90)
    while _tw(d, sum_str + " Р", sum_font) > (hero_x2 - tx - 40) and sum_font.size > 56:
        sum_font = _font(sum_font.size - 4)
    sum_w = _tw(d, sum_str, sum_font)
    d.text((tx, top_y1 + 62), sum_str, font=sum_font, fill=TEXT)
    d.text((tx + sum_w + 16, top_y1 + 62 + sum_font.size - 48), "Р", font=_font(36), fill=SILVER)


    _gradient_box(img, (info_x1, top_y1, info_x2, top_y2),
                  SILVER, SILVER, alpha=10, radius=22)
    d.rounded_rectangle((info_x1, top_y1, info_x2, top_y2),
                        radius=22, outline=INNER_BRD + (255,), width=2)

    pad_in = 22
    info_in_x1 = info_x1 + pad_in + 6
    info_in_x2 = info_x2 - pad_in - 6

    row_h = 30
    cur_y = top_y1 + 16

    def _info_row(label, value, value_color=TEXT):
        nonlocal cur_y
        d.text((info_in_x1, cur_y), label.upper(), font=_font(11), fill=MUTED)
        val_w = _tw(d, value, _font(15))
        d.text((info_in_x2 - val_w, cur_y - 2), value, font=_font(15), fill=value_color)
        cur_y += row_h

    _info_row("Статус", "Ожидает оплаты", GOLD)
    _info_row("Покупатель", f"@{customer_name}")

    d.line((info_in_x1, cur_y + 2, info_in_x2, cur_y + 2), fill=INNER_BRD + (255,), width=1)
    cur_y += 12

    prod_shown = product_name
    if _tw(d, prod_shown, _font(15)) > (info_in_x2 - info_in_x1) - 100:
        while prod_shown and _tw(d, prod_shown + "...", _font(15)) > (info_in_x2 - info_in_x1) - 100:
            prod_shown = prod_shown[:-1]
        prod_shown += "..."

    _info_row("Товар", prod_shown, SILVER_HI)
    _info_row("Сумма", f"{_fmt(amount)} Р", SILVER_HI)
    _info_row("Скидка", f"-{discount_percent}%" if discount_percent > 0 else "0%", GREEN if discount_percent > 0 else DIM)

    # Реквизиты
    req_y1 = top_y2 + 20
    req_y2 = req_y1 + 250
    req_x1 = PAD_X
    req_x2 = CANVAS_W - M - PAD_X

    _gradient_box(img, (req_x1, req_y1, req_x2, req_y2), SILVER, SILVER, alpha=6, radius=22)
    d.rounded_rectangle((req_x1, req_y1, req_x2, req_y2), radius=22, outline=INNER_BRD + (255,), width=2)

    pad_req = 30
    h3_y = req_y1 + 24
    _draw_icon(d, req_x1 + pad_req + 12, h3_y + 9, I_CREDIT, 20, SILVER)
    d.text((req_x1 + pad_req + 38, h3_y), "Реквизиты для оплаты", font=_font(16), fill=SILVER)
    hint = "Выбери банк в меню ниже — реквизиты удобно скопируются"
    hint_w = _tw(d, hint, _font(13))
    d.text((req_x2 - pad_req - hint_w, h3_y + 2), hint, font=_font(13), fill=MUTED)

    grid_x1 = req_x1 + pad_req
    grid_x2 = req_x2 - pad_req
    grid_w = grid_x2 - grid_x1
    cell_gap = 16
    cols = 3 if len(REQUISITES) <= 3 else 2
    cell_w = (grid_w - cell_gap * (cols - 1)) // cols
    cell_h = 126
    rows_n = (len(REQUISITES) + cols - 1) // cols
    grid_total_h = cell_h * rows_n + cell_gap * max(0, rows_n - 1)
    grid_y1 = h3_y + 48
    grid_y2_inner = req_y2 - pad_req
    free_h = grid_y2_inner - grid_y1
    if free_h > grid_total_h:
        grid_y1 += (free_h - grid_total_h) // 2

    for i, (bank_name, bank_num, bank_icon) in enumerate(REQUISITES):
        col = i % cols
        row = i // cols
        cx1 = grid_x1 + col * (cell_w + cell_gap)
        cy1 = grid_y1 + row * (cell_h + cell_gap)
        cx2 = cx1 + cell_w
        cy2 = cy1 + cell_h
        d.rounded_rectangle((cx1, cy1, cx2, cy2), radius=16, fill=(24, 24, 32) + (255,), outline=(40, 40, 47) + (255,), width=2)
        logo_size2 = 54
        lx = cx1 + 24
        ly = cy1 + (cell_h - logo_size2) // 2
        _gradient_box(img, (lx, ly, lx + logo_size2, ly + logo_size2), SILVER, SILVER, alpha=22, radius=14)
        d.rounded_rectangle((lx, ly, lx + logo_size2, ly + logo_size2), radius=14, outline=SILVER + (130,), width=2)
        _draw_icon(d, lx + logo_size2 // 2, ly + logo_size2 // 2 + 1, bank_icon, 24, SILVER_HI)
        info_x = lx + logo_size2 + 20
        info_cy = cy1 + cell_h // 2
        d.text((info_x, info_cy - 26), bank_name.upper(), font=_font(13), fill=MUTED)
        d.text((info_x, info_cy - 2), bank_num, font=_font(20), fill=TEXT)

    # Нижние рамки: скриншот + советы/консультант
    note_y = req_y2 + 20
    note_h = CANVAS_H - PAD_Y - note_y - 18
    gap_n = 20
    left_w = 980
    n1x1, n1x2 = PAD_X, PAD_X + left_w
    n2x1, n2x2 = n1x2 + gap_n, CANVAS_W - M - PAD_X

    # Важное: скриншот
    _alpha_fill(img, (n1x1, note_y, n1x2, note_y + note_h), GOLD, alpha=18, radius=18)
    d.rounded_rectangle((n1x1, note_y, n1x2, note_y + note_h), radius=18, outline=GOLD + (140,), width=2)
    _draw_icon(d, n1x1 + 30, note_y + 34, I_WARNING, 20, GOLD)
    d.text((n1x1 + 58, note_y + 20), "ВАЖНО ПОСЛЕ ОПЛАТЫ", font=_font(16), fill=GOLD)
    d.text((n1x1 + 58, note_y + 54), "Пришлите скриншот оплаты в этот тикет.", font=_font(24), fill=TEXT)
    d.text((n1x1 + 58, note_y + 94), "Консультант проверит платёж и подтвердит заказ. Без скриншота подтверждение может занять дольше.",
           font=_font(14), fill=MUTED)

    # Советы / консультант
    _gradient_box(img, (n2x1, note_y, n2x2, note_y + note_h), SILVER, SILVER, alpha=8, radius=18)
    d.rounded_rectangle((n2x1, note_y, n2x2, note_y + note_h), radius=18, outline=INNER_BRD + (255,), width=2)
    _draw_icon(d, n2x1 + 28, note_y + 32, I_INFO, 18, SILVER_HI)
    d.text((n2x1 + 54, note_y + 20), "ПОДСКАЗКИ", font=_font(15), fill=SILVER_HI)
    tips = [
        "Проверь сумму и получателя перед переводом.",
        "Реквизиты можно скопировать через меню ниже.",
        "Если нужна помощь — напишите в тикет, консультант подскажет.",
    ]
    ty = note_y + 58
    for tip in tips:
        d.text((n2x1 + 28, ty), f"• {tip}", font=_font(14), fill=MUTED)
        ty += 30

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    logger.info(f"Чек сгенерирован: {order_id} — {total} Р")
    return buf

def generate_receipt_id() -> str:
    return f"D-{int(time.time())}-{random.randint(100, 999)}"

# ============================================================
# БЛОК 2: VIEW СЧЁТА
# ============================================================
EMOJI_BANKS = PartialEmoji(name="banks", id=1556311895106003075)
EMOJI_PHONE = PartialEmoji(name="phone", id=1556311870627905657)

REQ_OPTIONS = {
    "tbank": {
        "label": "Т-Банк",
        "description": "Перевод на карту Т-Банк",
        "emoji": EMOJI_BANKS,
        "title": "Т-Банк",
        "value": "2200 7020 8029 9345",
        "type": "Карта",
    },
    "sbp": {
        "label": "СБП",
        "description": "Система быстрых платежей · телефон",
        "emoji": EMOJI_PHONE,
        "title": "СБП (Система быстрых платежей)",
        "value": "+7 983 694 76 41",
        "type": "Телефон",
    },
    "ozon": {
        "label": "ОзонБанк",
        "description": "Перевод на карту ОзонБанк",
        "emoji": EMOJI_BANKS,
        "title": "ОзонБанк",
        "value": "2204 3204 4881 5151",
        "type": "Карта",
    },
}


def generate_paid_receipt_png(
    *,
    order_id: str,
    customer_name: str,
    item_name: str,
    amount: int,
    tip: int = 0,
    paid_at: str = "",
    ticket_name: str = "",
) -> io.BytesIO:
    """???????? ??? ???????? ?????? (????? ??? ? ?????)."""
    order_id = (_sanitize(order_id, fallback="?") or "?")[:32]
    customer_name = (_sanitize(customer_name, fallback="??????") or "??????")[:28]
    item_name = (_sanitize(item_name, fallback="?????") or "?????")[:60]
    ticket_name = (_sanitize(ticket_name, fallback="?") or "?")[:32]
    paid_at = (_sanitize(paid_at, fallback="?") or "?")[:32]
    amount = max(0, int(amount or 0))
    tip = max(0, int(tip or 0))

    W, H = 1800, 820
    M = 56
    PAD_X = M + 34
    PAD_Y = M + 28

    img = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(img)

    # frame
    _alpha_fill(img, (M, M, W - M, H - M), SILVER, alpha=10, radius=32)
    d.rounded_rectangle((M, M, W - M, H - M), radius=32, outline=INNER_BRD + (255,), width=2)

    # header
    hx = PAD_X
    hy = PAD_Y
    logo_size = 68

    _gradient_box(img, (hx, hy, hx + logo_size, hy + logo_size),
                  (74, 74, 82), (42, 42, 48), alpha=255, radius=18)
    d.rounded_rectangle((hx, hy, hx + logo_size, hy + logo_size),
                        radius=18, outline=(90, 90, 98) + (255,), width=2)
    _draw_icon(d, hx + logo_size // 2, hy + logo_size // 2 + 1,
               I_RECEIPT, 32, SILVER_HI)

    bx = hx + logo_size + 20
    d.text((bx, hy + 6), "DIAMOND", font=_font(34), fill=TEXT)
    d.text((bx + 4, hy + 48), "SHOP & ECOSYSTEM", font=_font(15), fill=MUTED)

    meta_r = W - M - PAD_X
    lbl = "??? ?? ??????"
    lbl_w = _tw(d, lbl, _font(14))
    d.text((meta_r - lbl_w, hy + 8), lbl, font=_font(14), fill=MUTED)

    id_lbl = f"????? #{order_id}"
    id_w = _tw(d, id_lbl, _font(18))
    d.text((meta_r - id_w, hy + 36), id_lbl, font=_font(18), fill=TEXT)

    d.line((PAD_X, hy + logo_size + 28, W - M - PAD_X, hy + logo_size + 28),
           fill=STACK_HDR + (255,), width=2)

    y1 = hy + logo_size + 28

    # hero
    top_y1 = y1 + 24
    top_h = 170
    top_y2 = top_y1 + top_h
    hero_x1 = PAD_X
    hero_x2 = W - M - PAD_X

    _gradient_box(img, (hero_x1, top_y1, hero_x2, top_y2), GREEN, GREEN, alpha=18, radius=22)
    d.rounded_rectangle((hero_x1, top_y1, hero_x2, top_y2), radius=22, outline=GREEN + (150,), width=2)

    icon_size = 96
    icon_x1 = hero_x1 + 40
    icon_y1 = top_y1 + (top_h - icon_size) // 2
    icon_x2 = icon_x1 + icon_size
    icon_y2 = icon_y1 + icon_size
    _alpha_fill(img, (icon_x1 - 10, icon_y1 - 10, icon_x2 + 10, icon_y2 + 10), GREEN, alpha=28, radius=30)
    _alpha_fill(img, (icon_x1, icon_y1, icon_x2, icon_y2), GREEN, alpha=62, radius=26)
    d.rounded_rectangle((icon_x1, icon_y1, icon_x2, icon_y2), radius=26, outline=GREEN + (210,), width=2)
    _draw_icon(d, (icon_x1 + icon_x2) // 2, (icon_y1 + icon_y2) // 2 + 1, I_CHECK, 46, GREEN)

    tx = icon_x2 + 34
    d.text((tx, top_y1 + 28), "?????? ????????", font=_font(15), fill=GREEN)
    amount_text = f"{amount:,}".replace(",", " ") + " ?"
    d.text((tx, top_y1 + 58), amount_text, font=_font(82), fill=GREEN)
    d.text((tx, top_y1 + 136), "??????: ????????????  ?  ?????? ????????", font=_font(16), fill=MUTED)

    # details
    det_y1 = top_y2 + 20
    det_y2 = H - PAD_Y - 18
    det_x1 = PAD_X
    det_x2 = W - M - PAD_X
    _gradient_box(img, (det_x1, det_y1, det_x2, det_y2), SILVER, SILVER, alpha=6, radius=22)
    d.rounded_rectangle((det_x1, det_y1, det_x2, det_y2), radius=22, outline=INNER_BRD + (255,), width=2)

    pad = 30
    h_y = det_y1 + 24
    _draw_icon(d, det_x1 + pad + 12, h_y + 9, I_LIST, 20, SILVER)
    d.text((det_x1 + pad + 38, h_y), "?????? ??????", font=_font(16), fill=SILVER)
    hint = "???????  ?  ?????? ????????????"
    hint_w = _tw(d, hint, _font(13))
    d.text((det_x2 - pad - hint_w, h_y + 2), hint, font=_font(13), fill=MUTED)

    cols = 3
    gap = 16
    inner_x1 = det_x1 + pad
    inner_x2 = det_x2 - pad
    inner_w = inner_x2 - inner_x1
    cell_w = (inner_w - gap * (cols - 1)) // cols
    cell_h = 96
    start_y = h_y + 46

    tip_text = f"+{tip:,}".replace(",", " ") + " ?" if tip > 0 else "?"
    cells = [
        ("???????", item_name, I_CART),
        ("??????", customer_name, I_USER),
        ("????????", paid_at, I_CLOCK),
        ("?????", amount_text, I_MONEY),
        ("??????", tip_text, I_GIFT),
        ("?????", ticket_name, I_COMMENTS),
    ]

    for i, (label, value, icon) in enumerate(cells):
        col = i % cols
        row = i // cols
        cx1 = inner_x1 + col * (cell_w + gap)
        cy1 = start_y + row * (cell_h + gap)
        cx2 = cx1 + cell_w
        cy2 = cy1 + cell_h
        d.rounded_rectangle((cx1, cy1, cx2, cy2), radius=16, fill=(24, 24, 32) + (255,), outline=(40, 40, 47) + (255,), width=2)
        _draw_icon(d, cx1 + 24, cy1 + 24, icon, 18, SILVER_HI)
        d.text((cx1 + 46, cy1 + 14), label.upper(), font=_font(12), fill=MUTED)
        shown = _ellipsis(d, str(value), _font(20), cell_w - 56)
        d.text((cx1 + 20, cy1 + 46), shown, font=_font(20), fill=TEXT)

    d.text((PAD_X, H - PAD_Y - 2), "??????? ?? ??????? ? Diamond Shop", font=_font(13), fill=MUTED)

    out = io.BytesIO()
    img.save(out, format="PNG", optimize=True)
    out.seek(0)
    return out

class ReceiptSelect(Select):
    def __init__(self):
        options = [
            SelectOption(
                label=data["label"],
                description=data["description"],
                emoji=data["emoji"],
                value=key,
            )
            for key, data in REQ_OPTIONS.items()
        ]
        super().__init__(
            placeholder="Выбери банк для копирования реквизитов...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="receipt:req_select",
        )

    async def callback(self, inter: disnake.MessageInteraction):
        key = inter.data.values[0]
        data = REQ_OPTIONS.get(key)
        if not data:
            return await inter.response.send_message(
                "❌ Реквизит не найден.", ephemeral=True,
            )
        try:
            e1 = disnake.Embed(color=6776679)
            e1.set_image(url=IMG_STRIPE)

            e2 = disnake.Embed(
                title=f"{data['title']} · {data['type']}",
                description=(
                    f"> **Номер для перевода:**\n"
                    f"> `{data['value']}`\n\n"
                    f"> Нажми на номер — он скопируется."
                ),
                color=6776679,
            )
            e2.set_image(url=IMG_STRIPE)
            e2.set_footer(text="Нажми на номер — он скопируется")

            await inter.response.send_message(
                embeds=[e1, e2],
                ephemeral=True,
            )
        except Exception as e:
            logger.warning(f"ReceiptSelect send req {key}: {e}")

class ReceiptView(View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(ReceiptSelect())

# ============================================================
# БЛОК 3: РЕНДЕРЫ ТИКЕТОВ (Политика)
# ============================================================
REVIEW_CHANNEL_NAME = "отзывы"

def _draw_policy_block(img, d, x, y, w, h, color, icon_code, title, text):
    border = tuple(min(int(c + (255 - c) * 0.25), 255) for c in color)
    d.rounded_rectangle((x, y, x + w, y + h), radius=14,
                        fill=INNER_BG + (255,),
                        outline=INNER_BRD + (255,), width=2)
    d.rounded_rectangle((x, y + 10, x + 5, y + h - 10), radius=2,
                        fill=color + (255,))

    icon_size = 52
    ib_x = x + 22
    ib_y = y + 18

    _alpha_fill(img, (ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                color, alpha=65, radius=13)
    d.rounded_rectangle((ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                        radius=13, outline=color + (210,), width=2)
    _draw_icon(d, ib_x + icon_size // 2, ib_y + icon_size // 2 + 1,
               icon_code, 24, color)

    tx = ib_x + icon_size + 18
    d.text((tx, ib_y + 4), title.upper(), font=_font(16), fill=color)

    text_font = _font(14)
    max_w = x + w - 24 - tx
    lines = _wrap(d, text, text_font, max_w, max_lines=4)
    text_y = ib_y + 30
    for i, line in enumerate(lines):
        d.text((tx, text_y + i * 22), line, font=text_font, fill=TEXT_SOFT)

def _draw_left_block(img, d, x, y, w, h, color, icon_code, label, value):
    border = tuple(min(int(c + (255 - c) * 0.25), 255) for c in color)
    light = tuple(min(int(c + (255 - c) * 0.45), 255) for c in color)

    _gradient_box(img, (x, y, x + w, y + h), color, color, alpha=30, radius=15)
    d.rounded_rectangle((x, y, x + w, y + h),
                        radius=15, outline=border + (255,), width=3)
    d.rounded_rectangle((x + 4, y + 12, x + 8, y + h - 12),
                        radius=2, fill=color + (255,))

    icon_size = 54
    ib_x = x + 20
    ib_y = y + (h - icon_size) // 2

    _alpha_fill(img, (ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                color, alpha=70, radius=14)
    d.rounded_rectangle((ib_x, ib_y, ib_x + icon_size, ib_y + icon_size),
                        radius=14, outline=border + (200,), width=2)
    _draw_icon(d, ib_x + icon_size // 2, ib_y + icon_size // 2 + 1,
               icon_code, 24, color)

    tx = ib_x + icon_size + 16
    d.text((tx, y + 16), label.upper(), font=_font(13), fill=light)
    val_font = _font(22)
    max_w = x + w - 18 - tx
    val_shown = _ellipsis(d, value, val_font, max_w)
    d.text((tx, y + 44), val_shown, font=val_font, fill=color)

def _draw_left_panel_rating(img, d, box, top_icon, top_label, top_value, blocks):
    _draw_stack_panel(img, d, box, radius=22)
    x1, y1, x2, y2 = box
    pad = 28

    bal_icon_size = 84
    ib_x = x1 + pad
    ib_y = y1 + pad

    _gradient_box(img, (ib_x, ib_y, ib_x + bal_icon_size, ib_y + bal_icon_size),
                  SILVER, SILVER_DIM, alpha=42, radius=22)
    d.rounded_rectangle((ib_x, ib_y, ib_x + bal_icon_size, ib_y + bal_icon_size),
                        radius=22, outline=SILVER + (200,), width=3)
    _draw_icon(d, ib_x + bal_icon_size // 2, ib_y + bal_icon_size // 2 + 1,
               top_icon, 34, SILVER_HI)

    lbl_x = ib_x + bal_icon_size + 20
    d.text((lbl_x, ib_y + 8), top_label.upper(), font=_font(14), fill=MUTED)

    top_str = str(top_value)
    val_font = _font(34)
    max_w = x2 - pad - lbl_x - 16
    while _tw(d, top_str, val_font) > max_w and val_font.size > 20:
        val_font = _font(val_font.size - 2)
    d.text((lbl_x, ib_y + 32), top_str, font=val_font, fill=TEXT)

    sep_y = ib_y + bal_icon_size + 26
    d.line((x1 + pad, sep_y, x2 - pad, sep_y),
           fill=STACK_HDR + (255,), width=2)

    if blocks:
        bb_h = 92
        bb_gap = 14
        top_y = sep_y + 26
        for i, blk in enumerate(blocks):
            by1 = top_y + i * (bb_h + bb_gap)
            _draw_left_block(
                img, d, x1 + pad, by1, (x2 - pad) - (x1 + pad), bb_h,
                blk["color"], blk["icon"], blk["label"], blk["value"],
            )

def render_policy(user_id: int, kind: str = "real") -> io.BytesIO:
    kind = "dc" if str(kind).lower() == "dc" else "real"
    title = "Политика DC-заказов" if kind == "dc" else "Политика заказов"
    subtitle = "Diamond Coins / внутренняя валюта" if kind == "dc" else "Реальные деньги / услуги"
    img, d = _base_canvas(user_id, title, "Актуально")

    body_y = 140
    body_h = CANVAS_H - M - PAD_Y - body_y - 26

    left_w = 460
    gap = 30
    left_x1 = PAD_X
    left_x2 = left_x1 + left_w
    right_x1 = left_x2 + gap
    right_x2 = CANVAS_W - M - PAD_X

    left_blocks = [
        {"color": BLUE,  "icon": I_CLOCK,   "label": "Срок обработки", "value": "до 2 дней"},
        {"color": RED,   "icon": I_ROTATE,  "label": "Возврат",        "value": "50% от суммы"},
        {"color": GREEN, "icon": I_SHIELD,  "label": "Гарантия",      "value": "100% выдача"},
        {"color": GOLD,  "icon": I_PERCENT, "label": "Скидки",         "value": "по сумме заказа"},
    ]
    if kind == "dc":
        left_blocks = [
            {"color": BLUE,  "icon": I_CLOCK,   "label": "Обработка", "value": "обычно быстро"},
            {"color": RED,   "icon": I_ROTATE,  "label": "Возврат",   "value": "50% от суммы"},
            {"color": GREEN, "icon": I_SHIELD,  "label": "Выдача",    "value": "после проверки"},
            {"color": GOLD,  "icon": I_PERCENT, "label": "Скидки/бонусы", "value": "по правилам DC"},
        ]

    _draw_left_panel_rating(
        img, d, (left_x1, body_y, left_x2, body_y + body_h),
        top_icon=I_RECEIPT, top_label="Документ", top_value=title,
        blocks=left_blocks,
    )

    _draw_stack_panel(img, d, (right_x1, body_y, right_x2, body_y + body_h), radius=22)
    rx1 = right_x1 + 30
    rx2 = right_x2 - 30

    _draw_right_head(d, rx1, body_y + 22, rx2, title, subtitle)

    items_y = body_y + 118
    items_bottom = body_y + body_h - 22 - 60
    gap_item = 12
    col_gap = 24

    if kind == "dc":
        rules = [
            {"color": BLUE, "icon": I_CLOCK, "title": "Как проходит DC-заказ",
             "text": "Тикет по Diamond Coins обрабатывается продавцом. Укажи товар/действие и сумму/количество. ИИ-консультант может помочь с вопросами, но финальное выполнение — за продавцом."},
            {"color": GOLD, "icon": I_PERCENT, "title": "Скидки и баланс",
             "text": "Скидки/бонусы применяются по правилам сервера. Перед подтверждением проверь итоговую цену и свой баланс DC. Ошибочно выбранный товар — сообщи сразу в тикете."},
            {"color": GREEN, "icon": I_CHECK, "title": "Выдача и подтверждение",
             "text": "После оплаты/списания DC продавец проверяет заявку и выдаёт товар/услугу. Не закрывай тикет, пока не получил результат. Если нужна проверка — приложи детали/скрин."},
            {"color": RED, "icon": I_ROTATE, "title": "Возврат средств",
             "text": "Если ты отказываешься после покупки — возврат 50% от суммы. 50% удерживается за резервацию/обработку. При нашей ошибке вопрос решается индивидуально в пользу клиента."},
            {"color": GOLD, "icon": I_BAN, "title": "Адекватность и стоп-флуд",
             "text": "Общайся по делу и уважительно. Флуд, спам, оскорбления, давление, попытки обмана или обхода правил приводят к стоп-статусу и отказу в обслуживании по тикету."},
            {"color": SILVER, "icon": I_XMARK, "title": "Отмена заказа",
             "text": "Заказ можно отменить до фактической выдачи/обработки. После выполнения возврат/замена возможны только по правилам выше. Если есть вопрос — напиши в тикете, не создавай лишний спам."},
        ]
    else:
        rules = [
            {"color": BLUE, "icon": I_CLOCK, "title": "Сроки обработки",
             "text": "Максимальный срок — 2 рабочих дня с момента подтверждения оплаты. Обычно быстрее. Сроки по МСК/согласованные. Если заказ срочный — предупреди заранее в тикете."},
            {"color": GREEN, "icon": I_CHECK, "title": "Как оформляется заказ",
             "text": "ИИ-консультант помогает собрать детали заказа и ответить на вопросы. Финальное выполнение заказа делает продавец. После оплаты прикрепи чек/подтверждение и жди выдачи."},
            {"color": RED, "icon": I_ROTATE, "title": "Возврат средств",
             "text": "Если ты отказываешься после покупки — возврат 50% от суммы. 50% удерживается за резерв/обработку. Если проблема по нашей стороне — решаем индивидуально и честно."},
            {"color": GOLD, "icon": I_PERCENT, "title": "Скидки и условия",
             "text": "Скидки не суммируются. Если есть системная и личная скидка, применяется одна (наиболее подходящая по правилам). Итоговую цену и состав заказа подтверждай до оплаты."},
            {"color": GOLD, "icon": I_BAN, "title": "Адекватность и стоп-флуд",
             "text": "Просим общаться адекватно и по делу. Флуд, оскорбления, давление на персонал, попытки обмана/слива, вредные или незаконные запросы — тикет закрывается со стоп-статусом."},
            {"color": SILVER, "icon": I_XMARK, "title": "Отмена и корректировки",
             "text": "Заказ можно отменить до выполнения. После выполнения — по правилам возврата выше. Для быстрых изменений пиши в том же тикете: товар, сумма, реквизиты/детали, что нужно исправить."},
        ]

    n_per_col = (len(rules) + 1) // 2
    n_cols = 2
    item_h = (items_bottom - items_y - gap_item * (n_per_col - 1)) // n_per_col
    col_w = (rx2 - rx1 - col_gap * (n_cols - 1)) // n_cols

    for i, rule in enumerate(rules):
        col = i // n_per_col
        row = i % n_per_col
        cx = rx1 + col * (col_w + col_gap)
        cy = items_y + row * (item_h + gap_item)
        _draw_policy_block(img, d, cx, cy, col_w, item_h,
                           rule["color"], rule["icon"], rule["title"], rule["text"])

    hint_h = 48
    hint_y = items_bottom + 12
    _alpha_fill(img, (rx1, hint_y, rx2, hint_y + hint_h), GOLD, alpha=22, radius=11)
    d.rounded_rectangle((rx1, hint_y, rx2, hint_y + hint_h),
                        radius=11, outline=GOLD + (150,), width=2)
    _draw_icon(d, rx1 + 24, hint_y + hint_h // 2, I_INFO, 18, GOLD)
    d.text((rx1 + 48, hint_y + hint_h // 2 - 9),
           "Соблюдай политику и общайся адекватно — так тикет решится быстрее.",
           font=_font(14), fill=TEXT_SOFT)

    _draw_footer(d, f"Политика • {_now_msk_str()} МСК", "v2.0")

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf

def render_question_guide(user_id: int) -> io.BytesIO:
    img, d = _base_canvas(user_id, "Как задать вопрос", "Гайд")
    body_y = 140
    body_h = CANVAS_H - M - PAD_Y - body_y - 26
    left_w = 460
    gap = 30
    left_x1 = PAD_X
    left_x2 = left_x1 + left_w
    right_x1 = left_x2 + gap
    right_x2 = CANVAS_W - M - PAD_X

    _draw_left_panel_rating(
        img, d, (left_x1, body_y, left_x2, body_y + body_h),
        top_icon=I_INFO, top_label="Подсказка", top_value="Вопрос",
        blocks=[
            {"color": BLUE,  "icon": I_CHECK,  "label": "Стиль", "value": "Коротко и ясно"},
            {"color": GREEN, "icon": I_SHIELD, "label": "Контекст", "value": "Суть + ожидание"},
            {"color": GOLD,  "icon": I_CLOCK,  "label": "Ответ", "value": "От персонала"},
        ],
    )

    _draw_stack_panel(img, d, (right_x1, body_y, right_x2, body_y + body_h), radius=22)
    rx1 = right_x1 + 30
    rx2 = right_x2 - 30
    _draw_right_head(d, rx1, body_y + 22, rx2, "Как правильно задать вопрос", "Чётко • коротко • по делу")

    items_y = body_y + 118
    items_bottom = body_y + body_h - 22 - 60
    gap_item = 12
    col_gap = 24

    rules = [
        {"color": BLUE, "icon": I_CHECK, "title": "Определи цель",
         "text": "Пойми, какая информация тебе нужна. Один вопрос — одна цель. Так быстрее получишь точный ответ."},
        {"color": GREEN, "icon": I_INFO, "title": "Говори просто",
         "text": "Пиши без лишних слов и сложных конструкций. Коротко опиши суть проблемы или вопроса."},
        {"color": GOLD, "icon": I_BAN, "title": "Без наводок",
         "text": "Не подталкивай к нужному тебе ответу. Просто спроси — и получишь честный и полезный ответ."},
        {"color": PURPLE, "icon": I_CLOCK, "title": "Открытый вопрос",
         "text": "Начинай со слов «что», «как», «почему», «когда» и т.д., чтобы получить развёрнутый ответ."},
        {"color": SILVER, "icon": I_RECEIPT, "title": "Добавь контекст",
         "text": "Если вопрос по заказу/проблеме: что случилось, что уже пробовал, какой результат ожидал. Это ускорит решение."},
        {"color": GREEN, "icon": I_SHIELD, "title": "Что указать",
         "text": "Суть вопроса, важные детали (ID/сумма/время/скрин если есть) и желаемый результат. Без флуда и лишних тегов."},
    ]

    n_per_col = (len(rules) + 1) // 2
    n_cols = 2
    item_h = (items_bottom - items_y - gap_item * (n_per_col - 1)) // n_per_col
    col_w = (rx2 - rx1 - col_gap * (n_cols - 1)) // n_cols

    for i, rule in enumerate(rules):
        col = i // n_per_col
        row = i % n_per_col
        cx = rx1 + col * (col_w + col_gap)
        cy = items_y + row * (item_h + gap_item)
        _draw_policy_block(img, d, cx, cy, col_w, item_h,
                           rule["color"], rule["icon"], rule["title"], rule["text"])

    hint_h = 48
    hint_y = items_bottom + 12
    _alpha_fill(img, (rx1, hint_y, rx2, hint_y + hint_h), BLUE, alpha=22, radius=11)
    d.rounded_rectangle((rx1, hint_y, rx2, hint_y + hint_h), radius=11, outline=BLUE + (150,), width=2)
    _draw_icon(d, rx1 + 24, hint_y + hint_h // 2, I_INFO, 18, BLUE)
    d.text((rx1 + 48, hint_y + hint_h // 2 - 9), "Чем понятнее вопрос — тем быстрее и точнее ответ.", font=_font(14), fill=TEXT_SOFT)
    _draw_footer(d, f"Гайд по вопросам • {_now_msk_str()} МСК", "v1.0")

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


async def show_question_guide(inter: disnake.MessageInteraction):
    if not inter.response.is_done():
        try:
            await inter.response.defer(ephemeral=True)
        except Exception:
            pass
    try:
        buf = await asyncio.to_thread(render_question_guide, inter.author.id)
        fname = f"question_guide_{inter.author.id}.png"
        file = disnake.File(buf, filename=fname)
        embed = disnake.Embed(color=6776679)
        embed.set_image(url=f"attachment://{fname}")
        await inter.followup.send(embed=embed, file=file, ephemeral=True)
    except Exception as e:
        logger.exception(f"show_question_guide: {e}")
        try:
            msg = f"❌ Ошибка рендера: `{str(e)[:200]}`"
            if inter.response.is_done():
                await inter.followup.send(msg, ephemeral=True)
            else:
                await inter.response.send_message(msg, ephemeral=True)
        except Exception:
            pass


async def show_policy(inter: disnake.MessageInteraction, kind: str = "real"):
    if not inter.response.is_done():
        try:
            await inter.response.defer(ephemeral=True)
        except Exception:
            pass

    try:
        buf = await asyncio.to_thread(render_policy, inter.author.id, kind)
        fname = f"policy_{kind}_{inter.author.id}.png"
        file = disnake.File(buf, filename=fname)
        embed = disnake.Embed(color=6776679)
        embed.set_image(url=f"attachment://{fname}")
        await inter.followup.send(embed=embed, file=file, ephemeral=True)
    except Exception as e:
        logger.exception(f"show_policy: {e}")
        try:
            msg = f"❌ Ошибка рендера: `{str(e)[:200]}`"
            if inter.response.is_done():
                await inter.followup.send(msg, ephemeral=True)
            else:
                await inter.response.send_message(msg, ephemeral=True)
        except Exception:
            pass
