# -*- coding: utf-8 -*-
"""
HR-бот «Рабочее».

Отдельный Discord-бот (HHRU_TOKEN):
  · публикует панель заявок в канале HR_CHANNEL_ID;
  · Селектор подаёт заявку на работника;
  · заявка приходит владельцу в ЛС с кнопками «Одобрить / Отклонить»;
  · при одобрении бот выдаёт рабочую роль и уведомляет кандидата.
"""
import asyncio
import os
import re
import time
import uuid
from datetime import datetime, timezone

import disnake
from disnake import ButtonStyle, SelectOption, TextInputStyle
from disnake.ext import commands
from disnake.ui import Modal, TextInput

from core.bot import IMG_STRIPE
from core.salary import (
    SALARY_ROLES,
    SALARY_ADVANCE_DAY,
    SALARY_PAYDAY,
)
from core.utils import (
    CONFIG, DATA_DIR, logger, load_json, save_json, log_discord, is_supreme,
)
from modules.hr_render import render_salary_card

# ============================================================
# КОНФИГУРАЦИЯ
# ============================================================
HOKEN = (
    os.getenv("HOKEN")
    or os.getenv("HR_TOKEN")
    or os.getenv("HR_BOT_TOKEN")
    or os.getenv("DISCORD_HR_TOKEN")
    or ""
).strip()
HHRU_TOKEN = HOKEN  # backward compat

HR_CHANNEL_ID = 1580441626910924902
HR_OWNER_ID = 796293832751972352
SELECTOR_ROLE_ID = 1580435620055093278
HR_FIRE_ROLE_ID = 1530822331188903966
HR_STAFF_COMMON_ROLE_ID = 1423360115335106570
HR_DATA_FILE = os.path.join(DATA_DIR, "hr_applications.json")

IMG_WORK_TOP = (
    "https://cdn.discordapp.com/attachments/1527006158282555412/1584970300867477674/"
    "image.png?ex=6b2bf61f&is=6b2aa49f&"
    "hm=928ec654f7457a68a030cb624299c8b236096fac9fe659e9d5db91036dbb3269&"
)

# направление -> роль
WORK_ROLES = {
    "advertiser": 1457964854441672806,  # Рекламер
    "selector": 1580435620055093278,    # Селектор
    "seller": 1471844291595731016,      # Продавец
    "content_maker": 1539523399611580476,  # Контент Мейкер (MT)
}
DIRECTION_ORDER = ["advertiser", "selector", "seller", "content_maker"]

# направление -> префикс ника
NICK_PREFIX = {
    "advertiser": "AD",
    "selector": "SC",
    "seller": "SL",
    "content_maker": "MT",
}

EMBED_COLOR = 0x2b2d31
GREEN = 0x2ecc71
RED = 0xeb5757
BLUE = 0x5e6ad2


# ============================================================
# БОТ
# ============================================================
intents = disnake.Intents.default()
intents.members = False
intents.guilds = True

hr_bot = commands.Bot(
    command_prefix=commands.when_mentioned,
    intents=intents,
    help_command=None,
)


# ============================================================
# ХРАНИЛИЩЕ
# ============================================================
def _load_apps() -> dict:
    data = load_json(HR_DATA_FILE, {})
    return data if isinstance(data, dict) else {}


def _save_apps(apps: dict):
    save_json(HR_DATA_FILE, apps)


def _new_app_id() -> str:
    return uuid.uuid4().hex[:12]


def _find_pending_app(message_id: int):
    for app_id, app in _load_apps().items():
        try:
            if int(app.get("dm_message_id") or 0) == int(message_id):
                if app.get("status") == "pending":
                    return app_id, app
        except Exception:
            continue
    return None, None


def _reset_stuck_apps():
    """После падения бота заявки в статусе processing возвращаем в ожидание."""
    apps = _load_apps()
    changed = False
    for app in apps.values():
        if app.get("status") == "processing":
            app["status"] = "pending"
            changed = True
    if changed:
        _save_apps(apps)


# ============================================================
# ПРОВЕРКИ
# ============================================================
def _is_owner(user) -> bool:
    return int(getattr(user, "id", 0)) == HR_OWNER_ID or is_supreme(int(getattr(user, "id", 0)))


def _is_selector(member) -> bool:
    if _is_owner(member):
        return True
    try:
        return member.get_role(SELECTOR_ROLE_ID) is not None
    except Exception:
        return False


def _is_advertiser(member) -> bool:
    if _is_owner(member):
        return True
    try:
        return member.get_role(WORK_ROLES["advertiser"]) is not None
    except Exception:
        return False



def _is_fire_manager(member) -> bool:
    if _is_owner(member):
        return True
    if not isinstance(member, disnake.Member):
        return False
    try:
        return member.get_role(HR_FIRE_ROLE_ID) is not None
    except Exception:
        return False

def _strip_prefix(name: str) -> str:
    return re.sub(r"^(AD|AS|SC|SL|WT|OS)\s*\|\s*", "", name or "", flags=re.IGNORECASE).strip()


def _prefixed_nick(display_name: str, direction: str) -> str:
    prefix = NICK_PREFIX.get(direction)
    if not prefix:
        return display_name
    base = _strip_prefix(display_name) or display_name or "Участник"
    return f"{prefix} | {base}"[:32].strip()


