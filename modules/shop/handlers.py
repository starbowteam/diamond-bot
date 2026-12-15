# -*- coding: utf-8 -*-
"""Логика витрины DC-Shop: навигация, покупка, пагинация, подарок."""
import io
import os
import time
import asyncio
import random
from datetime import datetime, timezone
from typing import Optional, Dict, List

import disnake

from core.utils import (
    CONFIG, ADD_DIR, CATALOG_DIR, DATA_DIR, FILES,
    logger, db, cur, load_json, save_json, now_ts,
    get_dc_cache, save_dc_cache, log_discord,
)
from modules.dc import (
    load_shop_catalog, get_user_balance, remove_dc, add_purchase,
    get_user_purchases, remove_purchase, get_user_dc_data,
    add_dc,
)
from modules.shop import state
from modules.shop import render as shop_render
from modules.shop.views import ShopUniversalView, ShopGiftModal

DAILY_DEAL_REFRESH_HOURS = 25
PAGE_SIZE = 6

REVIEW_CHANNEL_ID = CONFIG.get("REVIEW_COUNT_CHANNEL", 1462074763437543435)

# ============================================================
# ЗАЩИТА ОТ ДВОЙНОГО НАЖАТИЯ
# ============================================================
_BUY_LOCKS: dict = {}

def _prune_locks(now: float):
    if len(_BUY_LOCKS) > 200:
        cutoff = now - 60
        for k in list(_BUY_LOCKS.keys()):
            if _BUY_LOCKS[k] < cutoff:
                _BUY_LOCKS.pop(k, None)


# ============================================================
# ХЕЛПЕРЫ
# ============================================================
def _get_total_spent(user_id: int) -> int:
    data = get_dc_cache(user_id)
    total = 0
    for h in data.get("history", []) or []:
        amt = h.get("amount", 0) or 0
        reason = h.get("reason", "") or ""
        if amt < 0 and reason.startswith("Покупка"):
            total += abs(amt)
    return total


def _strip_emoji(s: str) -> str:
    if not s:
        return s
    out = []
    for ch in s:
        cp = ord(ch)
        if (
            0x1F300 <= cp <= 0x1FAFF
            or 0x2600 <= cp <= 0x27BF
            or 0x1F000 <= cp <= 0x1F02F
            or 0x2190 <= cp <= 0x21FF
            or cp in (0xFE0F, 0x200D, 0x20E3)
        ):
            continue
        out.append(ch)
    return "".join(out).strip()


_LABEL_OVERRIDES = {
    "casino": "Казино",
}

def _default_cat_description(key: str) -> str:
    return {
        "discounts": (
            "Скидки на заказы в магазине. После покупки Consultant "
            "увидит её в инвентаре и спросит, поставить вашу скидку "
            "или оставить уже действующую."
        ),
        "design": (
            "Индивидуальный дизайн от команды Diamond. Аватарка, "
            "баннер, логотип — сделаем под твой вкус, уточним "
            "детали в тикете."
        ),
        "ads_forever": (
            "Реклама на сервере навсегда. Выбирай нужный пинг "
            "(@everyone, @here или без пинга)."
        ),
        "ads_24h": (
            "Реклама на сервере ровно на 24 часа. Отличный вариант "
            "для быстрого анонса."
        ),
        "ads_personal": (
            "Личный канал с вашей рекламой на 1 неделю. "
            "Максимум внимания к вашему проекту."
        ),
        "roles_auto": (
            "Особые роли сервера. Часть выдаётся автоматически "
            "после покупки, часть — вручную в тикете. Каждая даёт "
            "свой стиль и доступ."
        ),
        "roles_custom": (
            "Элитные роли и кастомные. Включают в себя ручную "
            "выдачу или создание индивидуального дизайна."
        ),
        "boosts": (
            "Усилители DC-заработка: ×2 к сообщениям, войсу, "
            "отзывам. Активируются сразу после покупки и работают "
            "указанное время."
        ),
        "casino": (
            "Предметы для казино: страховка ставки, ×2 выигрыш, "
            "удачный час, билет джекпота. Применяются автоматически "
            "в играх."
        ),
        "gifts": (
            "Подари Diamond Coins другому участнику — с комиссией 5%. "
            "Введи ID получателя и сумма сразу уйдёт на его баланс."
        ),
    }.get(key, "Товары этой категории — выбери что-то по вкусу и оформи в тикет.")


def _default_item_description(cat_key: str, name: str) -> str:
    m = {
        "discounts": f"Скидка «{name}» действует на любой заказ в магазине. Применяется в тикете — она автоматически вычитается из итоговой суммы.",
        "design":    f"«{name}» делаем под тебя: стиль, цвета и композиция согласуются в тикете. Срок — до 2 рабочих дней.",
        "ads_forever": f"«{name}» публикуется в каналах Diamond и остается там навсегда. Расскажем о тебе или твоём проекте нашей аудитории.",
        "ads_24h":     f"«{name}» публикуется в каналах Diamond ровно на 24 часа. Расскажем о тебе или твоём проекте нашей аудитории.",
        "ads_personal": f"«{name}» создает отдельный канал на 1 неделю, где будет висеть ваша реклама.",
        "roles_auto": f"«{name}» — особая роль сервера. Даёт свой стиль, доступ к закрытым каналам и активностям.",
        "roles_custom": f"«{name}» — индивидуальная роль или создание кастомного дизайна.",
        "boosts":    f"«{name}» активируется сразу после покупки. Работает указанное время, потом можно купить снова.",
        "casino":    f"«{name}» — усилитель для игр в казино. Применяется автоматически в следующей партии.",
        "gifts":     f"«{name}» — подарок DC другому участнику. Комиссия магазина 5%.",
    }
    return m.get(cat_key, f"«{name}» — товар из категории магазина Diamond.")


# ============================================================
# ПОЛУЧЕНИЕ СПИСКА
# ============================================================
def _resolve_member(inter) -> Optional[disnake.Member]:
    a = inter.author
    if isinstance(a, disnake.Member):
        return a
    try:
        return inter.guild.get_member(a.id)
    except Exception:
        return None


