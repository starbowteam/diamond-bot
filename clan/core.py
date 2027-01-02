# -*- coding: utf-8 -*-
"""Ядро клановой лиги: БД, налог, вход, распределение, выплата, отчёт."""
import os
import time
import math
import asyncio
import random
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Tuple

import disnake

from core.utils import (
    CONFIG, DATA_DIR, ADD_DIR, FILES, logger, db, cur,
    load_json, save_json, log_discord, now_ts,
    get_dc_cache, save_dc_cache, update_user_roles,
)

# ============================================================
# КОНСТАНТЫ ЛИГИ
# ============================================================
MSK = timezone(timedelta(hours=3))

CLUB_ROLE_ID    = 1284697274655576186

MIN_BALANCE     = 45

HARD_EXCLUDED_USERS = {
    1124040555240898631,
}

EXCLUDE_FROM_CLAN = HARD_EXCLUDED_USERS

CLAN_CYCLE_DAYS = 30
PAYOUT_DAY      = 1
PAYOUT_HOUR_MSK = 0
PAYOUT_MINUTE   = 0

CLAN_POOL_THRESHOLD = 100
CLAN_POOL_SMALL     = 1.00
CLAN_POOL_BIG       = 1.00

CREATOR_ID = 796293832751972352

def clan_cut(amount: int) -> int:
    if amount <= 0:
        return 0
    return int(amount * 1.00)

# 👇 НОВЫЕ МНОЖИТЕЛИ (Топ-1 = 7, Топ-2 = 5, Топ-3 = 3)
TOP_BONUSES = [7.00, 5.00, 3.00]

MIN_CONTRIB_FOR_PAYOUT = 50

REPORT_DM_USER_ID = 796293832751972352

DAILY_CLAN_LIMIT = 10**12  # лимит убран

IMG_STRIPE = ("https://cdn.discordapp.com/attachments/1527006158282555412/"
              "1537851307757539390/image.png?ex=6abdd8e3&is=6abc8763&"
              "hm=103c4a69ce7a0e770b41ad99b7b1fcfab93163979bbe3f15b435645bcbb7e098&")

EMBEDS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "embeds")

# ============================================================
# НАЗВАНИЯ СЕЗОНОВ
# ============================================================
SEASON_NAMES = {
    1: "Первая огранка",
    2: "Высокое давление",
    3: "Чистый карат",
    4: "Острый блеск",
    5: "Холодный лёд",
    6: "Идеальная грань",
    7: "Чистый свет",
    8: "Чёрный алмаз",
    9: "Вечный алмаз",
}

SEASON_WINNER_ROLES = {
    1: 1582790762154696916,
    2: 1582790810900897792,
    3: 1582790854584836217,
    4: 1582793998848893058,
    5: 1582794017203298334,
    6: 1582794017912131604,
    7: 1582794018570637453,
    8: 1582794019287867432,
    9: 1582794020285845776,
}

# Роли кланов (новый сезон)
CLAN_ROLE_CRYSTALLIZATION = 1551280425312194650  # Алмаз — Кристализация
CLAN_ROLE_AMETHYST = 1552707675257831525          # Аметист — Аметистизация
LEGACY_CLAN_ROLE = 1552707025723465838            # Старый 3-й клан (расформировывается)

# Распределение наград
WINNER_CLAN_SHARE = 0.65
LOSER_CLAN_SHARE = 0.35
TOP3_BONUS_POOL = 0.15  # доля клана на бонусы топ-3
TOP3_SPLIT = [0.50, 0.30, 0.20]  # внутри бонусного фонда
LEADER_BOOST = 0.10  # +10% к выплате лидера (топ-1)

# Цель дня / механики
DAILY_GOAL_DC = 500
DAILY_GOAL_BONUS_POINTS = 100
STREAK_DAYS_REQUIRED = 3
STREAK_BONUS_PCT = 0.10
STREAK_BONUS_CAP = 0.10
CLUTCH_DAY_MULT = 1.5


def get_season_name(number: int) -> str:
    if number in SEASON_NAMES:
        return SEASON_NAMES[number]
    return f"Сезон {number}"


def get_season_title(number: int) -> str:
    if number in SEASON_NAMES:
        return f"Сезон {number} · {SEASON_NAMES[number]}"
    return f"Сезон {number}"


# ============================================================
# КЛАНЫ
# ============================================================
CLANS_DATA = [
    {
        "id": 1,
        "name": "Аметистизация",
        "emoji": "💜",
        "role_id": 1552707675257831525,
        "color": 0xb47ee5,
        "color_dark": 0x7a4bb3,
        "fa_icon": "fa-star",
        "description": "Аметистовый клан. Холодный фокус, давление и точный удар.",
    },
    {
        "id": 3,
        "name": "Кристализация",
        "emoji": "💎",
        "role_id": 1551280425312194650,
        "color": 0x8799ae,
        "color_dark": 0xd7e3f2,
        "fa_icon": "fa-gem",
        "description": "Алмазный клан. Чистота формы, дисциплина и сила под давлением.",
    },
]

# Легаси-клан (v1), не участвует в сезоне
LEGACY_CLANS_DATA = [
    {
        "id": 2,
        "name": "Сияние",
        "emoji": "✨",
        "role_id": 1552707025723465838,
        "color": 0xaa8ae7,
        "color_dark": 0x582189,
        "fa_icon": "fa-star",
        "description": "Легаси-клан v1.",
    },
]

ACTIVE_CLAN_IDS = (1, 3)


# ============================================================
# ИНИЦИАЛИЗАЦИЯ
# ============================================================
def init_clan_core():
    for c in CLANS_DATA + LEGACY_CLANS_DATA:
        cur.execute(
            "INSERT OR IGNORE INTO clans (id, name, emoji, role_id, color, description) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (c["id"], c["name"], c["emoji"], c["role_id"], c["color"], c["description"])
        )
        cur.execute(
            "UPDATE clans SET name=?, emoji=?, role_id=?, color=?, description=? WHERE id=?",
            (c["name"], c["emoji"], c["role_id"], c["color"], c["description"], c["id"])
        )
    cur.execute("""
        CREATE TABLE IF NOT EXISTS clan_daily_limit (
            user_id  INTEGER,
            date     TEXT,
            amount   INTEGER DEFAULT 0,
            PRIMARY KEY (user_id, date)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS clan_points_bonus (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            cycle_id  INTEGER,
            clan_id   INTEGER,
            user_id   INTEGER DEFAULT 0,
            day       TEXT,
            kind      TEXT,
            points    INTEGER DEFAULT 0,
            ts        INTEGER
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS clan_day_state (
            cycle_id  INTEGER,
            day       TEXT,
            leader_clan_id INTEGER,
            PRIMARY KEY (cycle_id, day)
        )
    """)
    db.commit()
    cleanup_excluded_users()
    ensure_active_cycle()
    
    # Принудительно даем создателю 1-й клан, если его нет или он вылетел
    try:
        from core.utils import get_dc_cache
        if not get_user_clan(CREATOR_ID):
            cur.execute(
                "INSERT OR REPLACE INTO clan_members (user_id, clan_id, joined_at, left_at, cycle_joined) VALUES (?, ?, ?, NULL, ?)", 
                (CREATOR_ID, 1, int(time.time()), 0)
            )
            db.commit()
            logger.info("👑 Создатель принудительно добавлен в клан Мультяшности.")
    except Exception as e:
        logger.warning(f"Force assign creator: {e}")


def ensure_active_cycle() -> Optional[dict]:
    cycle = get_current_cycle()
    if cycle:
        logger.info(
            f"Клан-лига: идёт {get_season_title(cycle['number'])} "
            f"до {datetime.fromtimestamp(cycle['ends_at'], MSK):%d.%m.%Y %H:%M}"
        )
        return cycle

    logger.warning("Клан-лига: активного сезона не было — запускаю автоматически")
    cycle = start_new_cycle()
    return cycle


def cleanup_excluded_users() -> dict:
    if not HARD_EXCLUDED_USERS:
        return {}

    report = {}

    for uid in HARD_EXCLUDED_USERS:
        contrib_rows = cur.execute(
            "SELECT cycle_id, clan_id, amount FROM clan_contributions WHERE user_id=?",
            (uid,)
        ).fetchall()

        if contrib_rows:
            total = sum(r["amount"] for r in contrib_rows)
            count = len(contrib_rows)
            cycles = sorted(set(r["cycle_id"] for r in contrib_rows))
            clans = sorted(set(r["clan_id"] for r in contrib_rows))
            report[uid] = {
                "sum": total,
                "count": count,
                "cycles": cycles,
                "clans": clans,
            }

        cur.execute("DELETE FROM clan_contributions WHERE user_id=?", (uid,))
        cur.execute("DELETE FROM clan_payouts WHERE user_id=?", (uid,))
        cur.execute(
            "UPDATE clan_members SET left_at=? WHERE user_id=? AND left_at IS NULL",
            (int(time.time()), uid)
        )

    db.commit()

    for uid, data in report.items():
        clan_names = []
        for cid in data["clans"]:
            c = get_clan(cid)
            if c:
                clan_names.append(f"{c['emoji']} {c['name']}")
        logger.warning(
            f"🧹 Cleanup user {uid}: удалено вкладов на {data['sum']} DC "
            f"({data['count']} шт.) из кланов: {', '.join(clan_names) or '—'}"
        )

    return report


