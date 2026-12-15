# -*- coding: utf-8 -*-
"""РђРєС†РёСЏ РґРЅСЏ: РїСЂРѕСЃРјРѕС‚СЂ Рё РїРѕРєСѓРїРєР°."""

import asyncio

import disnake
from disnake import ButtonStyle, PartialEmoji
from disnake.ui import View, Button

from core.utils import logger, log_discord
from modules.dc import get_user_balance, add_purchase, remove_dc
from bonus import core as bcore
from bonus import render as brender


P = "\u3164"

E_SHOP  = PartialEmoji(name="shop1", id=1555654407776112750)

def _btn_pad(text: str, total: int) -> str:
    base = len(text)
    extra = max(0, total - base)
    left = extra // 2
    right = extra - left
    return f"{P * left}{text}{P * right}"

# ============================================================
# VIEW: РђРљР¦РРЇ Р”РќРЇ
# ============================================================
class DealView(View):
    def __init__(self, deal):
        super().__init__(timeout=300)
        self.deal = deal
        price = deal.get("new_price", 0)
        lbl = _btn_pad(f"РљСѓРїРёС‚СЊ Р·Р° {price} DC", 36)

        btn = Button(label=lbl, style=ButtonStyle.secondary, custom_id="bonus_deal:buy", emoji=E_SHOP, row=0)
        btn.callback = self._buy
        self.add_item(btn)

    async def _buy(self, inter: disnake.MessageInteraction):
        try:
            await inter.response.defer(ephemeral=True)
        except Exception:
            pass

        slot = bcore.current_deal_slot()
        if bcore.has_bought_deal(inter.author.id, slot):
            return await inter.followup.send("❌ Ты уже купил акционный товар в этой акции. Дождись следующего обновления.", ephemeral=True)

        item = self.deal.get("item_data", {})
        cat_key = self.deal.get("cat_key", "")
        item_key = self.deal.get("item_key", "")
        price = self.deal.get("new_price", 0)
        name = item.get("name", "вЂ”")
        role_id = item.get("role_id")

        guild = inter.guild
        member = inter.author

        if role_id and member is not None:
            try:
                if member.get_role(int(role_id)):
                    return await inter.followup.send(f"❌ Роль <{name}> у тебя уже есть.", ephemeral=True)
            except Exception:
                pass

        balance = await get_user_balance(inter.author.id)
        if balance < price:
            return await inter.followup.send(f"❌ Недостаточно DC. Нужно: {price}, у тебя: {balance}.", ephemeral=True)

        if not bcore.try_mark_deal_bought(inter.author.id, slot, item_key):
            return await inter.followup.send("❌ Ты уже купил акционный товар в этой акции. Дождись следующего обновления.", ephemeral=True)

        ok = await remove_dc(inter.author.id, price, f"Акция дня: {name}")
        if not ok:
            bcore.unmark_deal_bought(inter.author.id, slot)
            return await inter.followup.send("❌ Ошибка списания DC.", ephemeral=True)

        kind = "inventory"
        role_name = ""
        lootbox_result = None
        if item.get("lootbox") or cat_key == "mystery":
            # кейс/лутбокс из акции открываем сразу
            try:
                from modules.shop.handlers import _open_lootbox
                lootbox_result = await _open_lootbox(inter.author.id, member, price, item)
                kind = "lootbox"
                name = lootbox_result.get("display_name", name)
            except Exception as e:
                logger.warning(f"deal DM lootbox open: {e}")
                await add_purchase(inter.author.id, cat_key, name)
        elif role_id and str(cat_key).startswith("roles"):
            kind = "role"
            try:
                role = guild.get_role(int(role_id))
                if role and role not in member.roles:
                    await member.add_roles(role, reason=f"Акция дня (DM): {name}")
                role_name = role.name if role else name
            except Exception as e:
                logger.warning(f"deal DM auto role: {e}")
        elif item.get("boost_type"):
            kind = "boost"
            try:
                from core.utils import activate_item

                activate_item(
                    user_id=inter.author.id,
                    item_key=item_key,
                    item_type=cat_key,
                    value=float(item.get("value", 0) or 0),
                    duration_hours=int(item.get("duration_hours", 0) or 0),
                    uses=int(item.get("uses", -1)),
                )
            except Exception as e:
                logger.warning(f"deal DM boost: {e}")
        else:
            await add_purchase(inter.author.id, cat_key, name)

        try:
            await log_discord(
                title="рџ›’ РџРѕРєСѓРїРєР° РїРѕ Р°РєС†РёРё РґРЅСЏ",
                description=f"> **Р®Р·РµСЂ:** {inter.author.mention}\n> **РўРѕРІР°СЂ:** {name}\n> **Р¦РµРЅР°:** {price} DC\n> **РўРёРї:** {kind}",
                color=0x00aaff,
                channel_id=bcore.CONFIG["LOG_TICKET_CHANNEL_ID"],
            )
        except Exception:
            pass

        if kind == "lootbox":
            msg = f"✅ Куплено! Ваш приз: {name}"
        elif kind == "role":
            msg = f"✅ Куплено! Роль выдана: {role_name or name}"
        elif kind == "boost":
            msg = f"✅ Куплено! Буст активирован: {name}"
        else:
            msg = f"✅ Куплено! Товар в инвентаре: {name}"
        try:
            await inter.edit_original_response(content=msg, embeds=[], attachments=[], view=None)
        except Exception:
            await inter.followup.send(msg, ephemeral=True)


