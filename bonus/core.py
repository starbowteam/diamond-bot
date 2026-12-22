# -*- coding: utf-8 -*-
"""
Ядро бонус-панели: акция дня.
"""
import os
import time
import asyncio
from datetime import datetime, timezone, timedelta
from typing import Optional

import disnake

from core.utils import (
    CONFIG, DATA_DIR, logger, db, cur, load_json, save_json,
)
from core.schedule import MSK_OFFSET_HOURS, DEAL_RESET_HOUR, DEAL_RESET_MINUTE

# ============================================================
# КОНСТАНТЫ
# ============================================================
BONUS_CHANNEL_ID       = 1557590012667891774   # старый канал бонусов (удалён)
CLUB_ROLE_ID           = 1284697274655576186   # роль «Клуб»
ADVERTISER_ROLE_ID     = 1457964854441672806   # роль «Адвертисер»
SUPREME_USER_ID        = 796293832751972352    # доступ без роли

DEAL_PING_ROLE_ID      = 1127428607606796290   # пинг в анонсе акции
MSK                    = timezone(timedelta(hours=MSK_OFFSET_HOURS))
PROFILE_CHANNEL_ID     = 1540018373503483934   # канал с панелью профиля


# ============================================================
# ИНИЦИАЛИЗАЦИЯ
# ============================================================
def init_bonus_tables():
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS deal_purchases (
        user_id      INTEGER NOT NULL,
        slot         INTEGER NOT NULL,
        item_key     TEXT,
        purchased_at INTEGER NOT NULL,
        PRIMARY KEY (user_id, slot)
    );
    """)
    db.commit()


# ============================================================
# АКЦИЯ ДНЯ
# ============================================================
DEAL_ANNOUNCE_STATE = os.path.join(DATA_DIR, "bonus_deal_announce.json")

# 👇 ТУТ ОБНОВЛЕНА ССЫЛКА НА КАРТИНКУ
DEAL_ANNOUNCE_IMG = (
    "https://cdn.discordapp.com/attachments/1530453871581855744/"
    "1568655620708769853/image.png?ex=6af09be4&is=6aef4a64&"
    "hm=dd55fad952e7ac7ed7f8e7e0fe83c6a54ade54875442eb22ebf38a271af5e336&"
)


def build_deal_dm_embed(deal: dict) -> disnake.Embed:
    item = (deal or {}).get("item_data", {})
    name = item.get("name", "—")
    original = int((deal or {}).get("original_price", 0) or 0)
    new_price = int((deal or {}).get("new_price", 0) or 0)
    embed = disnake.Embed(
        title="Акция дня и ежедневный подарок",
        description=(
            f"> 🔥 **Акция дня:** скидка на товар — **{name}**.\n"
            f"> Цена по скидке — **{new_price} DC**, без скидки — **{original} DC**.\n"
            f"> Хочешь забрать по скидке — жми кнопку ниже.\n\n"
            f"> 🎁 **Ежедневный подарок** уже ждёт тебя.\n"
            f"> Забери его в профиле: <#{PROFILE_CHANNEL_ID}> → кнопка **«Подарок»**.\n\n"
            f"`Акция дня и ежедневный подарок обновляются каждый день в 00:00 МСК`"
        ),
        color=6776679,
    )
    embed.set_image(url=DEAL_ANNOUNCE_IMG)
    return embed

def current_deal_slot() -> int:
    """Слот акции дня — сутки по МСК, смена в 00:00 (core/schedule.py)."""
    now = datetime.now(MSK)
    reset = now.replace(hour=DEAL_RESET_HOUR, minute=DEAL_RESET_MINUTE, second=0, microsecond=0)
    if now < reset:
        reset = reset - timedelta(days=1)
    return int(reset.timestamp())


def has_bought_deal(user_id: int, slot: int) -> bool:
    try:
        row = cur.execute(
            "SELECT 1 FROM deal_purchases WHERE user_id=? AND slot=?",
            (int(user_id), int(slot)),
        ).fetchone()
        return bool(row)
    except Exception:
        return False


def try_mark_deal_bought(user_id: int, slot: int, item_key: str = "") -> bool:
    """Резервирует покупку акции за слот. False = уже куплено в этом слоте."""
    try:
        cur.execute(
            "INSERT OR IGNORE INTO deal_purchases (user_id, slot, item_key, purchased_at) VALUES (?, ?, ?, ?)",
            (int(user_id), int(slot), str(item_key or ""), int(time.time())),
        )
        inserted = cur.rowcount > 0
        db.commit()
        return inserted
    except Exception as e:
        logger.warning(f"try_mark_deal_bought: {e}")
        try:
            db.rollback()
        except Exception:
            pass
        return False


def unmark_deal_bought(user_id: int, slot: int) -> None:
    try:
        cur.execute("DELETE FROM deal_purchases WHERE user_id=? AND slot=?", (int(user_id), int(slot)))
        db.commit()
    except Exception:
        pass


def _load_announce_state() -> dict:
    return load_json(DEAL_ANNOUNCE_STATE, {"slot": 0, "message_id": 0})

def _save_announce_state(state: dict):
    save_json(DEAL_ANNOUNCE_STATE, state)

async def announce_deal_change(bot, deal: dict):
    state = _load_announce_state()
    slot = current_deal_slot()

    if state.get("slot") == slot:
        return

    # Удаляем старый анонс из канала (чтобы почистить мусор, если он там был раньше)
    old_id = state.get("message_id")
    if old_id:
        try:
            ch = bot.get_channel(BONUS_CHANNEL_ID)
            if not ch:
                ch = await bot.fetch_channel(BONUS_CHANNEL_ID)
            if ch:
                old = await ch.fetch_message(old_id)
                await old.delete()
        except Exception:
            pass

    if not deal:
        state["slot"] = slot
        state["message_id"] = 0
        _save_announce_state(state)
        logger.info(f"🔥 Анонс акции: слот {slot} — товара нет")
        return

    # Уведомление уходит через бот «Экономика» (DM-бот), основной бот не рассылает ЛС.
    try:
        from notifications import emit as notify_emit
    except Exception:
        notify_emit = None

    guild = bot.get_guild(int(CONFIG["GUILD_ID"]))
    sent_count = 0
    if guild and notify_emit:
        promo_enabled = (os.getenv("NOTIFY_PROMO_DM_ENABLED", "1") or "1").strip().lower() not in ("0", "false", "no", "off")
        max_recipients = max(0, int(os.getenv("NOTIFY_PROMO_MAX_RECIPIENTS", "0") or "0"))
        club_role = guild.get_role(CLUB_ROLE_ID)
        if club_role and promo_enabled:
            members = [m for m in club_role.members if not getattr(m, "bot", False)]
            if max_recipients > 0:
                members = members[:max_recipients]
            logger.info(f"[notify:promo] queueing deal promo slot={slot} recipients={len(members)}")
            for member in members:
                ok = notify_emit(
                    "promo_started",
                    member.id,
                    {
                        "promo_id": f"deal_day_slot_{slot}",
                        "promo_name": ((deal.get("item_data") or {}).get("name")) or deal.get("title") or "????? ???",
                        "benefit": f"???? ?? ????? - {deal.get('new_price', 0)} DC, ??? ????? - {deal.get('original_price', 0)} DC",
                        "conditions": "?????? ???? ??? ?? ??????? ?????",
                        "ends_at": "?? 00:00 ???",
                        "buyable": True,
                        "deal": deal,
                        "dedupe_key": f"slot:{slot}",
                    },
                    event_id=f"promo_started:slot:{slot}:user:{member.id}",
                )
                if ok:
                    sent_count += 1
            logger.info(f"[notify:promo] queued deal promo slot={slot} queued={sent_count}")
        elif club_role and not promo_enabled:
            logger.info(f"[notify:promo] auto promo DM disabled by NOTIFY_PROMO_DM_ENABLED; slot={slot}")

    state["slot"] = slot
    state["message_id"] = 0 # Больше не храним ID сообщения в канале
    _save_announce_state(state)