def _get_categories_list() -> List[Dict]:
    catalog = load_shop_catalog()
    result = []
    for key, cat in catalog.items():
        items = cat.get("items", {})
        label = _LABEL_OVERRIDES.get(key, cat.get("label", key))
        description = _strip_emoji(cat.get("description", "") or "")
        prices = [int(it.get("price", 0)) for it in items.values()]
        min_price = min(prices) if prices else 0
        if not description:
            description = _default_cat_description(key)
        result.append({
            "key": key,
            "label": _strip_emoji(label),
            "count": len(items),
            "min_price": min_price,
            "description": description,
            "fa": shop_render.CATEGORY_FA.get(key, shop_render.I_CUBE),
        })
    return result


def _get_items_for_category(cat_key: str, member: Optional[disnake.Member] = None, purchased_names: Optional[set] = None) -> List[Dict]:
    catalog = load_shop_catalog()
    cat = catalog.get(cat_key, {})
    items = cat.get("items", {})
    result = []
    purchased_names = purchased_names or set()
    for key, it in items.items():
        name = _strip_emoji(it.get("name", key))
        desc = it.get("description", "") or ""
        if not desc:
            desc = _default_item_description(cat_key, name)

        role_id = it.get("role_id")
        owned = False
        if role_id and member is not None:
            try:
                owned = member.get_role(int(role_id)) is not None
            except Exception:
                owned = False
        # one-time товар: если уже покупался (даже использован) — показываем как купленный/недоступный
        if (not owned) and it.get("one_time") and name in purchased_names:
            owned = True

        result.append({
            "key": key,
            "name": name,
            "price": int(it.get("price", 0)),
            "description": desc,
            "fa": shop_render.CATEGORY_FA.get(cat_key, shop_render.I_CUBE),
            "role_id": role_id,
            "owned": owned,
            "emoji": it.get("emoji"),
        })
    result.sort(key=lambda x: x["price"])
    return result


def _filter_history_purchases(history: list) -> list:
    result = []
    for h in history or []:
        amt = h.get("amount", 0) or 0
        reason = h.get("reason", "") or ""
        if amt < 0 and reason.startswith("Покупка"):
            result.append(h)
    return result


async def _send_screen(inter, *, buf: io.BytesIO, view):
    fname = f"shop_{inter.author.id}_{int(time.time() * 1000)}.png"
    file = disnake.File(buf, filename=fname)
    embed = disnake.Embed(color=shop_render.EMBED_COLOR)
    embed.set_image(url=f"attachment://{fname}")
    await inter.response.send_message(
        embed=embed, file=file, view=view, ephemeral=True
    )


async def _edit_screen(inter, *, buf: io.BytesIO, view):
    fname = f"shop_{inter.author.id}_{int(time.time() * 1000)}.png"
    file = disnake.File(buf, filename=fname)
    embed = disnake.Embed(color=shop_render.EMBED_COLOR)
    embed.set_image(url=f"attachment://{fname}")

    kwargs = dict(
        content=None,
        embed=embed,
        file=file,
        attachments=[],
        view=view,
    )

    try:
        if inter.response.is_done():
            await inter.edit_original_response(**kwargs)
        else:
            await inter.response.edit_message(**kwargs)
    except disnake.InteractionResponded:
        await inter.edit_original_response(**kwargs)


# ============================================================
# ОТКРЫТИЕ
# ============================================================
async def open_shop(inter: disnake.MessageInteraction):
    user_id = inter.author.id
    balance = await get_user_balance(user_id)
    total_spent = _get_total_spent(user_id)
    categories = _get_categories_list()
    total_items = sum(c["count"] for c in categories)

    buf = shop_render.render_categories(
        user_id=user_id,
        balance=balance,
        total_spent=total_spent,
        categories=categories,
        total_items=total_items,
    )
    view = ShopUniversalView("categories", {"categories": categories})
    await _send_screen(inter, buf=buf, view=view)


# ============================================================
# НАВИГАЦИЯ
# ============================================================
async def goto_categories(inter: disnake.MessageInteraction):
    user_id = inter.author.id
    balance = await get_user_balance(user_id)
    total_spent = _get_total_spent(user_id)
    categories = _get_categories_list()
    total_items = sum(c["count"] for c in categories)

    buf = shop_render.render_categories(
        user_id=user_id,
        balance=balance,
        total_spent=total_spent,
        categories=categories,
        total_items=total_items,
    )
    view = ShopUniversalView("categories", {"categories": categories})
    await _edit_screen(inter, buf=buf, view=view)