def is_hard_excluded(user_id: int) -> bool:
    return user_id in HARD_EXCLUDED_USERS


def cleanup_specific_user(user_id: int) -> dict:
    contrib_rows = cur.execute(
        "SELECT cycle_id, clan_id, amount, reason, ts FROM clan_contributions WHERE user_id=?",
        (user_id,)
    ).fetchall()

    total = sum(r["amount"] for r in contrib_rows) if contrib_rows else 0
    count = len(contrib_rows)

    by_clan = {}
    by_cycle = {}
    for r in contrib_rows:
        by_clan[r["clan_id"]] = by_clan.get(r["clan_id"], 0) + r["amount"]
        by_cycle[r["cycle_id"]] = by_cycle.get(r["cycle_id"], 0) + r["amount"]

    cur.execute("DELETE FROM clan_contributions WHERE user_id=?", (user_id,))
    cur.execute("DELETE FROM clan_payouts WHERE user_id=?", (user_id,))
    cur.execute(
        "UPDATE clan_members SET left_at=? WHERE user_id=? AND left_at IS NULL",
        (int(time.time()), user_id)
    )
    db.commit()

    clan_stats = []
    for cid, amount in by_clan.items():
        c = get_clan(cid)
        if c:
            clan_stats.append({
                "clan": f"{c['emoji']} {c['name']}",
                "amount": amount,
            })

    cycle_stats = []
    for cyc_id, amount in by_cycle.items():
        cycle_row = cur.execute("SELECT number FROM clan_cycle WHERE id=?", (cyc_id,)).fetchone()
        cycle_num = cycle_row["number"] if cycle_row else "?"
        cycle_stats.append({
            "cycle": f"Сезон #{cycle_num}",
            "amount": amount,
        })

    return {
        "user_id": user_id,
        "total": total,
        "count": count,
        "by_clan": clan_stats,
        "by_cycle": cycle_stats,
    }


# ============================================================
# ДНЕВНОЙ ЛИМИТ ВКЛАДА
# ============================================================
def _get_today_str() -> str:
    return datetime.now(MSK).strftime("%Y-%m-%d")


def _get_daily_contributed(user_id: int) -> int:
    row = cur.execute(
        "SELECT amount FROM clan_daily_limit WHERE user_id=? AND date=?",
        (user_id, _get_today_str())
    ).fetchone()
    return row["amount"] if row else 0


def _add_daily_contributed(user_id: int, amount: int):
    today = _get_today_str()
    cur.execute("""
        INSERT INTO clan_daily_limit (user_id, date, amount)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id, date) DO UPDATE SET amount = amount + ?
    """, (user_id, today, amount, amount))
    db.commit()


def get_remaining_daily_limit(user_id: int) -> int:
    return 10**12  # лимит убран


# ============================================================
# КЛАНЫ — доступ
# ============================================================
def get_clan(clan_id: int) -> Optional[dict]:
    row = cur.execute("SELECT * FROM clans WHERE id=?", (clan_id,)).fetchone()
    return dict(row) if row else None


def get_clan_by_role(role_id: int) -> Optional[dict]:
    row = cur.execute("SELECT * FROM clans WHERE role_id=?", (role_id,)).fetchone()
    return dict(row) if row else None


def get_all_clans(include_legacy: bool = False) -> List[dict]:
    if include_legacy:
        rows = cur.execute("SELECT * FROM clans ORDER BY id").fetchall()
    else:
        rows = cur.execute("SELECT * FROM clans WHERE id IN (1,3) ORDER BY id").fetchall()
    return [dict(r) for r in rows]


def get_active_clans() -> List[dict]:
    return get_all_clans(include_legacy=False)


# ============================================================
# СОСТАВ КЛАНА
# ============================================================
def get_user_clan(user_id: int) -> Optional[dict]:
    if is_hard_excluded(user_id):
        return None

    row = cur.execute(
        "SELECT clan_id FROM clan_members WHERE user_id=? AND left_at IS NULL",
        (user_id,)
    ).fetchone()
    if not row:
        return None
    return get_clan(row["clan_id"])


def is_club_member(guild: disnake.Guild, user_id: int) -> bool:
    member = guild.get_member(user_id)
    if not member:
        return False
    return any(r.id == CLUB_ROLE_ID for r in member.roles)


def _get_clan_stats() -> List[Tuple[dict, int, int]]:
    result = []
    for c in get_all_clans():
        members = cur.execute(
            "SELECT user_id FROM clan_members WHERE clan_id=? AND left_at IS NULL",
            (c["id"],)
        ).fetchall()
        filtered = [m for m in members if not is_hard_excluded(m["user_id"])]
        count = len(filtered)
        total_bal = 0
        for m in filtered:
            b = cur.execute("SELECT balance FROM dc_cache WHERE user_id=?", (m["user_id"],)).fetchone()
            if b:
                total_bal += b["balance"]
        result.append((c, count, total_bal))
    return result


def clan_role_needs_fix(member, clan: dict) -> bool:
    if member is None:
        return False

    target_id = clan["role_id"]
    member_role_ids = {r.id for r in member.roles}

    if target_id not in member_role_ids:
        return True

    alien = {c["role_id"] for c in get_all_clans()} - {target_id}
    return bool(alien & member_role_ids)


async def enforce_clan_role(member, clan: dict) -> Optional[str]:
    if member is None:
        return None

    guild = member.guild
    target = guild.get_role(clan["role_id"])
    alien_roles = []

    for c in get_all_clans():
        if c["id"] == clan["id"]:
            continue
        role = guild.get_role(c["role_id"])
        if role is not None and role in member.roles:
            alien_roles.append(role)

    changed = None

    for role in alien_roles:
        try:
            await member.remove_roles(role, reason="Клан-лига: это не его клан")
            changed = "removed"
            logger.info(f"➖ Снята чужая роль клана у {member.id}: {role.id}")
        except Exception as e:
            logger.warning(f"❌ НЕ СНЯТЬ чужую роль клана {role.id} у {member.id}: {e}")

    if target is not None and target not in member.roles:
        try:
            await member.add_roles(target, reason="Клан-лига: роль клана")
            changed = "fixed" if changed else "added"
            logger.info(f"➕ Выдана роль клана {member.id}: {target.id}")
        except Exception as e:
            logger.warning(f"❌ НЕ ВЫДАТЬ роль клана {target.id} участнику {member.id}: {e}")

    return changed


def assign_user_to_clan(user_id: int, guild: disnake.Guild) -> Optional[dict]:
    if get_user_clan(user_id):
        return None

    member = guild.get_member(user_id)
    if not member:
        return None

    block = clan_block_reason(guild, user_id)
    if block:
        logger.info(f"Клан не выдан {user_id}: {block}")
        return None

    stats = _get_clan_stats()
    stats.sort(key=lambda x: (x[1], x[2]))
    target_clan = stats[0][0]

    cycle = get_current_cycle()
    cycle_id = cycle["id"] if cycle else 0

    cur.execute(
        "INSERT OR REPLACE INTO clan_members (user_id, clan_id, joined_at, left_at, cycle_joined) "
        "VALUES (?, ?, ?, NULL, ?)",
        (user_id, target_clan["id"], int(time.time()), cycle_id)
    )
    db.commit()

    role = guild.get_role(target_clan["role_id"])
    if role and role not in member.roles:
        try:
            asyncio.create_task(enforce_clan_role(member, target_clan))
        except Exception as e:
            logger.warning(f"assign role {role.id}: {e}")

    asyncio.create_task(send_welcome_dm(member, target_clan))

    asyncio.create_task(log_discord(
        title=f"{target_clan['emoji']} Новый участник клана",
        description=(
            f"> **Клан:** {target_clan['emoji']} **{target_clan['name']}**\n"
            f"> **Участник:** {member.mention} (`{member.id}`)"
        ),
        color=target_clan["color"],
        channel_id=CONFIG["LOG_TICKET_CHANNEL_ID"]
    ))

    return target_clan


async def try_auto_assign_clan(user_id: int) -> Optional[dict]:
    try:
        from core.bot import bot
    except Exception as e:
        logger.warning(f"try_auto_assign_clan: нет бота ({e})")
        return None

    guild = bot.get_guild(int(CONFIG["GUILD_ID"]))
    if not guild:
        return None

    try:
        clan = assign_user_to_clan(user_id, guild)
    except Exception as e:
        logger.warning(f"try_auto_assign_clan {user_id}: {e}")
        return None

    if clan:
        logger.info(
            f"👑 Автовыдача клана: {user_id} → {clan['emoji']} {clan['name']}"
        )
    return clan


