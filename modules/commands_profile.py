# -*- coding: utf-8 -*-
import os
import json
import asyncio
from datetime import datetime, timezone

import disnake
from disnake import ButtonStyle, SelectOption, PartialEmoji
from disnake.ui import Button, Modal, Select, TextInput, View

from core.utils import (
    CONFIG, FILES, ADD_DIR, logger,
    load_json, log_discord,
    get_dc_cache,
    clean_embed_for_discohook,
)
from modules.dc import (
    get_user_purchases,
    claim_daily_gift,
    get_daily_gift_status,
)

P = "\u3164"

_IMG_STRIPE = "https://cdn.discordapp.com/attachments/1527006158282555412/1537851307757539390/image.png?ex=6abdd8e3&is=6abc8763&hm=103c4a69ce7a0e770b41ad99b7b1fcfab93163979bbe3f15b435645bcbb7e098&"

IMG_INV_TOP   = "https://cdn.discordapp.com/attachments/1527006158282555412/1551572210811011142/image.png?ex=6ab275b9&is=6ab12439&hm=7d8e471545619f792391577a7a0bf5335995f759c5c8b09534ac840b881fc806&"
IMG_ROLES_TOP = "https://cdn.discordapp.com/attachments/1527006158282555412/1551572020427366481/image.png?ex=6ab2758c&is=6ab1240c&hm=2fec780d4d97c17f705cba8dceac2434a1e521ec92c60d43569f730d613076ca&"

# Суммарная длина подписей 3 кнопок профиля = 19 символов
PROFILE_BTN_TOTAL = 36

# Суммарная длина подписей 3 кнопок панели профиля (Профиль / Чужой профиль / Подарок)
PROFILE_PANEL_BTN_TOTAL = 32

# ============================================================
# ХЕЛПЕР ПОДПИСЕЙ
# ============================================================
def _btn_labels_total(labels, total=PROFILE_BTN_TOTAL):
    """Добивает подписи невидимыми пробелами так, чтобы СУММА == total."""
    base = sum(len(s) for s in labels)
    extra = max(0, total - base)
    n = len(labels)
    if n == 0:
        return labels
    per = extra // n
    rem = extra % n
    result = []
    for i, s in enumerate(labels):
        pad = per + (1 if i < rem else 0)
        left = pad // 2
        right = pad - left
        result.append(f"{P * left}{s}{P * right}")
    return result


# одна общая длина для всех 3 кнопки профиля
PROFILE_BTN_TOTAL = 30
_L_INV, _L_ACH, _L_CLAN = _btn_labels_total([
    "Инвентарь",
    "Достижения",
    "Клан",
], total=PROFILE_BTN_TOTAL)


# ============================================================
EMOJI_INV     = PartialEmoji(name="prize", id=1539657202170859561)
EMOJI_CLAN    = PartialEmoji(name="banks", id=1556311895106003075)
EMOJI_ACH     = PartialEmoji(name="shla",  id=1557087851949203600)


# ============================================================
# ЗАГРУЗКА EMBED-ФАЙЛОВ
# ============================================================
def load_embed_from_file(filename: str):
    path = os.path.join(ADD_DIR, filename)
    if not os.path.exists(path):
        return [disnake.Embed(title="❌ Файл не найден",
                              description=f"`{filename}`", color=0xff0000)]
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return [disnake.Embed.from_dict(clean_embed_for_discohook(e))
                for e in data.get("embeds", [])]
    except Exception as e:
        logger.error(f"load_embed err {filename}: {e}")
        return [disnake.Embed(title="❌ Ошибка", description=str(e), color=0xff0000)]


def _role_info(count: int):
    thresholds = [
        (0,  "none",      "Клуб"),
        (1,  "bronze",    "Bronze Buyer"),
        (6,  "silver",    "Silver Buyer"),
        (11, "gold",      "Gold Buyer"),
        (16, "diamond",   "Diamond Buyer"),
        (21, "crystalis", "Crystalis Buyer"),
        (26, "pka",       "Покупатель Века"),
    ]
    cur = thresholds[0]
    for t in thresholds:
        if count >= t[0]:
            cur = t
        else:
            break
    return cur[1], cur[2]


