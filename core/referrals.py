# -*- coding: utf-8 -*-
"""Реферальная система: персональные ссылки, статистика и начисления."""
import time
from typing import Optional

import disnake
from disnake.ext import tasks

from core.utils import CONFIG, logger, db, cur, log_discord
from modules.dc import add_dc

# ============================================================
# КОНСТАНТЫ
# ============================================================
REF_INVITE_CHANNEL_ID = 1580441626910924902   # канал «Рабочее»
REF_MIN_ALIVE_SECONDS = 3600                  # 1 час — порог зачёта
REF_REWARD_BALANCE = 50                       # 50 DC юзеру за приглашённого
REF_COOLDOWN_MIN = 15                         # таск каждые 15 минут


# ============================================================
# ИНИЦИАЛИЗАЦИЯ
# ============================================================
def init_referral_tables():
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS user_ref_links (
        user_id     INTEGER PRIMARY KEY,
        invite_code TEXT UNIQUE,
        invite_url  TEXT,
        created_at  INTEGER
    );
    """)
    db.commit()

    try:
        cols = [r[1] for r in cur.execute("PRAGMA table_info(invites)").fetchall()]
        if "ref_user_id" not in cols:
            cur.execute("ALTER TABLE invites ADD COLUMN ref_user_id INTEGER DEFAULT NULL")
            db.commit()
            logger.info("Миграция invites.ref_user_id добавлена")
    except Exception as e:
        logger.warning(f"Миграция invites.ref_user_id: {e}")


# ============================================================
# ССЫЛКИ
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
    channel = bot.get_channel(REF_INVITE_CHANNEL_ID)
    if not channel:
        try:
            channel = await bot.fetch_channel(REF_INVITE_CHANNEL_ID)
        except Exception as e:
            logger.warning(f"ensure_user_ref_link: канал {REF_INVITE_CHANNEL_ID} не найден: {e}")
            return None
    if isinstance(channel, disnake.TextChannel):
        return channel
    logger.warning(f"ensure_user_ref_link: канал {REF_INVITE_CHANNEL_ID} не текстовый")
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
# СТАТИСТИКА
# ============================================================
def _is_alive(row) -> bool:
    return row["left_at"] is None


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
# НАЧИСЛЕНИЕ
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


def get_ref_leaderboard(limit: int = 10) -> list[dict]:
    rows = cur.execute(
        """
        SELECT ref_user_id as user_id,
               COUNT(*) as total,
               SUM(CASE WHEN rewarded=1 THEN 1 ELSE 0 END) as rewarded,
               SUM(CASE WHEN is_bot=0 AND is_fake=0 AND left_at IS NULL THEN 1 ELSE 0 END) as alive
        FROM invites
        WHERE ref_user_id IS NOT NULL AND is_bot=0 AND is_fake=0
        GROUP BY ref_user_id
        ORDER BY rewarded DESC, total DESC, alive DESC
        LIMIT ?
        """, (limit,)
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["earned"] = int(d.get("rewarded") or 0) * REF_REWARD_BALANCE
        out.append(d)
    return out


def start_referral_tasks(bot):
    if not ref_reward_task.is_running():
        ref_reward_task.start(bot)
