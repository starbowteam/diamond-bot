# clan/panels.py
# -*- coding: utf-8 -*-
"""UI и таски клановой лиги. Все игровые экраны — через clan/render.py."""
import os
import time
import asyncio
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict

import disnake
from disnake import ButtonStyle, SelectOption, PartialEmoji
from disnake.ui import Button, Select, View, Modal, TextInput
from disnake.ext import tasks

from core.utils import (
    CONFIG, logger, db, cur, load_json, save_json, log_discord,
)

from clan.core import (
    CLANS_DATA, CLUB_ROLE_ID, MIN_BALANCE,
    get_clan, get_all_clans, get_user_clan, assign_user_to_clan,
    get_clan_bank, get_clan_score, get_clan_top, get_clan_members_count,
    get_user_contribution, get_recent_contributions_all,
    get_current_cycle, start_new_cycle, close_cycle_and_pay,
    make_progress_bar, clan_status_emoji,
    MSK, EMBEDS_DIR, IMG_STRIPE, REPORT_DM_USER_ID,
    get_season_title, get_season_name,
    DAILY_CLAN_LIMIT, _get_daily_contributed,
)

from clan.quests import (
    format_quests_embed, reset_daily_quests, reset_weekly_quests,
    on_panel_click_quest_hook,
)

from clan.cases_views import CasesSelectView, show_cases_screen

from clan.render import (
    render_clan_deposits,
    render_clan_last,
    render_clan_total_pool,
    render_clan_bank,
    render_clan_top,
    render_clan_howto,
)

P = "\u3164"

# Длина label кнопки «Игромания» в панели игр (ровно 31 символов).
# Менять здесь, если нужно подогнать ширину кнопки в Discord.
GAMES_BTN_LABEL_LEN = 31
GAMES_BTN_LABEL = "Игромания".center(GAMES_BTN_LABEL_LEN, P)

EMOJI_BANK   = PartialEmoji.from_str("<:1d1ds:1552730624572391584>")
EMOJI_TOP    = PartialEmoji.from_str("<:d1edf:1552730601155596348>")
EMOJI_HOWTO  = PartialEmoji.from_str("<:infor:1552730394795970621>")

EMOJI_QUESTS = PartialEmoji.from_str("<:d11d1:1552732333394763776>")
EMOJI_SLOTS  = PartialEmoji.from_str("<:game1:1552732315606589460>")
EMOJI_CASES  = PartialEmoji(name="S21", id=1552381035092648026)

EMOJI_DEPOSITS = PartialEmoji.from_str("<:Otziv:1541808692314243172>")
EMOJI_TOTAL    = PartialEmoji.from_str("<:Politic:1539657020695650384>")

EMOJI_ROULETTE  = "<:ropulet:1550563615675781282>"
EMOJI_BLACKJACK = "<:joke:1551288467659428020>"
EMOJI_COINFLIP  = "<:coins:1539649259245408340>"

IMG_SLOTS_TOP = ("https://cdn.discordapp.com/attachments/1527006158282555412/1568106675116970034/image.png?ex=6aee9ca5&is=6aed4b25&hm=d13635215a5bb1487bd9d770ee087a10fd471fec726a5d28f4ba63ee2191fe0b&")

IMG_SEASON_TOP = ("https://cdn.discordapp.com/attachments/1527006158282555412/1584968336310145074/image.png?ex=6b2bf44a&is=6b2aa2ca&hm=d6b5cb5b510a02dd6588501f1e1a2a9c5cb99ce2bdf75f9f8b7cac77e9352fb2&")

IMG_NEWS_TOP = ("https://cdn.discordapp.com/attachments/1527006158282555412/1556729818517741649/image.png?backend=b2&ex=6ac5391f&is=6ac3e79f&hm=700cd6018aa1de7b77e8c0eafd8e2cb5d2534b7f280e6fa5bd90e6a83471bf46&")

IMG_ADMIN_TOP = ("https://cdn.discordapp.com/attachments/1527006158282555412/1553238615444815963/image.png?ex=6ab885af&is=6ab7342f&hm=cd565ec3073866b96954abcb9ef14bd41b860d9f087492ebdf6c200eecbcfdc2&")

async def _send_clan_screen(inter: disnake.MessageInteraction, buf, fname: str):
    try:
        await inter.response.defer(ephemeral=True)
    except Exception:
        pass
    try:
        file = disnake.File(buf, filename=fname)
        embed = disnake.Embed(color=6776679)
        embed.set_image(url=f"attachment://{fname}")
        await inter.followup.send(embed=embed, file=file, ephemeral=True)
    except Exception as e:
        logger.exception(f"_send_clan_screen: {e}")
        try:
            await inter.followup.send(
                content=f"❌ Ошибка рендера: `{str(e)[:200]}`",
                ephemeral=True,
            )
        except Exception:
            pass

def _time_ago(ts: int) -> str:
    try:
        sec = int(datetime.now(timezone.utc).timestamp()) - int(ts)
    except Exception:
        return "—"
    if sec < 60: return "только что"
    if sec < 3600: return f"{sec // 60} мин назад"
    if sec < 86400: return f"{sec // 3600} ч назад"
    if sec < 86400 * 2: return "вчера"
    return f"{sec // 86400} дн назад"

async def _get_balance(user_id: int) -> int:
    try:
        from modules.dc import get_user_balance
        return await get_user_balance(user_id)
    except Exception:
        try:
            from core.utils import get_dc_cache
            return get_dc_cache(user_id).get("balance", 0)
        except Exception:
            return 0

def _guild_name(inter: disnake.MessageInteraction, user_id: int) -> str:
    try:
        m = inter.guild.get_member(user_id) if inter.guild else None
        if m:
            return m.display_name
    except Exception:
        pass
    return str(user_id)

def _build_static_pool_embeds() -> List[disnake.Embed]:
    data = load_json(os.path.join(EMBEDS_DIR, "clan_pool.json"), {})
    embeds = []
    for e in data.get("embeds", []):
        embeds.append(disnake.Embed.from_dict(e))
    if not embeds:
        embeds = [disnake.Embed(color=6776679)]
    return embeds