# ============================================================
# ЖЁСТКАЯ ПЕРЕСБОРКА КЛАНОВ
# ============================================================
async def strip_all_clan_roles(guild: disnake.Guild) -> dict:
    clans = get_all_clans()
    clan_role_ids = {c["role_id"] for c in clans}

    stripped = 0
    errors = 0

    for member in guild.members:
        if member.bot:
            continue

        own = [r for r in member.roles if r.id in clan_role_ids]
        if not own:
            continue

        try:
            await member.remove_roles(*own, reason="Клан-лига: полная пересборка")
            stripped += 1
        except Exception as e:
            errors += 1
            logger.warning(
                f"❌ НЕ СНЯТЬ роли клана у {member.id} ({[r.id for r in own]}): {e}"
            )
        await asyncio.sleep(0.1)

    cur.execute(
        "UPDATE clan_members SET left_at=? WHERE left_at IS NULL",
        (int(time.time()),)
    )
    db.commit()

    logger.info(f"Пересборка: роли сняты у {stripped} чел., ошибок {errors}")
    return {"stripped": stripped, "errors": errors}


async def rebuild_clans_random(guild: disnake.Guild) -> dict:
    stripped = await strip_all_clan_roles(guild)

    eligible = []
    skipped = 0

    for member in guild.members:
        if member.bot:
            continue
        if not any(r.id == CLUB_ROLE_ID for r in member.roles):
            continue

        block = clan_block_reason(guild, member.id)
        if block:
            skipped += 1
            logger.info(f"Пересборка: {member.id} мимо — {block}")
            continue

        eligible.append(member)

    random.shuffle(eligible)

    clans = get_all_clans()
    cycle = get_current_cycle()
    cycle_id = cycle["id"] if cycle else 0
    now = int(time.time())

    assigned = 0
    role_errors = 0
    distribution = {c["name"]: 0 for c in clans}

    for idx, member in enumerate(eligible):
        clan = clans[idx % len(clans)]
        distribution[clan["name"]] += 1

        cur.execute(
            "INSERT OR REPLACE INTO clan_members "
            "(user_id, clan_id, joined_at, left_at, cycle_joined) "
            "VALUES (?, ?, ?, NULL, ?)",
            (member.id, clan["id"], now, cycle_id)
        )

        try:
            await enforce_clan_role(member, clan)
        except Exception as e:
            role_errors += 1
            logger.warning(f"rebuild role {member.id}: {e}")

        assigned += 1
        await asyncio.sleep(0.15)

    db.commit()

    moved = resync_contribution_clans()

    logger.info(
        f"🎲 Пересборка кланов: снято у {stripped['stripped']}, "
        f"роздано {assigned}, мимо {skipped}, вкладов перенесено {moved}, "
        f"расклад: {distribution}"
    )

    return {
        "stripped": stripped["stripped"],
        "strip_errors": stripped["errors"],
        "assigned": assigned,
        "skipped": skipped,
        "moved": moved,
        "role_errors": role_errors,
        "distribution": distribution,
    }


def distribute_all_club_members(guild: disnake.Guild) -> Dict[str, int]:
    assigned = 0
    skipped = 0
    excluded = 0
    repaired = 0

    cleanup_excluded_users()

    for member in guild.members:
        if member.bot:
            continue
        if not any(r.id == CLUB_ROLE_ID for r in member.roles):
            continue
        if is_hard_excluded(member.id):
            excluded += 1
            continue

        user_clan = get_user_clan(member.id)
        if user_clan:
            if clan_role_needs_fix(member, user_clan):
                try:
                    asyncio.create_task(enforce_clan_role(member, user_clan))
                    repaired += 1
                    logger.info(
                        f"♻️ Чиню роли клана: {member.id} → {user_clan['name']}"
                    )
                except Exception as e:
                    logger.warning(f"repair clan role {member.id}: {e}")
            else:
                skipped += 1
            continue

        result = assign_user_to_clan(member.id, guild)
        if result:
            assigned += 1

    max_iter = 500
    while max_iter > 0:
        max_iter -= 1
        stats = _get_clan_stats()
        stats.sort(key=lambda x: x[1])
        smallest = stats[0]
        largest = stats[-1]
        diff = largest[1] - smallest[1]
        if diff <= 1:
            break

        members_big = cur.execute(
            "SELECT user_id FROM clan_members WHERE clan_id=? AND left_at IS NULL "
            "ORDER BY joined_at DESC LIMIT 1",
            (largest[0]["id"],)
        ).fetchone()
        if not members_big:
            break
        moved_uid = members_big["user_id"]

        if is_hard_excluded(moved_uid):
            break

        cur.execute(
            "UPDATE clan_members SET clan_id=? WHERE user_id=?",
            (smallest[0]["id"], moved_uid)
        )
        db.commit()

        moved_member = guild.get_member(moved_uid)
        if moved_member:
            new_clan = get_clan(smallest[0]["id"])
            if new_clan:
                try:
                    asyncio.create_task(enforce_clan_role(moved_member, new_clan))
                    logger.info(
                        f"🔀 Ребаланс: {moved_uid} → {new_clan['emoji']} {new_clan['name']}"
                    )
                except Exception as e:
                    logger.warning(f"rebalance role {moved_uid}: {e}")

        assigned += 1

    moved = resync_contribution_clans()

    logger.info(
        f"Распределение кланов: assigned={assigned}, repaired={repaired}, "
        f"skipped={skipped}, excluded={excluded}, вкладов перенесено={moved}"
    )
    return {
        "assigned": assigned,
        "repaired": repaired,
        "skipped": skipped,
        "excluded": excluded,
        "moved": moved,
    }


# ============================================================
# УСЛОВИЯ НАХОЖДЕНИЯ В КЛАНЕ
# ============================================================
INACTIVE_DAYS_LIMIT = 30


def clan_block_reason(guild: disnake.Guild, user_id: int) -> Optional[str]:
    if user_id == CREATOR_ID:
        return None
    if is_hard_excluded(user_id):
        return "жёсткое исключение"

    row = cur.execute(
        "SELECT balance, last_active_ts FROM dc_cache WHERE user_id=?",
        (user_id,)
    ).fetchone()
    balance = (row["balance"] or 0) if row else 0
    last_active = (row["last_active_ts"] or 0) if row else 0

    if balance < MIN_BALANCE:
        return f"баланс меньше {MIN_BALANCE} DC"

    member = guild.get_member(user_id)
    if not member:
        return "нет на сервере"
    if not any(r.id == CLUB_ROLE_ID for r in member.roles):
        return "нет роли покупателя (нет отзывов)"

    if last_active > 0:
        days_afk = (int(time.time()) - last_active) // 86400
        if days_afk >= INACTIVE_DAYS_LIMIT:
            return f"нет действий {days_afk} дн."

    return None


async def prune_ineligible_clan_members(guild: disnake.Guild) -> dict:
    now = int(time.time())
    checked = 0
    removed = []
    seeded = 0
    total_removed_dc = 0

    cycle = get_current_cycle()
    cycle_id = cycle["id"] if cycle else 0

    for c in get_all_clans():
        rows = cur.execute(
            "SELECT user_id FROM clan_members WHERE clan_id=? AND left_at IS NULL",
            (c["id"],)
        ).fetchall()

        for r in rows:
            uid = r["user_id"]
            if uid == CREATOR_ID:
                continue
            if is_hard_excluded(uid):
                continue

            checked += 1

            row = cur.execute(
                "SELECT last_active_ts FROM dc_cache WHERE user_id=?", (uid,)
            ).fetchone()
            if row is None or (row["last_active_ts"] or 0) <= 0:
                d = get_dc_cache(uid)
                d["last_active_ts"] = now
                save_dc_cache(uid, d)
                seeded += 1
                continue

            reason = clan_block_reason(guild, uid)
            if not reason:
                continue

            contrib = 0
            if cycle_id:
                r_c = cur.execute(
                    "SELECT COALESCE(SUM(amount), 0) AS s FROM clan_contributions "
                    "WHERE cycle_id=? AND user_id=?",
                    (cycle_id, uid)
                ).fetchone()
                contrib = r_c["s"] or 0

            cur.execute(
                "UPDATE clan_members SET left_at=? WHERE user_id=? AND left_at IS NULL",
                (now, uid)
            )

            if cycle_id and contrib > 0:
                cur.execute(
                    "DELETE FROM clan_contributions WHERE cycle_id=? AND user_id=?",
                    (cycle_id, uid)
                )
                total_removed_dc += contrib

            db.commit()

            member = guild.get_member(uid)
            role = guild.get_role(c["role_id"])
            if role and member and role in member.roles:
                try:
                    await member.remove_roles(role, reason=f"Клан-лига: {reason}")
                except Exception as e:
                    logger.warning(f"prune remove role {uid}: {e}")

            removed.append({
                "user_id": uid,
                "clan": c["name"],
                "reason": reason,
                "contrib": contrib,
            })

            asyncio.create_task(log_discord(
                title="🚪 Исключён из клана",
                description=(
                    f"> **Участник:** <@{uid}> (`{uid}`)\n"
                    f"> **Клан:** {c['emoji']} **{c['name']}**\n"
                    f"> **Причина:** {reason}\n"
                    f"> **Вклад унесён из копилки:** `{contrib} DC`"
                ),
                color=0xff6600,
                channel_id=CONFIG["LOG_TICKET_CHANNEL_ID"]
            ))

            await asyncio.sleep(0.25)

    if seeded:
        logger.info(f"Чистка клана: {seeded} юзерам проставлен старт отсчёта активности")

    logger.info(
        f"Чистка клана: проверено {checked}, исключено {len(removed)}, "
        f"вкладов вычищено на {total_removed_dc} DC"
    )

    return {
        "checked": checked,
        "removed": len(removed),
        "seeded": seeded,
        "removed_dc": total_removed_dc,
        "users": removed,
    }