async def _apply_nick_prefix(member, direction: str):
    prefix = NICK_PREFIX.get(direction)
    if not prefix:
        return
    new_nick = _prefixed_nick(member.display_name, direction)
    if member.display_name == new_nick:
        return
    try:
        await member.edit(nick=new_nick, reason=f"HR: направление {direction}")
    except Exception as e:
        logger.warning(f"HR: не удалось обновить ник {member.id}: {e}")


async def _resolve_candidate(guild, raw: str):
    """Понимает ID, упоминание, @username, отображаемое имя и ник."""
    text = (raw or "").strip()
    if not text:
        return None

    m = re.search(r"\d{15,25}", text)
    if m:
        candidate_id = int(m.group())
        try:
            member = guild.get_member(candidate_id) or await guild.fetch_member(candidate_id)
        except Exception:
            member = None
        if member is not None:
            return member

    low = text.lstrip("@#").strip().lower()
    if not low:
        return None

    members = [m for m in guild.members if not m.bot]
    for member in members:
        names = {
            (member.name or "").lower(),
            (member.display_name or "").lower(),
            (member.nick or "").lower(),
            (getattr(member, "global_name", "") or "").lower(),
        }
        names |= {_strip_prefix(n).lower() for n in names if n}
        if low in names:
            return member

    for member in members:
        if (member.name or "").lower().startswith(low) or (member.display_name or "").lower().startswith(low):
            return member
    return None


# ============================================================
# EMBED-Ы
# ============================================================
def _role_info(direction: str):
    role_id = WORK_ROLES[direction]
    info = SALARY_ROLES.get(role_id, {})
    return {
        "role_id": role_id,
        "label": info.get("name", direction),
        "advance": info.get("advance", 0),
        "salary": info.get("salary", 0),
    }


def _panel_embeds():
    e1 = disnake.Embed(color=6776679)
    e1.set_image(url=IMG_WORK_TOP)

    e2 = disnake.Embed(
        title="Рабочее",
        description=(
            "> В данной панеле, собрано то, что нужно рабочему персоналу, "
            "работающему в Diamond Shop"
        ),
        color=6776679,
    )
    e2.set_image(url=IMG_STRIPE)
    return [e1, e2]


def _salary_embeds(filename: str):
    e1 = disnake.Embed(color=EMBED_COLOR)
    e1.set_image(url=f"attachment://{filename}")

    e2 = disnake.Embed(
        title="Зарплаты и авансы",
        description=(
            f"> **Аванс:** {SALARY_ADVANCE_DAY} числа\n"
            f"> **Зарплата:** {SALARY_PAYDAY} числа\n"
            "> Начисления автоматические — нужна рабочая роль."
        ),
        color=EMBED_COLOR,
    )
    e2.set_image(url=IMG_STRIPE)
    return [e1, e2]


def _application_embed(
    app: dict,
    *,
    actor=None,
    member=None,
    reason: str = "",
    status: str = "",
):
    direction = app.get("direction", "")
    info = _role_info(direction)
    status = status or app.get("status", "pending")
    color = {"pending": BLUE, "approved": GREEN, "rejected": RED}.get(status, BLUE)

    candidate_id = int(app.get("candidate_id", 0) or 0)
    candidate_text = f"<@{candidate_id}>\n`{candidate_id}`"
    if member is None:
        try:
            guild = hr_bot.get_guild(int(CONFIG["GUILD_ID"]))
            member = guild.get_member(candidate_id) if guild else None
        except Exception:
            member = None
    if member is None and not candidate_id:
        candidate_text = "`не указан`"

    embed = disnake.Embed(
        title="📄 Заявка на работника",
        color=color,
        timestamp=datetime.now(timezone.utc),
    )
    embed.add_field(name="Кандидат", value=candidate_text, inline=True)
    embed.add_field(name="Направление", value=info["label"], inline=True)
    embed.add_field(name="Кто подал", value=f"<@{app.get('selector_id', 0)}>", inline=True)
    embed.add_field(
        name="О человеке",
        value=app.get("description", "—")[:1024],
        inline=False,
    )
    embed.add_field(
        name="Условия",
        value=(
            f"> Аванс: `{info['advance']} DC`\n"
            f"> ЗП: `{info['salary']} DC`\n"
            f"> Выплаты {SALARY_ADVANCE_DAY} и {SALARY_PAYDAY} числа"
        ),
        inline=False,
    )

    if status == "approved":
        embed.add_field(
            name="Решение",
            value=f"✅ Одобрено · {actor.mention if actor else '—'}",
            inline=False,
        )
    elif status == "rejected":
        embed.add_field(
            name="Решение",
            value=(
                f"❌ Отклонено · {actor.mention if actor else '—'}\n"
                f"> **Причина:** {reason or 'не указана'}"
            ),
            inline=False,
        )

    if member is not None:
        try:
            embed.set_thumbnail(url=member.display_avatar.url)
        except Exception:
            pass

    created = int(app.get("created_at", 0) or 0)
    created_text = datetime.fromtimestamp(created).strftime("%d.%m.%Y %H:%M") if created else "—"
    embed.set_footer(text=f"Заявка {app.get('id', '—')} · {created_text}")
    return embed