def _build_season_static_embeds() -> List[disnake.Embed]:
    cycle = get_current_cycle()
    season_num = cycle["number"] if cycle else 1

    if cycle:
        title = f"Клубная лига — {get_season_title(season_num)}!"
    else:
        title = f"Клубная лига — {get_season_title(1)}!"

    e1 = disnake.Embed(color=6776679)
    e1.set_image(url=IMG_SEASON_TOP)

    if cycle:
        ends_ts = cycle["ends_at"]
        desc = (
            f"> Каждый клан, копит разными способами DC для клана, благодаря кнопкам ниже, ты можешь узнать как можно получить валюту для клана.\n\n"
            f"**Конец сезона:** <t:{ends_ts}:f>"
        )
    else:
        desc = (
            f"> Каждый клан, копит разными способами DC для клана, благодаря кнопкам ниже, ты можешь узнать как можно получить валюту для клана.\n\n"
            f"**Конец сезона:** межсезонье (новый сезон скоро стартует)"
        )

    e2 = disnake.Embed(title=title, description=desc, color=6776679)
    e2.set_image(url=IMG_STRIPE)

    return [e1, e2]

def _build_games_embeds() -> List[disnake.Embed]:
    data = load_json(os.path.join(EMBEDS_DIR, "clan_games.json"), {})
    embeds = []
    for e in data.get("embeds", []):
        embeds.append(disnake.Embed.from_dict(e))
    if not embeds:
        embeds = [disnake.Embed(color=6776679)]
    return embeds

async def send_detailed_report_dm(bot, user_id, clan_id, inter_guild):
    clan = get_clan(clan_id)
    if not clan: return

    bank = get_clan_bank(clan_id)
    members = get_clan_members_count(clan_id)
    top = get_clan_top(clan_id, limit=10)
    
    active_members = sum(1 for t in top if t["total"] > 0)
    zero_contrib = max(0, members - active_members)
    
    pros = []
    cons = []
    
    if bank > 10000: pros.append("Очень высокий банк клана")
    if active_members > 5: pros.append("Много активных участников")
    if top and top[0]["total"] > 5000: pros.append("Есть явный лидер по вкладу")
    
    if zero_contrib > members / 2: cons.append(f"Больше половины участников ({zero_contrib}) не внесли вклад")
    if bank < 1000: cons.append("Низкий общий банк клана")
    if not top: cons.append("Нет вкладов вообще")
    
    e1 = disnake.Embed(title=f"📊 Отчёт по клану {clan['emoji']} {clan['name']}", color=clan["color"])
    e1.add_field(name="Банк клана", value=f"`{bank} DC`", inline=True)
    e1.add_field(name="Участников", value=f"`{members} чел.`", inline=True)
    e1.add_field(name="Активных", value=f"`{active_members} чел.`", inline=True)
    e1.add_field(name="Средний вклад", value=f"`{bank // max(members, 1)} DC`", inline=True)
    
    e2 = disnake.Embed(title="🏆 Топ участников", color=clan["color"])
    if top:
        lines = []
        for i, t in enumerate(top[:10], 1):
            m = inter_guild.get_member(t["user_id"])
            name = m.display_name if m else str(t["user_id"])
            lines.append(f"`#{i}` {name} — **{t['total']} DC**")
        e2.description = "\n".join(lines)
    else:
        e2.description = "Нет вкладов."
        
    e3 = disnake.Embed(title="📋 Оценка сезона", color=clan["color"])
    e3.add_field(name="✅ Плюсы", value="\n".join(f"• {p}" for p in pros) or "• Пока нет", inline=False)
    e3.add_field(name="⚠️ Минусы", value="\n".join(f"• {c}" for c in cons) or "• Пока нет", inline=False)
    

class ClanPoolView(View):
    def __init__(self):
        super().__init__(timeout=None)

    @disnake.ui.button(
        label=f"{P}Банк клана{P}",
        style=ButtonStyle.gray,
        custom_id="clan_pool:bank",
        emoji=EMOJI_BANK
    )
    async def bank(self, button, inter: disnake.MessageInteraction):
        await on_panel_click_quest_hook(inter.author.id)

        user_clan = get_user_clan(inter.author.id)
        if not user_clan:
            return await inter.response.send_message(
                "❌ Ты не в клане. Получи роль покупателя — и получишь клан.",
                ephemeral=True,
            )

        balance = await _get_balance(inter.author.id)
        bank_sum = get_clan_bank(user_clan["id"])
        members = get_clan_members_count(user_clan["id"])
        my_contrib = get_user_contribution(inter.author.id)

        all_top = get_clan_top(user_clan["id"], limit=1000)
        my_rank = None
        for i, t in enumerate(all_top, 1):
            if t["user_id"] == inter.author.id:
                my_rank = i
                break

        to_top3 = 0
        if all_top and len(all_top) >= 3 and my_rank and my_rank > 3:
            to_top3 = max(all_top[2]["total"] - my_contrib + 1, 0)

        top3 = []
        for t in all_top[:3]:
            top3.append({
                "user_id": t["user_id"],
                "user_name": _guild_name(inter, t["user_id"]),
                "total": t["total"],
            })

        try:
            buf = render_clan_bank(
                inter.author.id, balance, user_clan,
                bank_sum, members, my_contrib, my_rank, to_top3, top3,
            )
        except Exception as e:
            logger.exception(f"render_clan_bank: {e}")
            return await inter.response.send_message(
                f"❌ Ошибка рендера: `{str(e)[:200]}`", ephemeral=True
            )

        await _send_clan_screen(inter, buf, f"clan_bank_{inter.author.id}.png")

    @disnake.ui.button(
        label=f"{P}Топ{P}",
        style=ButtonStyle.gray,
        custom_id="clan_pool:top",
        emoji=EMOJI_TOP
    )
    async def top(self, button, inter: disnake.MessageInteraction):
        await on_panel_click_quest_hook(inter.author.id)

        user_clan = get_user_clan(inter.author.id)
        if not user_clan:
            return await inter.response.send_message("❌ Ты не в клане.", ephemeral=True)

        balance = await _get_balance(inter.author.id)
        my_contrib = get_user_contribution(inter.author.id)
        top_raw = get_clan_top(user_clan["id"], limit=10)

        my_rank = None
        to_first = 0
        for i, t in enumerate(top_raw, 1):
            if t["user_id"] == inter.author.id:
                my_rank = i
                break
        if top_raw and my_rank and my_rank > 1:
            to_first = max(top_raw[0]["total"] - my_contrib + 1, 0)

        top_list = []
        for t in top_raw:
            top_list.append({
                "user_id": t["user_id"],
                "user_name": _guild_name(inter, t["user_id"]),
                "total": t["total"],
            })

        try:
            buf = render_clan_top(inter.author.id, balance, user_clan, top_list, my_rank, my_contrib, to_first)
        except Exception as e:
            logger.exception(f"render_clan_top: {e}")
            return await inter.response.send_message(f"❌ Ошибка рендера: `{str(e)[:200]}`", ephemeral=True)

        await _send_clan_screen(inter, buf, f"clan_top_{inter.author.id}.png")

    @disnake.ui.button(
        label=f"{P}О наградах лиги{P}",
        style=ButtonStyle.gray,
        custom_id="clan_pool:howto",
        emoji="<:gid1:1555654337953267794>"
    )
    async def howto(self, button, inter: disnake.MessageInteraction):
        await on_panel_click_quest_hook(inter.author.id)
        balance = await _get_balance(inter.author.id)
        try:
            buf = render_clan_howto(inter.author.id, balance)
        except Exception as e:
            logger.exception(f"render_clan_howto: {e}")
            return await inter.response.send_message(f"❌ Ошибка рендера: `{str(e)[:200]}`", ephemeral=True)
        await _send_clan_screen(inter, buf, f"clan_howto_{inter.author.id}.png")

