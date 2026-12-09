# -*- coding: utf-8 -*-
"""
Ядро бонус-панели: акция дня, реферальная система (обычные + адвайтеры).
"""
import os
import json
import time
import random
import asyncio
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict

import disnake
from disnake.ext import tasks

from core.utils import (
    CONFIG, DATA_DIR, CATALOG_DIR, ADD_DIR,
    logger, db, cur, load_json, save_json,
    log_discord, get_dc_cache, activate_item,
)
from modules.dc import add_dc, remove_dc, get_user_balance, add_purchase

# ============================================================
# КОНСТАНТЫ
# ============================================================
BONUS_CHANNEL_ID       = 1557590012667891774   # канал Бонусы
REF_INVITE_CHANNEL_ID  = BONUS_CHANNEL_ID       # канал для реф-ссылок = бонус-панель
CLUB_ROLE_ID           = 1284697274655576186   # роль «Клуб»
ADVERTISER_ROLE_ID     = 1457964854441672806   # роль «Адвайтер»
SUPREME_USER_ID        = 796293832751972352    # доступ без роли

REF_MIN_ALIVE_SECONDS  = 3600                  # 1 час — порог зачёта
REF_REWARD_BALANCE     = 50                    # 50 DC юзеру за приглашённого
REF_COOLDOWN_MIN       = 15                    # таск каждые 15 мин

DEAL_PING_ROLE_ID      = 1127428607606796290   # пинг в анонсе акции
DEAL_SLOT_SECONDS      = 25 * 3600