# ============================================================
# ПЕРЕСЧЁТ И ОБНОВЛЕНИЕ КЛАНОВ
# ============================================================
async def recalculate_clan_league(guild: disnake.Guild) -> dict:
    counts = load_json(FILES["review_counts"], {}) or {}

    stats = {
        "roles_checked": 0,
        "roles_errors": 0,
        "members_checked": 0,
        "removed": 0,
        "seeded": 0,
        "assigned": 0,
        "repaired": 0,
        "skipped": 0,
        "excluded": 0,
        "moved": 0,
        "removed_dc": 0,
    }

    for member in guild.members:
        if member.bot:
            continue
        cnt = int(counts.get(str(member.id), 0) or 0)
        if cnt <= 0:
            continue
        try:
            await update_user_roles(member, cnt, keep_pka=True)
            stats["roles_checked"] += 1
        except Exception as e:
            stats["roles_errors"] += 1
            logger.warning(f"recalculate_clan_league roles {member.id}: {e}")
        await asyncio.sleep(0.15)

    pruned = await prune_ineligible_clan_members(guild)
    stats["members_checked"] = pruned["checked"]
    stats["removed"] = pruned["removed"]
    stats["seeded"] = pruned["seeded"]
    stats["removed_dc"] = pruned.get("removed_dc", 0)

    dist = distribute_all_club_members(guild)
    stats["assigned"] = dist["assigned"]
    stats["repaired"] = dist.get("repaired", 0)
    stats["skipped"] = dist["skipped"]
    stats["excluded"] = dist.get("excluded", 0)
    stats["moved"] = dist.get("moved", 0)

    logger.info(f"Обновление кланов: {stats}")
    return stats