class ClanSeasonView(View):
    def __init__(self):
        super().__init__(timeout=None)

    @disnake.ui.button(
        label=f"{P}Аркада{P}",
        style=ButtonStyle.gray,
        custom_id="clan_season:deposits",
        emoji=EMOJI_SLOTS
    )
    async def deposits(self, button, inter: disnake.MessageInteraction):
        await _send_arcade(inter)

    @disnake.ui.button(
        label=f"{P}Испытания{P}",
        style=ButtonStyle.gray,
        custom_id="clan_season:quests",
        emoji=EMOJI_QUESTS
    )
    async def quests(self, button, inter: disnake.MessageInteraction):
        await on_panel_click_quest_hook(inter.author.id)

        from clan.quests import build_quests_embeds
        try:
            embeds, file = build_quests_embeds(inter.author.id)
        except Exception as e:
            logger.exception(f"build_quests_embeds: {e}")
            return await inter.response.send_message(f"❌ Ошибка: `{str(e)[:200]}`", ephemeral=True)

        if file:
            await inter.response.send_message(embeds=embeds, file=file, ephemeral=True)
        else:
            await inter.response.send_message(embeds=embeds, ephemeral=True)

    @disnake.ui.button(
        label=f"{P}Общий пул{P}",
        style=ButtonStyle.gray,
        custom_id="clan_season:total",
        emoji=EMOJI_TOTAL
    )
    async def total(self, button, inter: disnake.MessageInteraction):
        await on_panel_click_quest_hook(inter.author.id)
        balance = await _get_balance(inter.author.id)

        clans_data = []
        total_bank = 0
        total_members = 0
        top_clan = None
        top_bank = -1

        for c in get_all_clans():
            bank = get_clan_score(c["id"])
            members = get_clan_members_count(c["id"])
            clans_data.append({"clan": c, "bank": bank, "members_count": members})
            total_bank += bank
            total_members += members
            if bank > top_bank:
                top_bank = bank
                top_clan = c

        try:
            buf = render_clan_total_pool(inter.author.id, balance, total_bank, clans_data, total_members, top_clan)
        except Exception as e:
            logger.exception(f"render_clan_total_pool: {e}")
            return await inter.response.send_message(f"❌ Ошибка рендера: `{str(e)[:200]}`", ephemeral=True)

        await _send_clan_screen(inter, buf, f"clan_pool_{inter.author.id}.png")


async def _send_arcade(inter: disnake.MessageInteraction):
    await on_panel_click_quest_hook(inter.author.id)
    e1 = disnake.Embed(color=6776679)
    e1.set_image(url="https://cdn.discordapp.com/attachments/1527006158282555412/1581162802230329446/image.png?ex=6b1e1c1c&is=6b1cca9c&hm=e156132265fb064f23346ee1d333048a995caf356037dfa96ee360dec05dafd8&")
    e2 = disnake.Embed(
        title="Аркада",
        description="> Выбери игру, чтобы сыграть.\n> Все выигрыши — 100% суммы в копилку клана.",
        color=6776679
    )
    e2.set_image(url=IMG_STRIPE)
    view = View(timeout=300)
    select = Select(
        placeholder="В какую игру хочешь сыграть?",
        options=[
            SelectOption(label="Рулетка", description="Ставь Diamond Coins на удачу!", emoji=EMOJI_ROULETTE, value="roulette"),
            SelectOption(label="Блэкджек", description="21 очко - классика казино!", emoji=EMOJI_BLACKJACK, value="blackjack"),
            SelectOption(label="Монетка", description="Орел или решка? Угадай!", emoji=EMOJI_COINFLIP, value="coinflip"),
        ],
        custom_id="clan_games_select"
    )
    select.callback = _clan_games_select_callback
    view.add_item(select)
    await inter.response.send_message(embeds=[e1, e2], view=view, ephemeral=True)

class ClanGamesView(View):
    def __init__(self):
        super().__init__(timeout=None)

    @disnake.ui.button(
        label=GAMES_BTN_LABEL,
        style=ButtonStyle.gray,
        custom_id="clan_games:slots",
        emoji=EMOJI_SLOTS
    )
    async def slots(self, button, inter: disnake.MessageInteraction):
        await _send_arcade(inter)

async def _clan_games_select_callback(inter: disnake.MessageInteraction):
    value = inter.data.values[0]
    
    if value == "cases":
        await show_cases_screen(inter)
        return
        
    from modules.systems import RouletteModal, BlackjackBetModal, CoinflipBetModal

    if value == "roulette":
        await inter.response.send_modal(RouletteModal())
    elif value == "blackjack":
        await inter.response.send_modal(BlackjackBetModal())
    elif value == "coinflip":
        await inter.response.send_modal(CoinflipBetModal())

async def send_clan_pool_panel(bot):
    ch = bot.get_channel(CONFIG["CLAN_POOL_CHANNEL_ID"])
    if not ch:
        try:
            ch = await bot.fetch_channel(CONFIG["CLAN_POOL_CHANNEL_ID"])
        except Exception:
            ch = None
    if not ch:
        logger.warning("Clan pool channel not found")
        return

    async for msg in ch.history(limit=50):
        if msg.author == bot.user:
            try:
                await msg.delete()
            except Exception:
                pass

    embeds = _build_static_pool_embeds()
    await ch.send(embeds=embeds, view=ClanPoolView())
    logger.info("Клан-копилка: панель отправлена")

async def send_clan_season_panel(bot):
    ch = bot.get_channel(CONFIG["CLAN_SEASON_CHANNEL_ID"])
    if not ch:
        try:
            ch = await bot.fetch_channel(CONFIG["CLAN_SEASON_CHANNEL_ID"])
        except Exception:
            ch = None
    if not ch:
        logger.warning("Clan season channel not found")
        return

    async for msg in ch.history(limit=50):
        if msg.author == bot.user and msg.components:
            try:
                await msg.delete()
            except Exception:
                pass
            break

    embeds = _build_season_static_embeds()
    await ch.send(embeds=embeds, view=ClanSeasonView())
    logger.info("Клан-сезон: панель отправлена")

