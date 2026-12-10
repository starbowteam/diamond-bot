# -*- coding: utf-8 -*-
"""
Система достижений Diamond.
48 достижений, 8 категорий по 6.
"""
import time
import asyncio
import threading
from datetime import datetime, timezone
from typing import Optional, List, Dict

import disnake

from core.utils import (
    CONFIG, logger, db, cur, load_json, log_discord,
)

from clan.core import get_current_cycle


# ============================================================
# КОНСТАНТЫ
# ============================================================
CREATOR_USER_ID = 796293832751972352


# ============================================================
# КАТЕГОРИИ
# ============================================================
CATEGORIES: List[dict] = [
    {"key": "base", "label": "Базовые", "icon": "fa-star", "color": "green"},
    {"key": "buyers", "label": "Покупатели", "icon": "fa-bag-shopping", "color": "silver"},
    {"key": "economy", "label": "Экономика", "icon": "fa-coins", "color": "gold"},
    {"key": "activity", "label": "Активность", "icon": "fa-comments", "color": "blue"},
    {"key": "clan", "label": "Кланы", "icon": "fa-shield-halved", "color": "purple"},
    {"key": "casino", "label": "Казино", "icon": "fa-dice", "color": "red"},
    {"key": "quests", "label": "Испытания", "icon": "fa-list-check", "color": "orange"},
    {"key": "staff", "label": "Персонал", "icon": "fa-briefcase", "color": "steel"},
]

CATEGORY_ORDER: List[str] = [c["key"] for c in CATEGORIES]