# ============================================================
# ХЕЛПЕРЫ ОТПРАВКИ
# ============================================================
async def _send_ephemeral_file(inter, buf, filename, error_prefix="❌ Ошибка"):
    try:
        file = disnake.File(buf, filename=filename)
        embed = disnake.Embed(color=6776679)
        embed.set_image(url=f"attachment://{filename}")
        if inter.response.is_done():
            await inter.followup.send(embed=embed, file=file, ephemeral=True)
        else:
            await inter.response.send_message(embed=embed, file=file, ephemeral=True)
    except Exception as e:
        logger.exception(f"_send_ephemeral_file: {e}")
        try:
            msg = f"{error_prefix}: `{str(e)[:200]}`"
            if inter.response.is_done():
                await inter.followup.send(content=msg, ephemeral=True)
            else:
                await inter.response.send_message(content=msg, ephemeral=True)
        except Exception:
            pass


async def _send_ephemeral_text(inter, content: str):
    try:
        if inter.response.is_done():
            await inter.followup.send(content=content, ephemeral=True)
        else:
            await inter.response.send_message(content=content, ephemeral=True)
    except Exception as e:
        logger.warning(f"_send_ephemeral_text: {e}")


# ============================================================
# ВЬЮ КАРТОЧКИ ПРОФИЛЯ
# ============================================================
class ProfileCardView(View):
    def __init__(self):
        super().__init__(timeout=None)

    @disnake.ui.button(
        label=_L_INV,
        style=ButtonStyle.gray,
        custom_id="pcard:inv",
        emoji=EMOJI_INV,
        row=0,
    )
    async def inv_btn(self, button, inter):
        try:
            await inter.response.defer(ephemeral=True)
        except Exception:
            pass

        purchases = await get_user_purchases(inter.author.id, only_unused=False)
        # Показываем все покупки (включая скидки/one-time), чтобы было видно куплено/использовано
        filtered = [p for p in purchases if not p.get('used')]

        try:
            from modules.dc import get_user_balance
            balance = await get_user_balance(inter.author.id)
        except Exception:
            balance = get_dc_cache(inter.author.id).get("balance", 0)

        total_spent = _total_spent(inter.author.id)

        try:
            from modules.shop.render_profile import render_inventory
            buf = await asyncio.to_thread(
                render_inventory, inter.author.id, balance, total_spent, filtered,
            )
            fname = f"inv_{inter.author.id}_{int(datetime.now(timezone.utc).timestamp())}.png"
            await _send_ephemeral_file(inter, buf, fname)
        except Exception as e:
            logger.exception(f"inv_btn: {e}")
            await _send_ephemeral_text(inter, f"❌ Ошибка: `{str(e)[:200]}`")

    @disnake.ui.button(
        label=_L_ACH,
        style=ButtonStyle.gray,
        custom_id="pcard:achievements",
        emoji=EMOJI_ACH,
        row=0,
    )
    async def ach_btn(self, button, inter):
        try:
            await inter.response.defer(ephemeral=True)
        except Exception:
            pass

        try:
            from modules.systems import render_category
        except Exception as e:
            logger.exception(f"ach_btn import: {e}")
            return await _send_ephemeral_text(
                inter, "❌ Модуль достижений недоступен"
            )

        await render_category(inter, "base")


    @disnake.ui.button(
        label=_L_CLAN,
        style=ButtonStyle.gray,
        custom_id="pcard:clan",
        emoji=EMOJI_CLAN,
        row=0,
    )
    async def clan_btn(self, button, inter):
        try:
            await inter.response.defer(ephemeral=True)
        except Exception:
            pass

        try:
            from modules.shop.render_profile import render_profile_clan
            from clan.core import (
                get_user_clan, get_user_contribution, get_clan_top,
                get_current_cycle, get_clan_members_count, get_season_title,
                get_clan_bank, TOP_BONUSES, MIN_CONTRIB_FOR_PAYOUT,
            )
            import math as _math

            clan = get_user_clan(inter.author.id)
            if not clan:
                return await _send_ephemeral_text(inter, "❌ Вы не состоите в клане. Вступите в клуб и выберите клан, чтобы открыть эту вкладку.")

            contrib = 0
            rank = None
            members_count = 0
            season_title = ""
            possible_bonus = "x1.50"
            possible_payout = 0
            avatar_bytes = None
            try:
                avatar_bytes = await inter.author.display_avatar.replace(size=256, format="png").read()
            except Exception:
                avatar_bytes = None

            cycle = get_current_cycle()
            if cycle:
                season_title = get_season_title(cycle.get("number", 0))

            contrib = get_user_contribution(inter.author.id) or 0
            top = get_clan_top(clan["id"]) or []
            for i, row in enumerate(top, start=1):
                if int(row.get("user_id", 0)) == inter.author.id:
                    rank = i
                    break
            try:
                members_count = get_clan_members_count(clan["id"])
            except Exception:
                members_count = len(top)

            # estimate possible payout
            try:
                if cycle:
                    from core.utils import cur
                    cycle_id = cycle["id"]
                    bank = get_clan_bank(clan["id"], cycle_id)
                    rows = cur.execute(
                        "SELECT user_id, joined_at FROM clan_members WHERE clan_id=? AND left_at IS NULL",
                        (clan["id"],)
                    ).fetchall()
                    members = []
                    for r in rows:
                        uid = r["user_id"]
                        try:
                            from clan.core import is_hard_excluded
                            if is_hard_excluded(uid):
                                continue
                        except Exception:
                            pass
                        c_row = cur.execute(
                            "SELECT COALESCE(SUM(amount), 0) AS s FROM clan_contributions WHERE cycle_id=? AND user_id=?",
                            (cycle_id, uid)
                        ).fetchone()
                        cval = (c_row["s"] or 0) if c_row else 0
                        joined_at = r["joined_at"] or cycle["started_at"]
                        cycle_len = max(cycle["ends_at"] - cycle["started_at"], 1)
                        days_inside = max(cycle["ends_at"] - max(joined_at, cycle["started_at"]), 0)
                        weight = days_inside / cycle_len
                        members.append({"user_id": uid, "contrib": cval, "weight": weight})
                    sorted_members = sorted(members, key=lambda x: -x["contrib"])
                    top_ids = [m["user_id"] for m in sorted_members[:3]]
                    total_eff = 0.0
                    my_eff = 0.0
                    my_bonus = 1.5
                    for m in members:
                        eligible = m["contrib"] >= MIN_CONTRIB_FOR_PAYOUT
                        if m["user_id"] in top_ids and eligible:
                            bonus = TOP_BONUSES[top_ids.index(m["user_id"])]
                        else:
                            bonus = 1.5
                        eff = (m["weight"] * bonus) if eligible else 0.0
                        total_eff += eff
                        if m["user_id"] == inter.author.id:
                            my_eff = eff
                            my_bonus = bonus
                    if contrib >= MIN_CONTRIB_FOR_PAYOUT and total_eff > 0:
                        possible_payout = _math.floor(bank * my_eff / total_eff)
                    else:
                        possible_payout = 0
                    possible_bonus = f"x{my_bonus:g}"
            except Exception:
                logger.exception("clan_btn payout estimate")

            buf = await asyncio.to_thread(
                render_profile_clan,
                inter.author.id,
                inter.author.display_name,
                avatar_bytes,
                clan,
                contrib,
                rank,
                members_count,
                season_title,
                possible_payout,
                possible_bonus,
            )
            fname = f"clan_{inter.author.id}_{int(datetime.now(timezone.utc).timestamp())}.png"
            await _send_ephemeral_file(inter, buf, fname)
        except Exception as e:
            logger.exception(f"clan_btn: {e}")
            await _send_ephemeral_text(inter, f"❌ Ошибка: `{str(e)[:200]}`")