async def send_clan_games_panel(bot):
    ch = bot.get_channel(CONFIG["CLAN_GAMES_CHANNEL_ID"])
    if not ch:
        try:
            ch = await bot.fetch_channel(CONFIG["CLAN_GAMES_CHANNEL_ID"])
        except Exception:
            ch = None
    if not ch:
        logger.warning("Clan games channel not found")
        return

    async for msg in ch.history(limit=50):
        if msg.author == bot.user:
            try:
                await msg.delete()
            except Exception:
                pass

    embeds = _build_games_embeds()
    await ch.send(embeds=embeds, view=ClanGamesView())
    logger.info("Клан-игры: панель отправлена")

async def update_clan_pool_embed(bot):
    await send_clan_pool_panel(bot)
    await send_clan_season_panel(bot)
    await send_clan_games_panel(bot)

async def _post_clan_news(bot, title: str, news: str, description: str):
    try:
        ch = bot.get_channel(CONFIG["CLAN_NEWS_CHANNEL_ID"])
        if not ch:
            ch = await bot.fetch_channel(CONFIG["CLAN_NEWS_CHANNEL_ID"])
        if not ch:
            logger.warning("Clan news channel not found")
            return

        e1 = disnake.Embed(color=6776679)
        e1.set_image(url=IMG_NEWS_TOP)

        e2 = disnake.Embed(
            title=title,
            description=f"> Новость: {news}\n\n> Описание: {description}\n",
            color=6776679
        )
        e2.set_image(url=IMG_STRIPE)

        await ch.send(embeds=[e1, e2])
        logger.info(f"Клан-новость отправлена: {title}")
    except Exception as e:
        logger.exception(f"_post_clan_news: {e}")

async def post_news_season_start(bot):
    cycle = get_current_cycle()
    if not cycle:
        return
    season_title = get_season_title(cycle["number"])
    news = f"Стартует новый сезон — **{season_title}**."
    desc = (
        f"{season_title} официально открыт. "
        f"Сезонные счётчики обнулены, отсчёт пошёл. "
        f"Два клана (Кристализация vs Аметистизация) сражаются 1v1. "
        f"Очки: вклад DC + бонусы (клатч-день x1.5, цель дня +100, серия лидерства +10%)."
    )
    await _post_clan_news(bot, f"Старт — {season_title}", news, desc)

async def post_news_season_3days(bot):
    cycle = get_current_cycle()
    if not cycle:
        return
    season_name = get_season_name(cycle["number"])
    news = f"До финала сезона «{season_name}» осталось 3 дня."
    desc = (
        f"Самое время увеличить свой вклад в банк клана. "
        f"Победитель сезона получает 65% общего банка (проигравший 35%), "
        f"а внутри клана награды делятся по вкладу с бонусами топ-3."
    )
    await _post_clan_news(bot, "До финала клубной лиги 3 дня", news, desc)

async def post_news_season_1hour(bot):
    cycle = get_current_cycle()
    if not cycle:
        return
    season_name = get_season_name(cycle["number"])
    news = f"Остался последний час до финала сезона «{season_name}»."
    desc = (
        f"Успей внести последний вклад в свой клан. "
        f"В конце сезона общий банк двух кланов делится 65/35, "
        f"а внутри клана — по вкладу с бонусами топ-3 и бустом лидера."
    )
    await _post_clan_news(bot, "Час до финала клубной лиги", news, desc)

async def post_news_season_end(bot, report: dict):
    cycle = report["cycle"]
    season_title = get_season_title(cycle["number"])
    total = sum(c["bank"] for c in report["clans"])
    top_clan = max(report["clans"], key=lambda x: x["bank"]) if report["clans"] else None

    news = f"{season_title} официально завершён."
    winner_line = ""
    if top_clan:
        winner_line = (
            f"Победитель сезона — "
            f"{top_clan['clan']['emoji']} **{top_clan['clan']['name'].upper()}** "
            f"с банком {top_clan['bank']} DC. "
        )
    desc = (
        winner_line +
        f"Общий банк двух кланов составил {total} DC. "
        f"Делёж: 65% победителю / 35% проигравшему, внутри кланов — по вкладу с бонусами топ-3. "
        f"Итоги рассчитаны ботом (выдача вручную)."
    )
    await _post_clan_news(bot, f"{season_title} завершён", news, desc)

async def post_news_weekly(bot):
    cycle = get_current_cycle()
    if not cycle:
        return

    total_bank = 0
    top_clan = None
    top_bank = -1
    for c in get_all_clans():
        bank = get_clan_score(c["id"])
        total_bank += bank
        if bank > top_bank:
            top_bank = bank
            top_clan = c

    season_name = get_season_name(cycle["number"])
    news = f"Еженедельный отчёт по сезону «{season_name}»."
    if top_clan:
        desc = (
            f"В лидерах — {top_clan['emoji']} **{top_clan['name'].upper()}** "
            f"с банком {top_bank} DC. "
            f"Общий пул всех кланов составляет {total_bank} DC. "
            f"До конца сезона осталось совсем немного — успей поддержать свой клан."
        )
    else:
        desc = f"Общий пул кланов: {total_bank} DC. Успей поддержать свой клан."
    await _post_clan_news(bot, "Итоги недели в клубной лиге", news, desc)


# ============================================================
# МОДАЛКА ОТЧЁТА (стафф-панель)
# ============================================================
class ClanReportModal(Modal):
    def __init__(self):
        super().__init__(
            title="📊 Отчёт по клану в ЛС",
            components=[
                TextInput(
                    label="ID юзера (пусто = свой клан)",
                    placeholder="Например: 796293832751972352",
                    custom_id="target_id",
                    required=False,
                    max_length=30,
                ),
            ],
            custom_id="clan_report_modal",
        )

    async def callback(self, inter: disnake.ModalInteraction):
        if not _is_admin(inter):
            return await inter.response.send_message("⛔ Нет прав.", ephemeral=True)

        await inter.response.defer(ephemeral=True)

        raw = (inter.text_values.get("target_id") or "").strip()
        check_uid = inter.author.id
        if raw:
            if not raw.isdigit():
                return await inter.edit_original_response(content="❌ ID должен быть числом.")
            check_uid = int(raw)

        clan = get_user_clan(check_uid)
        if not clan:
            return await inter.edit_original_response(
                content=f"❌ У юзера `{check_uid}` нет клана."
            )

        try:
            await send_detailed_report_dm(inter.bot, inter.author.id, clan["id"], inter.guild)
        except Exception as e:
            logger.exception(f"send_detailed_report_dm: {e}")
            return await inter.edit_original_response(content=f"❌ Ошибка отправки: `{str(e)[:200]}`")

        await inter.edit_original_response(
            content=f"✅ Отчёт по клану {clan['emoji']} **{clan['name']}** отправлен в ЛС!"
        )