# ============================================================
# ЦИКЛ
# ============================================================
def get_current_cycle() -> Optional[dict]:
    row = cur.execute(
        "SELECT * FROM clan_cycle WHERE state='active' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return dict(row) if row else None


def get_any_last_cycle() -> Optional[dict]:
    row = cur.execute("SELECT * FROM clan_cycle ORDER BY id DESC LIMIT 1").fetchone()
    return dict(row) if row else None


def start_new_season_manual(force_number: Optional[int] = None, force_new: bool = False) -> dict:
    """Запуск нового сезона вручную (кнопка 'Начало новой клановой лиги')."""
    existing = get_current_cycle()
    if existing and not force_new:
        logger.info("Клан-лига: start_new_season_manual пропущен — активный сезон уже есть")
        return existing
    if existing and force_new:
        cur.execute("UPDATE clan_cycle SET state='finished', ends_at=? WHERE id=? AND state='active'", (int(time.time()), existing["id"]))
        db.commit()

    now_ts_val = int(time.time())
    ends_at = _next_payout_ts()
    if force_number is not None:
        number = int(force_number)
    else:
        last = get_any_last_cycle()
        number = (last["number"] + 1) if last else 1
    cur.execute(
        "INSERT INTO clan_cycle (number, started_at, ends_at, state) "
        "VALUES (?, ?, ?, 'active')",
        (number, now_ts_val, ends_at)
    )
    db.commit()
    cycle = get_current_cycle()
    logger.info(f"Клан-лига: ручной старт {get_season_title(number)} до {datetime.fromtimestamp(ends_at, MSK)}")
    return cycle


async def start_league_v2(guild: disnake.Guild, bot) -> dict:
    """Запуск нового сезона кланов: закрыть v1, перераспределить 3-й клан в 2 клана, старт сезона 1."""
    result = {
        "closed_v1": False,
        "redistributed": 0,
        "removed_legacy_roles": 0,
        "season_number": None,
        "errors": 0,
    }

    # 1) Закрыть активный сезон (v1) и посчитать выплаты
    cycle = get_current_cycle()
    if cycle:
        # close_cycle_and_pay планирует автозапуск через 5 минут — поэтому делаем закрытие сами
        # но чтобы не дублировать сложную логику, используем close_cycle_and_pay и потом отменим автозапуск
        # проще: пометим цикл finished после close_cycle_and_pay? Нет.
        # Безопасный путь: вызываем close_cycle_and_pay, затем стартуем новый вручную (он будет последним).
        try:
            closed = await close_cycle_and_pay(bot)
            result["closed_v1"] = bool(closed)
        except Exception as e:
            logger.exception(f"start_league_v2 close_cycle: {e}")
            result["errors"] += 1
        # даём таскам время на отправку
        await asyncio.sleep(2)

    # 2) Снять роли легаси-клана и перераспределить участников в 2 активных клана
    legacy_role = guild.get_role(LEGACY_CLAN_ROLE)
    role_by_clan = {1: guild.get_role(CLAN_ROLE_AMETHYST), 3: guild.get_role(CLAN_ROLE_CRYSTALLIZATION)}
    active_ids = [1, 3]

    # Участники с легаси-ролью
    legacy_members = list(legacy_role.members) if legacy_role else []
    # Также люди, которые в DB в клане 2
    rows = cur.execute("SELECT user_id FROM clan_members WHERE clan_id=2 AND left_at IS NULL").fetchall()
    legacy_ids = {m.id for m in legacy_members} | {r["user_id"] for r in rows}

    for uid in legacy_ids:
        if is_hard_excluded(uid):
            continue
        member = guild.get_member(uid)
        if member is None:
            try:
                member = await guild.fetch_member(uid)
            except Exception:
                member = None
        if not member:
            continue
        try:
            # снять все клановые роли
            to_remove = [r for r in [legacy_role, role_by_clan.get(1), role_by_clan.get(3)] if r and r in member.roles]
            if to_remove:
                await member.remove_roles(*to_remove, reason="Перераспределение кланов")
                result["removed_legacy_roles"] += 1
            # назначить в один из 2 активных кланов (балансировка по кол-ву)
            c1 = get_clan_members_count(1)
            c3 = get_clan_members_count(3)
            target_id = 1 if c1 <= c3 else 3
            # если равны — случайно
            if c1 == c3:
                target_id = random.choice([1, 3])
            target_role = role_by_clan.get(target_id)
            if target_role and target_role not in member.roles:
                await member.add_roles(target_role, reason="Назначение в клан нового сезона")
            # обновить DB
            cur.execute("UPDATE clan_members SET left_at=? WHERE user_id=? AND left_at IS NULL", (int(time.time()), uid))
            cur.execute(
                "INSERT OR REPLACE INTO clan_members (user_id, clan_id, joined_at, left_at, cycle_joined) VALUES (?, ?, ?, NULL, ?)",
                (uid, target_id, int(time.time()), 0)
            )
            db.commit()
            result["redistributed"] += 1
        except Exception as e:
            logger.warning(f"start_league_v2 redistribute {uid}: {e}")
            result["errors"] += 1

    # 3) Снять легаси-роль у всех оставшихся (на всякий)
    if legacy_role:
        for member in list(legacy_role.members):
            try:
                await member.remove_roles(legacy_role, reason="Удаление легаси-клана")
                result["removed_legacy_roles"] += 1
            except Exception:
                result["errors"] += 1

    # 4) Всегда запускаем новый сезон Лиги 2.0 с номера 1
    await asyncio.sleep(1)
    cycle = start_new_season_manual(force_number=1, force_new=True)
    result["season_number"] = cycle["number"] if cycle else None
    return result


def _msk_now() -> datetime:
    return datetime.now(MSK)


def _next_payout_ts(from_dt: Optional[datetime] = None) -> int:
    now = from_dt or _msk_now()
    target = now.replace(day=PAYOUT_DAY, hour=PAYOUT_HOUR_MSK, minute=PAYOUT_MINUTE,
                         second=0, microsecond=0)
    if target <= now:
        if now.month == 12:
            target = target.replace(year=now.year + 1, month=1)
        else:
            target = target.replace(month=now.month + 1)
    return int(target.timestamp())


def start_new_cycle(force_short: bool = False) -> dict:
    existing = get_current_cycle()
    if existing:
        logger.info("Клан-лига: start_new_cycle пропущен — активный сезон уже есть")
        return existing

    now_ts_val = int(time.time())
    ends_at = _next_payout_ts()

    last = get_any_last_cycle()
    number = (last["number"] + 1) if last else 1

    cur.execute(
        "INSERT INTO clan_cycle (number, started_at, ends_at, state) "
        "VALUES (?, ?, ?, 'active')",
        (number, now_ts_val, ends_at)
    )
    db.commit()

    cycle = get_current_cycle()
    logger.info(f"Клан-лига: старт {get_season_title(number)} до {datetime.fromtimestamp(ends_at, MSK)}")
    return cycle


async def close_cycle_and_pay(bot) -> bool:
    cycle = get_current_cycle()
    if not cycle:
        return False

    cleanup_excluded_users()

    cur.execute("UPDATE clan_cycle SET state='payout' WHERE id=?", (cycle["id"],))
    db.commit()

    cycle_id = cycle["id"]
    all_clans = get_all_clans()  # только активные кланы

    report = {"cycle": cycle, "clans": [], "total": 0, "payouts": [], "total_pool": 0, "winner_clan_id": None}
    payouts_dm = report["payouts"]

    # Собираем данные по кланам
    clan_blocks = []
    total_pool = 0
    for c in all_clans:
        bank_row = cur.execute(
            "SELECT COALESCE(SUM(amount), 0) AS s FROM clan_contributions WHERE cycle_id=? AND clan_id=?",
            (cycle_id, c["id"])
        ).fetchone()
        bank = int(bank_row["s"] or 0)
        total_pool += bank
        bonus_points = get_clan_bonus_points(c["id"], cycle_id)
        score = bank + bonus_points

        members = cur.execute(
            "SELECT user_id, joined_at FROM clan_members WHERE clan_id=? AND left_at IS NULL",
            (c["id"],)
        ).fetchall()
        members = [m for m in members if not is_hard_excluded(m["user_id"])]

        members_list = []
        for m in members:
            user_id = m["user_id"]
            joined_at = m["joined_at"] or cycle["started_at"]
            contrib_row = cur.execute(
                "SELECT COALESCE(SUM(amount), 0) AS s FROM clan_contributions WHERE cycle_id=? AND user_id=?",
                (cycle_id, user_id)
            ).fetchone()
            contrib = int(contrib_row["s"] or 0)
            members_list.append({
                "user_id": user_id,
                "contrib": contrib,
                "weight": 1.0,
                "joined_at": joined_at,
            })

        clan_blocks.append({
            "clan": c,
            "bank": bank,
            "bonus_points": bonus_points,
            "score": score,
            "members_list": members_list,
            "members_count": len(members_list),
        })

    report["total_pool"] = total_pool

    # Определяем победителя (2 клана). Победа по сезонным очкам (банк + бонусы).
    # Ничья по очкам -> больше участников.
    winner_clan_id = None
    if len(clan_blocks) == 1:
        winner_clan_id = clan_blocks[0]["clan"]["id"]
    elif len(clan_blocks) >= 2:
        a, b = clan_blocks[0], clan_blocks[1]
        a_score = a.get("score", a.get("bank", 0))
        b_score = b.get("score", b.get("bank", 0))
        if a_score > b_score:
            winner_clan_id = a["clan"]["id"]
        elif b_score > a_score:
            winner_clan_id = b["clan"]["id"]
        else:
            # Только при ничьей: у кого больше участников
            if a["members_count"] >= b["members_count"]:
                winner_clan_id = a["clan"]["id"]
            else:
                winner_clan_id = b["clan"]["id"]
    report["winner_clan_id"] = winner_clan_id

    total_paid = 0

    for block in clan_blocks:
        c = block["clan"]
        bank = block["bank"]
        members_list = block["members_list"]
        is_winner = (c["id"] == winner_clan_id)

        clan_share_pct = WINNER_CLAN_SHARE if is_winner else LOSER_CLAN_SHARE
        clan_pool = math.floor(total_pool * clan_share_pct)

        eligible = [m for m in members_list if m["contrib"] >= MIN_CONTRIB_FOR_PAYOUT]
        ineligible = [m for m in members_list if m["contrib"] < MIN_CONTRIB_FOR_PAYOUT]
        total_contrib = sum(m["contrib"] for m in eligible)

        # Базовое пропорциональное распределение 85%
        base_pool = math.floor(clan_pool * (1.0 - TOP3_BONUS_POOL))
        bonus_pool = clan_pool - base_pool

        # Сортировка по вкладу для топ-3
        eligible_sorted = sorted(eligible, key=lambda x: -x["contrib"])
        top_ids = [m["user_id"] for m in eligible_sorted[:3]]
        top_bonus_amounts = {uid: math.floor(bonus_pool * TOP3_SPLIT[i]) for i, uid in enumerate(top_ids)}

        payouts_by_user = {}
        for m in members_list:
            uid = m["user_id"]
            if m["contrib"] >= MIN_CONTRIB_FOR_PAYOUT and total_contrib > 0:
                payout = math.floor(base_pool * m["contrib"] / total_contrib)
                payout += top_bonus_amounts.get(uid, 0)
                m["eligible"] = True
            else:
                payout = 0
                m["eligible"] = False
            payouts_by_user[uid] = payout
            m["place"] = (top_ids.index(uid) + 1) if uid in top_ids and m["eligible"] else None
            m["bonus"] = 1.0

        # Буст лидера (топ-1): +10% к его выплате, забираем пропорционально у остальных
        if top_ids:
            leader_id = top_ids[0]
            leader_payout = payouts_by_user.get(leader_id, 0)
            if leader_payout > 0:
                boost = math.floor(leader_payout * LEADER_BOOST)
                others = [(uid, amt) for uid, amt in payouts_by_user.items() if uid != leader_id and amt > 0]
                others_sum = sum(amt for _, amt in others)
                taken = 0
                if others_sum > 0 and boost > 0:
                    for uid, amt in others:
                        cut = min(amt, math.floor(boost * amt / others_sum))
                        payouts_by_user[uid] = amt - cut
                        taken += cut
                payouts_by_user[leader_id] = leader_payout + taken

        clan_paid = 0
        top_report = []
        for m in members_list:
            payout = int(payouts_by_user.get(m["user_id"], 0))
            m["payout"] = payout
            clan_paid += payout

            if payout > 0:
                m["reason"] = None
            elif not m["eligible"]:
                m["reason"] = f"вклад в копилку меньше {MIN_CONTRIB_FOR_PAYOUT} DC"
            elif clan_pool <= 0:
                m["reason"] = "призовой фонд сезона пуст"
            else:
                m["reason"] = "доля вышла меньше 1 DC"

            # Автоматическая выдача DC за сезон + фиксация выплаты.
            credited = False
            if payout > 0:
                try:
                    from modules.dc import add_dc
                    await add_dc(
                        m["user_id"],
                        int(payout),
                        f"Выплата за сезон: {get_season_title(cycle['number'])} ({c['name']})",
                    )
                    credited = True
                except Exception as e:
                    logger.warning(f"season payout add_dc failed user={m['user_id']} amount={payout}: {e}")

            _ensure_clan_payouts_cols()
            cur.execute(
                "INSERT INTO clan_payouts (cycle_id, clan_id, user_id, weight, bonus_mult, final_amount, paid_at, credited_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (cycle_id, c["id"], m["user_id"], m["weight"], m["bonus"], payout, int(time.time()) if credited or payout == 0 else 0, int(time.time()) if credited else 0)
            )

            if m["place"]:
                top_report.append({
                    "user_id": m["user_id"],
                    "place": m["place"],
                    "contrib": m["contrib"],
                    "bonus": m["bonus"],
                    "payout": payout,
                })

            payouts_dm.append({
                "user_id": m["user_id"],
                "clan_name": c["name"],
                "clan_emoji": c["emoji"],
                "clan_color": c["color"],
                "season": get_season_title(cycle["number"]),
                "contrib": m["contrib"],
                "place": m["place"],
                "bonus": m["bonus"],
                "payout": payout,
                "reason": m["reason"],
                "bank": bank,
                "eligible": m["eligible"],
                "is_winner": is_winner,
                "clan_pool": clan_pool,
                "total_pool": total_pool,
            })

        db.commit()
        total_paid += clan_paid

        report["clans"].append({
            "clan": c,
            "bank": bank,
            "bonus_points": block.get("bonus_points", 0),
            "score": block.get("score", bank),
            "members": len(members_list),
            "top": top_report,
            "paid": clan_paid,
            "not_eligible": sum(1 for m in members_list if not m["eligible"]),
            "is_winner": is_winner,
            "clan_pool": clan_pool,
        })

    report["total"] = total_paid

    cur.execute("UPDATE clan_cycle SET state='finished', total_paid=? WHERE id=?",
                (total_paid, cycle_id))
    db.commit()

    # Роль победителя сезона всему клану-победителю
    async def _assign_winner_roles():
        try:
            winner_role_id = SEASON_WINNER_ROLES.get(cycle["number"])
            if not winner_role_id or not winner_clan_id:
                return
            guild = bot.get_guild(CONFIG["GUILD_ID"])
            if not guild:
                return
            role = guild.get_role(winner_role_id)
            if not role:
                logger.warning(f"winner role not found: {winner_role_id}")
                return
            winner_rows = cur.execute(
                "SELECT user_id FROM clan_members WHERE clan_id=? AND left_at IS NULL",
                (winner_clan_id,)
            ).fetchall()
            for row in winner_rows:
                uid = row["user_id"]
                if is_hard_excluded(uid):
                    continue
                member = guild.get_member(uid)
                if member is None:
                    try:
                        member = await guild.fetch_member(uid)
                    except Exception:
                        member = None
                if member and role not in member.roles:
                    try:
                        await member.add_roles(role, reason="Роль победителя сезона")
                    except Exception as e:
                        logger.warning(f"winner role add failed {uid}: {e}")
        except Exception as e:
            logger.warning(f"winner role assignment failed: {e}")

    try:
        bot.loop.create_task(_assign_winner_roles())
    except Exception as e:
        logger.warning(f"winner role task failed: {e}")

    try:
        from clan.achievements import unlock_achievement
        top_clan_data = next((x for x in report["clans"] if x.get("is_winner")), None)
        if top_clan_data:
            for member_row in cur.execute(
                "SELECT user_id FROM clan_members WHERE clan_id=? AND left_at IS NULL",
                (top_clan_data["clan"]["id"],)
            ).fetchall():
                uid = member_row["user_id"]
                if not is_hard_excluded(uid):
                    bot.loop.create_task(unlock_achievement(uid, "clan_champion", bot=bot))
            if top_clan_data["top"]:
                winner_id = top_clan_data["top"][0]["user_id"]
                bot.loop.create_task(unlock_achievement(winner_id, "clan_champion", bot=bot))
    except Exception as e:
        logger.warning(f"clan season achievements: {e}")

    asyncio.create_task(send_payout_report_dm(bot, report))
    asyncio.create_task(post_payout_results(bot, report))
    asyncio.create_task(send_payout_dms(bot, report))

    try:
        from clan.panels import post_news_season_end
        asyncio.create_task(post_news_season_end(bot, report))
    except Exception as e:
        logger.warning(f"post_news_season_end: {e}")

    winner_name = "—"
    for b in report["clans"]:
        if b.get("is_winner"):
            winner_name = f"{b['clan'].get('emoji','')} {b['clan'].get('name','')}".strip()

    asyncio.create_task(log_discord(
        title=f"🏁 Клановая лига: {get_season_title(cycle['number'])} завершён",
        description=(
            f"> **Победитель:** {winner_name}\n"
            f"> **Общий банк:** `{total_pool} DC`\n"
            f"> **К победителю:** `{math.floor(total_pool * WINNER_CLAN_SHARE)} DC`\n"
            f"> **Проигравшему:** `{math.floor(total_pool * LOSER_CLAN_SHARE)} DC`\n"
            f"> **Рассчитано к выплате:** `{total_paid} DC`\n"
            f"> **Выдача:** вручную (бот посчитал)"
        ),
        color=0xFFD700,
        channel_id=CONFIG["LOG_TICKET_CHANNEL_ID"]
    ))

    logger.info(f"Клан-лига: {get_season_title(cycle['number'])} закрыт, total_pool={total_pool}, рассчитано={total_paid}")

    async def _delayed_start():
        await asyncio.sleep(60)
        if get_current_cycle():
            logger.info("Клан-лига: delayed_start пропущен — активный сезон уже есть")
            return
        start_new_cycle()
        from clan.panels import (
            update_clan_pool_embed,
            post_news_season_start,
        )
        await update_clan_pool_embed(bot)
        try:
            await post_news_season_start(bot)
        except Exception as e:
            logger.warning(f"post_news_season_start delayed: {e}")

    asyncio.create_task(_delayed_start())

    return True


# ============================================================
# ОЧКИ СЕЗОНА (бонусы: клатч-день / цель дня / серия лидерства)
# ============================================================

def _msk_today_str() -> str:
    return _msk_now().strftime("%Y-%m-%d")


def _is_clutch_day(cycle: Optional[dict] = None) -> bool:
    cycle = cycle or get_current_cycle()
    if not cycle:
        return False
    now = _msk_now()
    ends = datetime.fromtimestamp(cycle["ends_at"], MSK)
    last_day = (ends - timedelta(days=1)).date()
    return now.date() == last_day


def get_clan_bonus_points(clan_id: int, cycle_id: Optional[int] = None) -> int:
    if cycle_id is None:
        cycle = get_current_cycle()
        if not cycle:
            return 0
        cycle_id = cycle["id"]
    row = cur.execute(
        "SELECT COALESCE(SUM(points),0) AS s FROM clan_points_bonus WHERE cycle_id=? AND clan_id=?",
        (cycle_id, clan_id)
    ).fetchone()
    return int(row["s"] or 0)


def get_clan_score(clan_id: int, cycle_id: Optional[int] = None) -> int:
    # Сезонный счёт = реальный банк DC + бонусные очки.
    return int(get_clan_bank(clan_id, cycle_id)) + int(get_clan_bonus_points(clan_id, cycle_id))


def _record_bonus_point(cycle_id: int, clan_id: int, day: str, kind: str, points: int, user_id: int = 0):
    if not points:
        return
    cur.execute(
        "INSERT INTO clan_points_bonus (cycle_id, clan_id, user_id, day, kind, points, ts) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (cycle_id, clan_id, user_id, day, kind, int(points), int(time.time()))
    )
    db.commit()


def _clan_day_contrib_total(clan_id: int, cycle_id: int, day: str) -> int:
    try:
        start = int(datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=MSK).timestamp())
        end = start + 86400
    except Exception:
        return 0
    row = cur.execute(
        "SELECT COALESCE(SUM(amount),0) AS s FROM clan_contributions WHERE cycle_id=? AND clan_id=? AND ts>=? AND ts<?",
        (cycle_id, clan_id, start, end)
    ).fetchone()
    return int(row["s"] or 0)