def _total_spent(user_id: int) -> int:
    total = 0
    try:
        data = get_dc_cache(user_id)
        for h in data.get("history", []) or []:
            amt = h.get("amount", 0) or 0
            reason = h.get("reason", "") or ""
            if amt < 0 and reason.startswith("Покупка"):
                total += abs(amt)
    except Exception:
        pass
    return total


# ============================================================
# РЕНДЕР ПРОФИЛЯ В ИНТЕРАКЦИЮ
# ============================================================
async def render_profile_into_interaction(inter, user, view=None):
    """
    Рендерит карточку профиля в уже отложенную интеракцию.
    Используется из modules/achievements_views.py.
    """
    from modules.profile_card import generate_profile_card

    counts = load_json(FILES["review_counts"], {})
    review_count = counts.get(str(user.id), 0)
    role_key, _ = _role_info(review_count)

    dc = get_dc_cache(user.id)
    balance = dc.get("balance", 0)
    history = list(reversed((dc.get("history") or [])[-5:]))

    avatar_bytes = None
    try:
        avatar_bytes = await user.display_avatar.replace(size=256, format="png").read()
    except Exception as e:
        logger.warning(f"avatar fetch err: {e}")

    joined_at = None
    if isinstance(user, disnake.Member) and user.joined_at:
        joined_at = user.joined_at

    spending = _total_spent(user.id)
    work_role = ""
    work_role_color = None
    highest_role = ""
    highest_role_color = None
    member = user if isinstance(user, disnake.Member) else None
    if member is None:
        try:
            guild = inter.guild
            if guild is None:
                from core.utils import CONFIG as _CFG
                guild = inter.bot.get_guild(int(_CFG.get("GUILD_ID", 0) or 0)) if hasattr(inter, "bot") else None
            if guild:
                member = guild.get_member(user.id)
                if member is None:
                    member = await guild.fetch_member(user.id)
        except Exception:
            member = None
    if member is not None:
        work_role_id = None
        # work role
        try:
            from core.salary import SALARY_ROLES
            for rid, info in SALARY_ROLES.items():
                role = member.get_role(int(rid))
                if role:
                    work_role = str(info.get("name", "")) or role.name
                    work_role_id = role.id
                    c = getattr(role, "color", None)
                    if c and getattr(c, "value", 0):
                        work_role_color = (c.r, c.g, c.b)
                    break
        except Exception as e:
            logger.warning(f"profile work role detect: {e}")

        # highest role
        try:
            excluded_ids = {work_role_id} if work_role_id else set()
            try:
                roles_map = load_json(FILES.get("roles", "data/roles.json"), {})
                for v in (roles_map.values() if isinstance(roles_map, dict) else []):
                    try:
                        excluded_ids.add(int(v))
                    except Exception:
                        pass
            except Exception:
                pass
            try:
                from core.utils import CONFIG
                for k in ("FIXED_PKA_ROLE_ID", "CLUB_ROLE_ID"):
                    if CONFIG.get(k):
                        excluded_ids.add(int(CONFIG[k]))
            except Exception:
                pass
            try:
                from clan.core import get_user_clan as _guc
                uc = _guc(user.id)
                if uc and uc.get("role_id"):
                    excluded_ids.add(int(uc["role_id"]))
            except Exception:
                pass

            guild_id = getattr(getattr(member, "guild", None), "id", None)
            for role in sorted(getattr(member, "roles", []), key=lambda r: getattr(r, "position", 0), reverse=True):
                rid = getattr(role, "id", 0)
                name = getattr(role, "name", "") or ""
                if rid == guild_id or name == "@everyone":
                    continue
                if rid in excluded_ids or (work_role_id and rid == work_role_id):
                    continue
                low = name.lower()
                if "buyer" in low or "покупател" in low:
                    continue
                if work_role and name == work_role:
                    continue
                if low.startswith("клан ") or "clan" in low:
                    continue
                highest_role = name
                c = getattr(role, "color", None)
                if c and getattr(c, "value", 0):
                    highest_role_color = (c.r, c.g, c.b)
                break
        except Exception as e:
            logger.warning(f"profile highest role detect: {e}")

    buf = await asyncio.to_thread(
        generate_profile_card,
        user.display_name,
        user.id,
        avatar_bytes,
        role_key,
        review_count,
        balance,
        joined_at,
        history,
        spending,
        work_role,
        work_role_color,
        highest_role,
        highest_role_color,
    )

    fname = f"profile_{user.id}_{int(datetime.now(timezone.utc).timestamp())}.png"
    file = disnake.File(buf, filename=fname)
    embed = disnake.Embed(color=6776679)
    embed.set_image(url=f"attachment://{fname}")

    kwargs = dict(embed=embed, file=file, attachments=[], view=view)

    if inter.response.is_done():
        await inter.edit_original_response(**kwargs)
    else:
        await inter.response.edit_message(**kwargs)