class SetMyReviewsModal(Modal):
    def __init__(self):
        super().__init__(
            title="Задать количество отзывов",
            components=[
                TextInput(
                    label="Количество отзывов",
                    placeholder="Например: 12",
                    custom_id="count",
                    min_length=1,
                    max_length=5,
                    required=True,
                )
            ],
        )

    async def callback(self, inter: disnake.ModalInteraction):
        raw = (inter.text_values.get("count") or "").strip()
        if not raw.isdigit():
            return await inter.response.send_message("❌ Укажи число.", ephemeral=True)
        count = max(0, int(raw))
        await inter.response.defer(ephemeral=True)
        try:
            from core.utils import FILES, load_json, save_json
            counts = load_json(FILES["review_counts"], {})
            counts[str(inter.author.id)] = count
            save_json(FILES["review_counts"], counts)

            # обновим роль/счётчик если возможно
            try:
                from core.bot import update_user_roles, update_review_counter
                member = inter.guild.get_member(inter.author.id) if inter.guild else None
                if member:
                    await update_user_roles(member, count, keep_pka=True)
                await update_review_counter(silent=True)
            except Exception:
                pass

            # триггер ачивок покупателя
            try:
                from clan.achievements import check_and_unlock
                await check_and_unlock(inter.author.id, "reviews", value=count, bot=inter.bot)
                await check_and_unlock(inter.author.id, "buyer_count", value=count, bot=inter.bot)
            except Exception:
                pass

            await inter.edit_original_response(content=f"✅ Твоё количество отзывов установлено: **{count}**")
        except Exception as e:
            await inter.edit_original_response(content=f"❌ Ошибка: {str(e)[:180]}")
def _catalog_price_map():
    """name/value -> price (best-effort) из shop_catalog."""
    try:
        from core.utils import load_json
        catalog = load_json("catalog/shop_catalog.json", {})
    except Exception:
        catalog = {}
    mp = {}
    for cat_key, cat in (catalog or {}).items():
        for item_key, item in (cat.get("items") or {}).items():
            price = int(item.get("price", 0) or 0)
            name = str(item.get("name", "")).strip()
            if name:
                mp[(cat_key, name)] = price
            # sometimes value stored as key-like name
            mp[(cat_key, str(item_key))] = price
    return mp


async def _refund_all_unused_purchases() -> dict:
    import json as _json
    from core.utils import db, cur
    from modules.dc import add_dc, get_dc_cache, save_dc_cache, sync_dc_to_json

    price_map = _catalog_price_map()
    rows = cur.execute("SELECT user_id, purchases FROM dc_cache").fetchall()
    users = 0
    items = 0
    refunded = 0
    for row in rows:
        uid = int(row["user_id"])
        try:
            purchases = _json.loads(row["purchases"]) if row["purchases"] else []
        except Exception:
            purchases = []
        if not purchases:
            continue
        keep = []
        user_refund = 0
        user_items = 0
        for p in purchases:
            if p.get("used"):
                keep.append(p)
                continue
            ptype = str(p.get("type") or "")
            pval = str(p.get("value") or "")
            price = price_map.get((ptype, pval), 0)
            if price <= 0:
                # try by stripping emoji-like names not needed; fallback 0 (skip unsafe refund)
                keep.append(p)
                continue
            user_refund += price
            user_items += 1
        if user_items <= 0:
            continue
        data = get_dc_cache(uid)
        data["purchases"] = keep
        save_dc_cache(uid, data)
        await add_dc(uid, user_refund, "Возврат за товары (очистка инвентаря)", notify=False, log=False, to_clan_pool=False)
        users += 1
        items += user_items
        refunded += user_refund
    sync_dc_to_json()
    return {"users": users, "items": items, "refunded": refunded}


class _RefundAllConfirmView(disnake.ui.View):
    def __init__(self):
        super().__init__(timeout=60)

    @disnake.ui.button(label="Да, вернуть всем", style=disnake.ButtonStyle.danger, emoji="⚠️")
    async def confirm(self, button: disnake.ui.Button, inter: disnake.MessageInteraction):
        if not _is_admin(inter):
            return await inter.response.send_message("❌ Нет прав.", ephemeral=True)
        await inter.response.defer()
        try:
            res = await _refund_all_unused_purchases()
            await inter.edit_original_response(
                content=f"✅ Готово. Пользователей: **{res['users']}**, товаров возвращено: **{res['items']}**, начислено: **{res['refunded']} DC**.",
                view=None,
            )
        except Exception as e:
            await inter.edit_original_response(content=f"❌ Ошибка: {str(e)[:200]}", view=None)

    @disnake.ui.button(label="Отмена", style=disnake.ButtonStyle.secondary)
    async def cancel(self, button: disnake.ui.Button, inter: disnake.MessageInteraction):
        if not _is_admin(inter):
            return await inter.response.send_message("❌ Нет прав.", ephemeral=True)
        await inter.response.edit_message(content="Отменено.", view=None)