def _daily_goal_awarded(cycle_id: int, clan_id: int, day: str) -> bool:
    row = cur.execute(
        "SELECT 1 FROM clan_points_bonus WHERE cycle_id=? AND clan_id=? AND day=? AND kind='daily_goal' LIMIT 1",
        (cycle_id, clan_id, day)
    ).fetchone()
    return bool(row)


def _maybe_award_daily_goal(clan_id: int, cycle_id: int, day: str):
    if _daily_goal_awarded(cycle_id, clan_id, day):
        return
    total = _clan_day_contrib_total(clan_id, cycle_id, day)
    if total >= DAILY_GOAL_DC:
        _record_bonus_point(cycle_id, clan_id, day, "daily_goal", DAILY_GOAL_BONUS_POINTS, 0)


def _get_day_leader_clan_id(cycle_id: int, day: str) -> Optional[int]:
    clans = get_all_clans()
    best = None
    best_score = None
    for c in clans:
        day_total = _clan_day_contrib_total(c["id"], cycle_id, day)
        row = cur.execute(
            "SELECT COALESCE(SUM(points),0) AS s FROM clan_points_bonus WHERE cycle_id=? AND clan_id=? AND day=?",
            (cycle_id, c["id"], day)
        ).fetchone()
        score = day_total + int(row["s"] or 0)
        if best_score is None or score > best_score:
            best_score = score
            best = c["id"]
        elif score == best_score:
            best = None
    return best


def _update_day_leader_snapshot(cycle_id: int, day: str):
    leader = _get_day_leader_clan_id(cycle_id, day)
    cur.execute(
        "INSERT OR REPLACE INTO clan_day_state (cycle_id, day, leader_clan_id) VALUES (?, ?, ?)",
        (cycle_id, day, leader)
    )
    db.commit()


def _leader_streak_days(cycle_id: int, clan_id: int, today: str) -> int:
    try:
        d = datetime.strptime(today, "%Y-%m-%d").date()
    except Exception:
        return 0
    streak = 0
    for i in range(1, 15):
        day = (d - timedelta(days=i)).strftime("%Y-%m-%d")
        row = cur.execute(
            "SELECT leader_clan_id FROM clan_day_state WHERE cycle_id=? AND day=?",
            (cycle_id, day)
        ).fetchone()
        if row and row["leader_clan_id"] == clan_id:
            streak += 1
        else:
            break
    return streak