# ============================================================
# ДОСТИЖЕНИЯ (48)
# ============================================================
ACHIEVEMENTS: Dict[str, dict] = {
    # ── БАЗОВЫЕ ──
    "newbie": {"name": "Новичок", "desc": "Появиться на сервере Diamond", "icon": "fa-seedling", "category": "base", "reward": 50},
    "first_message": {"name": "Первый шаг", "desc": "Написать первое сообщение в чате", "icon": "fa-comment", "category": "base", "reward": 50},
    "first_voice": {"name": "Первый голос", "desc": "Провести время в голосовом канале", "icon": "fa-microphone", "category": "base", "reward": 75},
    "first_review": {"name": "Первый отзыв", "desc": "Оставить первый отзыв о магазине", "icon": "fa-pen-fancy", "category": "base", "reward": 100},
    "first_purchase": {"name": "Первая покупка", "desc": "Совершить первую покупку за DC", "icon": "fa-cart-shopping", "category": "base", "reward": 100},
    "creator": {"name": "Создатель Diamond", "desc": "Основать Diamond Shop", "icon": "fa-crown", "category": "base", "rare": True, "reward": 1000},

    # ── ПОКУПАТЕЛИ ──
    "buyer_bronze": {"name": "Бронзовый покупатель", "desc": "Получить статус Bronze Buyer", "icon": "fa-medal", "category": "buyers", "reward": 100},
    "buyer_silver": {"name": "Серебряный покупатель", "desc": "Получить статус Silver Buyer", "icon": "fa-award", "category": "buyers", "reward": 200},
    "buyer_gold": {"name": "Золотой покупатель", "desc": "Получить статус Gold Buyer", "icon": "fa-trophy", "category": "buyers", "reward": 400},
    "buyer_diamond": {"name": "Алмазный покупатель", "desc": "Получить статус Diamond Buyer", "icon": "fa-gem", "category": "buyers", "reward": 800},
    "buyer_crystalis": {"name": "Кристальный покупатель", "desc": "Получить статус Crystalis Buyer", "icon": "fa-diamond", "category": "buyers", "reward": 1200},
    "buyer_pka": {"name": "Покупатель века", "desc": "Получить статус PKA", "icon": "fa-crown", "category": "buyers", "reward": 2000},

    # ── ЭКОНОМИКА ──
    "balance_5k": {"name": "Первый капитал", "desc": "Накопить 5 000 DC на балансе", "icon": "fa-wallet", "category": "economy", "reward": 100},
    "balance_25k": {"name": "Крепкий кошелёк", "desc": "Накопить 25 000 DC на балансе", "icon": "fa-coins", "category": "economy", "reward": 250},
    "balance_100k": {"name": "Состояние", "desc": "Накопить 100 000 DC на балансе", "icon": "fa-sack-dollar", "category": "economy", "reward": 750},
    "spent_5k": {"name": "Первые траты", "desc": "Потратить 5 000 DC в магазине", "icon": "fa-bag-shopping", "category": "economy", "reward": 100},
    "spent_25k": {"name": "Клиент Diamond", "desc": "Потратить 25 000 DC в магазине", "icon": "fa-cart-shopping", "category": "economy", "reward": 300},
    "spent_100k": {"name": "Инвестор", "desc": "Потратить 100 000 DC в магазине", "icon": "fa-chart-line", "category": "economy", "reward": 1000},

    # ── АКТИВНОСТЬ ──
    "msg_100": {"name": "На связи", "desc": "Написать 100 сообщений", "icon": "fa-comment", "category": "activity", "reward": 75},
    "msg_1000": {"name": "Свой человек", "desc": "Написать 1 000 сообщений", "icon": "fa-comments", "category": "activity", "reward": 200},
    "msg_5000": {"name": "Душа чата", "desc": "Написать 5 000 сообщений", "icon": "fa-fire", "category": "activity", "reward": 500},
    "voice_1h": {"name": "Зашёл в голос", "desc": "Провести 1 час в голосовых каналах", "icon": "fa-headphones", "category": "activity", "reward": 75},
    "voice_10h": {"name": "Постоянный голос", "desc": "Провести 10 часов в голосовых каналах", "icon": "fa-microphone", "category": "activity", "reward": 250},
    "voice_50h": {"name": "Легенда войса", "desc": "Провести 50 часов в голосовых каналах", "icon": "fa-headset", "category": "activity", "reward": 700},

    # ── КЛАНЫ ──
    "clan_first_deposit": {"name": "Первый вклад", "desc": "Внести DC в копилку клана", "icon": "fa-hand-holding-dollar", "category": "clan", "reward": 50},
    "clan_dep_1k": {"name": "Поддержка", "desc": "Внести 1 000 DC в клан за сезон", "icon": "fa-coins", "category": "clan", "reward": 100},
    "clan_dep_10k": {"name": "Щит клана", "desc": "Внести 10 000 DC в клан за сезон", "icon": "fa-shield-halved", "category": "clan", "reward": 300},
    "clan_dep_50k": {"name": "Столп клана", "desc": "Внести 50 000 DC в клан за сезон", "icon": "fa-gem", "category": "clan", "reward": 800},
    "clan_top1": {"name": "Лидер клана", "desc": "Стать топ-1 вкладчиком своего клана", "icon": "fa-trophy", "category": "clan", "reward": 500},
    "clan_champion": {"name": "Чемпион сезона", "desc": "Победить в сезоне вместе с кланом", "icon": "fa-crown", "category": "clan", "reward": 700},

    # ── КАЗИНО ──
    "casino_first": {"name": "Первая ставка", "desc": "Сыграть первую игру в казино", "icon": "fa-dice", "category": "casino", "reward": 25},
    "casino_25": {"name": "Игрок", "desc": "Сыграть 25 игр в казино", "icon": "fa-dice-five", "category": "casino", "reward": 100},
    "casino_100": {"name": "Азартный", "desc": "Сыграть 100 игр в казино", "icon": "fa-dice-six", "category": "casino", "reward": 300},
    "casino_bet_2k": {"name": "Смелая ставка", "desc": "Сделать ставку от 2 000 DC", "icon": "fa-coins", "category": "casino", "reward": 100},
    "casino_bet_10k": {"name": "Хайроллер", "desc": "Сделать ставку от 10 000 DC", "icon": "fa-money-bill-1-wave", "category": "casino", "reward": 300},
    "casino_win_10k": {"name": "Крупный выигрыш", "desc": "Выиграть 10 000 DC за одну игру", "icon": "fa-trophy", "category": "casino", "reward": 500},

    # ── ИСПЫТАНИЯ ──
    "quest_1": {"name": "Первое испытание", "desc": "Выполнить 1 испытание", "icon": "fa-check", "category": "quests", "reward": 50},
    "quest_5": {"name": "Взялся за дело", "desc": "Выполнить 5 испытаний", "icon": "fa-list", "category": "quests", "reward": 100},
    "quest_15": {"name": "На потоке", "desc": "Выполнить 15 испытаний", "icon": "fa-list-check", "category": "quests", "reward": 200},
    "quest_30": {"name": "Охотник за испытаниями", "desc": "Выполнить 30 испытаний", "icon": "fa-medal", "category": "quests", "reward": 400},
    "quest_60": {"name": "Мастер испытаний", "desc": "Выполнить 60 испытаний", "icon": "fa-star", "category": "quests", "reward": 700},
    "quest_100": {"name": "Легенда испытаний", "desc": "Выполнить 100 испытаний", "icon": "fa-trophy", "category": "quests", "reward": 1200},

    # ── ПЕРСОНАЛ ──
    "staff_first_ticket": {"name": "Первый тикет", "desc": "Закрыть первый тикет", "icon": "fa-ticket", "category": "staff", "reward": 100},
    "staff_10_tickets": {"name": "Надёжные руки", "desc": "Закрыть 10 тикетов", "icon": "fa-briefcase", "category": "staff", "reward": 250},
    "staff_50_tickets": {"name": "Опора команды", "desc": "Закрыть 50 тикетов", "icon": "fa-shield-halved", "category": "staff", "reward": 700},
    "staff_5_ratings": {"name": "Хорошая репутация", "desc": "Получить 5 оценок от покупателей", "icon": "fa-star", "category": "staff", "reward": 200},
    "staff_rating_45": {"name": "Сервис 4.5+", "desc": "Держать среднюю оценку 4.5+ (от 10 оценок)", "icon": "fa-award", "category": "staff", "reward": 400},
    "staff_first_salary": {"name": "Первая зарплата", "desc": "Получить первую зарплату", "icon": "fa-sack-dollar", "category": "staff", "reward": 150},
}