# ============================================================
# ИНИЦИАЛИЗАЦИЯ
# ============================================================
def init_bonus_tables():
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS user_ref_links (
        user_id     INTEGER PRIMARY KEY,
        invite_code TEXT UNIQUE,
        invite_url  TEXT,
        created_at  INTEGER
    );
    CREATE TABLE IF NOT EXISTS deal_purchases (
        user_id      INTEGER NOT NULL,
        slot         INTEGER NOT NULL,
        item_key     TEXT,
        purchased_at INTEGER NOT NULL,
        PRIMARY KEY (user_id, slot)
    );
    """)
    db.commit()

    for col, ddl in [
        ("ref_user_id", "ref_user_id INTEGER DEFAULT NULL"),
    ]:
        try:
            cols = [r[1] for r in cur.execute("PRAGMA table_info(invites)").fetchall()]
            if col not in cols:
                cur.execute(f"ALTER TABLE invites ADD COLUMN {ddl}")
                db.commit()
                logger.info(f"Миграция invites.{col} добавлена")
        except Exception as e:
            logger.warning(f"Миграция invites.{col}: {e}")


# ============================================================
# РОЛИ И ДОСТУП
# ============================================================
def has_club_role(member) -> bool:
    if member is None:
        return False
    try:
        return any(r.id == CLUB_ROLE_ID for r in member.roles)
    except Exception:
        return False

def has_advertiser_role(member) -> bool:
    if member is None:
        return False
    try:
        return any(r.id == ADVERTISER_ROLE_ID for r in member.roles)
    except Exception:
        return False

def has_bonus_access(member) -> bool:
    if member is None:
        return False
    if member.id == SUPREME_USER_ID:
        return True
    return has_club_role(member) or has_advertiser_role(member)


# ============================================================
# РЕФ-ССЫЛКИ
# ============================================================
def get_user_ref_link(user_id: int) -> Optional[dict]:
    row = cur.execute(
        "SELECT * FROM user_ref_links WHERE user_id=?", (user_id,)
    ).fetchone()
    return dict(row) if row else None

def get_user_by_ref_code(code: str) -> Optional[int]:
    if not code:
        return None
    row = cur.execute(
        "SELECT user_id FROM user_ref_links WHERE invite_code=?", (code,)
    ).fetchone()
    return row["user_id"] if row else None

def _invite_code_from(code_or_url: str) -> str:
    """Достаёт invite-code из discord.gg/CODE, discord.com/invite/CODE или сырого CODE."""
    raw = (code_or_url or "").strip().rstrip("/")
    if not raw:
        return ""
    if "/" not in raw:
        return raw
    tail = raw.rsplit("/", 1)[-1]
    return tail.split("?", 1)[0].strip()


def _invite_url_shape_ok(url: str) -> bool:
    u = (url or "").strip().lower()
    return (
        u.startswith("https://discord.gg/")
        or u.startswith("https://discord.com/invite/")
        or u.startswith("https://discordapp.com/invite/")
        or u.startswith("https://discord.new/")
    )


async def _invite_alive(bot, code_or_url: str) -> bool:
    """Проверяет, что приглашение существует, если Discord это позволяет."""
    code = _invite_code_from(code_or_url)
    if not code:
        return False
    try:
        await bot.fetch_invite(code)
        return True
    except Exception:
        return False


async def _get_invite_channel(bot):
    """Канал для персональных реф-ссылок с фолбэком в бонус-панель."""
    candidates = [REF_INVITE_CHANNEL_ID, BONUS_CHANNEL_ID]
    seen = set()
    for cid in candidates:
        if not cid or cid in seen:
            continue
        seen.add(cid)
        channel = bot.get_channel(cid)
        if not channel:
            try:
                channel = await bot.fetch_channel(cid)
            except Exception as e:
                logger.warning(f"ensure_user_ref_link: канал {cid} не найден: {e}")
                continue
        if isinstance(channel, disnake.TextChannel):
            return channel
        logger.warning(f"ensure_user_ref_link: канал {cid} не текстовый")
    return None


async def _create_user_invite(channel, user_id: int):
    invite = await channel.create_invite(
        max_age=0, max_uses=0, unique=True,
        reason=f"user-ref:{user_id}",
    )
    now = int(time.time())
    cur.execute(
        "INSERT OR REPLACE INTO user_ref_links "
        "(user_id, invite_code, invite_url, created_at) "
        "VALUES (?, ?, ?, ?)",
        (user_id, invite.code, invite.url, now)
    )
    db.commit()
    logger.info(f"👥 Юзер-реф ссылка создана/обновлена: {user_id} → {invite.url}")
    return invite


async def ensure_user_ref_link(bot, user_id: int) -> Optional[dict]:
    existing = get_user_ref_link(user_id)
    if existing:
        url = (existing.get("invite_url") or "").strip()
        code = (existing.get("invite_code") or "").strip()
        # Старые/битые записи не отдаём: проверяем форму + живость и пересоздаём.
        if url and _invite_url_shape_ok(url) and await _invite_alive(bot, code or url):
            return existing
        logger.warning(f"ensure_user_ref_link: битая реф-ссылка user={user_id}, пересоздаю")

    channel = await _get_invite_channel(bot)
    if not channel:
        logger.error("ensure_user_ref_link: нет текстового канала для приглашений")
        return None

    try:
        await _create_user_invite(channel, user_id)
    except Exception as e:
        logger.exception(f"ensure_user_ref_link create_invite: {e}")
        return None

    return get_user_ref_link(user_id)


# ============================================================
# ПОДСЧЁТ РЕФ-СТАТИСТИКИ
# ============================================================
def _is_alive(row) -> bool:
    return row["left_at"] is None

def _is_valid(row) -> bool:
    joined_at = row["joined_at"] or 0
    left_at = row["left_at"]
    now = int(time.time())
    if left_at:
        return (left_at - joined_at) >= REF_MIN_ALIVE_SECONDS
    return (now - joined_at) >= REF_MIN_ALIVE_SECONDS

def _is_on_review(row) -> bool:
    joined_at = row["joined_at"] or 0
    left_at = row["left_at"]
    if not left_at:
        return False
    return (left_at - joined_at) < REF_MIN_ALIVE_SECONDS

def get_user_ref_stats(user_id: int) -> dict:
    rows = cur.execute(
        "SELECT * FROM invites WHERE ref_user_id=? AND is_bot=0 AND is_fake=0 "
        "ORDER BY joined_at DESC",
        (user_id,)
    ).fetchall()

    total = len(rows)
    rewarded = sum(1 for r in rows if r["rewarded"])
    on_review = sum(1 for r in rows if not r["rewarded"] and _is_on_review(r))
    alive = sum(1 for r in rows if _is_alive(r))

    return {
        "rows": [dict(r) for r in rows],
        "total": total,
        "rewarded": rewarded,
        "on_review": on_review,
        "alive": alive,
        "earned": rewarded * REF_REWARD_BALANCE,
    }


# ============================================================
# ТОПЫ (ОБЩИЙ)
# ============================================================
def get_top_all(limit: int = 10) -> dict:
    """Возвращает два списка: обычные и адвайтеры, собирая данные из обеих колонок."""
    rows = cur.execute("""
        SELECT 
            COALESCE(ref_user_id, advertiser_id) as inviter_id,
            COUNT(id) as total, 
            SUM(CASE WHEN rewarded=1 THEN 1 ELSE 0 END) as rewarded
        FROM invites 
        WHERE (ref_user_id IS NOT NULL OR advertiser_id IS NOT NULL) AND is_bot=0 AND is_fake=0
        GROUP BY COALESCE(ref_user_id, advertiser_id)
    """).fetchall()
    
    guild = None
    try:
        from core.bot import bot
        guild = bot.get_guild(int(CONFIG["GUILD_ID"]))
    except Exception:
        pass
        
    regular_list = []
    adv_list = []
    
    for r in rows:
        uid = r["inviter_id"]
        if not uid: continue
        rewarded = r["rewarded"]
        total = r["total"]
        
        entry = {
            "user_id": uid,
            "username": _resolve_username(guild, uid),
            "rewarded": rewarded,
            "total": total,
            "earned": rewarded * REF_REWARD_BALANCE,
        }
        
        if guild:
            member = guild.get_member(uid)
            if has_advertiser_role(member):
                adv_list.append(entry)
            else:
                regular_list.append(entry)
        else:
            regular_list.append(entry)
            
    regular_list.sort(key=lambda x: (-x["rewarded"], -x["total"]))
    adv_list.sort(key=lambda x: (-x["rewarded"], -x["total"]))
    
    return {
        "regular": regular_list[:limit],
        "advertiser": adv_list[:limit]
    }

def _resolve_username(guild, user_id: int) -> str:
    if guild is None:
        return f"@{user_id}"
    try:
        m = guild.get_member(user_id)
        if m is not None:
            return m.display_name
    except Exception:
        pass
    return f"@{user_id}"


# ============================================================
# НАЧИСЛЕНИЕ РЕФ-НАГРАД
# ============================================================
async def _pay_ref_rewards(bot):
    now = int(time.time())
    threshold = now - REF_MIN_ALIVE_SECONDS

    rows = cur.execute(
        "SELECT id, member_id, ref_user_id, joined_at, left_at FROM invites "
        "WHERE ref_user_id IS NOT NULL AND rewarded=0 AND is_bot=0 AND is_fake=0"
    ).fetchall()

    paid = 0
    for r in rows:
        joined_at = r["joined_at"] or 0
        left_at = r["left_at"]

        eligible = False
        if left_at:
            if (left_at - joined_at) >= REF_MIN_ALIVE_SECONDS:
                eligible = True
        else:
            if joined_at <= threshold:
                eligible = True

        if not eligible:
            continue

        uid = r["ref_user_id"]
        try:
            await add_dc(
                uid, REF_REWARD_BALANCE,
                f"Реф-награда за #{r['member_id']}",
                notify=True, log=False,
                to_clan_pool=False,
            )

            try:
                from clan.core import add_clan_contribution
                await add_clan_contribution(uid, REF_REWARD_BALANCE, f"Реф: {r['member_id']}")
            except Exception as e:
                logger.warning(f"ref clan contribution: {e}")

            cur.execute("UPDATE invites SET rewarded=1 WHERE id=?", (r["id"],))
            db.commit()
            paid += 1

            await log_discord(
                title="👥 Реф-награда",
                description=(
                    f"> **Юзер:** <@{uid}>\n"
                    f"> **Приглашённый:** <@{r['member_id']}>\n"
                    f"> **Баланс:** `+{REF_REWARD_BALANCE} DC`\n"
                    f"> **В копилку:** `+{REF_REWARD_BALANCE} DC`"
                ),
                color=0x2ecc71,
                channel_id=CONFIG["LOG_TICKET_CHANNEL_ID"]
            )
        except Exception as e:
            logger.warning(f"_pay_ref_rewards {uid}: {e}")

    if paid:
        logger.info(f"👥 Реф-награды: {paid} × {REF_REWARD_BALANCE} DC")


@tasks.loop(minutes=REF_COOLDOWN_MIN)
async def ref_reward_task(bot):
    await bot.wait_until_ready()
    try:
        await _pay_ref_rewards(bot)
    except Exception as e:
        logger.exception(f"ref_reward_task: {e}")


# ============================================================
# АНОНС АКЦИИ ДНЯ (РАССЫЛКА В ЛС)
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
        title="Новая скидка на товар!",
        description=(
            f"> Сейчас проходит скидка на товар - **{name}**.\n"
            f"Цена по скидке - **{new_price} DC**. Цена без скидки - **{original} DC**.\n\n"
            f"Хочешь купить? Жми на кнопку ниже!\n\n"
            f"`Следующее обновление акции через день!`"
        ),
        color=6776679,
    )
    embed.set_image(url=DEAL_ANNOUNCE_IMG)
    return embed

def current_deal_slot() -> int:
    return int(time.time() // DEAL_SLOT_SECONDS)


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
    slot = int(time.time() // DEAL_SLOT_SECONDS)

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

    from bonus.views import DealDMView

    embed = build_deal_dm_embed(deal)
    view = DealDMView()

    # Рассылка в ЛС только тем, у кого есть роль Club
    guild = bot.get_guild(int(CONFIG["GUILD_ID"]))
    if guild:
        club_role = guild.get_role(CLUB_ROLE_ID)
        if club_role:
            logger.info(f"🔥 Начинаю рассылку акции дня в ЛС клубным (слот {slot})")
            success_count = 0
            for member in club_role.members:
                if member.bot:
                    continue
                try:
                    await member.send(embed=embed, view=view)
                    success_count += 1
                    await asyncio.sleep(1.0) # Задержка, чтобы Discord не выдал Rate Limit
                except disnake.Forbidden:
                    pass # У пользователя закрыты ЛС
                except Exception as e:
                    logger.warning(f"Ошибка отправки ЛС {member.id}: {e}")

            logger.info(f"🔥 Рассылка акции дня завершена. Отправлено: {success_count} чел.")

    state["slot"] = slot
    state["message_id"] = 0 # Больше не храним ID сообщения в канале
    _save_announce_state(state)


# ============================================================
# ЗАПУСК ТАСКОВ
# ============================================================
def start_bonus_tasks(bot):
    if not ref_reward_task.is_running():
        ref_reward_task.start(bot)