async def add_clan_contribution(user_id: int, amount: int, reason: str):
    if is_hard_excluded(user_id):
        return False

    if amount <= 0:
        return False

    clan = get_user_clan(user_id)
    if not clan:
        return False

    cycle = get_current_cycle()
    if not cycle:
        return False

    already = _get_daily_contributed(user_id)
    remaining = 10**12  # лимит убран
    actual_amount = int(amount)

    cur.execute(
        "INSERT INTO clan_contributions (cycle_id, clan_id, user_id, amount, reason, ts) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (cycle["id"], clan["id"], user_id, actual_amount, reason, int(time.time()))
    )
    db.commit()

    _add_daily_contributed(user_id, actual_amount)

    # Бонусные сезонные очки (не меняют реальный DC)
    try:
        day = _msk_today_str()
        # Клатч-день: +50% к сезонным очкам за вклад (итого x1.5)
        if _is_clutch_day(cycle):
            clutch_bonus = math.floor(actual_amount * (CLUTCH_DAY_MULT - 1.0))
            _record_bonus_point(cycle["id"], clan["id"], day, "clutch", clutch_bonus, user_id)

        # Серия лидерства 3 дня: +10% к очкам вклада (кап 10%)
        streak = _leader_streak_days(cycle["id"], clan["id"], day)
        if streak >= STREAK_DAYS_REQUIRED:
            streak_bonus = math.floor(actual_amount * min(STREAK_BONUS_PCT, STREAK_BONUS_CAP))
            _record_bonus_point(cycle["id"], clan["id"], day, "streak", streak_bonus, user_id)

        # Цель дня: +100 очков клану при достижении 500 DC за день (один раз в день)
        _maybe_award_daily_goal(clan["id"], cycle["id"], day)

        # Снимок лидера дня (для серии)
        _update_day_leader_snapshot(cycle["id"], day)
    except Exception as e:
        logger.warning(f"clan season bonus points: {e}")

    try:
        from clan.achievements import check_and_unlock
        from core.bot import bot
        total = get_user_contribution(user_id)
        asyncio.create_task(check_and_unlock(user_id, "clan_deposit", value=total, bot=bot))
    except Exception as e:
        logger.warning(f"clan deposit achievements: {e}")

    return True


async def send_welcome_dm(member: disnake.Member, clan: dict):
    try:
        data = load_json(os.path.join(EMBEDS_DIR, "welcome.json"), {})
        embeds = []
        for e in data.get("embeds", []):
            embeds.append(disnake.Embed.from_dict(e))

        e2 = disnake.Embed(
            title=f"Добро пожаловать в клан {clan['emoji']} {clan['name']}!",
            description=(
                f"> Ты теперь часть команды, {member.mention}!\n\n"
                f"**Как играть:**\n"
                f"> • Вкладывай DC в банк клана — это твой вклад в сезон\n"
                f"> • В конце сезона общий банк двух кланов делится: **65%** победителю / **35%** проигравшему\n"
                f"> • Внутри клана награда распределяется по вкладу, топ-3 получают бонусы за место\n"
                f"> • Лидер клана (топ-1 вкладчик) получает дополнительный буст\n"
                f"> • Последний день сезона — **клатч-день** (×1.5 к сезонным очкам)\n\n"
                f"**Где смотреть:**\n"
                f"> 📊 Копилка — <#1552700960474800128>\n"
                f"> 📊 Сезон — <#1552700989465956403>\n"
                f"> 🎮 Игры и квесты — <#1552700973753827509>\n"
                f"> 📰 Новости — <#1552700701128400979>\n\n"
                f"> Удачи!"
            ),
            color=clan["color"]
        )
        e2.set_image(url=IMG_STRIPE)
        embeds.append(e2)
        await member.send(embeds=embeds)
    except Exception as e:
        logger.warning(f"welcome DM {member.id}: {e}")


# ============================================================
# ТОПЫ / СТАТИСТИКА
# ============================================================
def resync_contribution_clans(cycle_id: Optional[int] = None) -> int:
    if cycle_id is None:
        cycle = get_current_cycle()
        cycle_id = cycle["id"] if cycle else 0

    if not cycle_id:
        return 0

    rows = cur.execute(
        "SELECT user_id, clan_id FROM clan_members WHERE left_at IS NULL"
    ).fetchall()

    if not rows:
        return 0

    moved = 0
    for r in rows:
        cur.execute(
            "UPDATE clan_contributions "
            "   SET clan_id = ? "
            " WHERE cycle_id = ? "
            "   AND user_id = ? "
            "   AND clan_id <> ?",
            (r["clan_id"], cycle_id, r["user_id"], r["clan_id"])
        )
        moved += cur.rowcount or 0

    db.commit()

    if moved:
        logger.info(f"🔄 Вклады пересопоставлены с текущими кланами: {moved} записей")

    return moved


def get_clan_bank(clan_id: int, cycle_id: Optional[int] = None) -> int:
    if cycle_id is None:
        cycle = get_current_cycle()
        cycle_id = cycle["id"] if cycle else 0

    if HARD_EXCLUDED_USERS:
        ids = list(HARD_EXCLUDED_USERS)
        placeholders = ",".join("?" * len(ids))
        row = cur.execute(
            f"SELECT COALESCE(SUM(amount), 0) AS s FROM clan_contributions "
            f"WHERE cycle_id=? AND clan_id=? AND user_id NOT IN ({placeholders})",
            (cycle_id, clan_id, *ids)
        ).fetchone()
    else:
        row = cur.execute(
            "SELECT COALESCE(SUM(amount), 0) AS s FROM clan_contributions "
            "WHERE cycle_id=? AND clan_id=?",
            (cycle_id, clan_id)
        ).fetchone()
    return row["s"] or 0


def get_clan_top(clan_id: int, cycle_id: Optional[int] = None, limit: int = 10) -> List[dict]:
    if cycle_id is None:
        cycle = get_current_cycle()
        cycle_id = cycle["id"] if cycle else 0

    if HARD_EXCLUDED_USERS:
        ids = list(HARD_EXCLUDED_USERS)
        placeholders = ",".join("?" * len(ids))
        rows = cur.execute(
            f"SELECT user_id, COALESCE(SUM(amount), 0) AS total "
            f"FROM clan_contributions WHERE cycle_id=? AND clan_id=? "
            f"AND user_id NOT IN ({placeholders}) "
            f"GROUP BY user_id ORDER BY total DESC LIMIT ?",
            (cycle_id, clan_id, *ids, limit)
        ).fetchall()
    else:
        rows = cur.execute(
            "SELECT user_id, COALESCE(SUM(amount), 0) AS total "
            "FROM clan_contributions WHERE cycle_id=? AND clan_id=? "
            "GROUP BY user_id ORDER BY total DESC LIMIT ?",
            (cycle_id, clan_id, limit)
        ).fetchall()
    return [{"user_id": r["user_id"], "total": r["total"]} for r in rows]


def get_clan_members_count(clan_id: int) -> int:
    rows = cur.execute(
        "SELECT user_id FROM clan_members WHERE clan_id=? AND left_at IS NULL",
        (clan_id,)
    ).fetchall()
    return sum(1 for r in rows if not is_hard_excluded(r["user_id"]))


def get_user_contribution(user_id: int, cycle_id: Optional[int] = None) -> int:
    if is_hard_excluded(user_id):
        return 0

    if cycle_id is None:
        cycle = get_current_cycle()
        cycle_id = cycle["id"] if cycle else 0
    row = cur.execute(
        "SELECT COALESCE(SUM(amount), 0) AS s FROM clan_contributions "
        "WHERE cycle_id=? AND user_id=?",
        (cycle_id, user_id)
    ).fetchone()
    return row["s"] or 0


def reset_user_contribution(user_id: int, cycle_id: Optional[int] = None) -> int:
    """Удаляет вклад пользователя за цикл (по умолчанию текущий). Возвращает сумму удалённого вклада."""
    if cycle_id is None:
        cycle = get_current_cycle()
        cycle_id = cycle["id"] if cycle else 0
    row = cur.execute(
        "SELECT COALESCE(SUM(amount), 0) AS s FROM clan_contributions WHERE cycle_id=? AND user_id=?",
        (cycle_id, int(user_id)),
    ).fetchone()
    removed = int(row["s"] or 0)
    cur.execute("DELETE FROM clan_contributions WHERE cycle_id=? AND user_id=?", (cycle_id, int(user_id)))
    db.commit()
    logger.info(f"clan contribution reset: user={user_id} cycle={cycle_id} removed={removed}")
    return removed