# ============================================================
# СОРТИРОВКА И УТИЛИТЫ
# ============================================================
CATEGORY_MAP = {c["key"]: c for c in CATEGORIES}
CATEGORY_KEYS: Dict[str, List[str]] = {c["key"]: [] for c in CATEGORIES}
for _k, _v in ACHIEVEMENTS.items():
    cat = _v.get("category")
    if cat in CATEGORY_KEYS:
        CATEGORY_KEYS[cat].append(_k)


def get_category_of(ach_key: str) -> Optional[str]:
    ach = ACHIEVEMENTS.get(ach_key)
    return ach.get("category") if ach else None


def get_achievements_in_category(cat_key: str) -> List[str]:
    return CATEGORY_KEYS.get(cat_key, [])


_db_lock = threading.RLock()

# ============================================================
# РАБОТА С БД
# ============================================================
def has_achievement(user_id: int, ach_key: str) -> bool:
    with _db_lock:
        row = db.execute(
            "SELECT 1 FROM clan_achievements WHERE user_id=? AND ach_key=?",
            (user_id, ach_key)
        ).fetchone()
    return bool(row)


def get_user_achievements(user_id: int) -> List[str]:
    with _db_lock:
        rows = db.execute(
            "SELECT ach_key FROM clan_achievements WHERE user_id=? ORDER BY unlocked_at DESC",
            (user_id,)
        ).fetchall()
    return [r["ach_key"] for r in rows]


def get_user_unlocked_set(user_id: int) -> set:
    return set(get_user_achievements(user_id))


def get_category_progress(user_id: int) -> Dict[str, dict]:
    unlocked = get_user_unlocked_set(user_id)
    result = {}
    for c in CATEGORIES:
        keys = CATEGORY_KEYS[c["key"]]
        done = sum(1 for k in keys if k in unlocked)
        result[c["key"]] = {"unlocked": done, "total": len(keys)}
    return result


def get_overall_progress(user_id: int) -> Dict[str, int]:
    unlocked = get_user_unlocked_set(user_id)
    return {
        "unlocked": sum(1 for k in ACHIEVEMENTS if k in unlocked),
        "total": len(ACHIEVEMENTS),
    }


