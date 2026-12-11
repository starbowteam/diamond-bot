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
            return await inter.followup.send("в›” РўС‹ СѓР¶Рµ РєСѓРїРёР» Р°РєС†РёРѕРЅРЅС‹Р№ С‚РѕРІР°СЂ РІ СЌС‚РѕР№ Р°РєС†РёРё. Р”РѕР¶РґРёСЃСЊ СЃР»РµРґСѓСЋС‰РµРіРѕ РѕР±РЅРѕРІР»РµРЅРёСЏ.", ephemeral=True)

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
                    return await inter.followup.send(f"в›” Р РѕР»СЊ В«{name}В» СѓР¶Рµ Сѓ С‚РµР±СЏ РЅР° Р°РєРєР°СѓРЅС‚Рµ.", ephemeral=True)
            except Exception:
                pass

        balance = await get_user_balance(inter.author.id)
        if balance < price:
            return await inter.followup.send(f"вќЊ РќРµРґРѕСЃС‚Р°С‚РѕС‡РЅРѕ DC. РќСѓР¶РЅРѕ {price}, Сѓ С‚РµР±СЏ {balance}.", ephemeral=True)

        if not bcore.try_mark_deal_bought(inter.author.id, slot, item_key):
            return await inter.followup.send("в›” РўС‹ СѓР¶Рµ РєСѓРїРёР» Р°РєС†РёРѕРЅРЅС‹Р№ С‚РѕРІР°СЂ РІ СЌС‚РѕР№ Р°РєС†РёРё. Р”РѕР¶РґРёСЃСЊ СЃР»РµРґСѓСЋС‰РµРіРѕ РѕР±РЅРѕРІР»РµРЅРёСЏ.", ephemeral=True)

        ok = await remove_dc(inter.author.id, price, f"РђРєС†РёСЏ РґРЅСЏ: {name}")
        if not ok:
            bcore.unmark_deal_bought(inter.author.id, slot)
            return await inter.followup.send("вќЊ РћС€РёР±РєР° СЃРїРёСЃР°РЅРёСЏ", ephemeral=True)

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
        elif cat_key == "roles" and role_id:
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

        outcome = {"kind": kind, "name": name, "price": price, "role_name": role_name}

        try:
            buf = await asyncio.to_thread(brender.render_deal_success, inter.author.id, self.deal, outcome)
            fname = f"bonus_deal_ok_{inter.author.id}.png"
            file = disnake.File(buf, filename=fname)
            e = disnake.Embed(color=6776679)
            e.set_image(url=f"attachment://{fname}")
            await inter.edit_original_response(embeds=[e], file=file, attachments=[], view=None)
        except Exception as e:
            logger.exception(f"deal success render: {e}")
            await inter.followup.send(f"вњ… РљСѓРїР»РµРЅРѕ! {name} В· {price} DC", ephemeral=True)


class DealNoDealView(View):
    def __init__(self):
        super().__init__(timeout=300)