def _ensure_clan_payouts_cols():
    try:
        cur.execute("ALTER TABLE clan_payouts ADD COLUMN credited_at INTEGER DEFAULT 0")
        db.commit()
    except Exception:
        pass


async def payout_season_dc(season_number: int, *, force: bool = False) -> dict:
    """Выдать DC за сезон по уже рассчитанным clan_payouts. Идемпотентно."""
    _ensure_clan_payouts_cols()
    row = cur.execute("SELECT id, number FROM clan_cycle WHERE number=? ORDER BY id DESC LIMIT 1", (int(season_number),)).fetchone()
    if not row:
        return {"ok": False, "error": f"Сезон {season_number} не найден", "paid_users": 0, "paid_dc": 0}
    cycle_id = int(row["id"])
    rows = cur.execute(
        "SELECT id, user_id, final_amount, COALESCE(credited_at,0) AS credited_at FROM clan_payouts WHERE cycle_id=? AND COALESCE(final_amount,0) > 0 ORDER BY id ASC",
        (cycle_id,),
    ).fetchall()
    paid_users = 0
    paid_dc = 0
    skipped = 0
    errors = 0
    from modules.dc import add_dc
    for r in rows:
        uid = int(r["user_id"])
        amount = int(r["final_amount"] or 0)
        credited_at = int(r["credited_at"] or 0)
        if amount <= 0:
            continue
        if credited_at and not force:
            skipped += 1
            continue
        try:
            await add_dc(uid, amount, f"Выплата за сезон: Сезон {int(season_number)}")
            cur.execute("UPDATE clan_payouts SET credited_at=? WHERE id=?", (int(time.time()), int(r["id"])))
            db.commit()
            paid_users += 1
            paid_dc += amount
        except Exception as e:
            errors += 1
            logger.warning(f"payout_season_dc failed season={season_number} user={uid} amount={amount}: {e}")
    return {"ok": True, "season": int(season_number), "cycle_id": cycle_id, "paid_users": paid_users, "paid_dc": paid_dc, "skipped": skipped, "errors": errors}


def get_last_contributions(clan_id: int, limit: int = 5) -> List[dict]:
    if HARD_EXCLUDED_USERS:
        ids = list(HARD_EXCLUDED_USERS)
        placeholders = ",".join("?" * len(ids))
        rows = cur.execute(
            f"SELECT user_id, amount, reason, ts FROM clan_contributions "
            f"WHERE clan_id=? AND user_id NOT IN ({placeholders}) "
            f"ORDER BY ts DESC LIMIT ?",
            (clan_id, *ids, limit)
        ).fetchall()
    else:
        rows = cur.execute(
            "SELECT user_id, amount, reason, ts FROM clan_contributions "
            "WHERE clan_id=? ORDER BY ts DESC LIMIT ?",
            (clan_id, limit)
        ).fetchall()
    return [dict(r) for r in rows]


def get_recent_contributions_all(limit: int = 5) -> List[dict]:
    if HARD_EXCLUDED_USERS:
        ids = list(HARD_EXCLUDED_USERS)
        placeholders = ",".join("?" * len(ids))
        rows = cur.execute(
            f"SELECT user_id, amount, reason, ts, clan_id FROM clan_contributions "
            f"WHERE user_id NOT IN ({placeholders}) "
            f"ORDER BY ts DESC LIMIT ?",
            (*ids, limit)
        ).fetchall()
    else:
        rows = cur.execute(
            "SELECT user_id, amount, reason, ts, clan_id FROM clan_contributions "
            "ORDER BY ts DESC LIMIT ?",
            (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


# ============================================================
# ОТЧЁТЫ
# ============================================================
async def send_payout_report_dm(bot, report: dict):
    try:
        user = bot.get_user(REPORT_DM_USER_ID)
        if not user:
            user = await bot.fetch_user(REPORT_DM_USER_ID)

        cycle = report["cycle"]
        lines = []
        for c_data in report["clans"]:
            c = c_data["clan"]
            lines.append(
                f"\n**{c['emoji']} {c['name'].upper()}** — {c_data['members']} чел., банк `{c_data['bank']} DC`"
            )
            for t in c_data["top"]:
                medal = ["🥇", "🥈", "🥉"][t["place"] - 1]
                lines.append(
                    f"> {medal} <@{t['user_id']}> — {t['contrib']} DC (×{t['bonus']}) → **{t['payout']} DC**"
                )
            lines.append(f"> ─── Итого выплачено: `{c_data['paid']} DC`")
            if c_data.get("not_eligible"):
                lines.append(
                    f"> ─── Без выплаты (вклад < {MIN_CONTRIB_FOR_PAYOUT} DC): "
                    f"`{c_data['not_eligible']}` чел."
                )

        top_clan = max(report["clans"], key=lambda x: x["bank"]) if report["clans"] else None

        e1 = disnake.Embed(color=0xFFD700)
        e1.set_image(url=IMG_STRIPE)
        e2 = disnake.Embed(
            title=f"📊 ОТЧЁТ ПО КЛАНОВОЙ ЛИГЕ — {get_season_title(cycle['number']).upper()}",
            description="".join(lines) + (
                f"\n\n━━━━━━━━━━━━━━━━━━━━━━\n"
                f"💰 **Общий оборот:** `{sum(c['bank'] for c in report['clans'])} DC`\n"
                f"💸 **Выплачено:** `{report['total']} DC`\n"
                + (f"🏆 **Победитель сезона:** {top_clan['clan']['emoji']} "
                   f"**{top_clan['clan']['name'].upper()}**" if top_clan else "")
            ),
            color=0xFFD700
        )
        e2.set_image(url=IMG_STRIPE)
        await user.send(embeds=[e1, e2])
        logger.info(f"Отчёт по клан-лиге отправлен {REPORT_DM_USER_ID}")
    except Exception as e:
        logger.exception(f"send_payout_report_dm: {e}")


async def send_payout_dms(bot, report: dict):
    # Clan payout DMs removed (anti-spam/quarantine). Season finale is posted to news channel.
    logger.info("send_payout_dms: skipped (DM notifications disabled)")
    return


async def post_payout_results(bot, report: dict):
    """Публикует итоги сезона в канал новостей."""
    try:
        news_channel_id = 1462070136856117258
        ch = bot.get_channel(news_channel_id)
        if not ch:
            ch = await bot.fetch_channel(news_channel_id)

        cycle = report["cycle"]
        season_title = get_season_title(cycle["number"])
        total_bank = sum(c["bank"] for c in report["clans"])
        total_paid = sum(c.get("paid", 0) for c in report["clans"])
        top_clan = max(report["clans"], key=lambda x: x["bank"]) if report["clans"] else None

        lines = []
        for c_data in report["clans"]:
            c = c_data["clan"]
            lines.append(
                f"{c['emoji']} **{c['name'].upper()}**\n"
                f"> Банк: `{c_data['bank']} DC` • Выплачено: `{c_data.get('paid', 0)} DC` • Участников: `{c_data['members']}`"
            )
            top = c_data.get("top") or []
            if top:
                medals = ["🥇", "🥈", "🥉"]
                for t in top:
                    medal = medals[t["place"] - 1] if 1 <= t["place"] <= 3 else "•"
                    lines.append(f"> {medal} <@{t['user_id']}> — вклад `{t['contrib']} DC` (x{t.get('bonus', 1):.2f})")
            lines.append("")

        winner_text = (
            f"{top_clan['clan']['emoji']} **{top_clan['clan']['name'].upper()}**"
            if top_clan else "—"
        )

        e1 = disnake.Embed(color=0xFFD700)
        e1.set_image(url=IMG_STRIPE)
        e2 = disnake.Embed(
            title=f"🏆 {season_title.upper()} ЗАВЕРШЁН!",
            description=(
                f"@everyone\n\n"
                f"**Победитель сезона:** {winner_text}\n"
                f"**Общий банк:** `{total_bank} DC`\n"
                f"**Выплачено:** `{total_paid} DC`\n\n"
                + "\n".join(lines).strip()
                + "\n\n> Спасибо всем за участие! Новый сезон стартует вручную кнопкой администратора."
            ),
            color=0xFFD700,
        )
        e2.set_image(url=IMG_STRIPE)
        await ch.send(content="@everyone", embeds=[e1, e2], allowed_mentions=disnake.AllowedMentions(everyone=True))
        logger.info("post_payout_results: published to news channel %s", news_channel_id)
    except Exception as e:
        logger.exception(f"post_payout_results: {e}")


def make_progress_bar(percent: float, length: int = 10) -> str:
    percent = max(0.0, min(1.0, percent))
    filled = int(round(percent * length))
    return "▰" * filled + "▱" * (length - filled)


def clan_status_emoji(bank: int) -> str:
    if bank >= 5000:
        return "🔥"
    if bank >= 2000:
        return "⚡"
    return "💤"