# ============================================================
# ВЫДАЧА ДОСТИЖЕНИЙ
# ============================================================
async def unlock_achievement(user_id: int, ach_key: str,
                             bot=None, notify: bool = True) -> bool:
    if ach_key not in ACHIEVEMENTS:
        return False
    ach = ACHIEVEMENTS[ach_key]
    cycle = get_current_cycle()
    cycle_id = cycle["id"] if cycle else 0

    with _db_lock:
        if has_achievement(user_id, ach_key):
            return False
        cur_res = db.execute(
            "INSERT OR IGNORE INTO clan_achievements (user_id, ach_key, unlocked_at, season_id, rewarded) "
            "VALUES (?, ?, ?, ?, 0)",
            (user_id, ach_key, int(time.time()), cycle_id)
        )
        db.commit()
        inserted = getattr(cur_res, "rowcount", 0) != 0
    if not inserted:
        return False

    reward = int(ach.get("reward", 0) or 0)
    if reward > 0:
        try:
            from modules.dc import add_dc
            await add_dc(
                user_id, reward,
                f"Достижение: {ach['name']}",
                notify=False, log=False, to_clan_pool=False
            )
            with _db_lock:
                db.execute(
                    "UPDATE clan_achievements SET rewarded=1 WHERE user_id=? AND ach_key=?",
                    (user_id, ach_key)
                )
                db.commit()
            logger.info(f"Выдано {reward} DC за достижение «{ach['name']}» (user {user_id})")
        except Exception as e:
            logger.warning(f"achievement reward {user_id}: {e}")

    logger.info(f"Достижение выдано: {user_id} -> {ach_key}")

    extra_lines = await _grant_buyer_milestone_reward(user_id, ach_key, bot=bot)

    if notify and bot:
        asyncio.create_task(_send_achievement_dm(bot, user_id, ach_key, extra_lines=extra_lines))
        asyncio.create_task(log_discord(
            title="🏆 Достижение разблокировано",
            description=(
                f"> **Пользователь:** <@{user_id}>\n"
                f"> **Достижение:** {ach['name']}\n"
                f"> **Описание:** {ach['desc']}\n"
                f"> **Награда:** `+{reward} DC`"
                + (("\n> **Бонус:** " + ", ".join(extra_lines)) if extra_lines else "")
            ),
            color=0xffaa00,
            channel_id=CONFIG["LOG_TICKET_CHANNEL_ID"]
        ))

    return True


BUYER_MILESTONE_REWARDS = {
    "buyer_silver":    {"discount": 2,  "case_num": None, "case_name": None},
    "buyer_gold":      {"discount": 5,  "case_num": 2,    "case_name": "Быстрый кейс"},
    "buyer_diamond":   {"discount": 7,  "case_num": 2,    "case_name": "Быстрый кейс"},
    "buyer_crystalis": {"discount": 10, "case_num": 3,    "case_name": "Серьёзный кейс"},
    "buyer_pka":       {"discount": 15, "case_num": 4,    "case_name": "Королевский кейс"},
}


async def _grant_buyer_milestone_reward(user_id: int, ach_key: str, bot=None, notify_dm: bool = True) -> List[str]:
    """Выдаёт бонусы за порог покупателя (без дублей; только если ещё не выдано)."""
    reward = BUYER_MILESTONE_REWARDS.get(ach_key)
    if not reward:
        return []

    lines: List[str] = []
    try:
        from modules.dc import add_purchase, get_dc_cache

        dc_data = get_dc_cache(user_id)
        existing = dc_data.get("purchases", []) or []

        discount = int(reward.get("discount") or 0)
        if discount > 0:
            disc_name = f"Скидка {discount}%"
            has_disc = any(str(p.get("type")) == "discounts" and str(p.get("value")) == disc_name for p in existing)
            if not has_disc:
                await add_purchase(user_id, "discounts", disc_name, from_action=True)
                lines.append(f"скидка {discount}% (в инвентаре)")

        case_num = reward.get("case_num")
        case_name = reward.get("case_name") or (f"Кейс #{case_num}" if case_num else None)
        if case_num:
            token_name = f"Бесплатный кейс: {case_name} (#{case_num})"
            has_case = any(str(p.get("type")) == "case_tokens" and str(p.get("value","")) == token_name for p in existing)
            granted_case = False
            if not has_case:
                await add_purchase(user_id, "case_tokens", token_name, from_action=True)
                lines.append(f"бесплатный кейс: {case_name}")
                granted_case = True

            # DM с кнопкой открытия кейса только когда кейс реально выдан сейчас
            if bot and notify_dm and granted_case:
                try:
                    user = bot.get_user(user_id)
                    if user is None:
                        user = await bot.fetch_user(user_id)
                    if user:
                        disc = int(reward.get("discount") or 0)
                        bonus_lines = []
                        if disc > 0:
                            bonus_lines.append(f"скидка **{disc}%** (в инвентаре)")
                        bonus_lines.append(f"бесплатный кейс **{case_name}**")
                        e1 = disnake.Embed(
                            title="🎁 Награда за достижение получена",
                            description=(
                                f"Поздравляем! Ты получил бонус за новый порог.\n\n"
                                f"> **Достижение:** {ACHIEVEMENTS.get(ach_key, {}).get('name', ach_key)}\n"
                                f"> **Бонусы:** " + ", ".join(bonus_lines) + "\n"
                                f"> **Кейс:** уже в инвентаре, можно открыть кнопкой ниже\n\n"
                                f"Награда за порог выдаётся один раз."
                            ),
                            color=disnake.Color.light_grey(),
                        )
                        view = disnake.ui.View(timeout=None)
                        view.add_item(FreeCaseOpenButton(case_num=case_num, user_id=user_id, case_name=case_name))
                        await user.send(embed=e1, view=view)
                except Exception as e:
                    logger.warning(f"buyer case DM {user_id}: {e}")
    except Exception as e:
        logger.warning(f"_grant_buyer_milestone_reward {user_id}/{ach_key}: {e}")

    return lines