class ClanAdminSelect(disnake.ui.StringSelect):
    def __init__(self):
        options = [
            SelectOption(label="🚀Начало новой клановой лиги", description="Закрыть сезон v1, перераспределить в 2 клана, старт 2.0", emoji="🚀", value="start_league_v2"),
            SelectOption(label="🔄Обновить кланы", description="Роли + чистка + перераспределение", emoji="👥", value="update_clans"),
            SelectOption(label="🔥Пересобрать кланы", description="Снять роли у всех и исключить игроков", emoji="⚠️", value="rebuild_clans"),
            SelectOption(label="🏆Пересчитать достижения", description="Выдать всем заслуженные ачивки и DC по ним", emoji="🏆", value="recalc_ach"),
            SelectOption(label="💸Выдать всем бонус", description="+100 DC в копилку", emoji="💰", value="give_bonus"),
            SelectOption(label="💰Выдать выплаты за 1 сезон", description="Начислить DC по рассчитанным выплатам сезона 1", emoji="💰", value="payout_season_1"),
            SelectOption(label="🧹Обнулить мой вклад", description="Сбросить ваш вклад в текущем сезоне до 0", emoji="🧹", value="reset_my_contribution"),
            SelectOption(label="📄Отчёт по клану в ЛС", description="Полная статистика + список с ролями", emoji="📋", value="report"),
            SelectOption(label="🔁Обновить панель", description="Пересобрать панель", emoji="♻️", value="refresh"),
        ]
        super().__init__(placeholder="Выберите действие...", min_values=1, max_values=1, options=options, custom_id="clan_admin_select")

    async def callback(self, inter: disnake.MessageInteraction):
        if not _is_admin(inter):
            return await inter.response.send_message("⛔ Нет прав.", ephemeral=True)
        value = inter.data.values[0]

        # Отчёт — открывает модалку, defer не нужен
        if value == "report":
            await inter.response.send_modal(ClanReportModal())
            return

        if value == "payout_season_1":
            await inter.response.defer(with_message=True, ephemeral=True)
            try:
                from clan.core import payout_season_dc
                res = await payout_season_dc(1, force=False)
                if not res.get("ok"):
                    return await inter.edit_original_response(content=f"❌ {res.get('error','Ошибка выплаты')}")
                await inter.edit_original_response(
                    content=(
                        f"✅ **Выплаты за сезон 1 обработаны**\n\n"
                        f"> Начислено пользователям: **{res.get('paid_users',0)}**\n"
                        f"> Сумма DC: **{res.get('paid_dc',0)}**\n"
                        f"> Уже были выданы (пропущено): **{res.get('skipped',0)}**\n"
                        f"> Ошибок: **{res.get('errors',0)}**"
                    )
                )
            except Exception as e:
                logger.exception(f"payout_season_1: {e}")
                await inter.edit_original_response(content=f"❌ Ошибка: {str(e)[:300]}")
            return

        if value == "reset_my_contribution":
            await inter.response.defer(with_message=True, ephemeral=True)
            try:
                from clan.core import reset_user_contribution, get_current_cycle
                cycle = get_current_cycle()
                cycle_id = cycle["id"] if cycle else 0
                removed = reset_user_contribution(inter.author.id, cycle_id=cycle_id)
                await inter.edit_original_response(content=f"✅ Ваш вклад в текущем сезоне обнулён. Удалено: **{removed} DC**.")
            except Exception as e:
                logger.exception(f"reset_my_contribution: {e}")
                await inter.edit_original_response(content=f"❌ Ошибка: {str(e)[:200]}")
            return

        if value == "start_league_v2":
            await inter.response.send_message(
                content=(
                    "🚀 **Начало новой клановой лиги**\n\n"
                    "> Закроет текущий сезон и посчитает выплаты (v1).\n"
                    "> Опубликует сообщение о выплатах за последний сезон.\n"
                    "> Снимет роли старых кланов и перераспределит участников в **Кристализацию** и **Аметистизацию**.\n"
                    "> Обнулит сезонные счётчики и запустит новый сезон.\n\n"
                    "⚠️ Действие тяжёлое. Подтвердить?"
                ),
                view=ClanLeagueV2ConfirmView(),
                ephemeral=True,
            )
            return

        await inter.response.defer(with_message=True, ephemeral=True)

        if value == "update_clans": await self._update_clans(inter)
        elif value == "rebuild_clans": await self._confirm_rebuild(inter)
        elif value == "recalc_ach": await self._recalc_ach(inter)
        elif value == "give_bonus": await self._give_bonus(inter)
        elif value == "refresh":
            await update_clan_pool_embed(inter.bot)
            await inter.edit_original_response(content="✅ Панели обновлены.")


    async def _test_buyer_reward(self, inter: disnake.MessageInteraction):
        """Тестовая отправка награды за переход Gold -> Diamond в ЛС."""
        target_id = inter.author.id
        try:
            from clan.achievements import _grant_buyer_milestone_reward, ACHIEVEMENTS
            ach_key = "buyer_diamond"
            extra = await asyncio.wait_for(_grant_buyer_milestone_reward(target_id, ach_key, bot=inter.bot), timeout=20)
            ach = ACHIEVEMENTS.get(ach_key, {})
            user = inter.bot.get_user(target_id)
            if user is None:
                try:
                    user = await asyncio.wait_for(inter.bot.fetch_user(target_id), timeout=10)
                except Exception:
                    user = None
            sent_dm = False
            if user:
                e = disnake.Embed(
                    title="🧪 Тест: награда за переход Gold → Diamond",
                    description=(
                        f"**Порог:** {ach.get('name','Diamond Buyer')}\n"
                        f"> Скидка: **7%** (выдана в инвентарь, одноразово при переходе порога)\n"
                        f"> Кейс: **Быстрый кейс** (выдан в инвентарь, кнопка открытия в ЛС)\n"
                        f"> Награда: **+{ach.get('reward',800)} DC** (в реальном достижении выдаётся один раз при переступлении порога)\n\n"
                        f"Это тестовая отправка."
                    ),
                    color=0x2ecc71,
                )
                try:
                    await asyncio.wait_for(user.send(embed=e), timeout=10)
                    sent_dm = True
                except Exception:
                    await inter.edit_original_response(content="⚠️ Не смог отправить в ЛС, но бонусы начислены.", embed=e)
                    return
            await inter.edit_original_response(content=f"✅ Тест Gold→Diamond: бонусы {', '.join(extra) if extra else '—'}. " + (f"Отправлено в ЛС <@{target_id}>." if sent_dm else "ЛС не отправлено, но бонусы начислены."))
        except Exception as e:
            logger.exception(f"test_buyer_reward: {e}")
            try:
                await inter.edit_original_response(content=f"❌ Ошибка теста: {str(e)[:200]}")
            except Exception:
                pass
    async def _confirm_refund_all(self, inter: disnake.MessageInteraction):
        view = _RefundAllConfirmView()
        await inter.edit_original_response(
            content="⚠️ **КРИТИЧЕСКОЕ ДЕЙСТВИЕ**\nЭто очистит **неиспользованные покупки (инвентарь DC)** у всех пользователей и вернёт стоимость на баланс.\nПродолжить?",
            view=view,
        )

    async def _give_bonus(self, inter: disnake.MessageInteraction):
        try:
            cycle = get_current_cycle()
            cycle_id = cycle["id"] if cycle else 0
            for cid in [1, 3]:
                if cycle_id:
                    cur.execute("INSERT INTO clan_contributions (cycle_id, clan_id, user_id, amount, reason, ts) VALUES (?, ?, ?, ?, ?, ?)", (cycle_id, cid, 0, 100, "Админ-бонус клубам", int(time.time())))
            db.commit()
            await inter.edit_original_response(content="✅ Всем кланам начислено по **100 DC** в копилку!")
        except Exception as e:
            logger.exception(f"give_bonus: {e}")
            await inter.edit_original_response(content=f"❌ Ошибка: {str(e)[:100]}")

    async def _confirm_rebuild(self, inter: disnake.MessageInteraction):
        await inter.edit_original_response(
            content=(
                "⚠️ **Полная пересборка кланов**\n\n"
                "> Снимет роли кланов **у всех** и раскидает заново случайно.\n"
                "> Вклады за сезон переедут за людьми в их новые кланы.\n\n"
                "> Точно делаем?"
            ),
            view=ClanRebuildConfirmView()
        )

    async def _update_clans(self, inter: disnake.MessageInteraction):
        try:
            from clan.core import (
                recalculate_clan_league, MIN_BALANCE, INACTIVE_DAYS_LIMIT,
            )

            await inter.edit_original_response(
                content="⏳ Обновляю кланы: роли, чистка, распределение...\n"
                        "> Это может занять пару минут."
            )

            stats = await recalculate_clan_league(inter.guild)

            await update_clan_pool_embed(inter.bot)

            await inter.edit_original_response(
                content=(
                    f"✅ **Обновление кланов завершено**\n\n"
                    f"**Роли покупателей**\n"
                    f"> 🔍 Пересчитано (есть отзыв): **{stats['roles_checked']}**\n"
                    f"> ⚠️ Ошибок: **{stats['roles_errors']}**\n\n"
                    f"**Чистка кланов**\n"
                    f"> 📋 Условия (провалил любое — вон): баланс < {MIN_BALANCE} DC, "
                    f"нет роли покупателя, нет действий {INACTIVE_DAYS_LIMIT} дн.\n"
                    f"> 👀 Проверено участников: **{stats['members_checked']}**\n"
                    f"> 🚪 Исключено из клана: **{stats['removed']}**\n"
                    f"> 💸 Вкладов вычищено: **{stats.get('removed_dc', 0)} DC**\n"
                    f"> ⏳ Первый отсчёт активности: **{stats.get('seeded', 0)}**\n\n"
                    f"**Распределение**\n"
                    f"> ♻️ Возвращены снятые роли: **{stats.get('repaired', 0)}**\n"
                    f"> 🔄 Вклады перенесены в текущий клан: **{stats.get('moved', 0)}**\n"
                    f"> ✅ Выдан клан заново: **{stats['assigned']}**\n"
                    f"> 👥 Уже были в клане (роль на месте): **{stats['skipped']}**\n"
                    f"> ⛔ В жёстком исключении: **{stats['excluded']}**"
                )
            )
        except Exception as e:
            logger.exception(f"update_clans: {e}")
            await inter.edit_original_response(
                content=f"❌ Ошибка обновления кланов: `{str(e)[:300]}`"
            )

    async def _recalc_ach(self, inter: disnake.MessageInteraction):
        try:
            from clan.achievements import recalculate_all_achievements
            await inter.edit_original_response(
                content="⏳ Начинаю пересчёт достижений для всех юзеров...\n"
                        "> Это может занять несколько минут, всем получателям придут ЛС."
            )
            stats = await recalculate_all_achievements(inter.bot)
            await inter.edit_original_response(
                content=(
                    f"✅ **Пересчёт достижений завершён!**\n\n"
                    f"> **Проверено юзеров:** `{stats['checked']}`\n"
                    f"> **Ошибок:** `{stats['errors']}`\n"
                    f"> **Выдано DC за достижения:** `{stats.get('dc_paid', 0)}`\n\n"
                    f"> Всем получателям отправлены ЛС о новых достижениях."
                )
            )
        except Exception as e:
            logger.exception(f"recalc_ach: {e}")
            await inter.edit_original_response(
                content=f"❌ Ошибка пересчёта: `{str(e)[:300]}`"
            )