# ============================================================
# ПОКАЗ КАРТОЧКИ ПРОФИЛЯ
# ============================================================
async def show_profile_card(
    inter,
    user: disnake.Member,
    show_view: bool = True,
    viewer: disnake.Member = None,
):
    await inter.response.defer(with_message=True, ephemeral=True)

    from modules.profile_card import generate_profile_card

    counts = load_json(FILES["review_counts"], {})
    review_count = counts.get(str(user.id), 0)
    role_key, _ = _role_info(review_count)

    dc = get_dc_cache(user.id)
    balance = dc.get("balance", 0)
    history_raw = dc.get("history", []) or []
    history = list(reversed(history_raw[-5:]))

    avatar_bytes = None
    try:
        avatar_bytes = await user.display_avatar.replace(size=256, format="png").read()
    except Exception as e:
        logger.warning(f"avatar fetch err: {e}")

    joined_at = None
    if isinstance(user, disnake.Member) and user.joined_at:
        joined_at = user.joined_at

    try:
        buf = await asyncio.to_thread(
            generate_profile_card,
            user.display_name,
            user.id,
            avatar_bytes,
            role_key,
            review_count,
            balance,
            joined_at,
            history,
        )

        filename = f"profile_{user.id}_{int(datetime.now(timezone.utc).timestamp())}.png"
        file = disnake.File(buf, filename=filename)

        embed = disnake.Embed(color=6776679)
        embed.set_image(url=f"attachment://{filename}")

        view = ProfileCardView() if show_view else None

        await inter.edit_original_response(
            content=None, embed=embed, file=file,
            attachments=[], view=view,
        )

        if viewer and viewer.id != user.id:
            asyncio.create_task(log_discord(
                title="👁️ Просмотр чужого профиля",
                description=(
                    f"> **Кто смотрел:** {viewer.mention} (`{viewer}`)\n"
                    f"> **Чей профиль:** {user.mention} (`{user}`)\n"
                    f"> **ID цели:** `{user.id}`"
                ),
                color=0xf7c991,
                channel_id=CONFIG["LOG_TICKET_CHANNEL_ID"]
            ))
        else:
            asyncio.create_task(log_discord(
                title="📇 Карточка профиля",
                description=f"> **Пользователь:** {user.mention}",
                color=0x00aaff,
                channel_id=CONFIG["LOG_TICKET_CHANNEL_ID"]
            ))
    except Exception as e:
        logger.exception(f"profile card err: {e}")
        try:
            await inter.edit_original_response(content=f"❌ Ошибка: `{str(e)[:200]}`")
        except Exception:
            pass