# ============================================================
# УВЕДОМЛЕНИЯ
# ============================================================
async def _notify_selector(app: dict, *, approved: bool, actor, reason: str = ""):
    try:
        selector_id = int(app.get("selector_id", 0) or 0)
        selector = hr_bot.get_user(selector_id) or await hr_bot.fetch_user(selector_id)
        if selector is None:
            return
        info = _role_info(app.get("direction", ""))
        candidate_id = int(app.get("candidate_id", 0) or 0)
        if approved:
            embed = disnake.Embed(
                title="✅ Заявка одобрена",
                description=(
                    f"> **Кандидат:** <@{candidate_id}>\n"
                    f"> **Направление:** {info['label']}\n"
                    f"> **Решение:** {actor.mention}"
                ),
                color=GREEN,
            )
        else:
            embed = disnake.Embed(
                title="❌ Заявка отклонена",
                description=(
                    f"> **Кандидат:** <@{candidate_id}>\n"
                    f"> **Направление:** {info['label']}\n"
                    f"> **Причина:** {reason or 'не указана'}"
                ),
                color=RED,
            )
        await selector.send(embed=embed)
    except Exception as e:
        logger.warning(f"HR: не удалось уведомить селектора: {e}")


async def _welcome_candidate(member, app: dict):
    info = _role_info(app.get("direction", ""))
    embed = disnake.Embed(
        title="✅ Тебя приняли в команду",
        description=(
            f"> **Направление:** {info['label']}\n"
            f"> **Аванс:** `{info['advance']} DC` — {SALARY_ADVANCE_DAY} числа\n"
            f"> **Зарплата:** `{info['salary']} DC` — {SALARY_PAYDAY} числа\n\n"
            "> Добро пожаловать! Если появятся вопросы — напиши Селектору."
        ),
        color=GREEN,
    )
    try:
        await member.send(embed=embed)
    except Exception:
        pass


async def _log_decision(app: dict, *, approved: bool, actor, reason: str = ""):
    info = _role_info(app.get("direction", ""))
    try:
        await log_discord(
            title="✅ HR: заявка одобрена" if approved else "❌ HR: заявка отклонена",
            description=(
                f"> **Кандидат:** <@{int(app.get('candidate_id', 0) or 0)}>\n"
                f"> **Направление:** {info['label']}\n"
                f"> **Кто подал:** <@{int(app.get('selector_id', 0) or 0)}>\n"
                f"> **Решение принял:** {actor.mention}\n"
                + (f"> **Причина:** {reason}\n" if reason else "")
            ),
            color=GREEN if approved else RED,
        )
    except Exception as e:
        logger.warning(f"HR: лог решения не отправлен: {e}")


# ============================================================
# ОДОБРЕНИЕ / ОТКАЗ
# ============================================================
async def _approve(inter: disnake.MessageInteraction):
    try:
        app_id, app = _find_pending_app(getattr(inter.message, "id", 0))
        if app_id is None:
            if not inter.response.is_done():
                return await inter.response.send_message("❌ Заявка не найдена или уже обработана.", ephemeral=True)
            return await inter.followup.send("❌ Заявка не найдена или уже обработана.", ephemeral=True)
        if not _is_owner(inter.author):
            if not inter.response.is_done():
                return await inter.response.send_message("❌ Решение принимает только владелец.", ephemeral=True)
            return await inter.followup.send("❌ Решение принимает только владелец.", ephemeral=True)
        await inter.response.defer(ephemeral=True)
    except Exception as e:
        logger.exception(f"HR approve precheck error: {e}")
        try:
            if not inter.response.is_done():
                await inter.response.send_message(f"❌ Ошибка: {str(e)[:180]}", ephemeral=True)
            else:
                await inter.followup.send(f"❌ Ошибка: {str(e)[:180]}", ephemeral=True)
        except Exception:
            pass
        return

    apps = _load_apps()
    app = apps.get(app_id)
    if not app or app.get("status") != "pending":
        return await inter.followup.send("❌ Заявка уже обработана.", ephemeral=True)

    app["status"] = "processing"
    apps[app_id] = app
    _save_apps(apps)

    def _back_to_pending():
        current = _load_apps()
        if current.get(app_id, {}).get("status") == "processing":
            current[app_id]["status"] = "pending"
            _save_apps(current)

    guild_id = int(CONFIG.get("GUILD_ID", 0) or 0)
    bot = getattr(inter, "client", None)
    guild = None
    for b in (bot, hr_bot):
        if b is None:
            continue
        guild = b.get_guild(guild_id)
        if guild:
            break
    if guild is None and bot is not None:
        try:
            guild = await bot.fetch_guild(guild_id)
        except Exception:
            guild = None
    if guild is None:
        _back_to_pending()
        return await inter.followup.send("❌ Сервер не найден.", ephemeral=True)

    candidate_id = int(app.get("candidate_id", 0) or 0)
    try:
        member = guild.get_member(candidate_id) or await guild.fetch_member(candidate_id)
    except Exception:
        member = None

    if member is None:
        _back_to_pending()
        return await inter.followup.send(
            "❌ Кандидат не найден на сервере. Заявка осталась в ожидании.",
            ephemeral=True,
        )

    role_id = _role_info(app.get("direction", ""))["role_id"]
    role = guild.get_role(role_id)
    if role is None:
        _back_to_pending()
        return await inter.followup.send(
            "❌ Роль направления не найдена. Проверь настройки.", ephemeral=True
        )

    try:
        await member.add_roles(role, reason=f"HR заявка {app_id}")
    except Exception as e:
        logger.exception(f"HR: не удалось выдать роль {role_id}: {e}")
        _back_to_pending()
        return await inter.followup.send(
            f"❌ Не удалось выдать роль: `{str(e)[:180]}`", ephemeral=True
        )

    try:
        common_role = guild.get_role(HR_STAFF_COMMON_ROLE_ID)
        if common_role and common_role not in member.roles:
            await member.add_roles(common_role, reason=f"HR заявка {app_id}: общая рабочая роль")
    except Exception as e:
        logger.warning(f"HR: не удалось выдать общую рабочую роль {HR_STAFF_COMMON_ROLE_ID}: {e}")

    await _apply_nick_prefix(member, app.get("direction", ""))

    app["status"] = "approved"
    app["decided_by"] = inter.author.id
    app["decided_at"] = int(time.time())
    apps[app_id] = app
    _save_apps(apps)

    try:
        await inter.message.edit(
            embed=_application_embed(app, actor=inter.author, member=member),
            view=None,
        )
    except Exception as e:
        logger.warning(f"HR: не удалось обновить заявку: {e}")

    await _notify_selector(app, approved=True, actor=inter.author)
    await _welcome_candidate(member, app)
    await _log_decision(app, approved=True, actor=inter.author)

    await inter.followup.send("✅ Заявка одобрена, роль выдана.", ephemeral=True)