class ClanAdminView(View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(ClanAdminSelect())

def _is_admin(inter: disnake.MessageInteraction) -> bool:
    from core.utils import has_admin_command_roles
    return has_admin_command_roles(inter.author)

class ClanLeagueV2ConfirmView(View):
    def __init__(self):
        super().__init__(timeout=120)

    @disnake.ui.button(
        label="Да, запустить Лигу 2.0",
        style=ButtonStyle.danger,
        custom_id="clan_league_v2:yes",
        emoji="🚀",
    )
    async def confirm(self, button, inter: disnake.MessageInteraction):
        if not _is_admin(inter):
            return await inter.response.send_message("⛔ Нет прав.", ephemeral=True)
        await inter.response.defer(with_message=True, ephemeral=True)
        try:
            from clan.core import start_league_v2
            await inter.edit_original_response(content="⏳ Запускаю Лигу 2.0: закрываю сезон, считаю выплаты, перераспределяю кланы...", view=None)
            stats = await start_league_v2(inter.guild, inter.bot)
            try:
                await update_clan_pool_embed(inter.bot)
            except Exception:
                pass
            await inter.edit_original_response(
                content=(
                    "✅ **Новая клановая лига запущена**\n\n"
                    f"> Сезон v1 закрыт: **{'да' if stats.get('closed_v1') else 'нет/уже не было'}**\n"
                    f"> Перераспределено участников: **{stats.get('redistributed', 0)}**\n"
                    f"> Снято легаси-ролей: **{stats.get('removed_legacy_roles', 0)}**\n"
                    f"> Номер нового сезона: **{stats.get('season_number', '—')}**\n"
                    f"> Ошибок: **{stats.get('errors', 0)}**\n\n"
                    "> Кланы: **Кристализация** (Алмаз) и **Аметистизация** (Аметист). Сезон начался с момента запуска."
                ),
                view=None
            )
        except Exception as e:
            logger.exception(f"start_league_v2: {e}")
            await inter.edit_original_response(content=f"❌ Ошибка запуска Лиги 2.0: {str(e)[:300]}", view=None)

    @disnake.ui.button(
        label="Отмена",
        style=ButtonStyle.secondary,
        custom_id="clan_league_v2:no",
    )
    async def cancel(self, button, inter: disnake.MessageInteraction):
        await inter.response.edit_message(content="❌ Запуск Лиги 2.0 отменён.", view=None)


class ClanRebuildConfirmView(View):
    def __init__(self):
        super().__init__(timeout=120)

    @disnake.ui.button(
        label="Да, снять всех и раскидать",
        style=ButtonStyle.danger,
        custom_id="clan_rebuild:yes",
        emoji="🎲",
    )
    async def confirm(self, button, inter: disnake.MessageInteraction):
        if not _is_admin(inter):
            return await inter.response.send_message("⛔ Нет прав.", ephemeral=True)
        await inter.response.defer(with_message=True, ephemeral=True)
        await _run_clan_rebuild(inter)

    @disnake.ui.button(
        label="Отмена",
        style=ButtonStyle.secondary,
        custom_id="clan_rebuild:no",
    )
    async def cancel(self, button, inter: disnake.MessageInteraction):
        await inter.response.edit_message(
            content="❌ Пересборка кланов отменена.", view=None
        )

async def _run_clan_rebuild(inter: disnake.MessageInteraction):
    try:
        from clan.core import rebuild_clans_random

        await inter.edit_original_response(
            content="🎲 Пересобираю кланы: снимаю всех и раскидываю заново...\n"
                    "> Может занять пару минут, не трогай панель.",
            view=None
        )

        stats = await rebuild_clans_random(inter.guild)

        await update_clan_pool_embed(inter.bot)

        dist_lines = "\n".join(
            f"> · {name}: **{count}**" for name, count in stats["distribution"].items()
        )

        await inter.edit_original_response(
            content=(
                f"🎲 **Кланы пересобраны с нуля**\n\n"
                f"**Снято**\n"
                f"> 🚪 Освобождено от кланов: **{stats['stripped']}** чел.\n"
                f"> ⚠️ Ошибок снятия: **{stats['strip_errors']}**\n\n"
                f"**Раскидано заново (случайно)**\n"
                f"> ✅ Получили клан: **{stats['assigned']}**\n"
                f"> 🚫 Не прошли условия: **{stats['skipped']}**\n"
                f"> ⚠️ Ошибок с ролями: **{stats['role_errors']}**\n\n"
                f"**Новая раскладка**\n{dist_lines}\n\n"
                f"> 🔄 Вклады перенесены: **{stats['moved']}** записей"
            ),
            view=None
        )
    except Exception as e:
        logger.exception(f"_run_clan_rebuild: {e}")
        await inter.edit_original_response(
            content=f"❌ Ошибка пересборки: `{str(e)[:300]}`", view=None
        )

async def send_clan_admin_panel(bot):
    STAFF_CHANNEL = 1551276116679860314
    ch = bot.get_channel(STAFF_CHANNEL)
    if not ch:
        ch = await bot.fetch_channel(STAFF_CHANNEL)
    if not ch:
        return

    async for msg in ch.history(limit=30):
        if msg.author == bot.user and msg.embeds:
            for e in msg.embeds:
                if e.title and "клановой лигой" in e.title.lower():
                    try:
                        await msg.delete()
                    except Exception:
                        pass
                    break

    e = disnake.Embed(
        title="Управление клановой лигой",
        description=(
            "> Обновление кланов, пересборка случайно, пересчёт достижений, обновление панелей.\n"
            "> Сезон идёт автоматически: старт и выплата."
        ),
        color=0x676767
    )
    e.set_image(url=IMG_STRIPE)

    await ch.send(embed=e, view=ClanAdminView())

async def handle_clan_interaction(inter: disnake.MessageInteraction):
    pass

_last_payout_date = None
_news_sent = {
    "3days": None,
    "1hour": None,
    "weekly": None,
}

def start_clan_tasks(bot):
    if not _clan_cycle_task.is_running():
        _clan_cycle_task.start(bot)
    if not _clan_daily_reset_task.is_running():
        _clan_daily_reset_task.start(bot)
    if not _clan_weekly_reset_task.is_running():
        _clan_weekly_reset_task.start(bot)
    if not _clan_news_task.is_running():
        _clan_news_task.start(bot)
    if not _clan_prune_task.is_running():
        _clan_prune_task.start(bot)

@tasks.loop(minutes=1)
async def _clan_cycle_task(bot):
    """Авто-завершение сезона по ends_at (MSK timestamp) и запуск нового."""
    await bot.wait_until_ready()
    try:
        cycle = get_current_cycle()
        if not cycle:
            return
        now_ts = int(time.time())
        ends_at = int(cycle.get("ends_at") or 0)
        if ends_at <= 0 or now_ts < ends_at:
            return
        logger.info(f"Clan season auto-close: season={cycle.get('number')} ended_at={ends_at} now={now_ts}")
        closed = await close_cycle_and_pay(bot)
        if closed:
            logger.info(f"Clan season auto-close: season {cycle.get('number')} closed")
    except Exception as e:
        logger.exception(f"_clan_cycle_task: {e}")

@tasks.loop(minutes=1)
async def _clan_daily_reset_task(bot):
    await bot.wait_until_ready()
    now = datetime.now(MSK)
    if now.hour == 0 and now.minute == 0:
        reset_daily_quests()

@tasks.loop(minutes=1)
async def _clan_weekly_reset_task(bot):
    await bot.wait_until_ready()
    now = datetime.now(MSK)
    if now.weekday() == 0 and now.hour == 0 and now.minute == 0:
        reset_weekly_quests()

@tasks.loop(minutes=1)
async def _clan_news_task(bot):
    await bot.wait_until_ready()
    try:
        now = datetime.now(MSK)
        today = now.date()
        cycle = get_current_cycle()
        if not cycle:
            return

        if now.day == 25 and now.hour == 20 and now.minute < 2:
            if _news_sent["3days"] != today:
                _news_sent["3days"] = today
                await post_news_season_3days(bot)

        if now.day == 28 and now.hour == 19 and now.minute < 2:
            if _news_sent["1hour"] != today:
                _news_sent["1hour"] = today
                await post_news_season_1hour(bot)

        if now.weekday() == 6 and now.hour == 20 and now.minute < 2:
            if _news_sent["weekly"] != today:
                _news_sent["weekly"] = today
                await post_news_weekly(bot)
    except Exception as e:
        logger.exception(f"clan news task: {e}")

@tasks.loop(hours=6)
async def _clan_prune_task(bot):
    """Автоматическая чистка кланов каждые 6 часов."""
    await bot.wait_until_ready()
    try:
        from clan.core import prune_ineligible_clan_members
        guild = bot.get_guild(int(CONFIG["GUILD_ID"]))
        if not guild:
            return
        result = await prune_ineligible_clan_members(guild)
        if result["removed"] > 0:
            logger.info(
                f"🧹 Авто-чистка кланов: исключено {result['removed']} чел., "
                f"вычищено {result.get('removed_dc', 0)} DC из копилок"
            )
            await update_clan_pool_embed(bot)
    except Exception as e:
        logger.exception(f"_clan_prune_task: {e}")

def init_clan_panels():
    pass