class DealNoDealView(View):
    def __init__(self):
        super().__init__(timeout=300)


class DealDMView(View):
    """Кнопка покупки акции дня из ЛС (persistent)."""

    def __init__(self):
        super().__init__(timeout=None)

    @disnake.ui.button(
        label="Купить товар по акции",
        style=ButtonStyle.secondary,
        emoji=E_SHOP,
        custom_id="bonus_deal_dm:buy",
    )
    async def buy(self, _button: disnake.ui.Button, inter: disnake.MessageInteraction):
        try:
            await inter.response.defer()
        except Exception:
            pass

        from modules.systems import refresh_daily_deal

        deal = refresh_daily_deal()
        if not deal:
            await inter.followup.send("❌ Акция сейчас недоступна. Загляни позже.")
            return

        slot = bcore.current_deal_slot()
        if bcore.has_bought_deal(inter.author.id, slot):
            await inter.followup.send("❌ Ты уже купил товар в этой акции. Дождись следующего обновления.")
            return

        item = deal.get("item_data", {}) or {}
        cat_key = str(deal.get("cat_key", "") or "")
        item_key = str(deal.get("item_key", "") or "")
        price = int(deal.get("new_price", 0) or 0)
        name = str(item.get("name", "Товар") or "Товар")
        role_id = item.get("role_id")

        guild = inter.bot.get_guild(int(bcore.CONFIG["GUILD_ID"]))
        if not guild:
            await inter.followup.send("❌ Сервер недоступен. Попробуй позже.")
            return

        member = guild.get_member(inter.author.id)
        if not member:
            try:
                member = await guild.fetch_member(inter.author.id)
            except Exception:
                member = None
        if not member:
            await inter.followup.send("❌ Не нашёл тебя на сервере. Зайди на сервер и попробуй снова.")
            return

        if role_id:
            try:
                if member.get_role(int(role_id)):
                    await inter.followup.send(f"❌ У тебя уже есть <{name}>.")
                    return
            except Exception:
                pass

        balance = await get_user_balance(inter.author.id)
        if balance < price:
            await inter.followup.send(f"❌ Недостаточно DC. Нужно: {price}, у тебя: {balance}.")
            return

        if not bcore.try_mark_deal_bought(inter.author.id, slot, item_key):
            await inter.followup.send("❌ Ты уже купил товар в этой акции. Дождись следующего обновления.")
            return

        ok = await remove_dc(inter.author.id, price, f"Акция дня (DM): {name}")
        if not ok:
            bcore.unmark_deal_bought(inter.author.id, slot)
            await inter.followup.send("❌ Не удалось списать DC. Попробуй ещё раз.")
            return

        kind = "inventory"
        role_name = ""
        result_name = name
        try:
            if item.get("lootbox") or cat_key == "mystery":
                from modules.shop.handlers import _open_lootbox
                lootbox_result = await _open_lootbox(inter.author.id, member, price, item)
                kind = "lootbox"
                result_name = str(lootbox_result.get("display_name", name) or name)
            elif role_id and str(cat_key).startswith("roles"):
                kind = "role"
                role = guild.get_role(int(role_id))
                if role and role not in member.roles:
                    await member.add_roles(role, reason=f"Акция дня (DM): {name}")
                role_name = role.name if role else name
            elif item.get("boost_type"):
                kind = "boost"
                from core.utils import activate_item
                activate_item(
                    user_id=inter.author.id,
                    item_key=item_key,
                    item_type=cat_key,
                    value=float(item.get("value", 0) or 0),
                    duration_hours=int(item.get("duration_hours", 0) or 0),
                    uses=int(item.get("uses", -1)),
                )
            else:
                await add_purchase(inter.author.id, cat_key, name)
        except Exception as e:
            logger.exception(f"deal DM deliver: {e}")
            # delivery failed after payment - refund
            bcore.unmark_deal_bought(inter.author.id, slot)
            try:
                await add_dc(inter.author.id, price, f"Возврат: ошибка выдачи акции ({name})", notify=False, log=False)
            except Exception:
                pass
            await inter.followup.send("❌ Ошибка при выдаче товара. DC возвращены, попробуй позже.")
            return

        try:
            await log_discord(
                title="🛒 Покупка акции дня (DM)",
                description=(
                    f"> **Пользователь:** {member.mention}\n"
                    f"> **Товар:** {name}\n"
                    f"> **Выпало/выдано:** {result_name}\n"
                    f"> **Цена:** {price} DC\n"
                    f"> **Тип:** {kind}"
                ),
                color=0x00aaff,
                channel_id=bcore.CONFIG["LOG_TICKET_CHANNEL_ID"],
            )
        except Exception:
            pass

        if kind == "lootbox":
            msg = f"✅ Куплено! Ваш приз: {result_name}"
        elif kind == "role":
            msg = f"✅ Куплено! Роль выдана: {role_name or result_name}"
        elif kind == "boost":
            msg = f"✅ Куплено! Буст активирован: {result_name}"
        else:
            msg = f"✅ Куплено! Товар в инвентаре: {result_name}"
        await inter.followup.send(msg)