class DealDMView(View):
    """РџРѕРєСѓРїРєР° Р°РєС†РёРё РґРЅСЏ РїСЂСЏРјРѕ РёР· Р›РЎ. Р Р°Р±РѕС‚Р°РµС‚ РїРѕСЃР»Рµ СЂРµСЃС‚Р°СЂС‚Р° (persistent)."""

    def __init__(self):
        super().__init__(timeout=None)

    @disnake.ui.button(
        label=_btn_pad("РљСѓРїРёС‚СЊ Р°РєС†РёРѕРЅРЅС‹Р№ С‚РѕРІР°СЂ", 38),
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
            await inter.followup.send("вќЊ РђРєС†РёСЏ СЃРµР№С‡Р°СЃ РЅРµРґРѕСЃС‚СѓРїРЅР°. Р—Р°РіР»СЏРЅРё РїРѕР·Р¶Рµ.")
            return

        slot = bcore.current_deal_slot()
        if bcore.has_bought_deal(inter.author.id, slot):
            await inter.followup.send("в›” РўС‹ СѓР¶Рµ РєСѓРїРёР» Р°РєС†РёРѕРЅРЅС‹Р№ С‚РѕРІР°СЂ РІ СЌС‚РѕР№ Р°РєС†РёРё. Р”РѕР¶РґРёСЃСЊ СЃР»РµРґСѓСЋС‰РµРіРѕ РѕР±РЅРѕРІР»РµРЅРёСЏ.")
            return

        item = deal.get("item_data", {})
        cat_key = deal.get("cat_key", "")
        item_key = deal.get("item_key", "")
        price = int(deal.get("new_price", 0) or 0)
        name = item.get("name", "вЂ”")
        role_id = item.get("role_id")

        guild = inter.bot.get_guild(int(bcore.CONFIG["GUILD_ID"]))
        if not guild:
            await inter.followup.send("вќЊ РЎРµСЂРІРµСЂ РЅРµРґРѕСЃС‚СѓРїРµРЅ. РџРѕРїСЂРѕР±СѓР№ РїРѕР·Р¶Рµ.")
            return

        member = guild.get_member(inter.author.id)
        if not member:
            try:
                member = await guild.fetch_member(inter.author.id)
            except Exception:
                member = None
        if not member:
            await inter.followup.send("вќЊ РќРµ РІРёР¶Сѓ С‚РµР±СЏ РЅР° СЃРµСЂРІРµСЂРµ. Р—Р°Р№РґРё РЅР° СЃРµСЂРІРµСЂ Рё РїРѕРїСЂРѕР±СѓР№ СЃРЅРѕРІР°.")
            return

        if role_id:
            try:
                if member.get_role(int(role_id)):
                    await inter.followup.send(f"в›” Р РѕР»СЊ В«{name}В» СѓР¶Рµ Сѓ С‚РµР±СЏ РЅР° Р°РєРєР°СѓРЅС‚Рµ.")
                    return
            except Exception:
                pass

        balance = await get_user_balance(inter.author.id)
        if balance < price:
            await inter.followup.send(f"вќЊ РќРµРґРѕСЃС‚Р°С‚РѕС‡РЅРѕ DC. РќСѓР¶РЅРѕ {price}, Сѓ С‚РµР±СЏ {balance}.")
            return

        if not bcore.try_mark_deal_bought(inter.author.id, slot, item_key):
            await inter.followup.send("в›” РўС‹ СѓР¶Рµ РєСѓРїРёР» Р°РєС†РёРѕРЅРЅС‹Р№ С‚РѕРІР°СЂ РІ СЌС‚РѕР№ Р°РєС†РёРё. Р”РѕР¶РґРёСЃСЊ СЃР»РµРґСѓСЋС‰РµРіРѕ РѕР±РЅРѕРІР»РµРЅРёСЏ.")
            return

        ok = await remove_dc(inter.author.id, price, f"РђРєС†РёСЏ РґРЅСЏ (DM): {name}")
        if not ok:
            bcore.unmark_deal_bought(inter.author.id, slot)
            await inter.followup.send("вќЊ РћС€РёР±РєР° СЃРїРёСЃР°РЅРёСЏ")
            return

        kind = "inventory"
        role_name = ""
        if cat_key == "roles" and role_id:
            kind = "role"
            try:
                role = guild.get_role(int(role_id))
                if role and role not in member.roles:
                    await member.add_roles(role, reason=f"РђРєС†РёСЏ РґРЅСЏ (DM): {name}")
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
                title="рџ›’ РџРѕРєСѓРїРєР° РїРѕ Р°РєС†РёРё РґРЅСЏ (Р›РЎ)",
                description=(
                    f"> **Р®Р·РµСЂ:** {member.mention}\n"
                    f"> **РўРѕРІР°СЂ:** {name}\n"
                    f"> **Р¦РµРЅР°:** {price} DC\n"
                    f"> **РўРёРї:** {kind}"
                ),
                color=0x00aaff,
                channel_id=bcore.CONFIG["LOG_TICKET_CHANNEL_ID"],
            )
        except Exception:
            pass

        outcome = {"kind": kind, "name": name, "price": price, "role_name": role_name}
        try:
            buf = await asyncio.to_thread(brender.render_deal_success, inter.author.id, deal, outcome)
            fname = f"bonus_deal_ok_{inter.author.id}.png"
            file = disnake.File(buf, filename=fname)
            e = disnake.Embed(color=6776679)
            e.set_image(url=f"attachment://{fname}")
            await inter.followup.send(embeds=[e], file=file)
        except Exception as e:
            logger.exception(f"deal DM success render: {e}")
            await inter.followup.send(f"вњ… РљСѓРїР»РµРЅРѕ! {name} В· {price} DC")