class RejectModal(Modal):
    def __init__(self, app_id: str):
        self.app_id = app_id
        super().__init__(
            title="Отклонить заявку",
            components=[
                TextInput(
                    label="Причина отказа",
                    placeholder="Коротко: почему кандидат не подходит",
                    custom_id="reason",
                    style=TextInputStyle.paragraph,
                    min_length=3,
                    max_length=400,
                    required=True,
                )
            ],
        )

    async def callback(self, inter: disnake.ModalInteraction):
        if not _is_owner(inter.author):
            return await inter.response.send_message(
                "⛔ Решение принимает только владелец.", ephemeral=True
            )

        await inter.response.defer(ephemeral=True)

        apps = _load_apps()
        app = apps.get(self.app_id)
        if not app or app.get("status") != "pending":
            return await inter.edit_original_response(
                content="❌ Заявка уже обработана."
            )

        app["status"] = "processing"
        apps[self.app_id] = app
        _save_apps(apps)

        reason = inter.text_values["reason"].strip()
        app["status"] = "rejected"
        app["reason"] = reason
        app["decided_by"] = inter.author.id
        app["decided_at"] = int(time.time())
        apps[self.app_id] = app
        _save_apps(apps)

        try:
            message = await inter.channel.fetch_message(int(app.get("dm_message_id", 0) or 0))
            await message.edit(
                embed=_application_embed(app, actor=inter.author, reason=reason),
                view=None,
            )
        except Exception as e:
            logger.warning(f"HR: не удалось обновить отклонённую заявку: {e}")

        await _notify_selector(app, approved=False, actor=inter.author, reason=reason)
        await _log_decision(app, approved=False, actor=inter.author, reason=reason)

        await inter.edit_original_response(content="❌ Заявка отклонена.")