async def ensure_buyer_milestone_rewards(user_id: int, bot=None, notify_dm: bool = False) -> List[str]:
    """Self-heal: если ачивка покупателя уже есть, но бонус не выдавался - выдаёт (без дублей)."""
    out: List[str] = []
    unlocked = get_user_unlocked_set(user_id)
    for ach_key in ("buyer_silver", "buyer_gold", "buyer_diamond", "buyer_crystalis", "buyer_pka"):
        if ach_key in unlocked:
            got = await _grant_buyer_milestone_reward(user_id, ach_key, bot=bot, notify_dm=notify_dm)
            if got:
                out.extend([f"{ach_key}: {x}" for x in got])
    return out


class FreeCaseOpenButton(disnake.ui.Button):
    def __init__(self, case_num: int, user_id: int, case_name: str):
        super().__init__(label=f"Открыть: {case_name}", style=disnake.ButtonStyle.green, emoji="🎁", custom_id=f"ach_free_case:{case_num}:{user_id}")
        self.case_num = case_num
        self.reward_user_id = user_id
        self.case_name = case_name

    async def callback(self, inter: disnake.MessageInteraction):
        if inter.author.id != self.reward_user_id:
            return await inter.response.send_message("❌ Эта награда не твоя.", ephemeral=True)
        await inter.response.defer()
        try:
            from clan.cases import open_case_free
            from modules.dc import get_user_purchases, get_dc_cache, save_dc_cache, sync_dc_to_json

            # списываем один токен кейса из инвентаря
            data = get_dc_cache(inter.author.id)
            purchases = data.get("purchases", [])
            token_idx = None
            for i, p in enumerate(purchases):
                if (not p.get("used")) and p.get("type") == "case_tokens" and f"(#{self.case_num})" in str(p.get("value", "")):
                    token_idx = i
                    break
            if token_idx is None:
                self.disabled = True
                try:
                    await inter.message.edit(view=self.view)
                except Exception:
                    pass
                return await inter.followup.send("Этот бесплатный кейс уже открыт/не найден в инвентаре.", ephemeral=True)

            result = await open_case_free(inter.bot, inter.author.id, self.case_num, reason=f"Награда за достижение: {self.case_name}")
            if not result.get("ok"):
                return await inter.followup.send(f"❌ {result.get('error','Ошибка')}", ephemeral=True)

            purchases[token_idx]["used"] = True
            purchases[token_idx]["used_at"] = int(time.time())
            data["purchases"] = purchases
            save_dc_cache(inter.author.id, data)
            sync_dc_to_json()

            self.disabled = True
            self.label = f"Открыто: {self.case_name}"
            try:
                await inter.message.edit(view=self.view)
            except Exception:
                pass

            case = result.get("case", {})
            desc = result.get("desc", "Приз")
            embed = disnake.Embed(
                title=f"🎉 Кейс открыт: {case.get('name', self.case_name)}",
                description=f"**Выпало:** {desc}\n\nНаграда уже начислена.",
                color=0x2ecc71,
            )
            await inter.followup.send(embed=embed)
        except Exception as e:
            logger.exception(f"FreeCaseOpenButton: {e}")
            await inter.followup.send(f"❌ Ошибка: {str(e)[:180]}", ephemeral=True)