# ============================================================
# ЕЖЕДНЕВНЫЙ ПОДАРОК
# ============================================================
def _daily_gift_stats(user_id):
    count = 0
    total = 0
    try:
        data = get_dc_cache(user_id)
        for h in data.get("history", []) or []:
            reason = (h.get("reason", "") or "").strip()
            amt = h.get("amount", 0) or 0
            if amt <= 0:
                continue
            if reason == "Ежедневный подарок" or reason.startswith("Ежедневный подарок"):
                count += 1
                total += amt
    except Exception as e:
        logger.warning(f"_daily_gift_stats {user_id}: {e}")
    return {"count": count, "total": total}


async def show_daily_gift(inter):
    user_id = inter.author.id
    try:
        await inter.response.defer(ephemeral=True)
    except Exception:
        pass

    result = await claim_daily_gift(user_id)
    stats = _daily_gift_stats(user_id)

    try:
        from modules.dc import get_user_balance
        balance = await get_user_balance(user_id)
    except Exception:
        balance = get_dc_cache(user_id).get("balance", 0)

    try:
        from modules.shop.render_gift import render_daily_gift
        buf = await asyncio.to_thread(
            render_daily_gift,
            user_id, balance, result, stats["count"], stats["total"],
        )
        fname = f"gift_{user_id}_{int(datetime.now(timezone.utc).timestamp())}.png"
        file = disnake.File(buf, filename=fname)
        embed = disnake.Embed(color=6776679)
        embed.set_image(url=f"attachment://{fname}")
        await inter.followup.send(embed=embed, file=file, ephemeral=True)
    except Exception as e:
        logger.exception(f"show_daily_gift: {e}")
        if result.get("ok"):
            txt = f"🎁 Сегодня тебе выпало **{result['amount']} DC**!"
        else:
            txt = "⏳ Ты уже забрал подарок сегодня. Возвращайся завтра!"
        await _send_ephemeral_text(inter, txt)
        return

    if result.get("ok"):
        prize = result.get("reward_display") or result.get("reward_name") or f"+{result.get('amount',0)} DC"
        extra = f"\n> **Замена дубля:** `{result.get('fallback_from')}`" if result.get('fallback_from') else ""
        asyncio.create_task(log_discord(
            title="🎁 Ежедневный подарок",
            description=(
                f"> **Пользователь:** {inter.author.mention}\n"
                f"> **Приз:** `{prize}`\n"
                f"> **DC начислено:** `+{result.get('amount', 0)} DC`"
                f"{extra}\n"
                f"> **Следующий через 24ч:** <t:{result['next_ts']}:f>"
            ),
            color=0xffaa00,
            channel_id=CONFIG["LOG_TICKET_CHANNEL_ID"]
        ))