# ============================================================
# VIEW-Ы
# ============================================================
class DecisionView(disnake.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @disnake.ui.button(
        label="Одобрить",
        style=ButtonStyle.green,
        emoji="✅",
        custom_id="hr_decision_approve",
    )
    async def approve(self, button: disnake.ui.Button, inter: disnake.MessageInteraction):
        await _approve(inter)

    @disnake.ui.button(
        label="Отклонить",
        style=ButtonStyle.red,
        emoji="❌",
        custom_id="hr_decision_reject",
    )
    async def reject(self, button: disnake.ui.Button, inter: disnake.MessageInteraction):
        app_id, app = _find_pending_app(inter.message.id)
        if app_id is None:
            return await inter.response.send_message(
                "❌ Заявка не найдена или уже обработана.", ephemeral=True
            )
        if not _is_owner(inter.author):
            return await inter.response.send_message(
                "⛔ Решение принимает только владелец.", ephemeral=True
            )
        await inter.response.send_modal(RejectModal(app_id))


class DirectionSelect(disnake.ui.Select):
    def __init__(self):
        options = []
        for direction in DIRECTION_ORDER:
            info = _role_info(direction)
            options.append(
                SelectOption(
                    label=info["label"],
                    description=f"Аванс {info['advance']} DC · ЗП {info['salary']} DC",
                    value=direction,
                    emoji="👤",
                )
            )
        super().__init__(
            placeholder="На какого работника заявка?",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="hr_direction_select",
        )

    async def callback(self, inter: disnake.MessageInteraction):
        await inter.response.send_message(
            "Выбери кандидата из списка участников:",
            view=CandidateView(self.values[0]),
            ephemeral=True,
        )


class CandidateSelect(disnake.ui.UserSelect):
    def __init__(self, direction: str):
        self.direction = direction
        super().__init__(
            placeholder="Найди кандидата по нику",
            min_values=1,
            max_values=1,
            custom_id="hr_candidate_select",
        )

    async def callback(self, inter: disnake.MessageInteraction):
        member = self.values[0]
        if member.bot:
            return await inter.response.send_message(
                "❌ Бота нельзя принять на работу.", ephemeral=True
            )
        await inter.response.send_modal(ApplicationModal(self.direction, member))


class ManualCandidateButton(disnake.ui.Button):
    def __init__(self, direction: str):
        self.direction = direction
        super().__init__(
            label="Ввести вручную",
            style=ButtonStyle.secondary,
            emoji="⌨️",
            custom_id="hr_candidate_manual",
        )

    async def callback(self, inter: disnake.MessageInteraction):
        await inter.response.send_modal(ManualCandidateModal(self.direction))


class CandidateView(disnake.ui.View):
    def __init__(self, direction: str):
        super().__init__(timeout=300)
        self.add_item(ManualCandidateButton(direction))
        self.add_item(CandidateSelect(direction))


class DirectionView(disnake.ui.View):
    def __init__(self):
        super().__init__(timeout=300)
        self.add_item(DirectionSelect())



async def _fire_member_by_id(inter, target_id: int):
    guild = inter.guild
    if guild is None:
        return await inter.followup.send("❌ Сервер не найден.", ephemeral=True)
    member = guild.get_member(int(target_id))
    if member is None:
        try:
            member = await guild.fetch_member(int(target_id))
        except Exception:
            member = None
    if member is None:
        return await inter.followup.send("❌ Пользователь не найден на сервере.", ephemeral=True)

    removed_roles = []
    role_ids_to_remove = set(WORK_ROLES.values()) | {HR_STAFF_COMMON_ROLE_ID}
    for rid in role_ids_to_remove:
        role = guild.get_role(rid)
        if role and role in member.roles:
            try:
                await member.remove_roles(role, reason=f"HR увольнение by {inter.author.id}")
                removed_roles.append(role.name)
            except Exception as e:
                logger.warning(f"HR fire remove role {rid} from {member.id}: {e}")

    nick_changed = False
    try:
        if member.nick:
            stripped = _strip_prefix(member.nick).strip()
            new_nick = stripped[:32] if stripped else None
            if new_nick == member.name:
                new_nick = None
            if member.nick != new_nick:
                await member.edit(nick=new_nick, reason=f"HR увольнение by {inter.author.id}")
                nick_changed = True
    except Exception as e:
        logger.warning(f"HR fire nick reset {member.id}: {e}")

    roles_text = ", ".join(removed_roles) if removed_roles else "рабочие роли не найдены/не сняты"
    dm_sent = False
    try:
        dm_embed = disnake.Embed(
            title="Уведомление о увольнении",
            description=(
                f"Привет, {member.mention}.\n\n"
                f"Ты был(а) снят(а) с рабочей должности в **Diamond Shop**.\n"
                f"> **Сняты роли:** {roles_text}\n"
                f"> **Ник:** {'сброшен к базовому' if nick_changed else 'без изменений'}\n\n"
                f"Если считаешь, что это ошибка — свяжись с руководством."
            ),
            color=RED,
        )
        await member.send(embed=dm_embed)
        dm_sent = True
    except Exception:
        dm_sent = False

    await inter.followup.send(
        f"✅ Сотрудник {member.mention} уволен.\n• Сняты роли: {roles_text}\n• Ник: {'сброшен к базовому' if nick_changed else 'без изменений/не удалось'}\n• ЛС сотруднику: {'отправлено' if dm_sent else 'не удалось отправить'}",
        ephemeral=True,
    )
class FireSelect(disnake.ui.StringSelect):
    def __init__(self, workers):
        options = []
        for m, dirs in workers[:25]:
            role_label = ", ".join(dirs) if dirs else "staff"
            options.append(SelectOption(
                label=(m.display_name or m.name)[:100],
                description=f"ID {m.id} • {role_label}"[:100],
                value=str(m.id),
            ))
        self._has_workers = bool(options)
        if not options:
            options = [SelectOption(label="Список пуст (введи вручную)", value="none", description="Нажми кнопку «Ввести вручную»")]
        super().__init__(placeholder="Выбери сотрудника", min_values=1, max_values=1, options=options, custom_id="hr_fire_select")

    async def callback(self, inter: disnake.MessageInteraction):
        if not _is_fire_manager(inter.author):
            return await inter.response.send_message("❌ Нет прав.", ephemeral=True)
        val = self.values[0]
        if val == "none":
            return await inter.response.send_message("Список пуст — используй кнопку «Ввести вручную».", ephemeral=True)
        await inter.response.defer(ephemeral=True)
        await _fire_member_by_id(inter, int(val))


class FireManualModal(disnake.ui.Modal):
    def __init__(self):
        super().__init__(
            title="Уволить по ID/нику",
            components=[TextInput(label="ID или @ник/имя", custom_id="target", placeholder="123... или @username", min_length=2, max_length=64)],
        )

    async def callback(self, inter: disnake.ModalInteraction):
        if not _is_fire_manager(inter.author):
            return await inter.response.send_message("❌ Нет прав.", ephemeral=True)
        raw = inter.text_values.get("target", "").strip()
        guild = inter.guild
        if guild is None:
            return await inter.response.send_message("❌ Сервер не найден.", ephemeral=True)
        member = await _resolve_candidate(guild, raw)
        if member is None:
            return await inter.response.send_message("❌ Пользователь не найден.", ephemeral=True)
        await inter.response.defer(ephemeral=True)
        removed_roles = []
        role_ids_to_remove = set(WORK_ROLES.values()) | {HR_STAFF_COMMON_ROLE_ID}
        for rid in role_ids_to_remove:
            role = guild.get_role(rid)
            if role and role in member.roles:
                try:
                    await member.remove_roles(role, reason=f"HR увольнение by {inter.author.id}")
                    removed_roles.append(role.name)
                except Exception as e:
                    logger.warning(f"HR fire remove role {rid} from {member.id}: {e}")
        # снять ник-приписку (вернуть оригинальный ник без префикса / системный)
        nick_changed = False
        try:
            if member.nick:
                stripped = _strip_prefix(member.nick).strip()
                new_nick = stripped[:32] if stripped else None
                # если после снятия префикса ник совпадает с username - можно убрать ник
                if new_nick == member.name:
                    new_nick = None
                if member.nick != new_nick:
                    await member.edit(nick=new_nick, reason=f"HR увольнение by {inter.author.id}")
                    nick_changed = True
        except Exception as e:
            logger.warning(f"HR fire nick reset {member.id}: {e}")
        roles_text = ", ".join(removed_roles) if removed_roles else "рабочие роли не найдены/не сняты"
        await inter.followup.send(
            f"✅ Сотрудник {member.mention} уволен.\n• Сняты роли: {roles_text}\n• Ник: {'сброшен к базовому' if nick_changed else 'без изменений/не удалось'}",
            ephemeral=True,
        )


class FireManualButton(disnake.ui.Button):
    def __init__(self):
        super().__init__(label="Ввести вручную", style=ButtonStyle.secondary, emoji="🔎", custom_id="hr_fire_manual")

    async def callback(self, inter: disnake.MessageInteraction):
        if not _is_fire_manager(inter.author):
            return await inter.response.send_message("❌ Нет прав.", ephemeral=True)
        await inter.response.send_modal(FireManualModal())


class FireView(disnake.ui.View):
    def __init__(self, workers):
        super().__init__(timeout=300)
        self.add_item(FireManualButton())
        self.add_item(FireSelect(workers))

class WorkPanelSelect(disnake.ui.Select):
    def __init__(self):
        super().__init__(
            placeholder="Выбери раздел",
            min_values=1,
            max_values=1,
            options=[
                SelectOption(
                    label="Подать заявку на работника",
                    description="Отправить кандидата владельцу",
                    value="apply",
                    emoji=disnake.PartialEmoji(name="banne1", id=1538551829246513312),
                ),
                SelectOption(
                    label="Зарплаты",
                    description="Ставки и даты выплат по ролям",
                    value="salary",
                    emoji=disnake.PartialEmoji(name="cakleb", id=1553236134316875846),
                ),
                SelectOption(
                    label="Панель Рекламщика",
                    description="Топ рекламщиков, награды и твоя ссылка",
                    value="ref",
                    emoji=disnake.PartialEmoji(name="wmore", id=1552330925684162580),
                ),
                SelectOption(
                    label="Правила работников",
                    description="Обязанности и правила для каждой роли",
                    value="rules",
                    emoji=disnake.PartialEmoji(name="questi", id=1544371841118773328),
                ),
                SelectOption(
                    label="Уволить",
                    description="Снять рабочие роли и убрать приписку",
                    value="fire",
                    emoji=disnake.PartialEmoji(name="jsons", id=1538401299459080263),
                ),
            ],
            custom_id="hr_work_panel",
        )

    async def callback(self, inter: disnake.MessageInteraction):
        value = self.values[0]

        if value == "apply":
            if not _is_selector(inter.author):
                return await inter.response.send_message(
                    "⛔ Заявки может подавать только Селектор.", ephemeral=True
                )
            return await inter.response.send_message(
                "На какого работника заявка?",
                view=DirectionView(),
                ephemeral=True,
            )

        if value == "salary":
            try:
                buf = render_salary_card()
            except Exception as e:
                logger.exception(f"HR: ошибка рендера зарплат: {e}")
                return await inter.response.send_message(
                    "❌ Не удалось собрать картинку с зарплатами.",
                    ephemeral=True,
                )
            file = disnake.File(buf, filename="salary.png")
            return await inter.response.send_message(
                embeds=_salary_embeds("salary.png"),
                file=file,
                ephemeral=True,
            )

        if value == "ref":
            if not _is_advertiser(inter.author):
                return await inter.response.send_message(
                    "❌ Эта панель доступна только рекламщикам (AD).",
                    ephemeral=True,
                )
            await inter.response.defer(ephemeral=True)
            try:
                from core.referrals import ensure_user_ref_link, get_user_ref_stats, get_ref_leaderboard
                from bonus import render as brender

                link = await ensure_user_ref_link(inter.client, inter.author.id)
                if not link:
                    return await inter.followup.send(
                        "❌ Не удалось создать реф-ссылку. Попробуй позже.",
                        ephemeral=True,
                    )
                stats = get_user_ref_stats(inter.author.id)
                leaderboard = get_ref_leaderboard(limit=200)
                by_uid = {int(r.get("user_id") or 0): r for r in leaderboard}

                guild = inter.guild
                # include all AD members (even with 0 referrals)
                ad_role = guild.get_role(WORK_ROLES["advertiser"]) if guild else None
                ad_members = list(ad_role.members) if ad_role else []
                # ensure author is present too
                if inter.author not in ad_members:
                    ad_members.append(inter.author)

                merged = []
                seen = set()
                for m in ad_members:
                    uid = int(m.id)
                    seen.add(uid)
                    row = dict(by_uid.get(uid) or {})
                    row.setdefault("user_id", uid)
                    row.setdefault("total", 0)
                    row.setdefault("rewarded", 0)
                    row.setdefault("alive", 0)
                    row.setdefault("earned", int(row.get("rewarded") or 0) * 50)
                    row["name"] = m.display_name
                    merged.append(row)

                # include any referrers not in AD role (safety)
                for uid, row in by_uid.items():
                    if uid in seen:
                        continue
                    row = dict(row)
                    name = None
                    if guild and uid:
                        mem = guild.get_member(uid)
                        if mem:
                            name = mem.display_name
                    if not name:
                        try:
                            u = inter.client.get_user(uid) or await inter.client.fetch_user(uid)
                            name = getattr(u, "global_name", None) or getattr(u, "name", None)
                        except Exception:
                            name = None
                    row["name"] = name or f"ID {uid}"
                    merged.append(row)

                leaderboard = sorted(
                    merged,
                    key=lambda r: (int(r.get("rewarded") or 0), int(r.get("total") or 0), int(r.get("earned") or 0), -int(r.get("user_id") or 0)),
                    reverse=True,
                )
                # keep top 8, but ensure current user is visible
                top = leaderboard[:8]
                me_id = int(inter.author.id)
                if not any(int(r.get("user_id") or 0) == me_id for r in top):
                    me_row = next((r for r in leaderboard if int(r.get("user_id") or 0) == me_id), None)
                    if me_row:
                        top = top[:7] + [me_row]
                leaderboard = top
                buf = await asyncio.to_thread(
                    brender.render_ref_panel,
                    inter.author.id,
                    inter.author.display_name,
                    stats,
                    link.get("invite_url", ""),
                    leaderboard,
                )
                file = disnake.File(buf, filename="refs.png")
                e1 = disnake.Embed(color=EMBED_COLOR)
                e1.set_image(url="attachment://refs.png")
                ref_url = link.get("invite_url", "")
                e2 = disnake.Embed(
                    title="🔗 Твоя реферальная ссылка",
                    description=f"Ссылка (личная, для приглашений):\n```\n{ref_url}\n```",
                    color=EMBED_COLOR,
                )
                e2.set_image(url=IMG_STRIPE)
                return await inter.followup.send(
                    embeds=[e1, e2], file=file, ephemeral=True
                )
            except Exception as e:
                logger.exception(f"HR: ошибка реф-панели: {e}")
                return await inter.followup.send(
                    "❌ Не удалось открыть реф-панель.", ephemeral=True
                )

        if value == "rules":
            try:
                from modules.hr_render import render_worker_rules
                buf = render_worker_rules()
                file = disnake.File(buf, filename="worker_rules.png")
                e1 = disnake.Embed(color=EMBED_COLOR)
                e1.set_image(url="attachment://worker_rules.png")
                e2 = disnake.Embed(
                    title="Правила работников",
                    description="> Ознакомься с обязанностями и правилами своей роли.",
                    color=EMBED_COLOR,
                )
                e2.set_image(url=IMG_STRIPE)
                return await inter.response.send_message(embeds=[e1, e2], file=file, ephemeral=True)
            except Exception as e:
                logger.exception(f"HR: ошибка правил работников: {e}")
                return await inter.response.send_message("❌ Не удалось открыть правила.", ephemeral=True)

        if value == "fire":
            if not _is_fire_manager(inter.author):
                return await inter.response.send_message("❌ Уволить может только роль управления персоналом.", ephemeral=True)
            guild = inter.guild
            if guild is None:
                return await inter.response.send_message("❌ Сервер не найден.", ephemeral=True)
            # собираем работников (с рабочими ролями)
            worker_role_ids = set(WORK_ROLES.values()) | {HR_STAFF_COMMON_ROLE_ID}
            workers = []
            for m in guild.members:
                if m.bot:
                    continue
                m_role_ids = {r.id for r in m.roles}
                has = [d for d, rid in WORK_ROLES.items() if rid in m_role_ids]
                if has or (HR_STAFF_COMMON_ROLE_ID in m_role_ids):
                    workers.append((m, has))
            workers.sort(key=lambda x: (x[0].display_name or "").lower())
            workers = workers[:25]
            view = FireView(workers)
            return await inter.response.send_message("Выбери сотрудника для увольнения:", view=view, ephemeral=True)


class WorkPanelView(disnake.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(WorkPanelSelect())


async def _create_application(inter, direction: str, member, description: str):
    """Создаёт заявку и отправляет её владельцу. Вызывать после defer()."""
    info = _role_info(direction)
    app_id = _new_app_id()

    app = {
        "id": app_id,
        "candidate_id": member.id,
        "direction": direction,
        "selector_id": inter.author.id,
        "description": description,
        "status": "pending",
        "created_at": int(time.time()),
        "dm_message_id": 0,
        "decided_by": 0,
        "decided_at": 0,
        "reason": "",
    }
    apps = _load_apps()
    apps[app_id] = app
    _save_apps(apps)

    embed = _application_embed(app, member=member, status="pending")

    # Предпочитаем HR-бота для ЛС владельцу (отдельный бот), fallback на основной
    bot = hr_bot or getattr(inter, "client", None)
    sent = None
    try:
        owner = bot.get_user(HR_OWNER_ID)
        if owner is None:
            owner = await bot.fetch_user(HR_OWNER_ID)
        if owner is None:
            raise RuntimeError("owner not found")
        sent = await owner.send(embed=embed, view=DecisionView())
        logger.info(f"HR: заявка {app_id} отправлена в ЛС владельцу от {getattr(getattr(bot,'user',None),'name','unknown')}")
    except Exception as e:
        logger.warning(f"HR: не удалось отправить DM владельцу через HR-бота ({e}), пробую fallback")
        try:
            fallback = getattr(inter, "client", None) or bot
            channel = fallback.get_channel(HR_CHANNEL_ID) or await fallback.fetch_channel(HR_CHANNEL_ID)
            if channel:
                sent = await channel.send(embed=embed, view=DecisionView())
        except Exception as e2:
            logger.error(f"HR: не удалось отправить заявку: {e2}")

    if sent is None:
        apps = _load_apps()
        apps.pop(app_id, None)
        _save_apps(apps)
        return await inter.edit_original_response(
            content="❌ Не удалось отправить заявку владельцу. Попробуй позже."
        )

    apps = _load_apps()
    apps[app_id]["dm_message_id"] = sent.id
    _save_apps(apps)

    await inter.edit_original_response(
        content=(
            "✅ Заявка отправлена владельцу.\n"
            f"> Кандидат: {member.mention}\n"
            f"> Направление: **{info['label']}**"
        )
    )


class ApplicationModal(Modal):
    def __init__(self, direction: str, member):
        self.direction = direction
        self.member = member
        info = _role_info(direction)
        super().__init__(
            title=f"Заявка · {info['label']}",
            components=[
                TextInput(
                    label=f"Кандидат: {member.display_name}"[:45],
                    placeholder="Описание о человеке",
                    custom_id="description",
                    style=TextInputStyle.paragraph,
                    min_length=5,
                    max_length=900,
                    required=True,
                ),
            ],
        )

    async def callback(self, inter: disnake.ModalInteraction):
        await inter.response.defer(ephemeral=True)
        await _create_application(
            inter,
            self.direction,
            self.member,
            inter.text_values["description"].strip(),
        )


class ManualCandidateModal(Modal):
    def __init__(self, direction: str):
        self.direction = direction
        info = _role_info(direction)
        super().__init__(
            title=f"Заявка · {info['label']}",
            components=[
                TextInput(
                    label="Кандидат",
                    placeholder="ID, @упоминание, ник или отображаемое имя",
                    custom_id="candidate",
                    min_length=2,
                    max_length=100,
                    required=True,
                ),
                TextInput(
                    label="Описание о человеке",
                    placeholder="Опыт, онлайн, чем занимался, почему подходит",
                    custom_id="description",
                    style=TextInputStyle.paragraph,
                    min_length=5,
                    max_length=900,
                    required=True,
                ),
            ],
        )

    async def callback(self, inter: disnake.ModalInteraction):
        await inter.response.defer(ephemeral=True)

        guild = hr_bot.get_guild(int(CONFIG["GUILD_ID"]))
        if guild is None:
            return await inter.edit_original_response(content="❌ Сервер не найден.")

        member = await _resolve_candidate(guild, inter.text_values["candidate"])
        if member is None:
            return await inter.edit_original_response(
                content=(
                    "❌ Кандидат не найден. Укажи ID, @упоминание, ник "
                    "или выбери участника из списка."
                )
            )
        if member.bot:
            return await inter.edit_original_response(content="❌ Бота нельзя принять на работу.")

        await _create_application(
            inter,
            self.direction,
            member,
            inter.text_values["description"].strip(),
        )


# ============================================================
# ПАНЕЛЬ
# ============================================================
async def post_work_panel(bot=None):
    bot = bot or hr_bot
    channel = bot.get_channel(HR_CHANNEL_ID)
    if channel is None:
        try:
            channel = await bot.fetch_channel(HR_CHANNEL_ID)
        except Exception as e:
            logger.warning(f"HR: канал {HR_CHANNEL_ID} не найден: {e}")
            return

    async for msg in channel.history(limit=100):
        if msg.author.id != getattr(bot.user, "id", None):
            continue
        is_panel = False
        for row in msg.components:
            for component in getattr(row, "children", []):
                if getattr(component, "custom_id", "") == "hr_work_panel":
                    is_panel = True
                    break
            if is_panel:
                break
        if not is_panel:
            continue
        try:
            await msg.delete()
        except Exception:
            pass

    await channel.send(embeds=_panel_embeds(), view=WorkPanelView())
    logger.info("HR: панель «Рабочее» обновлена")


_panel_posted = False
_views_ready = False


@hr_bot.event
async def on_ready():
    global _panel_posted, _views_ready
    logger.info(f"HR-бот запущен как {hr_bot.user} (id={getattr(hr_bot.user, 'id', 0)})")
    try:
        await hr_bot.change_presence(
            status=disnake.Status.online,
            activity=disnake.Activity(type=disnake.ActivityType.watching, name="Рассматриваю заявки на работу"),
        )
        logger.info("HR-бот статус установлен: Рассматриваю заявки на работу")
    except Exception as e:
        logger.warning(f"HR presence error: {e}")

    if not _views_ready:
        hr_bot.add_view(DecisionView())
        _views_ready = True

    # Панель «Рабочее» публикуется основным ботом. HR-бот только обрабатывает DM-решения.
    try:
        _reset_stuck_apps()
    except Exception as e:
        logger.exception(f"HR: ошибка инициализации: {e}")