async def _send_achievement_dm(bot, user_id: int, ach_key: str, extra_lines=None):
    try:
        ach = ACHIEVEMENTS.get(ach_key)
        if not ach:
            return
        user = bot.get_user(user_id)
        if not user:
            try:
                user = await bot.fetch_user(user_id)
            except Exception:
                return
        if not user:
            return
        color_map = {
            "gold": 0xf7c991, "green": 0x2ecc71, "blue": 0x6a9bd1,
            "purple": 0xb39ddb, "red": 0xff6b6b, "silver": 0xc6d0e0,
            "orange": 0xe08c5a, "steel": 0x96b4dc,
        }
        cat_key = ach.get("category")
        cat_color = CATEGORY_MAP.get(cat_key, {}).get("color", "gold")
        color = color_map.get(cat_color, 0xf7c991)
        cat_label = CATEGORY_MAP.get(cat_key, {}).get("label", "")
        reward = int(ach.get("reward", 0) or 0)
        extra_text = ""
        if extra_lines:
            extra_text = "\n> **Бонус:** " + ", ".join(extra_lines)
        embed = disnake.Embed(
            title="🏆 Достижение разблокировано!",
            description=(
                f"Поздравляем! Получено новое достижение.\n\n"
                f"**{ach['name']}**\n"
                f"> {ach['desc']}\n"
                f"> Категория: **{cat_label}**\n"
                f"> Награда: **+{reward} DC**{extra_text}\n\n"
                f"Награда за порог выдаётся один раз при достижении."
            ),
            color=disnake.Color.light_grey(),
            timestamp=datetime.now(timezone.utc)
        )
        embed.set_footer(text="Все достижения — в профиле")
        await user.send(embed=embed)
    except disnake.Forbidden:
        logger.debug(f"ЛС закрыты у {user_id}")
    except Exception as e:
        logger.warning(f"_send_achievement_dm {user_id}: {e}")


# ============================================================
# ТРИГГЕРЫ
# ============================================================
async def check_and_unlock(user_id: int, trigger: str, value: int = 0,
                           bot=None, **kwargs) -> List[str]:
    unlocked = []
    value = int(value or 0)

    def _try(key):
        if key in ACHIEVEMENTS and not has_achievement(user_id, key):
            unlocked.append(key)

    if trigger == "member_join":
        _try("newbie")
    elif trigger == "first_message":
        _try("first_message")
    elif trigger == "first_voice":
        _try("first_voice")
    elif trigger == "first_purchase":
        _try("first_purchase")
    elif trigger == "first_review":
        _try("first_review")
    elif trigger == "creator" and user_id == CREATOR_USER_ID:
        _try("creator")

    elif trigger == "messages_total":
        if value >= 1:    _try("first_message")
        if value >= 100:  _try("msg_100")
        if value >= 1000: _try("msg_1000")
        if value >= 5000: _try("msg_5000")

    elif trigger == "voice_total_seconds":
        if value > 0:          _try("first_voice")
        if value >= 3600:      _try("voice_1h")
        if value >= 36000:     _try("voice_10h")
        if value >= 180000:    _try("voice_50h")

    elif trigger == "reviews":
        if value >= 1: _try("first_review")

    elif trigger == "buyer_count":
        # review_count milestones / roles
        if value >= 1:  _try("buyer_bronze")
        if value >= 6:  _try("buyer_silver")
        if value >= 11: _try("buyer_gold")
        if value >= 16: _try("buyer_diamond")
        if value >= 21: _try("buyer_crystalis")
        if value >= 26: _try("buyer_pka")

    elif trigger == "balance":
        if value >= 5000:   _try("balance_5k")
        if value >= 25000:  _try("balance_25k")
        if value >= 100000: _try("balance_100k")

    elif trigger == "shop_spent":
        if value >= 5000:   _try("spent_5k")
        if value >= 25000:  _try("spent_25k")
        if value >= 100000: _try("spent_100k")

    elif trigger == "clan_deposit":
        if value >= 1:     _try("clan_first_deposit")
        if value >= 1000:  _try("clan_dep_1k")
        if value >= 10000: _try("clan_dep_10k")
        if value >= 50000: _try("clan_dep_50k")

    elif trigger == "clan_top1":
        if value: _try("clan_top1")

    elif trigger == "casino_games":
        if value >= 1:   _try("casino_first")
        if value >= 25:  _try("casino_25")
        if value >= 100: _try("casino_100")

    elif trigger == "casino_bet":
        if value >= 2000:  _try("casino_bet_2k")
        if value >= 10000: _try("casino_bet_10k")

    elif trigger == "casino_win":
        if value >= 10000: _try("casino_win_10k")

    elif trigger == "quests":
        if value >= 1:   _try("quest_1")
        if value >= 5:   _try("quest_5")
        if value >= 15:  _try("quest_15")
        if value >= 30:  _try("quest_30")
        if value >= 60:  _try("quest_60")
        if value >= 100: _try("quest_100")

    elif trigger == "staff_tickets":
        if value >= 1:  _try("staff_first_ticket")
        if value >= 10: _try("staff_10_tickets")
        if value >= 50: _try("staff_50_tickets")

    elif trigger == "staff_ratings":
        if value >= 5: _try("staff_5_ratings")

    elif trigger == "staff_rating_avg":
        # value expected as average*100 or passed via kwargs
        avg = float(kwargs.get("avg", 0) or 0)
        count = int(kwargs.get("count", 0) or 0)
        if avg >= 4.5 and count >= 10:
            _try("staff_rating_45")

    elif trigger == "staff_salary":
        _try("staff_first_salary")

    elif trigger == "role":
        role_key = kwargs.get("role_key")
        role_map = {
            "bronze": "buyer_bronze",
            "silver": "buyer_silver",
            "gold": "buyer_gold",
            "diamond": "buyer_diamond",
            "crystalis": "buyer_crystalis",
            "pka": "buyer_pka",
        }
        if role_key in role_map:
            _try(role_map[role_key])

    for key in unlocked:
        await unlock_achievement(user_id, key, bot=bot)

    return unlocked

