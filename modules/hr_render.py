# -*- coding: utf-8 -*-
"""Pillow-рендер зарплатной панели «Рабочее»."""
import io
from datetime import datetime

from PIL import Image, ImageDraw

from core.salary import (
    SALARY_ROLES,
    SALARY_ROLE_ORDER,
    SALARY_ADVANCE_DAY,
    SALARY_PAYDAY,
)
from modules.shop.render_profile import (
    BG, CARD_TOP, CARD_BRD, STACK_HDR, INNER_BG, INNER_BRD,
    TEXT, TEXT_SOFT, MUTED, DIM, SILVER, SILVER_HI, SILVER_DIM,
    GREEN, BLUE, GOLD, PURPLE,
    I_BRIEFCASE, I_COINS, I_CLOCK, I_CHECK, I_USER,
    _font, _draw_icon, _alpha_fill, _gradient_box,
    _tw, _wrap, _fmt,
)

W, H = 1600, 900
PAD = 40
R = 28


def _header(d):
    logo = 64
    d.rounded_rectangle((PAD, PAD, PAD + logo, PAD + logo), radius=16,
                        fill=(58, 58, 64, 255))
    _draw_icon(d, PAD + logo // 2, PAD + logo // 2 + 1, I_BRIEFCASE, 30, SILVER_HI)

    d.text((PAD + logo + 20, PAD + 2), "РАБОЧЕЕ", font=_font(36), fill=TEXT)
    d.text((PAD + logo + 24, PAD + 48), "ЗАРПЛАТЫ И АВАНСЫ",
           font=_font(14), fill=MUTED)

    meta = f"{SALARY_ADVANCE_DAY} / {SALARY_PAYDAY}"
    mw = _tw(d, meta, _font(30))
    d.text((W - PAD - mw, PAD + 4), meta, font=_font(30), fill=SILVER)
    label = "ДАТЫ ВЫПЛАТ"
    lw = _tw(d, label, _font(13))
    d.text((W - PAD - lw, PAD + 50), label, font=_font(13), fill=MUTED)

    d.line((PAD, PAD + logo + 24, W - PAD, PAD + logo + 24),
           fill=STACK_HDR + (255,), width=2)


def _section_title(img, d, y):
    d.rounded_rectangle((PAD, y + 2, PAD + 6, y + 38), radius=3,
                        fill=SILVER + (255,))
    d.text((PAD + 20, y), "ЗАРПЛАТЫ ПО РОЛЯМ", font=_font(26), fill=TEXT)

    pill_text = "АВТО-НАЧИСЛЕНИЕ"
    pill_w = _tw(d, pill_text, _font(13)) + 34
    px2 = W - PAD
    px1 = px2 - pill_w
    _gradient_box(img, (px1, y + 4, px2, y + 42), GREEN, GREEN, alpha=24, radius=12)
    d.rounded_rectangle((px1, y + 4, px2, y + 42), radius=12,
                        outline=GREEN + (140,), width=2)
    _draw_icon(d, px1 + 17, y + 23, I_CHECK, 15, GREEN)
    d.text((px1 + 30, y + 12), pill_text, font=_font(13), fill=GREEN)

    d.line((PAD, y + 56, W - PAD, y + 56), fill=STACK_HDR + (255,), width=2)


def _table(img, d, y):
    x1, x2 = PAD, W - PAD
    header_h = 46
    row_h = 94
    gap = 8

    d.rounded_rectangle((x1, y, x2, y + header_h), radius=12,
                        fill=STACK_HDR + (255,))
    head_font = _font(13)
    d.text((x1 + 30, y + 14), "РОЛЬ", font=head_font, fill=MUTED)
    _right_text(d, x2 - 420, y + 14, f"АВАНС · {SALARY_ADVANCE_DAY}", head_font, MUTED)
    _right_text(d, x2 - 220, y + 14, f"ЗП · {SALARY_PAYDAY}", head_font, MUTED)
    _right_text(d, x2 - 30, y + 14, "ИТОГО", head_font, MUTED)

    row_y = y + header_h + gap
    PALE_PINK = (244, 182, 210)
    PEACH = (255, 214, 178)  # orange-whitish
    role_accents = {
        1471844291595731016: SILVER,    # Селлерс
        1513935883475226796: PALE_PINK, # Ассистент
        1580435620055093278: PURPLE,    # Селектор
        1457964854441672806: BLUE,
        1539523399611580476: PEACH,     # Контент Мейкер (MT)      # Адвертисер
    }
    for i, role_id in enumerate(SALARY_ROLE_ORDER):
        info = SALARY_ROLES[role_id]
        cy = row_y + i * (row_h + gap)

        d.rounded_rectangle((x1, cy, x2, cy + row_h), radius=14,
                            fill=INNER_BG + (255,),
                            outline=INNER_BRD + (255,), width=2)

        accent = role_accents.get(role_id, SILVER)
        d.rounded_rectangle((x1 + 2, cy + 18, x1 + 8, cy + row_h - 18), radius=3,
                            fill=accent + (255,))

        icon_box = 52
        ix = x1 + 30
        iy = cy + (row_h - icon_box) // 2
        _alpha_fill(img, (ix, iy, ix + icon_box, iy + icon_box), accent, alpha=45, radius=13)
        _draw_icon(d, ix + icon_box // 2, iy + icon_box // 2 + 1, I_USER, 23, accent)

        d.text((ix + icon_box + 18, cy + 22), info["name"], font=_font(23), fill=TEXT)
        d.text((ix + icon_box + 20, cy + 56), "рабочая роль", font=_font(12), fill=DIM)

        _right_text(d, x2 - 420, cy + 28, f"{_fmt(info['advance'])} DC", _font(23), SILVER)
        _right_text(d, x2 - 220, cy + 28, f"{_fmt(info['salary'])} DC", _font(23), SILVER)
        total = info["advance"] + info["salary"]
        _right_text(d, x2 - 30, cy + 26, f"{_fmt(total)} DC", _font(25), GOLD)

    return row_y + len(SALARY_ROLE_ORDER) * (row_h + gap)


def _right_text(d, right_x, y, text, font, fill):
    d.text((right_x - _tw(d, text, font), y), text, font=font, fill=fill)


def _bottom(img, d, y):
    x1, x2 = PAD, W - PAD
    h = 86

    _gradient_box(img, (x1, y, x2, y + h), SILVER, SILVER_DIM, alpha=14, radius=16)
    d.rounded_rectangle((x1, y, x2, y + h), radius=16,
                        outline=SILVER + (120,), width=2)

    icon_box = 46
    ix = x1 + 20
    iy = y + (h - icon_box) // 2
    _alpha_fill(img, (ix, iy, ix + icon_box, iy + icon_box), SILVER, alpha=50, radius=12)
    _draw_icon(d, ix + icon_box // 2, iy + icon_box // 2 + 1, I_CLOCK, 21, SILVER_HI)

    tx = ix + icon_box + 16
    d.text((tx, y + 16), "КАК ЭТО РАБОТАЕТ", font=_font(13), fill=SILVER)
    desc = (
        f"Аванс начисляется {SALARY_ADVANCE_DAY} числа, зарплата — {SALARY_PAYDAY} числа. "
        "Выплаты автоматические: нужна только рабочая роль. "
        "Заявки на работника подаются через селект выше."
    )
    lines = _wrap(d, desc, _font(14), x2 - tx - 26, max_lines=2)
    for i, line in enumerate(lines):
        d.text((tx, y + 40 + i * 19), line, font=_font(14), fill=TEXT_SOFT)


def _footer(d, canvas_h=None):
    y = (canvas_h or H) - 52
    d.line((PAD, y - 12, W - PAD, y - 12), fill=STACK_HDR + (255,), width=2)
    _draw_icon(d, PAD + 10, y + 8, I_COINS, 15, DIM)
    d.text((PAD + 34, y), "Все суммы указаны в Diamond Coins", font=_font(13), fill=DIM)

    right = datetime.now().strftime("%d.%m.%Y")
    rw = _tw(d, right, _font(13))
    d.text((W - PAD - rw, y), right, font=_font(13), fill=SILVER)


def render_salary_card() -> io.BytesIO:
    rows = len(SALARY_ROLE_ORDER)
    table_top = 230
    table_h = 44 + 8 + rows * (96 + 8)
    bottom_h = 86
    footer_space = 70
    canvas_h = max(H, table_top + table_h + 16 + bottom_h + footer_space)

    img = Image.new("RGBA", (W, canvas_h), BG + (255,))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((14, 14, W - 15, canvas_h - 15), radius=R,
                        fill=CARD_TOP + (255,), outline=CARD_BRD + (255,), width=3)

    _header(d)
    _section_title(img, d, 152)
    table_end = _table(img, d, table_top)
    _bottom(img, d, table_end + 16)
    _footer(d, canvas_h)

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf


def render_worker_rules() -> io.BytesIO:
    W2, H2 = 1600, 1180
    img = Image.new("RGBA", (W2, H2), BG + (255,))
    d = ImageDraw.Draw(img)

    d.rounded_rectangle((12, 12, W2 - 12, H2 - 12), radius=R,
                        fill=CARD_TOP + (255,), outline=CARD_BRD + (255,), width=3)

    # header
    logo = 64
    d.rounded_rectangle((PAD, PAD, PAD + logo, PAD + logo), radius=16,
                        fill=(58, 58, 64, 255))
    _draw_icon(d, PAD + logo // 2, PAD + logo // 2 + 1, I_BRIEFCASE, 30, SILVER_HI)
    d.text((PAD + logo + 20, PAD + 2), "ПРАВИЛА РАБОТНИКОВ", font=_font(36), fill=TEXT)
    d.text((PAD + logo + 24, PAD + 48), "обязанности и стандарты по ролям", font=_font(14), fill=MUTED)
    meta = "DIAMOND SHOP"
    mw = _tw(d, meta, _font(20))
    d.text((W2 - PAD - mw, PAD + 14), meta, font=_font(20), fill=SILVER)

    y = PAD + logo + 28
    d.line((PAD, y, W2 - PAD, y), fill=STACK_HDR + (255,), width=2)
    y += 24

    PALE_PINK = (244, 182, 210)
    PEACH = (255, 214, 178)  # orange-whitish
    blocks = [
        {
            "title": "Селлерс",
            "accent": SILVER,
            "lines": [
                "Отвечают за продажи и работу с клиентами после консультанта (ИИ-бота).",
                "Общайтесь уважительно, спокойно и по делу.",
                "Пишите грамотно, понятно и аккуратно оформляйте предложения.",
                "Без давления, грубости, токсичности и лишних споров.",
                "Соблюдайте правила магазина и внутренние инструкции.",
            ],
        },
        {
            "title": "Селектор",
            "accent": PURPLE,
            "lines": [
                "Набирает людей на работу и отбирает адекватных кандидатов.",
                "Подробно и честно заполняет заявку: кто кандидат и почему подходит.",
                "Работает регулярно, отвечает за качество подбора.",
                "Не принимает сомнительные/конфликтные кандидатуры без причины.",
            ],
        },
        {
            "title": "Адвертисер",
            "accent": BLUE,
            "lines": [
                "Занимается рекламой и приглашениями в проект.",
                "Не спамит и не отправляет рекламу в докс/запрещённые места.",
                "Соблюдает адекватность, правила площадок и репутацию Diamond Shop.",
                "Работает по качеству, а не по количеству мусорных приглашений.",
            ],
        },
        {
            "title": "Обсейвер",
            "accent": PALE_PINK,
            "lines": [
                "Следит за чатом и активом на сервере, поддерживает порядок.",
                "Замечает нарушения, провокации и токсичное поведение, сообщает старшим.",
                "Помогает сохранять спокойную атмосферу без конфликтов и лишнего хаоса.",
                "Не принимает управленческих решений и не использует масштабные права.",
            ],
        },
    ]

    card_h = 220
    gap = 16
    x1, x2 = PAD, W2 - PAD
    for block in blocks:
        accent = block["accent"]
        d.rounded_rectangle((x1, y, x2, y + card_h), radius=16,
                            fill=INNER_BG + (255,), outline=INNER_BRD + (255,), width=2)
        d.rounded_rectangle((x1 + 2, y + 18, x1 + 8, y + card_h - 18), radius=3, fill=accent + (255,))

        icon_box = 48
        ix = x1 + 28
        iy = y + 24
        _alpha_fill(img, (ix, iy, ix + icon_box, iy + icon_box), accent, alpha=45, radius=12)
        _draw_icon(d, ix + icon_box // 2, iy + icon_box // 2 + 1, I_USER, 22, accent)
        d.text((ix + icon_box + 16, y + 30), block["title"].upper(), font=_font(24), fill=TEXT)

        ty = y + 84
        for line in block["lines"]:
            for wrapped in _wrap(d, f"• {line}", _font(16), x2 - x1 - 90, 2):
                d.text((x1 + 38, ty), wrapped, font=_font(16), fill=TEXT_SOFT)
                ty += 28
        y += card_h + gap

    footer = "Общее правило: уважение, адекватность, ответственность и польза для Diamond Shop."
    d.line((PAD, H2 - 74, W2 - PAD, H2 - 74), fill=STACK_HDR + (255,), width=2)
    d.text((PAD, H2 - 54), footer, font=_font(14), fill=MUTED)

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    buf.seek(0)
    return buf