# ============================================================
# МОДАЛКИ
# ============================================================
class OtherProfileModal(Modal):
    def __init__(self):
        components = [
            TextInput(
                label="ID пользователя",
                placeholder="Введите ID (например, 123456789012345678)",
                custom_id="target_id",
                min_length=1, max_length=30,
            )
        ]
        super().__init__(
            title="👤 Профиль другого пользователя",
            components=components,
            custom_id="other_profile_modal",
        )

    async def callback(self, inter):
        raw = inter.text_values["target_id"].strip()
        if not raw.isdigit():
            return await inter.response.send_message(
                "❌ ID должен состоять только из цифр.", ephemeral=True
            )
        target_id = int(raw)
        if target_id == inter.author.id:
            return await inter.response.send_message(
                "❌ Это ваш ID. Используйте пункт **«Мой профиль»**.", ephemeral=True
            )
        member = inter.guild.get_member(target_id)
        if not member:
            return await inter.response.send_message(
                f"❌ Пользователь с ID `{target_id}` не найден на сервере.",
                ephemeral=True
            )
        if member.bot:
            return await inter.response.send_message(
                "❌ Нельзя смотреть профиль бота.", ephemeral=True
            )
        await show_profile_card(inter, member, show_view=False, viewer=inter.author)


# ============================================================
# ПАНЕЛЬ ПРОФИЛЯ
# ============================================================
# ============================================================
# ������ �������
# ============================================================
_P_PROFILE, _P_OTHER, _P_GIFT = _btn_labels_total(
    ["Профиль", "Чужой профиль", "Подарок"],
    total=PROFILE_PANEL_BTN_TOTAL,
)


class ProfilePanelView(View):
    def __init__(self):
        super().__init__(timeout=None)

    @disnake.ui.button(
        label=_P_PROFILE,
        style=ButtonStyle.gray,
        custom_id="profile_panel:profile",
        emoji="<:svoii:1581178334883356784>",
        row=0,
    )
    async def my_profile(self, button: disnake.ui.Button, inter: disnake.MessageInteraction):
        await show_profile_card(inter, inter.author, show_view=True)

    @disnake.ui.button(
        label=_P_OTHER,
        style=ButtonStyle.gray,
        custom_id="profile_panel:other_profile",
        emoji="<:chyyhak:1581178272862175252>",
        row=0,
    )
    async def other_profile(self, button: disnake.ui.Button, inter: disnake.MessageInteraction):
        await inter.response.send_modal(OtherProfileModal())

    @disnake.ui.button(
        label=_P_GIFT,
        style=ButtonStyle.gray,
        custom_id="profile_panel:daily_gift",
        emoji="<:gid1:1555654337953267794>",
        row=0,
    )
    async def daily_gift(self, button: disnake.ui.Button, inter: disnake.MessageInteraction):
        await show_daily_gift(inter)


PROFILE_CHANNEL_ID = 1540018373503483934


async def send_profile_panel():
    from core.bot import bot
    await bot.wait_until_ready()
    channel = bot.get_channel(PROFILE_CHANNEL_ID) or await bot.fetch_channel(PROFILE_CHANNEL_ID)
    if not channel:
        logger.warning("Profile panel channel not found")
        return

    async for msg in channel.history(limit=50):
        if msg.author == bot.user and msg.components:
            try:
                await msg.delete()
            except Exception:
                pass
            break

    embed1 = disnake.Embed(color=6776679)
    embed1.set_image(url="https://cdn.discordapp.com/attachments/1527006158282555412/1556735380877746368/image.png?backend=b2&ex=6ac53e4d&is=6ac3eccd&hm=2f257e6fbd905bcfc836b4cecef7048e3608a14cb0af356a7e8868ca1c6ed110&")
    embed2 = disnake.Embed(
        title="Твой профиль на сервере Diamond Shop",
        description=(
            "> Здесь можно увидеть свой профиль, чужой профиль, посмотреть инвентарь, "
            "узнать о своем клане и достижениях. Также - не забудь забрать свой подарок!"
        ),
        color=6776679,
    )
    embed2.set_image(url=_IMG_STRIPE)

    await channel.send(embeds=[embed1, embed2], view=ProfilePanelView())
    await log_discord(
        title="👤 Панель Профиль отправлена",
        description=f"> Сообщение отправлено в {channel.mention}",
        color=0x00ff00,
    )