# ============================================================
# ПЕРЕСЧЁТ ВСЕХ + ВЫДАЧА DC
# ============================================================
async def recalculate_all_achievements(bot) -> Dict[str, int]:
    from clan.core import get_user_clan, get_user_contribution, get_clan_top
    from modules.dc import get_dc_cache

    stats = {"checked": 0, "errors": 0, "dc_paid": 0}

    guild = bot.get_guild(int(CONFIG["GUILD_ID"]))
    if not guild:
        logger.warning("recalculate_all_achievements: guild not found")
        return stats

    review_counts = load_json("data/review_counts.json", {})

    for member in guild.members:
        if member.bot:
            continue
        stats["checked"] += 1
        uid = member.id
        try:
            # Базовые: Новичок выдаём всем текущим участникам (включая админов).
            await unlock_achievement(uid, "newbie", bot=bot, notify=False)
            if uid == CREATOR_USER_ID:
                await unlock_achievement(uid, "creator", bot=bot, notify=False)

            # Роли/покупатели
            role_ids = CONFIG.get("ROLE_IDS", {})
            role_pairs = [
                ("bronze", "buyer_bronze"),
                ("silver", "buyer_silver"),
                ("gold", "buyer_gold"),
                ("diamond", "buyer_diamond"),
                ("crystalis", "buyer_crystalis"),
                ("pka", "buyer_pka"),
            ]
            for role_key, ach_key in role_pairs:
                role_id = role_ids.get(role_key)
                if role_id and member.get_role(role_id):
                    await unlock_achievement(uid, ach_key, bot=bot, notify=False)

            # DC/баланс/покупки/активность
            dc_data = get_dc_cache(uid)
            balance = int(dc_data.get("balance", 0) or 0)
            await check_and_unlock(uid, "balance", value=balance, bot=bot)

            purchases = dc_data.get("purchases", []) or []
            if purchases:
                await unlock_achievement(uid, "first_purchase", bot=bot, notify=False)

            # Сумма трат: берём persisted счетчик, если он пустой — считаем по истории.
            spent_total = int(dc_data.get("shop_spent_total", 0) or 0)
            if spent_total <= 0:
                hist = dc_data.get("history", []) or []
                for h in hist:
                    amt = int(h.get("amount", 0) or 0)
                    reason = str(h.get("reason", "") or "")
                    if amt < 0 and reason.startswith("Покупка"):
                        spent_total += abs(amt)
            if spent_total > 0:
                await check_and_unlock(uid, "shop_spent", value=spent_total, bot=bot)

            messages_total = int(dc_data.get("messages_total", 0) or 0)
            # Мягкий бэкфилл для старых данных: если есть активность сегодня, считаем минимум 1.
            if messages_total <= 0 and int(dc_data.get("messages_today", 0) or 0) > 0:
                messages_total = int(dc_data.get("messages_today", 0) or 0)
            if messages_total > 0:
                await check_and_unlock(uid, "messages_total", value=messages_total, bot=bot)

            voice_total = int(dc_data.get("voice_total_seconds", 0) or 0)
            if voice_total <= 0 and int(dc_data.get("voice_time_today", 0) or 0) > 0:
                voice_total = int(dc_data.get("voice_time_today", 0) or 0)
            if voice_total > 0:
                await check_and_unlock(uid, "voice_total_seconds", value=voice_total, bot=bot)

            review_count = int(review_counts.get(str(uid), 0) or 0)
            await check_and_unlock(uid, "reviews", value=review_count, bot=bot)
            await check_and_unlock(uid, "buyer_count", value=review_count, bot=bot)

            # Клан
            user_clan = get_user_clan(uid)
            if user_clan:
                contrib = int(get_user_contribution(uid) or 0)
                await check_and_unlock(uid, "clan_deposit", value=contrib, bot=bot)
                top = get_clan_top(user_clan["id"], limit=1)
                if top and int(top[0].get("user_id", 0)) == uid:
                    await check_and_unlock(uid, "clan_top1", value=1, bot=bot)

            # Казино
            casino_games = int(dc_data.get("casino_games_total", 0) or 0)
            if casino_games > 0:
                await check_and_unlock(uid, "casino_games", value=casino_games, bot=bot)
            best_bet = int(dc_data.get("casino_best_bet", 0) or 0)
            if best_bet > 0:
                await check_and_unlock(uid, "casino_bet", value=best_bet, bot=bot)
            best_win = int(dc_data.get("casino_best_win", 0) or 0)
            if best_win > 0:
                await check_and_unlock(uid, "casino_win", value=best_win, bot=bot)

            # Испытания (квесты)
            row = db.execute(
                "SELECT COUNT(*) AS c FROM quest_progress WHERE user_id=? AND completed_at IS NOT NULL",
                (uid,)
            ).fetchone()
            q_count = int(row["c"] if row else 0)
            if q_count > 0:
                await check_and_unlock(uid, "quests", value=q_count, bot=bot)

            # Персонал
            ms = db.execute(
                "SELECT closed_tickets, total_rating, ratings_count FROM manager_stats WHERE user_id=?",
                (uid,)
            ).fetchone()
            if ms:
                closed = int(ms["closed_tickets"] or 0)
                ratings_count = int(ms["ratings_count"] or 0)
                total_rating = int(ms["total_rating"] or 0)
                avg = (total_rating / ratings_count) if ratings_count > 0 else 0.0
                if closed > 0:
                    await check_and_unlock(uid, "staff_tickets", value=closed, bot=bot)
                if ratings_count > 0:
                    await check_and_unlock(uid, "staff_ratings", value=ratings_count, bot=bot)
                    await check_and_unlock(uid, "staff_rating_avg", value=0, bot=bot, avg=avg, count=ratings_count)

        except Exception as e:
            logger.exception(f"recalculate {uid}: {e}")
            stats["errors"] += 1
            continue

    # Выдача DC за ранее полученные достижения
    rows = db.execute(
        "SELECT user_id, ach_key FROM clan_achievements WHERE rewarded=0"
    ).fetchall()

    for r in rows:
        ach = ACHIEVEMENTS.get(r["ach_key"])
        if not ach:
            db.execute("UPDATE clan_achievements SET rewarded=1 WHERE user_id=? AND ach_key=?",
                        (r["user_id"], r["ach_key"]))
            db.commit()
            continue
        reward = int(ach.get("reward", 0) or 0)
        if reward <= 0:
            db.execute("UPDATE clan_achievements SET rewarded=1 WHERE user_id=? AND ach_key=?",
                        (r["user_id"], r["ach_key"]))
            db.commit()
            continue
        try:
            from modules.dc import add_dc
            await add_dc(
                r["user_id"], reward,
                f"Достижение: {ach['name']}",
                notify=False, log=False, to_clan_pool=False
            )
            db.execute("UPDATE clan_achievements SET rewarded=1 WHERE user_id=? AND ach_key=?",
                        (r["user_id"], r["ach_key"]))
            db.commit()
            stats["dc_paid"] += reward
        except Exception as e:
            logger.warning(f"recalc reward {r['user_id']}: {e}")

    logger.info(f"Пересчёт достижений: {stats}")
    return stats


# ============================================================
# ИНИЦИАЛИЗАЦИЯ
# ============================================================
def init_achievements():
    """Миграция БД: добавляем колонку rewarded, если её нет."""
    try:
        cols = [r[1] for r in db.execute("PRAGMA table_info(clan_achievements)").fetchall()]
        if "rewarded" not in cols:
            db.execute("ALTER TABLE clan_achievements ADD COLUMN rewarded INTEGER DEFAULT 0")
            db.commit()
            logger.info("Миграция clan_achievements.rewarded добавлена")
    except Exception as e:
        logger.warning(f"Миграция rewarded: {e}")