async def goto_products(inter: disnake.MessageInteraction, cat_key: str, page: int = 0, only_available: bool = False):
    user_id = inter.author.id
    member = _resolve_member(inter)

    balance = await get_user_balance(user_id)
    total_spent = _get_total_spent(user_id)
    catalog = load_shop_catalog()
    cat = catalog.get(cat_key)
    if not cat:
        return await inter.response.send_message("Категория не найдена.", ephemeral=True)
    
    cat_label = _strip_emoji(_LABEL_OVERRIDES.get(cat_key, cat.get("label", cat_key)))
    purchased_names = set()
    try:
        all_p = await get_user_purchases(user_id, only_unused=True)
        purchased_names = {str(pp.get("value")) for pp in all_p if str(pp.get("type")) == cat_key}
    except Exception:
        purchased_names = set()
    all_items = _get_items_for_category(cat_key, member, purchased_names=purchased_names)

    owned_count = sum(1 for it in all_items if it.get("owned"))
    affordable_count = sum(1 for it in all_items if (not it.get("owned") and balance >= int(it.get("price", 0))))
    available_count = sum(1 for it in all_items if not it.get("owned"))

    shown_items = all_items
    if only_available:
        shown_items = [it for it in all_items if (not it.get("owned") and balance >= int(it.get("price", 0)))]

    total_pages = max(1, (len(shown_items) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(page, total_pages - 1))
    start = page * PAGE_SIZE
    end = start + PAGE_SIZE
    page_items = shown_items[start:end]

    buf = shop_render.render_products(
        user_id=user_id,
        balance=balance,
        total_spent=total_spent,
        category_key=cat_key,
        category_label=cat_label,
        items=page_items,
        page=page,
        total_pages=total_pages,
        owned_count=owned_count,
        available_count=available_count,
        is_roles_category=cat_key.startswith("roles"),
        only_available=only_available,
        affordable_count=affordable_count,
        total_count=len(all_items),
    )
    ctx = {
        "cat_key": cat_key,
        "items": page_items,
        "page": page,
        "total_pages": total_pages,
        "only_available": only_available,
        "balance": balance,
    }
    view = ShopUniversalView("products", ctx)
    await _edit_screen(inter, buf=buf, view=view)


def _lootbox_info(cat_key: str, item: dict, price: int) -> dict | None:
    if not (item.get("lootbox") or cat_key == "mystery"):
        return None
    dc_ranges = {
        100: (30, 150), 200: (80, 300), 300: (120, 450), 400: (150, 600),
        500: (200, 800), 550: (200, 800), 750: (300, 1100), 800: (300, 1200),
        900: (350, 1300), 1000: (400, 1500), 1200: (450, 1700), 1500: (550, 2200),
        1800: (700, 2600), 2500: (1000, 3600),
    }
    dc_min, dc_max = dc_ranges.get(int(price), (max(10, int(price * 0.35)), max(20, int(price * 1.45))))
    discount_cap = int(price * 1.45)
    item_cap = int(price * 1.40)
    # Лимит наград лутбокса (баланс)
    try:
        catalog = load_shop_catalog()
        disc = (catalog.get("discounts") or {}).get("items", {})
        eligible = []
        for k, it in disc.items():
            if str(k) == "5_gift_once":
                continue
            p = int(it.get("price", 0) or 0)
            if 0 < p <= discount_cap:
                eligible.append(int(str(k)))
        eligible.sort()
        disc_text = ", ".join(f"{x}%" for x in eligible) if eligible else "нет"
    except Exception:
        disc_text = "не указан блок"
    return {
        "dc_min": dc_min,
        "dc_max": dc_max,
        "discount_cap": discount_cap,
        "item_cap": item_cap,
        "eligible_discounts": disc_text,
        "pity": PITY_TARGET,
    }


async def goto_detail(inter: disnake.MessageInteraction, cat_key: str, item_key: str, only_available: bool = False):
    user_id = inter.author.id
    member = _resolve_member(inter)

    balance = await get_user_balance(user_id)
    total_spent = _get_total_spent(user_id)
    catalog = load_shop_catalog()
    cat = catalog.get(cat_key, {})
    item = cat.get("items", {}).get(item_key)
    if not item:
        return await inter.response.send_message("Товар не найден.", ephemeral=True)

    cat_label = _strip_emoji(_LABEL_OVERRIDES.get(cat_key, cat.get("label", cat_key)))
    name = _strip_emoji(item.get("name", item_key))
    desc = item.get("description", "") or _default_item_description(cat_key, name)

    role_id = item.get("role_id")
    owned = False
    if role_id and member:
        try:
            owned = member.get_role(int(role_id)) is not None
        except Exception:
            owned = False
    if (not owned) and item.get("one_time"):
        try:
            all_p = await get_user_purchases(user_id, only_unused=False)
            owned = any(str(pp.get("type")) == cat_key and str(pp.get("value")) == name for pp in all_p)
        except Exception:
            pass

    item_view = {
        "name": name,
        "price": int(item.get("price", 0)),
        "description": desc,
        "fa": shop_render.CATEGORY_FA.get(cat_key, shop_render.I_CUBE),
        "owned": owned,
        "lootbox": bool(item.get("lootbox") or cat_key == "mystery"),
    }

    lootbox_info = _lootbox_info(cat_key, item, item_view["price"])
    pity_state = None
    if lootbox_info:
        ps = _get_pity(user_id)
        pity_state = {"count": ps.get(str(item_key), 0), "target": PITY_TARGET}

    buf = shop_render.render_detail(
        user_id=user_id,
        balance=balance,
        total_spent=total_spent,
        category_key=cat_key,
        category_label=cat_label,
        item=item_view,
        lootbox_info=lootbox_info,
        pity_state=pity_state,
    )

    ctx = {
        "cat_key": cat_key,
        "item_key": item_key,
        "price": item_view["price"],
        "only_available": bool(only_available),
    }
    view = ShopUniversalView("detail", ctx)
    await _edit_screen(inter, buf=buf, view=view)


async def goto_purchases(inter: disnake.MessageInteraction):
    user_id = inter.author.id
    balance = await get_user_balance(user_id)
    total_spent = _get_total_spent(user_id)
    purchases = await get_user_purchases(user_id, only_unused=True)
    filtered = [p for p in purchases if not p.get("used")]

    buf = shop_render.render_purchases(
        user_id=user_id,
        balance=balance,
        total_spent=total_spent,
        purchases=filtered,
    )
    view = ShopUniversalView("purchases")
    await _edit_screen(inter, buf=buf, view=view)


async def goto_daily(inter: disnake.MessageInteraction):
    from modules.systems import refresh_daily_deal
    user_id = inter.author.id
    balance = await get_user_balance(user_id)
    total_spent = _get_total_spent(user_id)

    deal = refresh_daily_deal()
    slot_seconds = DAILY_DEAL_REFRESH_HOURS * 3600
    now_ts_val = int(time.time())
    next_ts = ((now_ts_val // slot_seconds) + 1) * slot_seconds
    hours_left = max((next_ts - now_ts_val) // 3600, 0)

    buf = shop_render.render_daily_deal(
        user_id=user_id,
        balance=balance,
        total_spent=total_spent,
        deal=deal,
        hours_left=hours_left,
    )
    ctx = {}
    if deal:
        ctx = {"cat_key": deal.get("cat_key", ""), "item_key": deal.get("item_key", ""), "price": deal.get("new_price", 0)}
    view = ShopUniversalView("deal", ctx)
    await _edit_screen(inter, buf=buf, view=view)


async def goto_history(inter: disnake.MessageInteraction):
    user_id = inter.author.id
    balance = await get_user_balance(user_id)
    total_spent = _get_total_spent(user_id)
    data = get_dc_cache(user_id)
    raw = data.get("history") or []
    purchases = _filter_history_purchases(raw)
    history = list(reversed(purchases[-20:]))

    buf = shop_render.render_history(
        user_id=user_id,
        balance=balance,
        total_spent=total_spent,
        history=history,
    )
    view = ShopUniversalView("history")
    await _edit_screen(inter, buf=buf, view=view)


# ============================================================
# ВЫБОР ОУТКОМА
# ============================================================
# ============================================================
# A3: PITY (мягкая гарантия)
# ============================================================
PITY_TARGET = 5  # на N-м открытии гарантируем приз >= цены бокса

def _pity_path() -> str:
    return os.path.join(DATA_DIR, "lootbox_pity.json")

def _get_pity(user_id: int) -> dict:
    data = load_json(_pity_path(), {})
    return (data.get(str(user_id)) or {})

def _set_pity(user_id: int, box_key: str, value: int):
    data = load_json(_pity_path(), {})
    u = data.setdefault(str(user_id), {})
    u[str(box_key)] = int(value)
    save_json(_pity_path(), data)

def _bump_pity(user_id: int, box_key: str, price_paid: int, won_value: int) -> dict:
    state = _get_pity(user_id)
    before = int(state.get(str(box_key), 0) or 0)
    if won_value >= int(price_paid):
        after = 0
    else:
        after = before + 1
    _set_pity(user_id, box_key, after)
    return {"before": before, "after": after, "target": PITY_TARGET, "triggered": False}


def _build_outcome(cat_key: str, item: dict, name: str, price: int,
                   guild_id: int) -> dict:
    cat = (cat_key or "").lower()
    has_role = bool(item.get("role_id"))
    boost_type = item.get("boost_type")
    is_auto_role = (cat.startswith("roles") and has_role)
    is_boost = bool(boost_type) and cat in ("boosts", "casino")

    if is_auto_role:
        return {
            "kind": "role",
            "icon": shop_render.I_CHECK,
            "color": shop_render.GREEN,
            "uid_label": "покупка · роль",
            "head_title": "Роль выдана",
            "head_sub": "проверь профиль",
            "title": "Роль на твоём аккаунте!",
            "subtitle": (
                f"Роль «{name}» уже выдана автоматически — "
                f"загляни в свой профиль Discord, она уже там. "
                f"Все привилегии роли активны сразу."
            ),
            "item_line": f"{name} · {price} DC",
            "steps": [
                "Открой свой профиль Discord — увидишь новую роль",
                "Оставь отзыв — за одобренный отзыв начислим +15 DC",
                "Возвращайся в магазин — есть ещё много интересного",
            ],
            "hint": "Оставь отзыв — это даёт +15 DC на баланс",
            "show_review": True,
            "left_blocks": [
                {
                    "label": "Роль выдана",
                    "value": name,
                    "icon": shop_render.I_MASKS,
                    "color": shop_render.GREEN,
                },
            ],
        }

    if is_boost:
        return {
            "kind": "boost",
            "icon": shop_render.I_BOLT,
            "color": shop_render.PURPLE,
            "uid_label": "покупка · буст",
            "head_title": "Активировано",
            "head_sub": "применено сразу",
            "title": "Буст уже работает!",
            "subtitle": (
                f"«{name}» активирован автоматически — можешь "
                f"пользоваться прямо сейчас. Действует ровно "
                f"указанное время с момента покупки."
            ),
            "item_line": f"{name} · {price} DC",
            "steps": [
                "Пиши в чат — награда за 10 сообщений удвоена",
                "Прогресс и активные бусты — в панели профиля",
                "Когда буст закончится — можно купить ещё раз",
            ],
            "hint": "Активировано — можно пользоваться",
            "show_review": False,
            "left_blocks": [
                {
                    "label": "Активировано",
                    "value": name,
                    "icon": shop_render.I_BOLT,
                    "color": shop_render.PURPLE,
                },
            ],
        }

    return {
        "kind": "ticket",
        "icon": shop_render.I_TICKET,
        "color": shop_render.BLUE,
        "uid_label": "покупка · товар",
        "head_title": "Товар в инвентаре",
        "head_sub": "оформи в тикет",
        "title": "Осталось оформить тикет",
        "subtitle": (
            f"«{name}» добавлен в твой инвентарь. Оформи тикет, "
            f"чтобы менеджер выдал товар вручную — согласуете "
            f"стиль и детали работы."
        ),
        "item_line": f"{name} · {price} DC",
        "steps": [
            "Открой панель магазина в канале витрины",
            "Нажми «Купить» → выбери «Diamond Coins»",
            "Выбери этот товар в списке — откроется тикет",
            "Менеджер свяжется и выдаст заказ до 2 рабочих дней",
        ],
        "hint": "Оформи тикет через «Купить» → Diamond Coins",
        "show_review": False,
        "left_blocks": [
            {
                "label": "Куплено",
                "value": name,
                "icon": shop_render.I_TICKET,
                "color": shop_render.BLUE,
            },
            {
                "label": "Что дальше",
                "value": "Оформить тикет",
                "icon": shop_render.I_INFO,
                "color": shop_render.SILVER,
            },
        ],
    }


async def _open_lootbox(user_id: int, member, price_paid: int, box_item: dict, box_key: str = "") -> dict:
    """Открывает лутбокс: выбирает приз, выдаёт его, фиксирует результат."""
    catalog = load_shop_catalog()
    purchases = await get_user_purchases(user_id, only_unused=True)
    owned_unused = {(str(p.get("type")), str(p.get("value"))) for p in purchases if not p.get("used")}
    all_purchases = await get_user_purchases(user_id, only_unused=False)
    ever_owned = {(str(p.get("type")), str(p.get("value"))) for p in all_purchases}
    owned_role_ids = set()
    try:
        for r in (getattr(member, "roles", []) or []):
            rid = getattr(r, "id", None)
            if rid:
                owned_role_ids.add(int(rid))
    except Exception:
        pass

    candidates = []
    for cat_key, cat in (catalog or {}).items():
        if cat_key == "mystery":
            continue
        for item_key, it in (cat.get("items") or {}).items():
            if it.get("lootbox"):
                continue
            it_price = int(it.get("price", 0) or 0)
            name = _strip_emoji(it.get("name", item_key))
            role_id = it.get("role_id")

            if (cat_key, name) in owned_unused:
                continue
            if it.get("one_time") and (cat_key, name) in ever_owned:
                continue
            if role_id and int(role_id) in owned_role_ids:
                continue
            if it_price <= 0:
                continue

            # Жёсткий потолок: награда выше цены бокса слишком ломает экономику.
            # Скидки ограничены сильнее.
            cap = price_paid * (1.45 if cat_key == "discounts" else 1.40)
            if it_price > cap:
                continue

            diff = abs(it_price - price_paid)
            weight = 1.0 / (1.0 + (diff / max(price_paid, 1)))
            if it_price > price_paid:
                weight *= 0.7
            candidates.append({
                "cat_key": cat_key,
                "item_key": item_key,
                "item": it,
                "name": name,
                "price": it_price,
                "weight": max(weight, 0.01),
            })

    # DC prizes (fixed limits per box price)
    dc_ranges = {
        100: (30, 150),
        200: (80, 300),
        300: (120, 450),
        400: (150, 600),
        500: (200, 800),
        550: (200, 800),
        750: (300, 1100),
        800: (300, 1200),
        900: (350, 1300),
        1000: (400, 1500),
        1200: (450, 1700),
        1500: (550, 2200),
        1800: (700, 2600),
        2500: (1000, 3600),
    }
    dc_min, dc_max = dc_ranges.get(int(price_paid), (max(10, int(price_paid * 0.35)), max(20, int(price_paid * 1.45))))
    # a few DC outcomes so amount feels varied but within limits
    for _ in range(4):
        amount = random.randint(dc_min, dc_max)
        candidates.append({
            "cat_key": "dc",
            "item_key": f"dc_{amount}",
            "item": {"name": f"{amount} DC", "price": amount, "description": "Diamond Coins"},
            "name": f"{amount} DC",
            "price": amount,
            "weight": 1.15,
            "dc_amount": amount,
        })

    if not candidates:
        refund = max(10, int(price_paid * 0.5))
        await add_dc(user_id, refund, "Лутбокс: компенсация", notify=False, log=False)
        pity = _bump_pity(user_id, box_key or str(price_paid), price_paid, refund)
        return {
            "display_name": f"Компенсация {refund} DC",
            "result_cat": "mystery",
            "result_item": {"name": f"Компенсация {refund} DC", "price": refund, "description": "Компенсация"},
            "auto_role_given": False,
            "added_to_inventory": False,
            "compensation": refund,
            "pity": pity,
            "won_value": refund,
        }

    # A3: pity - на N-м открытии гарантируем приз не ниже цены бокса
    pity_before = int((_get_pity(user_id) or {}).get(str(box_key or price_paid), 0) or 0)
    pity_triggered = pity_before >= (PITY_TARGET - 1)
    pool = candidates
    if pity_triggered:
        good = [c for c in candidates if int(c.get("price", 0)) >= int(price_paid)]
        if good:
            pool = good

    total = sum(c["weight"] for c in pool)
    roll = random.uniform(0, total)
    upto = 0.0
    chosen = pool[-1]
    for c in pool:
        upto += c["weight"]
        if roll <= upto:
            chosen = c
            break

    cat_key = chosen["cat_key"]
    item_key = chosen["item_key"]
    item = chosen["item"]
    name = chosen["name"]
    auto_role_given = False
    added_to_inventory = False

    if cat_key == "dc":
        dc_amount = int(chosen.get("dc_amount") or item.get("price") or 0)
        await add_dc(user_id, dc_amount, "Лутбокс: выпали DC", notify=False, log=False, to_clan_pool=True)
        name = f"{dc_amount} DC"
        item = {"name": name, "price": dc_amount, "description": "Diamond Coins"}
        added_to_inventory = False
        won_value = dc_amount
    elif cat_key.startswith("roles") and item.get("role_id"):
        try:
            guild = getattr(member, "guild", None)
            role = guild.get_role(int(item["role_id"])) if guild else None
            if role and member and role not in member.roles:
                await member.add_roles(role, reason=f"Лутбокс DC-Shop: {name}")
                auto_role_given = True
            elif role and member:
                auto_role_given = True
        except Exception as e:
            logger.warning(f"lootbox role give {user_id}: {e}")
        won_value = int(chosen.get("price", 0) or 0)
    elif item.get("boost_type"):
        try:
            from core.utils import activate_item
            activate_item(
                user_id=user_id,
                item_key=item_key,
                item_type=cat_key,
                value=float(item.get("value", 0) or 0),
                duration_hours=int(item.get("duration_hours", 0) or 0),
                uses=int(item.get("uses", -1)),
            )
            added_to_inventory = True
        except Exception as e:
            logger.warning(f"lootbox boost {user_id}: {e}")
        won_value = int(chosen.get("price", 0) or 0)
    else:
        await add_purchase(user_id, cat_key, name)
        added_to_inventory = True
        won_value = int(chosen.get("price", 0) or 0)

    pity = _bump_pity(user_id, box_key or str(price_paid), price_paid, won_value)
    pity["triggered"] = pity_triggered

    return {
        "display_name": name,
        "result_cat": cat_key,
        "result_item": item,
        "auto_role_given": auto_role_given,
        "added_to_inventory": added_to_inventory,
        "compensation": 0,
        "pity": pity,
        "won_value": won_value,
        "box_key": box_key or str(price_paid),
    }
async def handle_buy(inter: disnake.MessageInteraction, cat_key: str, item_key: str):
    user_id = inter.author.id
    member = _resolve_member(inter)

    lock_key = (user_id, f"{cat_key}:{item_key}")
    now_val = time.time()
    prev = _BUY_LOCKS.get(lock_key, 0)
    if now_val - prev < 8:
        try:
            await inter.response.send_message(
                "⏳ Покупка уже обрабатывается, подожди пару секунд...",
                ephemeral=True,
            )
        except Exception:
            pass
        return
    _BUY_LOCKS[lock_key] = now_val
    _prune_locks(now_val)

    catalog = load_shop_catalog()
    cat = catalog.get(cat_key, {})
    item = cat.get("items", {}).get(item_key)
    if not item:
        return await inter.response.send_message("❌ Товар не найден.", ephemeral=True)

    price = int(item.get("price", 0))
    name = _strip_emoji(item.get("name", item_key))

    # ???? ??? ??????? ????? ??? ? ????????? ???? ?????.
    try:
        from modules.systems import refresh_daily_deal
        deal = refresh_daily_deal()
        if deal and str(deal.get("cat_key")) == str(cat_key) and str(deal.get("item_key")) == str(item_key):
            price = int(deal.get("new_price") or price)
    except Exception:
        pass

    role_id = item.get("role_id")
    if role_id and member is not None:
        try:
            if member.get_role(int(role_id)) is not None:
                return await inter.response.send_message(
                    f"⛔ Роль «{name}» уже у тебя на аккаунте.\n"
                    f"> Повторная покупка невозможна.",
                    ephemeral=True,
                )
        except Exception:
            pass

    # Ограничения покупок
    if item.get("one_time"):
        try:
            purchases = await get_user_purchases(user_id, only_unused=False)
            if any(p.get("type") == cat_key and str(p.get("value")) == name for p in purchases):
                return await inter.response.send_message(
                    f"⛔ «{name}» можно купить только один раз.",
                    ephemeral=True,
                )
        except Exception:
            pass

    await inter.response.defer(ephemeral=True)

    balance = await get_user_balance(user_id)
    if balance < price:
        return await inter.edit_original_response(
            content=f"❌ Недостаточно DC.\n> **Нужно:** `{price} DC`\n> **У тебя:** `{balance} DC`"
        )

    success = await remove_dc(user_id, price, f"Покупка: {name}")
    if not success:
        return await inter.edit_original_response(
            content="❌ Не удалось списать DC. Попробуй ещё раз."
        )

    # Лутбокс: выдаём случайный приз сразу после покупки
    lootbox_result = None
    opened_box = None
    if item.get("lootbox") or cat_key == "mystery":
        opened_box = {"name": _strip_emoji(item.get("name", item_key)), "price": price, "key": item_key}
        lootbox_result = await _open_lootbox(user_id, member, price, item, box_key=item_key)
        # item/name/cat_key для экрана успеха подменяем на выпавший приз
        name = lootbox_result["display_name"]
        cat_key = lootbox_result.get("result_cat", cat_key)
        item = lootbox_result.get("result_item", item)

    auto_role_given = False
    role_id = item.get("role_id")
    is_auto_role = bool(role_id) and (str(cat_key).startswith("roles") or str(cat_key).startswith("role"))
    if not lootbox_result and is_auto_role:
        try:
            guild = inter.guild
            role = guild.get_role(int(role_id)) if guild else None
            m = guild.get_member(user_id) if guild else None
            if m is None and guild:
                try:
                    m = await guild.fetch_member(user_id)
                except Exception:
                    m = None
            if role and m and role not in m.roles:
                await m.add_roles(role, reason=f"DC-Shop auto role: {name}")
                auto_role_given = True
            elif role and m:
                auto_role_given = True
            elif role is None:
                logger.warning(f"shop auto-role missing role_id={role_id} user={user_id} item={name}")
        except Exception as e:
            logger.warning(f"shop auto-role give {user_id}: {e}")

    if not lootbox_result and item.get("boost_type"):
        try:
            from core.utils import activate_item
            activate_item(
                user_id=user_id,
                item_key=item_key,
                item_type=cat_key,
                value=float(item.get("value", 0) or 0),
                duration_hours=int(item.get("duration_hours", 0) or 0),
                uses=int(item.get("uses", -1)),
            )
        except Exception as e:
            logger.warning(f"shop boost activate {user_id}: {e}")

    # ????-???? ? role_id ??????? ?? ?????? ? ????????? ? ?????? ?????? ????.
    if not lootbox_result and not is_auto_role and not item.get("boost_type"):
        await add_purchase(user_id, cat_key, name)

    try:
        from clan.quests import on_purchase_quest_hook
        await on_purchase_quest_hook(user_id, price)
    except Exception as e:
        logger.warning(f"shop buy clan hook: {e}")

    try:
        from clan.achievements import check_and_unlock
        from core.bot import bot
        from modules.dc import add_shop_spent_stat
        total_spent = await add_shop_spent_stat(user_id, price)
        await check_and_unlock(user_id, "first_purchase", bot=bot)
        await check_and_unlock(user_id, "shop_spent", value=int(total_spent or price), bot=bot)
    except Exception as e:
        logger.warning(f"shop buy ach: {e}")

    asyncio.create_task(log_discord(
        title="🛒 Покупка в DC-Shop",
        description=(
            f"> **Пользователь:** {inter.author.mention} (`{user_id}`)\n"
            f"> **Категория:** `{cat_key}`\n"
            f"> **Товар:** `{name}`\n"
            f"> **Цена:** `{price} DC`\n"
            f"> **Баланс до:** `{balance} DC`\n"
            f"> **Баланс после:** `{balance - price} DC`\n"
            f"> **Авто-роль:** {'выдана' if auto_role_given else 'не требовалась'}\n"
            f"> **Тип:** {'тайный бокс (открыт сразу)' if lootbox_result else ('авто' if (item.get('role_id') or item.get('boost_type')) else 'в инвентарь')}"
            + (f"\n> **Выпало:** `{lootbox_result.get('display_name','')}`" if lootbox_result else "")
        ),
        color=0x00aaff,
    ))

    await goto_success(inter, user_id, cat_key, item, name, price, lootbox_result=lootbox_result, opened_box=opened_box)


async def goto_success(inter, user_id: int,
                       cat_key: str, item: dict, name: str, price: int, lootbox_result: dict | None = None,
                       opened_box: dict | None = None):
    balance = await get_user_balance(user_id)
    total_spent = _get_total_spent(user_id)

    outcome = _build_outcome(
        cat_key, item, name, price, inter.guild.id if inter.guild else 0
    )
    if lootbox_result:
        outcome = dict(outcome)
        box_name = (opened_box or {}).get("name") or "Лутбокс"
        box_price = int((opened_box or {}).get("price") or price or 0)
        won_value = int(lootbox_result.get("won_value") or lootbox_result.get("result_item", {}).get("price") or 0)
        pity = lootbox_result.get("pity") or {}
        pity_after = int(pity.get("after", 0) or 0)
        pity_target = int(pity.get("target", PITY_TARGET) or PITY_TARGET)
        pity_triggered = bool(pity.get("triggered"))

        delivery = "Приз в инвентарь / см. инструкцию ниже"
        if lootbox_result.get("auto_role_given"):
            delivery = "Роль выдана автоматически"
        elif lootbox_result.get("result_cat") == "dc":
            delivery = "DC начислены на баланс"
        elif lootbox_result.get("added_to_inventory"):
            delivery = "Добавлено в инвентарь (активация через инв.)"

        outcome["icon"] = shop_render.I_GIFT
        outcome["color"] = shop_render.PURPLE
        outcome["uid_label"] = "Открытие лутбокса"
        outcome["head_title"] = "Лутбокс открыт"
        outcome["head_sub"] = "Ваш приз внутри"
        outcome["title"] = "Вам выпало!"
        outcome["subtitle"] = (
            f"Открыт {box_name} за {box_price} DC. Приз уже начислен/добавлен в "
            f"нужном формате ниже."
        )
        outcome["item_line"] = f"{box_name} ? {name}"
        outcome["big_prize"] = True
        outcome["prize_name"] = name
        outcome["prize_note"] = delivery
        outcome["steps"] = [
            f"Бокс: {box_name} за {box_price} DC",
            f"Приз: {name}" + (f" (оценка ~{won_value} DC)" if won_value else ""),
            delivery,
            ("Гарант сработал: этот приз был выдан по pity-счетчику." if pity_triggered else f"Гарант: {pity_after}/{pity_target} до гарантированного приза не ниже цены бокса"),
        ]
        outcome["hint"] = "Границы дропа и гарант показаны в карточке бокса"
        outcome["left_blocks"] = [
            {"label": "Приз", "value": name, "icon": shop_render.I_GIFT, "color": shop_render.PURPLE},
            {"label": "Бокс", "value": f"{box_name} | {box_price} DC", "icon": shop_render.I_CUBE, "color": shop_render.SILVER},
            {"label": "Гарант", "value": (f"сработал ({pity_target}/{pity_target})" if pity_triggered else f"{pity_after}/{pity_target}"), "icon": shop_render.I_STAR, "color": shop_render.GREEN if pity_triggered else shop_render.BLUE},
        ]

    buf = shop_render.render_success(
        user_id=user_id,
        balance=balance,
        total_spent=total_spent,
        outcome=outcome,
    )
    ctx = {"show_review": outcome.get("show_review", False)}
    view = ShopUniversalView("success", ctx)
    await _edit_screen(inter, buf=buf, view=view)


# ============================================================
async def handle_gift(inter: disnake.ModalInteraction,
                      cat_key: str, item_key: str, recipient_id: int):
    user_id = inter.author.id

    if recipient_id == user_id:
        return await inter.response.send_message(
            "Нельзя подарить самому себе.", ephemeral=True
        )

    guild = inter.guild
    target = guild.get_member(recipient_id)
    if not target:
        return await inter.response.send_message(
            "Получатель не найден на сервере.", ephemeral=True
        )
    if target.bot:
        return await inter.response.send_message(
            "Нельзя дарить ботам.", ephemeral=True
        )

    catalog = load_shop_catalog()
    cat = catalog.get(cat_key, {})
    item = cat.get("items", {}).get(item_key)
    if not item:
        return await inter.response.send_message("Товар не найден.", ephemeral=True)

    price = int(item.get("price", 0))
    name = _strip_emoji(item.get("name", item_key))
    gift_amount = item.get("gift_amount")

    await inter.response.defer(ephemeral=True)

    balance = await get_user_balance(user_id)
    if balance < price:
        return await inter.edit_original_response(
            content=f"❌ Недостаточно DC.\n> **Нужно:** `{price} DC`\n> **У тебя:** `{balance} DC`"
        )

    success = await remove_dc(
        user_id, price,
        f"Покупка: {name} (подарок для {recipient_id})"
    )
    if not success:
        return await inter.edit_original_response(
            content="❌ Не удалось списать DC. Попробуй позже."
        )

    if gift_amount:
        try:
            await add_dc(
                recipient_id,
                int(gift_amount),
                f"Подарок от {user_id}",
                notify=True,
                log=False,
            )
        except Exception as e:
            logger.warning(f"shop gift DC send {recipient_id}: {e}")

        try:
            embed = disnake.Embed(
                title="🎁 Тебе подарили Diamond Coins!",
                description=(
                    f"> **От:** <@{user_id}>\n"
                    f"> **Получено:** `+{gift_amount} DC`\n\n"
                    f"> Ты можешь потратить их в DC-магазине."
                ),
                color=0x2ecc71,
                timestamp=datetime.now(timezone.utc),
            )
            await target.send(embed=embed)
        except disnake.Forbidden:
            pass
        except Exception as e:
            logger.warning(f"shop gift DC DM {recipient_id}: {e}")
    else:
        await add_purchase(recipient_id, cat_key, name)
        try:
            embed = disnake.Embed(
                title="🎁 Тебе подарили товар!",
                description=(
                    f"> **От:** <@{user_id}>\n"
                    f"> **Товар:** {name}\n\n"
                    f"> Оформить можно в витрине — открой тикет за DC."
                ),
                color=0x2ecc71,
                timestamp=datetime.now(timezone.utc),
            )
            await target.send(embed=embed)
        except disnake.Forbidden:
            pass
        except Exception as e:
            logger.warning(f"shop gift item DM {recipient_id}: {e}")

    asyncio.create_task(log_discord(
        title="🎁 Подарок в DC-Shop",
        description=(
            f"> **От:** {inter.author.mention} (`{user_id}`)\n"
            f"> **Кому:** <@{recipient_id}> (`{recipient_id}`)\n"
            f"> **Товар:** `{name}`\n"
            f"> **Цена:** `{price} DC`"
            + (f"\n> **DC получателю:** `{gift_amount}`" if gift_amount else "")
        ),
        color=0xffaa00,
    ))

    if gift_amount:
        outcome = {
            "kind": "gift",
            "icon": shop_render.I_GIFT,
            "color": shop_render.GREEN,
            "uid_label": "подарок",
            "head_title": "Подарок отправлен",
            "head_sub": "получатель уведомлён",
            "title": "Подарок доставлен!",
            "subtitle": (
                f"<@{recipient_id}> получил {gift_amount} DC "
                f"и уведомление в ЛС."
            ),
            "item_line": f"{name} · {price} DC",
            "steps": [
                f"<@{recipient_id}> получил {gift_amount} DC на баланс",
                "Ему отправлено уведомление в личные сообщения",
                "Комиссия магазина 5% удержана при покупке",
                "Ты можешь подарить кому-то ещё",
            ],
            "hint": "Подарок доставлен получателю",
            "show_review": False,
            "left_blocks": [
                {
                    "label": "Подарок доставлен",
                    "value": f"+{gift_amount} DC",
                    "icon": shop_render.I_GIFT,
                    "color": shop_render.GREEN,
                },
            ],
        }
    else:
        outcome = {
            "kind": "gift",
            "icon": shop_render.I_GIFT,
            "color": shop_render.GREEN,
            "uid_label": "подарок",
            "head_title": "Подарок отправлен",
            "head_sub": "получатель уведомлён",
            "title": "Подарок доставлен!",
            "subtitle": (
                f"<@{recipient_id}> получил «{name}» в свой инвентарь."
            ),
            "item_line": f"{name} · {price} DC",
            "steps": [
                f"Товар добавлен в инвентарь <@{recipient_id}>",
                "Ему отправлено уведомление в личные сообщения",
                "Получатель оформит тикет и получит товар",
                "Ты можешь подарить кому-то ещё",
            ],
            "hint": "Подарок доставлен получателю",
            "show_review": False,
            "left_blocks": [
                {
                    "label": "Подарено",
                    "value": name,
                    "icon": shop_render.I_GIFT,
                    "color": shop_render.GREEN,
                },
            ],
        }

    try:
        balance = await get_user_balance(user_id)
        total_spent = _get_total_spent(user_id)
        buf = shop_render.render_success(
            user_id=user_id,
            balance=balance,
            total_spent=total_spent,
            outcome=outcome,
        )
        fname = f"shop_{user_id}_{int(time.time() * 1000)}.png"
        file = disnake.File(buf, filename=fname)
        embed = disnake.Embed(color=shop_render.EMBED_COLOR)
        embed.set_image(url=f"attachment://{fname}")
        
        view = ShopUniversalView("success", {"show_review": False})
        await inter.edit_original_response(
            content=None, embed=embed, file=file, attachments=[],
            view=view,
        )
    except Exception as e:
        logger.warning(f"gift success screen {user_id}: {e}")
        try:
            await inter.edit_original_response(
                content=f"✅ Готово! Подарок отправлен <@{recipient_id}>."
            )
        except Exception:
            pass


async def handle_shop_modal(inter):
    pass


async def repair_auto_roles_from_inventory(bot) -> dict:
    """??? ???????: ?????? ????-????, ??????? ???????? ????? ? ?????????, ? ??????? ??????."""
    from core.utils import cur
    from modules.dc import load_shop_catalog, get_dc_cache, save_dc_cache, sync_dc_to_json
    stats = {"found": 0, "given": 0, "removed": 0, "failed": 0, "users": 0}
    try:
        catalog = load_shop_catalog() or {}
        role_by_name = {}
        for cat_key, cat in catalog.items():
            if not str(cat_key).startswith("roles"):
                continue
            for item_key, item in (cat.get("items") or {}).items():
                rid = item.get("role_id")
                if rid:
                    role_by_name[str(item.get("name") or item_key)] = int(rid)
        if not role_by_name:
            logger.info("auto-role repair: no auto roles in catalog")
            return stats

        guild = bot.get_guild(int(CONFIG.get("GUILD_ID") or 0)) if bot else None
        rows = cur.execute("SELECT user_id FROM dc_cache").fetchall()
        for row in rows:
            uid = int(row["user_id"] if hasattr(row, "__getitem__") else row[0])
            data = get_dc_cache(uid)
            purchases = list(data.get("purchases") or [])
            changed = False
            keep = []
            for pitem in purchases:
                name = str((pitem or {}).get("value") or "")
                rid = role_by_name.get(name)
                if not rid:
                    keep.append(pitem)
                    continue
                stats["found"] += 1
                member = guild.get_member(uid) if guild else None
                if member is None and guild:
                    try:
                        member = await guild.fetch_member(uid)
                    except Exception:
                        member = None
                role = guild.get_role(int(rid)) if guild else None
                if role and member:
                    try:
                        if role not in member.roles:
                            await member.add_roles(role, reason="Auto-fix: role was stuck in inventory")
                        stats["given"] += 1
                        stats["removed"] += 1
                        changed = True
                        continue
                    except Exception as e:
                        logger.warning(f"auto-role repair give failed uid={uid} role={rid}: {e}")
                        stats["failed"] += 1
                        keep.append(pitem)
                        continue
                else:
                    stats["failed"] += 1
                    keep.append(pitem)
                    continue
            if changed:
                data["purchases"] = keep
                save_dc_cache(uid, data)
                stats["users"] += 1
        sync_dc_to_json()
        logger.info(
            "auto-role repair done: found=%s given=%s removed=%s failed=%s users=%s",
            stats["found"], stats["given"], stats["removed"], stats["failed"], stats["users"],
        )
    except Exception as e:
        logger.warning(f"auto-role repair error: {e}", exc_info=True)
        stats["error"] = str(e)
    return stats
