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

CLAN_CYCLE_DAYS = 28
PAYOUT_DAY      = 28
PAYOUT_HOUR_MSK = 20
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
    1: "Начало",
    2: "Стихия проклятья",
    3: "Неутопание кристалла",
    4: "Сияние богачей",
    5: "Кристализация магазина",
    6: "Предновогодний дроп",
    7: "27 Карат",
    8: "Февральская потеха",
    9: "Магнитуда сияния",
}

def get_season_name(number: int) -> str:
    if number in SEASON_NAMES:
        return SEASON_NAMES[number]
    return f"Сезон #{number}"

def get_season_title(number: int) -> str:
    if number in SEASON_NAMES:
        return f"Сезон {number} — {SEASON_NAMES[number]}"
    return f"Сезон #{number}"

# ============================================================
# КЛАНЫ
# ============================================================
CLANS_DATA = [
    {
        "id": 1,
        "name": "Мультяшности",
        "emoji": "🎮",
        "role_id": 1552707675257831525,
        "color": 0xb3e1b9,
        "color_dark": 0x749472,
        "fa_icon": "fa-gamepad",
        "description": "Яркие, как мультфильмы. Энергия, юмор и лёгкость на подъём.",
    },
    {
        "id": 2,
        "name": "Сияние",
        "emoji": "✨",
        "role_id": 1552707025723465838,
        "color": 0xaa8ae7,
        "color_dark": 0x582189,
        "fa_icon": "fa-star",
        "description": "Свет звёзд в ночи. Яркие, амбициозные, недосягаемые.",
    },
    {
        "id": 3,
        "name": "Кристализация",
        "emoji": "💎",
        "role_id": 1551280425312194650,
        "color": 0x8799ae,
        "color_dark": 0xf1f7ff,
        "fa_icon": "fa-gem",
        "description": "Чистота формы и холодный расчёт. Всё по полочкам.",
    },
]

# ============================================================
# ИНИЦИАЛИЗАЦИЯ
# ============================================================
def init_clan_core():
    for c in CLANS_DATA:
        cur.execute(
            "INSERT OR IGNORE INTO clans (id, name, emoji, role_id, color, description) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (c["id"], c["name"], c["emoji"], c["role_id"], c["color"], c["description"])
        )
    cur.execute("""
        CREATE TABLE IF NOT EXISTS clan_daily_limit (
            user_id  INTEGER,
            date     TEXT,
            amount   INTEGER DEFAULT 0,
            PRIMARY KEY (user_id, date)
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
                f"> • Зарабатывай DC — **100%** от заработка идёт в копилку клана\n"
                f"> • Выполняй квесты в <#1552700973753827509> — **100%** в копилку\n"
                f"> • Топ-1 по вкладу получит бонус ×7.00\n"
                f"> • Топ-2 по вкладу получит бонус ×5.00\n"
                f"> • Топ-3 по вкладу получит бонус ×3.00\n"
                f"> • Остальные участники получат бонус ×1.50\n"
                f"> • В конце цикла банк делится между всеми участниками\n"
                f"**Где смотреть:**\n"
                f"> 📊 Копилка — <#1552700960474800128>\n"
                f"> 📊 Сезон — <#1552700989465956403>\n"
                f"> 🎮 Игры и квесты — <#1552700973753827509>\n"
                f"> 📰 Новости — <#1552700701128400979>\n\n"
                f"> Удачи, воин!"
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
    season = get_season_title(report["cycle"]["number"])
    payouts = report.get("payouts", [])
    sent = 0
    skipped = 0

    for p in payouts:
        try:
            user = bot.get_user(p["user_id"])
            if user is None:
                try:
                    user = await bot.fetch_user(p["user_id"])
                except Exception:
                    skipped += 1
                    continue
            if user is None:
                skipped += 1
                continue

            got = p["payout"] > 0
            color = (p["clan_color"] or 0x2ecc71) if got else 0x2f3136

            lines = [
                f"> Сезон **«{season}»** завершён.",
                f"> Клан: {p['clan_emoji']} **{p['clan_name'].upper()}**",
                "",
                "**Твой итог за сезон**",
                f"> Вклад в копилку: `{p['contrib']} DC`",
                f"> Банк клана: `{p['bank']} DC`",
            ]
            if p["place"]:
                lines.append(f"> Место по вкладу: `#{p['place']}`")
                lines.append(f"> Множитель: `×{p['bonus']:.2f}`")
            else:
                lines.append(f"> Множитель: `×{p['bonus']:.2f}`")

            lines += ["", "────────────────────"]

            if got:
                lines += [
                    f"**💎 Получено: `{p['payout']} DC`**",
                    "",
                    "> Выплата уже на балансе.",
                    "> Спасибо, что держал копилку клана!",
                ]
            else:
                lines += ["**Выплата не начислена**", ""]
                lines.append(f"> Причина: {p['reason']}.")
                if not p.get("eligible", True):
                    lines += [
                        f"> Для выплаты нужно внести минимум `{MIN_CONTRIB_FOR_PAYOUT} DC` за сезон.",
                        "> В следующем сезоне всё в твоих руках.",
                    ]

            e = disnake.Embed(
                title="💎 Клановая лига — итоги сезона",
                description="\n".join(lines),
                color=color
            )
            e.set_footer(text="Diamond Shop · Клановая лига")

            await user.send(embed=e)
            sent += 1
            await asyncio.sleep(0.5)
        except disnake.Forbidden:
            skipped += 1
            continue
        except Exception as e:
            logger.warning(f"send_payout_dms {p['user_id']}: {e}")

    logger.info(
        f"send_payout_dms: отправлено {sent} ЛС, пропущено {skipped} "
        f"(всего участников: {len(payouts)})"
    )


async def post_payout_results(bot, report: dict):
    try:
        ch = bot.get_channel(CONFIG["CLAN_POOL_CHANNEL_ID"])
        if not ch:
            ch = await bot.fetch_channel(CONFIG["CLAN_POOL_CHANNEL_ID"])

        cycle = report["cycle"]
        lines = []
        for c_data in report["clans"]:
            c = c_data["clan"]
            lines.append(f"**{c['emoji']} {c['name'].upper()}** — банк `{c_data['bank']} DC`, "
                         f"выплачено `{c_data['paid']} DC` ({c_data['members']} чел.)")
            for t in c_data["top"]:
                medal = ["🥇", "🥈", "🥉"][t["place"] - 1]
                lines.append(f"> {medal} <@{t['user_id']}> — вклад `{t['contrib']} DC` (×{t['bonus']})")

        top_clan = max(report["clans"], key=lambda x: x["bank"]) if report["clans"] else None

        e1 = disnake.Embed(color=0xFFD700)
        e1.set_image(url=IMG_STRIPE)
        e2 = disnake.Embed(
            title=f"🏆 {get_season_title(cycle['number']).upper()} ЗАВЕРШЁН!",
            description="".join(lines) + (
                f"\n\n━━━━━━━━━━━━━━━━━━━━━━\n"
                f"💰 **Общий оборот:** `{sum(c['bank'] for c in report['clans'])} DC`\n"
                + (f"🏆 **Победитель:** {top_clan['clan']['emoji']} "
                   f"**{top_clan['clan']['name'].upper()}**" if top_clan else "") +
                f"\n\n> Новый сезон стартует через **5 минут**!"
            ),
            color=0xFFD700
        )
        e2.set_image(url=IMG_STRIPE)
        await ch.send(embeds=[e1, e2])
    except Exception as e:
        logger.exception(f"post_payout_results: {e}")


# ============================================================
# ВСПОМОГАТЕЛЬНОЕ
# ============================================================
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
