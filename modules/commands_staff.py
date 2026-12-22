# -*- coding: utf-8 -*-
"""
Служебные панели и админ-функции.
"""
import os
import json
import io
import re
import time
import asyncio
from datetime import datetime, timezone
from typing import Optional, List

import disnake
from disnake import ButtonStyle, SelectOption, PartialEmoji
from disnake.ui import Button, Modal, Select, TextInput, View
from disnake.ext import commands

from core.utils import (
    CONFIG, FILES, BASE_DIR, DATA_DIR, CATALOG_DIR, ADD_DIR,
    db, cur,
    logger,
    load_json, save_json, now_ts,
    log_discord, log_command,
    has_admin_command_roles,
    clean_embed_for_discohook, parse_emoji,
    update_user_roles,
    DEPRECATED_ROLE_IDS,
)
from modules.dc import (
    add_dc, remove_dc,
    get_user_purchases, remove_purchase,
    get_dc_cache, save_dc_cache,
    sync_dc_to_json
)
from core.catalog import (
    load_catalog_from_db,
    reload_catalog_from_json,
)
from modules.commands_profile import load_embed_from_file

STAFF_PANEL_CHANNEL_ID  = 1551276116679860314
TAROLOGY_CHANNEL_ID     = 1536796929873420308
TICKET_PANEL_CHANNEL_ID = 1462136361711829053

IMG_STRIPE = "https://cdn.discordapp.com/attachments/1527006158282555412/1537851307757539390/image.png?ex=6abdd8e3&is=6abc8763&hm=103c4a69ce7a0e770b41ad99b7b1fcfab93163979bbe3f15b435645bcbb7e098&"


# ============================================================
# ЭКОНОМИКА
# ============================================================
class DCSelect(disnake.ui.StringSelect):
    def __init__(self):
        options = [
            disnake.SelectOption(label="Выдать DC", description="Выдать DC пользователю", emoji="<:__:1538399607699021895>", value="give"),
            disnake.SelectOption(label="Снять DC", description="Снять DC у пользователя", emoji="<:minus:1538399627521429534>", value="take"),
            disnake.SelectOption(label="Установить скидку", description="Системная скидка на DC", value="system_discount_set"),
            disnake.SelectOption(label="Снять скидку", description="Системная скидка 0%", value="system_discount_off"),
        ]
        super().__init__(placeholder="Выберите действие...", min_values=1, max_values=1,
                         options=options, custom_id="dc_select")

    async def callback(self, inter: disnake.MessageInteraction):
        value = inter.data.values[0]
        await log_discord(
            title="⚙️ Выбор в панели экономики",
            description=f"> **Пользователь:** {inter.author.mention}\n> **Выбрано:** `{value}`",
            color=0x00aaff
        )

        if value == "system_discount_set":
            from modules.system_discounts import SetSystemDiscountModal
            return await inter.response.send_modal(SetSystemDiscountModal())

        if value == "system_discount_off":
            from modules.system_discounts import _apply_and_refresh
            return await _apply_and_refresh(inter, 0, note="off")

        if value == "give":
            await inter.response.send_modal(GiveDcModal())
        elif value == "take":
            await inter.response.send_modal(TakeDcModal())


class DCView(disnake.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(DCSelect())


def make_econ_panel_view():
    """Эконом-панель: выдать/снять DC, скидка."""
    return DCView()


class _SetMyReviewsModal(disnake.ui.Modal):
    def __init__(self):
        components = [disnake.ui.TextInput(label="Количество отзывов", custom_id="count", placeholder="Например: 4", max_length=4)]
        super().__init__(title="Задать отзывы себе", components=components, custom_id="svc_set_my_reviews")

    async def callback(self, inter: disnake.ModalInteraction):
        if not inter.author.guild_permissions.administrator:
            return await inter.response.send_message("❌ Нет прав.", ephemeral=True)
        raw = (inter.text_values.get("count") or "0").strip()
        try:
            n = max(0, int(raw))
        except Exception:
            return await inter.response.send_message("❌ Введите число.", ephemeral=True)
        await inter.response.defer(ephemeral=True)
        try:
            from modules.quests import get_profile, save_profile
            prof = get_profile(inter.author.id)
            prof["review_count"] = n
            save_profile(inter.author.id, prof)
            try:
                from clan_levels import emit_purchase_milestones_for_member, clear_purchase_milestones
                m = inter.guild.get_member(inter.author.id) if inter.guild else inter.author
                if n <= 0:
                    clear_purchase_milestones(inter.author.id)
                if m:
                    await emit_purchase_milestones_for_member(m, n)
            except Exception:
                pass
            await inter.edit_original_response(content=f"✅ Отзывы установлены: **{n}**. Награды проверены.")
        except Exception as e:
            await inter.edit_original_response(content=f"❌ Ошибка: {str(e)[:200]}")


class ServiceActionsSelect(disnake.ui.StringSelect):
    def __init__(self):
        options = [
            disnake.SelectOption(label="Перезапуск акции дня", description="Сброс покупок акции + глобальная рассылка всем", emoji="🔄", value="deal_restart"),
            disnake.SelectOption(label="Тест Бонус", description="Отправить тебе в ЛС: акция дня + ежедневный подарок", emoji="🧪", value="test_bonus"),
            disnake.SelectOption(label="Тест уведомлений", description="Отправить тестовые уведомления (акция/подарок/экономика)", emoji="📨", value="test_notifications"),
            disnake.SelectOption(label="Тесты системы", description="Проверка уведомлений, кнопок, дедупа, токенов, доставки", emoji="✅", value="system_tests"),
            disnake.SelectOption(label="Очистить очередь уведомлений", description="Снять все pending уведомления (стоп спама)", emoji="🛑", value="clear_notify_queue"),
            disnake.SelectOption(label="Сбросить мой вклад в клане", description="Обнулить мой вклад в текущем клане (бонусы клана остаются)", emoji="♻️", value="reset_my_clan_contribution"),
            disnake.SelectOption(label="Вернуть всем товары за DC", description="Очистить DC-инвентарь и вернуть стоимость на баланс", emoji="⚠️", value="refund_all_purchases"),
            disnake.SelectOption(label="Сброс ЛС основного бота", description="Очистить ЛС основного бота (при след. запуске/сейчас)", emoji="🧹", value="reset_main_dms"),
        ]
        super().__init__(placeholder="Выберите действие...", min_values=1, max_values=1, options=options, custom_id="service_actions_select")

    async def callback(self, inter: disnake.MessageInteraction):
        if not inter.author.guild_permissions.administrator:
            return await inter.response.send_message("❌ Нет прав.", ephemeral=True)
        value = inter.data.values[0]

        if value == "deal_restart":
            from modules.systems import refresh_daily_deal
            from bonus.core import CLUB_ROLE_ID, current_deal_slot
            from core.utils import db, cur
            from notifications import emit as notify_emit
            deal = refresh_daily_deal(force=True)
            if not deal:
                return await inter.response.send_message("❌ Акция дня не настроена.", ephemeral=True)
            slot = current_deal_slot()
            # сброс покупок акции (текущий слот), чтобы не ловили "уже купил" после перезапуска
            try:
                cur.execute("DELETE FROM deal_purchases WHERE slot=?", (int(slot),))
                db.commit()
            except Exception:
                pass
            # сброс отметки анонса, чтобы расписание/повтор не блокировались
            try:
                from bonus.core import _load_announce_state, _save_announce_state
                st = _load_announce_state()
                st["slot"] = 0
                st["message_id"] = 0
                _save_announce_state(st)
            except Exception:
                pass
            await inter.response.defer(ephemeral=True)
            guild = inter.bot.get_guild(int(CONFIG["GUILD_ID"]))
            if not guild:
                return await inter.edit_original_response(content="? ?????? ?? ??????.")
            role = guild.get_role(CLUB_ROLE_ID)
            promo_enabled = (os.getenv("NOTIFY_PROMO_DM_ENABLED", "1") or "1").strip().lower() not in ("0", "false", "no", "off")
            max_recipients = max(0, int(os.getenv("NOTIFY_PROMO_MAX_RECIPIENTS", "0") or "0"))
            members = [m for m in (role.members if role else guild.members) if not getattr(m, "bot", False)]
            total_members = len(members)
            if not promo_enabled:
                logger.info(f"deal_restart skipped DM queue: promo DM disabled by={inter.author.id} slot={slot}")
                return await inter.edit_original_response(content="?? ????? ????????????, ?? ???????? DM-???????? ????????? (`NOTIFY_PROMO_DM_ENABLED=0`).")
            if max_recipients > 0:
                members = members[:max_recipients]
            ok = 0
            fail = 0
            for m in members:
                try:
                    queued = notify_emit(
                        "promo_started",
                        m.id,
                        {
                            "promo_id": f"deal_day_slot_{slot}",
                            "promo_name": deal.get("title") or "????? ???",
                            "benefit": deal.get("description") or deal.get("benefit") or "??????/??????",
                            "conditions": deal.get("conditions") or "??????????? ? ????????",
                            "ends_at": "?? ????? ??????? ?????",
                            "buyable": True,
                            "dedupe_key": f"slot:{slot}:manual:{int(time.time())}",
                        },
                        event_id=f"promo_started:slot:{slot}:user:{m.id}:manual:{int(time.time())}",
                    )
                    if queued:
                        ok += 1
                    else:
                        fail += 1
                except Exception:
                    fail += 1
            logger.info(f"deal_restart queued: ok={ok} fail={fail} total={total_members} capped={len(members)} by={inter.author.id} slot={slot}")
            cap_note = f" (????? {max_recipients} ?? {total_members})" if max_recipients > 0 and total_members > max_recipients else ""
            return await inter.edit_original_response(content=f"? ????? ????????????. ??????????? ?????????? ? ??????? ???????????????{cap_note}: {ok}, ??????: {fail}.")

        if value == "test_bonus":
            from modules.systems import refresh_daily_deal
            from bonus.core import current_deal_slot
            from notifications import emit as notify_emit
            await inter.response.defer(ephemeral=True)
            deal = refresh_daily_deal()
            stamp = int(time.time())
            results = []
            if deal:
                slot = current_deal_slot()
                ok = notify_emit(
                    "promo_started",
                    inter.author.id,
                    {
                        "promo_id": f"deal_day_slot_{slot}",
                        "promo_name": deal.get("title") or "Акция дня",
                        "benefit": deal.get("description") or deal.get("benefit") or "Скидка/бонус",
                        "conditions": deal.get("conditions") or "Подробности в магазине",
                        "ends_at": "до конца текущей акции",
                        "buyable": True,
                    },
                    event_id=f"test:promo:{inter.author.id}:{stamp}",
                )
                results.append(f"{'✅' if ok else '⚠️'} Акция дня поставлена в очередь")
            else:
                results.append("⚠️ Акция дня не настроена")
            ok2 = notify_emit(
                "daily_gift_available",
                inter.author.id,
                {"gift_name": "Ежедневный подарок", "available_until": "до 00:00 МСК", "claimable": True, "gift_id": "daily"},
                event_id=f"test:gift:{inter.author.id}:{stamp}",
            )
            results.append(f"{'✅' if ok2 else '⚠️'} Ежедневный подарок поставлен в очередь")
            return await inter.edit_original_response(content="**Тест бонус-уведомлений**\n" + "\n".join(results) + "\n\nПроверяй ЛС от бота «Экономика».")


        if value == "test_notifications":
            await inter.response.defer(ephemeral=True)
            try:
                from notifications import emit as notify_emit
                from datetime import datetime, timezone, timedelta
                uid = inter.author.id
                stamp = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
                sent = []
                tests = [
                    ("promo_started", {"promo_id":"deal_day_slot_test","promo_name":"Акция дня (тест)","benefit":"Скидка 20%","conditions":"Тестовая отправка из сервисного меню","ends_at":"до 00:00 МСК","buyable":True}),
                    ("dc_credit", {"amount":100,"reason":"Тестовое начисление","balance":"—"}),
                    ("dc_debit", {"amount":50,"reason":"Тестовое списание","balance":"—"}),
                    ("achievement_unlocked", {"name":"Тестовое достижение","desc":"Проверка уведомления","category":"Система","reward":"+10 DC"}),
                    ("giveaway_joined", {"giveaway_name":"Тестовый розыгрыш","prize":"Тестовый приз","entry_no":"#1","ends_at":"скоро"}),
                    ("clan_bonus", {"clan_name":"Кристализация","bonus":"+100 очков","reason":"Тест","season":"Сезон 1"}),
                ]
                for etype, payload in tests:
                    ok = notify_emit(etype, uid, payload, event_id=f"test:{etype}:{uid}:{stamp}")
                    sent.append(f"{'✅' if ok else '⚠️'} {etype}")
                return await inter.edit_original_response(
                    content="**Тест уведомлений запущен**\n" + "\n".join(sent) + "\n\nПроверяй ЛС от соответствующих notify-ботов (без дублей от основного бота)."
                )
            except Exception as e:
                logger.exception(f"test_notifications: {e}")
                return await inter.edit_original_response(content=f"❌ Ошибка теста уведомлений: {str(e)[:300]}")

        if value == "system_tests":
            await inter.response.defer(ephemeral=True)
            results = []
            try:
                # 1) templates
                try:
                    from notifications.templates import build_message
                    from notifications.models import EVENT_BOT
                    from notifications.bots import _build_embed, EconomyActionView, EconomyPersistentView
                    import asyncio as _aio
                    for et, bot_key in EVENT_BOT.items():
                        msg = build_message(et, {"promo_id":"deal_day_slot_1","claimable":True,"buyable":True,"amount":10,"balance":"10 DC","reason":"test"})
                        emb = _build_embed(msg)
                        assert emb.title or emb.description
                    results.append(f"✅ Шаблоны: {len(EVENT_BOT)}/{len(EVENT_BOT)}")
                except Exception as e:
                    results.append(f"❌ Шаблоны: {e}")

                # 2) queue dedupe
                try:
                    from notifications.dispatcher import emit as notify_emit
                    from notifications import db as ndb
                    import tempfile, os as _os
                    old_db = _os.environ.get('NOTIFY_DB_PATH')
                    tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.db'); tmp.close()
                    _os.environ['NOTIFY_DB_PATH'] = tmp.name
                    # reset singleton
                    ndb._conn = None
                    eid = "test:system:1"
                    a = notify_emit('dc_credit', inter.author.id, {'amount':1,'reason':'t','balance':'1'}, event_id=eid)
                    b = notify_emit('dc_credit', inter.author.id, {'amount':1,'reason':'t','balance':'1'}, event_id=eid)
                    if old_db:
                        _os.environ['NOTIFY_DB_PATH'] = old_db
                    else:
                        _os.environ.pop('NOTIFY_DB_PATH', None)
                    ndb._conn = None
                    results.append("✅ Очередь/дедуп: OK" if (a and not b) else f"❌ Очередь/дедуп: first={a} second={b}")
                    try:
                        _os.unlink(tmp.name)
                    except Exception:
                        pass
                except Exception as e:
                    results.append(f"❌ Очередь/дедуп: {e}")

                # 3) economy buttons
                try:
                    from notifications.templates import build_message
                    from notifications.bots import EconomyActionView, EconomyPersistentView, _build_embed
                    msg = build_message('daily_gift_available', {'gift_name':'Подарок','available_until':'до 00:00 МСК','claimable':True,'gift_id':'daily'})
                    v = EconomyPersistentView()
                    assert len(v.children) >= 1
                    msg2 = build_message('promo_started', {'promo_name':'Акция','benefit':'-20%','conditions':'x','ends_at':'soon','buyable':True,'promo_id':'deal_day_slot_1'})
                    v2 = EconomyActionView(msg2.action)
                    assert len(v2.children) == 1
                    url = getattr(v2.children[0], 'url', None)
                    results.append(f"✅ Кнопки экономики: OK (promo url={'есть' if url else 'нет'})")
                except Exception as e:
                    results.append(f"❌ Кнопки экономики: {e}")

                # 4) tokens/config
                try:
                    from notifications.config import BOTS, token_for, enabled_for
                    for b in BOTS:
                        tok = token_for(b.key)
                        en = enabled_for(b.key)
                        results.append(f"{'✅' if (tok and en) else '⚠️'} Bot {b.key}: token={'есть' if tok else 'НЕТ'}, enabled={en}")
                except Exception as e:
                    results.append(f"❌ Конфиг notify-ботов: {e}")

                # 5) giveaway publish token
                gw = (os.getenv('NOTIFY_GIVEAWAYS_TOKEN') or '').strip()
                results.append(f"{'✅' if gw else '⚠️'} NOTIFY_GIVEAWAYS_TOKEN: {'есть' if gw else 'НЕТ (публикация уйдёт в fallback)'}")

                # 6) daily gift status check (no state change)
                try:
                    from modules.dc import get_daily_gift_status
                    st = get_daily_gift_status(inter.author.id)
                    results.append(f"✅ Daily gift status: ready={st.get('ready')} next_ts={st.get('next_ts')}")
                except Exception as e:
                    results.append(f"❌ Daily gift status: {e}")

                # 7) deal status
                try:
                    from modules.systems import refresh_daily_deal
                    deal = refresh_daily_deal()
                    if deal:
                        item = (deal.get('item_data') or {}).get('name') or '?'
                        results.append(f"✅ Акция дня: {item} / {deal.get('new_price')} DC")
                    else:
                        results.append("⚠️ Акция дня: не настроена")
                except Exception as e:
                    results.append(f"❌ Акция дня: {e}")

                text = "**Тесты системы (итог)**\n" + "\n".join(results)
                if len(text) > 1900:
                    text = text[:1900] + "\n..."
                return await inter.edit_original_response(content=text)
            except Exception as e:
                logger.exception(f"system_tests: {e}")
                return await inter.edit_original_response(content=f"❌ Ошибка тестов: {str(e)[:300]}")

        if value == "reset_my_clan_contribution":
            await inter.response.defer(ephemeral=True)
            try:
                from core.utils import db, cur
                from clan.core import get_user_clan, get_current_cycle

                uid = inter.author.id
                clan_id = get_user_clan(uid)
                if not clan_id:
                    return await inter.edit_original_response(content="❌ Ты не состоишь в клане.")

                cycle = get_current_cycle()
                cycle_id = int(cycle["cycle_id"])

                row = cur.execute(
                    "SELECT COALESCE(SUM(amount), 0) AS s FROM clan_contributions WHERE cycle_id=? AND clan_id=? AND user_id=?",
                    (cycle_id, int(clan_id), int(uid)),
                ).fetchone()
                total = int(row["s"] or 0) if row else 0

                cur.execute(
                    "DELETE FROM clan_contributions WHERE cycle_id=? AND clan_id=? AND user_id=?",
                    (cycle_id, int(clan_id), int(uid)),
                )
                try:
                    cur.execute(
                        "UPDATE clan_activity SET messages_count=0 WHERE cycle_id=? AND user_id=?",
                        (cycle_id, int(uid)),
                    )
                except Exception:
                    pass
                db.commit()

                try:
                    from core.utils import log_discord
                    await log_discord(
                        title="♻️ Сброс вклада в клане",
                        description=(
                            f"**Пользователь:** {inter.author.mention} (`{uid}`)\n"
                            f"**Клан ID:** `{clan_id}`\n"
                            f"**Цикл:** `{cycle_id}`\n"
                            f"**Обнулено вклада:** `{total} DC`\n"
                            f"**Бонусы клана:** сохранены"
                        ),
                        color=0xf39c12,
                        category="clan",
                        source="DiamondBot",
                    )
                except Exception:
                    pass

                return await inter.edit_original_response(
                    content=f"✅ Твой вклад в клане обнулён. Удалено из вклада: {total} DC (цикл {cycle_id}). Бонусы клана не трогал."
                )
            except Exception as e:
                logger.exception(f"reset_my_clan_contribution: {e}")
                return await inter.edit_original_response(content=f"❌ Ошибка: {str(e)[:200]}")

        if value == "clear_notify_queue":
            await inter.response.defer(ephemeral=True)
            try:
                from notifications import db as ndb
                c = ndb.conn()
                row = c.execute("SELECT COUNT(*) AS c FROM notify_deliveries WHERE status='pending'").fetchone()
                pending = int(row["c"] if row else 0)
                c.execute("UPDATE notify_deliveries SET status='skipped', error='manual_clear_service_menu' WHERE status='pending'")
                c.commit()
                logger.info(f"notify queue cleared by {inter.author.id}: pending={pending}")
                return await inter.edit_original_response(content=f"🛑 Очередь уведомлений очищена. Снято pending: {pending}.")
            except Exception as e:
                logger.exception(f"clear_notify_queue: {e}")
                return await inter.edit_original_response(content=f"❌ Ошибка очистки очереди: {str(e)[:200]}")

        if value == "reset_main_dms":
            await inter.response.defer(ephemeral=True)
            try:
                import json, asyncio
                from core.utils import DATA_DIR, db, cur
                flag = os.path.join(DATA_DIR, "main_dm_cleanup.flag")
                with open(flag, 'w', encoding='utf-8') as f:
                    json.dump({"pending": True, "requested_by": inter.author.id, "ts": int(time.time())}, f)

                async def _cleanup():
                    bot = inter.bot
                    user_ids = set()
                    for table, col in [("dc_cache","user_id"),("invites","member_id"),("invites","inviter_id")]:
                        try:
                            rows = cur.execute(f"SELECT DISTINCT {col} FROM {table} WHERE {col} IS NOT NULL").fetchall()
                            for r in rows:
                                try:
                                    uid = int(r[0])
                                    if uid > 0:
                                        user_ids.add(uid)
                                except Exception:
                                    pass
                        except Exception:
                            pass
                    guild = bot.get_guild(int(CONFIG.get('GUILD_ID', 0) or 0))
                    if guild:
                        for m in guild.members:
                            if not m.bot:
                                user_ids.add(m.id)
                    deleted = 0
                    users_done = 0
                    for uid in list(user_ids):
                        try:
                            user = bot.get_user(uid) or await bot.fetch_user(uid)
                            if not user:
                                continue
                            dm = user.dm_channel or await user.create_dm()
                            async for msg in dm.history(limit=100):
                                if msg.author and bot.user and msg.author.id == bot.user.id:
                                    try:
                                        await msg.delete()
                                        deleted += 1
                                        await asyncio.sleep(0.5)
                                    except Exception:
                                        pass
                            users_done += 1
                        except Exception:
                            pass
                        await asyncio.sleep(0.3)
                    try:
                        if os.path.exists(flag):
                            os.remove(flag)
                    except Exception:
                        pass
                    logger.info(f"main DM cleanup done: users={users_done} deleted={deleted}")

                asyncio.create_task(_cleanup())
                return await inter.edit_original_response(content="Очистка ЛС основного бота запущена в фоне. Флаг на следующий запуск тоже установлен.")
            except Exception as e:
                logger.exception(f'reset_main_dms: {e}')
                return await inter.edit_original_response(content=f"Ошибка: {str(e)[:200]}")

        if value == "refund_all_purchases":
            from clan.panels import _RefundAllConfirmView
            view = _RefundAllConfirmView()
            return await inter.response.send_message(
                "⚠️ **КРИТИЧЕСКОЕ ДЕЙСТВИЕ**\nЭто очистит **неиспользованные покупки (инвентарь DC)** у всех пользователей и вернёт стоимость на баланс.\nПродолжить?",
                view=view,
                ephemeral=True,
            )

class ServiceActionsView(disnake.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(ServiceActionsSelect())


def make_service_actions_view():
    return ServiceActionsView()


class GiveDcModal(Modal):
    def __init__(self):
        components = [
            TextInput(label="ID пользователя или @упоминание", custom_id="user", placeholder="Введите ID или @username", min_length=2, max_length=50),
            TextInput(label="Количество DC", custom_id="amount", placeholder="Число", min_length=1, max_length=10),
            TextInput(label="Причина (необязательно)", custom_id="reason", required=False, placeholder="Причина начисления", max_length=200),
        ]
        super().__init__(title="Начислить DC", components=components)

    async def callback(self, inter: disnake.ModalInteraction):
        user_input = inter.text_values["user"].strip()
        try:
            amount = int(inter.text_values["amount"].strip())
            if amount <= 0:
                raise ValueError
        except Exception:
            return await inter.response.send_message("❌ Введите корректное количество >0.", ephemeral=True)
        reason = inter.text_values.get("reason", "").strip() or "Начисление через панель"
        user_id = None
        if user_input.isdigit():
            user_id = int(user_input)
        else:
            m = re.search(r'<@!?(\d+)>', user_input)
            if m:
                user_id = int(m.group(1))
        if not user_id:
            return await inter.response.send_message("❌ Не удалось определить пользователя.", ephemeral=True)
        await add_dc(user_id, amount, reason, notify=True)
        await inter.response.send_message(f"✅ Начислено {amount} DC пользователю <@{user_id}>.", ephemeral=True)


class TakeDcModal(Modal):
    def __init__(self):
        components = [
            TextInput(label="ID пользователя или @упоминание", custom_id="user", placeholder="Введите ID или @username", min_length=2, max_length=50),
            TextInput(label="Количество DC", custom_id="amount", placeholder="Число", min_length=1, max_length=10),
            TextInput(label="Причина (необязательно)", custom_id="reason", required=False, placeholder="Причина списания", max_length=200),
        ]
        super().__init__(title="Снять DC", components=components)

    async def callback(self, inter: disnake.ModalInteraction):
        user_input = inter.text_values["user"].strip()
        try:
            amount = int(inter.text_values["amount"].strip())
            if amount <= 0:
                raise ValueError
        except Exception:
            return await inter.response.send_message("❌ Введите корректное количество >0.", ephemeral=True)
        reason = inter.text_values.get("reason", "").strip() or "Списание через панель"
        user_id = None
        if user_input.isdigit():
            user_id = int(user_input)
        else:
            m = re.search(r'<@!?(\d+)>', user_input)
            if m:
                user_id = int(m.group(1))
        if not user_id:
            return await inter.response.send_message("❌ Не удалось определить пользователя.", ephemeral=True)
        success = await remove_dc(user_id, amount, reason, notify=True, mark_activity=False)
        if success:
            await inter.response.send_message(f"✅ Снято {amount} DC у <@{user_id}>.", ephemeral=True)
        else:
            await inter.response.send_message(f"❌ Недостаточно DC у <@{user_id}>.", ephemeral=True)


# ============================================================
# КАТАЛОГ АВТОЗАКАЗА
# ============================================================
class AutoorderCatalogView(View):
    def __init__(self):
        super().__init__(timeout=180)

    @disnake.ui.button(label="🔄 Загрузить из файла", style=ButtonStyle.secondary, custom_id="aoc:reload")
    async def reload_btn(self, button, inter):
        if not has_admin_command_roles(inter.author):
            return await inter.response.send_message("⛔ Нет прав.", ephemeral=True)

        count = reload_catalog_from_json()
        if count == 0:
            return await inter.response.send_message(
                "❌ Не удалось загрузить каталог. Проверь `data/autoorder_catalog.json`.",
                ephemeral=True,
            )
        catalog = load_catalog_from_db()
        await inter.response.send_message(
            f"✅ Загружено **{count}** товаров из **{len(catalog)}** категорий.",
            ephemeral=True,
        )
        await log_discord(
            title="📦 Каталог Автозаказа перезагружен",
            description=f"> **Админ:** {inter.author.mention}\n> **Товаров:** `{count}`",
            color=0x00ff00,
        )

    @disnake.ui.button(label="🗑️ Очистить БД", style=ButtonStyle.danger, custom_id="aoc:clear")
    async def clear_btn(self, button, inter):
        if not has_admin_command_roles(inter.author):
            return await inter.response.send_message("⛔ Нет прав.", ephemeral=True)
        cur.execute("DELETE FROM autoorder_catalog")
        db.commit()
        await inter.response.send_message("✅ БД каталога очищена.", ephemeral=True)
        await log_discord(
            title="📦 Каталог Автозаказа очищен",
            description=f"> **Админ:** {inter.author.mention}",
            color=0xff6600,
        )

    @disnake.ui.button(label="📊 Статистика", style=ButtonStyle.secondary, custom_id="aoc:stats")
    async def stats_btn(self, button, inter):
        catalog = load_catalog_from_db()
        total = sum(len(c["items"]) for c in catalog.values())
        lines = [f"> **{cat['label']}:** `{len(cat['items'])}` товаров" for cat in catalog.values()]
        await inter.response.send_message(
            f"📦 **Всего:** `{total}` товаров в `{len(catalog)}` категориях\n\n"
            + "\n".join(lines),
            ephemeral=True,
        )


# ============================================================
# АДМИН-ПАНЕЛЬ
# ============================================================
class ClearModal(Modal):
    def __init__(self):
        components = [
            TextInput(label="ID канала", placeholder="Введите числовой ID канала", custom_id="channel_id", min_length=1, max_length=30),
            TextInput(label="Количество сообщений", placeholder="От 1 до 100", custom_id="amount", min_length=1, max_length=3),
        ]
        super().__init__(title="🧹 Очистка канала", components=components)

    async def callback(self, inter: disnake.ModalInteraction):
        cid_str = inter.text_values["channel_id"].strip()
        amt_str = inter.text_values["amount"].strip()
        if not cid_str.isdigit():
            return await inter.response.send_message("❌ ID канала должен быть числом.", ephemeral=True)
        try:
            amount = int(amt_str)
        except ValueError:
            return await inter.response.send_message("❌ Количество должно быть числом.", ephemeral=True)
        if amount < 1 or amount > 100:
            return await inter.response.send_message("❌ Количество 1-100.", ephemeral=True)
        channel = inter.guild.get_channel(int(cid_str))
        if not channel:
            return await inter.response.send_message("❌ Канал не найден.", ephemeral=True)
        if not isinstance(channel, disnake.TextChannel):
            return await inter.response.send_message("❌ Не текстовый канал.", ephemeral=True)
        bot_member = inter.guild.get_member(inter.bot.user.id)
        if not channel.permissions_for(bot_member).manage_messages:
            return await inter.response.send_message("❌ Нет прав на удаление.", ephemeral=True)
        try:
            deleted = await channel.purge(limit=amount, bulk=True)
            await inter.response.send_message(f"✅ Удалено **{len(deleted)}** сообщений в {channel.mention}.", ephemeral=True)
            await log_discord(
                title="🧹 Очистка канала",
                description=f"> **Админ:** {inter.author.mention}\n> **Канал:** {channel.mention}\n> **Удалено:** {len(deleted)}",
                color=0xff6600
            )
        except Exception as e:
            logger.exception("Очистка err: %s", e)
            await inter.response.send_message(f"❌ Ошибка: {e}", ephemeral=True)


class GetJsonModal(Modal):
    def __init__(self):
        components = [
            TextInput(label="Ссылка на сообщение", custom_id="link", placeholder="https://discord.com/channels/.../...", min_length=10, max_length=200),
        ]
        super().__init__(title="Получить JSON сообщения", components=components)

    async def callback(self, inter: disnake.ModalInteraction):
        if not has_admin_command_roles(inter.author):
            return await inter.response.send_message("⛔ Нет прав.", ephemeral=True)
        link = inter.text_values["link"].strip()
        try:
            parts = link.strip("/").split("/")
            gid, chid, mid = map(int, parts[-3:])
        except Exception:
            return await inter.response.send_message("❌ Неверная ссылка.", ephemeral=True)
        try:
            from core.bot import bot
            channel = bot.get_channel(chid) or await bot.fetch_channel(chid)
            msg = await channel.fetch_message(mid)
        except Exception as e:
            return await inter.response.send_message(f"Ошибка: {e}", ephemeral=True)
        payload = {"content": msg.content or " ", "embeds": [clean_embed_for_discohook(e.to_dict()) for e in msg.embeds]}
        buf = io.StringIO(json.dumps(payload, ensure_ascii=False, indent=2))
        await inter.response.send_message(file=disnake.File(fp=buf, filename="message.json"), ephemeral=True)
        await log_discord("📥 Выгрузка JSON", f"Админ {inter.author.mention} выгрузил JSON из {channel.mention}", color=0x00ff00)


class AdminSelect(disnake.ui.StringSelect):
    def __init__(self):
        options = [
            # 👇 УДАЛЕН ПУНКТ "Списать заказ в таблице"
            disnake.SelectOption(label="・Пересчёт отзывов и ролей", description="Применить актуальные роли и снять устаревшие",
                                 value="recalc_roles"),
            disnake.SelectOption(label="・Выгрузка JSON", description="Сообщение - Скрипт",
                                 emoji="<:jsons:1538401299459080263>", value="json"),
            disnake.SelectOption(label="・Очистка", description="Удаление сообщений в чате",
                                 emoji="<:clear:1538561439491686410>", value="clear"),
            disnake.SelectOption(label="・Каталог Автозаказа", description="Загрузка цен из файла, очистка БД",
                                 emoji="📦", value="autoorder_catalog"),
        ]
        super().__init__(placeholder="Выберите действие...", min_values=1, max_values=1,
                         options=options, custom_id="admin_select")

    async def callback(self, inter: disnake.MessageInteraction):
        await log_discord(
            title="🔧 Выбор в админ-панели",
            description=f"> **Пользователь:** {inter.author.mention}\n> **Выбрано:** `{inter.data.values[0]}`",
            color=0x00aaff
        )
        value = inter.data.values[0]
        if value == "recalc_roles":
            if not has_admin_command_roles(inter.author):
                return await inter.response.send_message("⛔ Пересчёт доступен только администратору.", ephemeral=True)
            await inter.response.defer(ephemeral=True)
            await recalc_all_roles(inter)
        elif value == "json":
            await inter.response.send_modal(GetJsonModal())
        elif value == "clear":
            await inter.response.send_modal(ClearModal())
        elif value == "autoorder_catalog":
            if not has_admin_command_roles(inter.author):
                return await inter.response.send_message("⛔ Нет прав.", ephemeral=True)
            await inter.response.send_message(
                embed=disnake.Embed(
                    title="📦 Каталог Автозаказа",
                    description=(
                        "> Управление товарами для Consultant.\n\n"
                        "> **🔄 Загрузить из файла** — синхронизирует БД с `data/autoorder_catalog.json`.\n"
                        "> **🗑️ Очистить БД** — удалит все товары из БД.\n"
                        "> **📊 Статистика** — сколько товаров и категорий."
                    ),
                    color=0x676767,
                ),
                view=AutoorderCatalogView(),
                ephemeral=True,
            )


class AdminView(disnake.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(AdminSelect())


async def recalc_all_roles(inter: disnake.MessageInteraction):
    guild = inter.guild
    counts = load_json(FILES["review_counts"], {})

    total = 0
    dep_removed = 0
    role_updated = 0
    errors = 0

    for member in guild.members:
        if member.bot:
            continue

        dep_to_remove = [r for r in member.roles if r.id in DEPRECATED_ROLE_IDS]
        if dep_to_remove:
            try:
                await member.remove_roles(*dep_to_remove)
                dep_removed += len(dep_to_remove)
            except Exception as e:
                logger.warning(f"remove deprecated {member.id}: {e}")
                errors += 1

        cnt = counts.get(str(member.id), 0)
        try:
            await update_user_roles(member, cnt, keep_pka=True)
            role_updated += 1
        except Exception as e:
            logger.error(f"recalc roles {member.id}: {e}")
            errors += 1

        total += 1
        await asyncio.sleep(0.05)

    try:
        await inter.edit_original_response(content=(
            f"✅ **Пересчёт завершён**\n"
            f"> **Проверено:** `{total}` юзеров\n"
            f"> **Обновлено ролей:** `{role_updated}`\n"
            f"> **Снято устаревших:** `{dep_removed}`\n"
            f"> **Ошибок:** `{errors}`"
        ))
    except Exception:
        try:
            await inter.followup.send(
                content=(
                    f"✅ **Пересчёт завершён**\n"
                    f"> **Проверено:** `{total}`\n"
                    f"> **Обновлено:** `{role_updated}`\n"
                    f"> **Снято устаревших:** `{dep_removed}`\n"
                    f"> **Ошибок:** `{errors}`"
                ),
                ephemeral=True
            )
        except Exception:
            pass

    await log_discord(
        title="🔄 Пересчёт отзывов и ролей",
        description=(
            f"> **Админ:** {inter.author.mention}\n"
            f"> **Проверено:** {total}\n"
            f"> **Обновлено:** {role_updated}\n"
            f"> **Снято устаревших:** {dep_removed}\n"
            f"> **Ошибок:** {errors}"
        ),
        color=0x00aaff
    )


# ============================================================
# TAROLOGY
# ============================================================
def _render_tarot_promo(user_id: int) -> io.BytesIO:
    from PIL import Image, ImageDraw, ImageFont
    import io, os, math, random
    from core.utils import ADD_DIR

    W, H = 1400, 800
    bg1 = (24, 16, 38)
    bg2 = (52, 30, 72)
    img = Image.new("RGBA", (W, H), bg1 + (255,))
    d = ImageDraw.Draw(img)

    # gradient
    for y in range(H):
        t = y / max(H - 1, 1)
        r = int(bg1[0] * (1 - t) + bg2[0] * t)
        g = int(bg1[1] * (1 - t) + bg2[1] * t)
        b = int(bg1[2] * (1 - t) + bg2[2] * t)
        d.line((0, y, W, y), fill=(r, g, b, 255))

    # stars
    rnd = random.Random(user_id + 77)
    for _ in range(90):
        x = rnd.randint(0, W - 1)
        y = rnd.randint(0, H - 1)
        s = rnd.choice([1, 2, 2, 3])
        a = rnd.randint(90, 220)
        d.ellipse((x, y, x + s, y + s), fill=(255, 235, 180, a))

    def font(size):
        try:
            return ImageFont.truetype(os.path.join(ADD_DIR, "Fredoka_One.ttf"), size)
        except Exception:
            return ImageFont.load_default()

    # decorative tarot cards in background
    def card(x, y, w, h, angle, fill, outline):
        c = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        cd = ImageDraw.Draw(c)
        cd.rounded_rectangle((0, 0, w - 1, h - 1), radius=22, fill=fill, outline=outline, width=3)
        cd.rounded_rectangle((12, 12, w - 13, h - 13), radius=14, outline=(255, 220, 150, 120), width=2)
        # moon/star mark
        cx, cy = w // 2, h // 2
        cd.ellipse((cx - 26, cy - 34, cx + 26, cy + 18), outline=(255, 225, 160, 180), width=3)
        cd.ellipse((cx - 10, cy - 42, cx + 34, cy + 10), fill=fill)
        for sx, sy, ss in [(cx, cy + 44, 5), (cx - 40, cy - 60, 3), (cx + 42, cy - 54, 3)]:
            cd.ellipse((sx - ss, sy - ss, sx + ss, sy + ss), fill=(255, 230, 170, 200))
        return c.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)

    for (x, y, w, h, ang, a) in [
        (70, 120, 180, 280, 18, 120),
        (1030, 90, 200, 310, -15, 120),
        (930, 420, 170, 260, 12, 95),
        (180, 430, 150, 230, -10, 95),
    ]:
        cimg = card(x, y, w, h, ang, (90, 55, 130, a), (210, 170, 255, 160))
        img.alpha_composite(cimg, (x, y))

    # main panel
    px1, py1, px2, py2 = 250, 90, 1150, 710
    panel = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(panel)
    pd.rounded_rectangle((px1, py1, px2, py2), radius=28, fill=(28, 20, 44, 220), outline=(205, 160, 255, 160), width=2)
    pd.rounded_rectangle((px1 + 16, py1 + 16, px2 - 16, py2 - 16), radius=20, outline=(255, 220, 150, 70), width=1)
    img.alpha_composite(panel)

    # header
    title = "Early Tarology"
    tfont = font(54)
    tw = d.textlength(title, font=tfont)
    d.text(((W - tw) / 2, 145), title, font=tfont, fill=(255, 244, 225, 255))
    sub = "подробности акции"
    sfont = font(22)
    sw = d.textlength(sub, font=sfont)
    d.text(((W - sw) / 2, 210), sub.upper(), font=sfont, fill=(210, 180, 255, 255))
    d.line((430, 255, 970, 255), fill=(255, 220, 150, 120), width=2)

    # text blocks
    body_font = font(24)
    small_font = font(20)
    lines = [
        "Покупай расклад в Early Tarology и получи",
        "бонус в Diamond после подтверждения.",
        "",
        "Как получить бонус:",
        "• Сделай покупку расклада (от 50Р).",
        "• Получи расклад на интересующую тему.",
        "• Оставь отзыв в Early Tarology и в Diamond.",
        "",
        "Бонус за выполнение условий: 500 DC",
    ]
    y = 300
    for line in lines:
        if line == "":
            y += 10
            continue
        color = (255, 235, 190, 255) if line.startswith("Бонус") else (236, 228, 245, 255)
        f = font(30) if line.startswith("Бонус") else (font(22) if line.startswith("•") else body_font)
        lw = d.textlength(line, font=f)
        d.text(((W - lw) / 2, y), line, font=f, fill=color)
        y += 42 if not line.startswith("•") else 36

    # footer note
    note = "Сохрани подтверждение покупки и отзыв"
    nf = font(18)
    nw = d.textlength(note, font=nf)
    d.text(((W - nw) / 2, 640), note, font=nf, fill=(190, 170, 210, 255))

    out = io.BytesIO()
    img.convert("RGB").save(out, format="PNG")
    out.seek(0)
    return out


class TarologySelect(disnake.ui.StringSelect):
    def __init__(self):
        options = [
            disnake.SelectOption(label="Контакты для связи", description="Как связаться с тарологом",
                                 emoji="<:people:1538395694648529009>", value="contacts"),
            disnake.SelectOption(label="Подробности о акции", description="Условия и бонус",
                                 emoji="<:CARDS:1538780592425017454>", value="details"),
        ]
        super().__init__(placeholder="Выберите действие", min_values=1, max_values=1,
                         options=options, custom_id="tarology_select")

    async def callback(self, inter: disnake.MessageInteraction):
        await log_discord(
            title="🔮 Выбор в Early Tarology",
            description=f"> **Пользователь:** {inter.author.mention}\n> **Выбран:** `{inter.data.values[0]}`",
            color=0x00aaff
        )
        value = inter.data.values[0]
        if value == "contacts":
            embed = disnake.Embed(
                title="Контакты для связи",
                description="> Связаться можно в Telegram: https://t.me/earlytarology",
                color=6776679
            )
            embed.set_image(url=IMG_STRIPE)
            await inter.response.send_message(embed=embed, ephemeral=True)
        elif value == "details":
            await inter.response.defer(ephemeral=True)
            try:
                buf = await asyncio.to_thread(_render_tarot_promo, inter.author.id)
                file = disnake.File(buf, filename=f"tarot_promo_{inter.author.id}.png")
                embed = disnake.Embed(color=6776679)
                embed.set_image(url=f"attachment://{file.filename}")
                await inter.followup.send(embed=embed, file=file, ephemeral=True)
            except Exception as e:
                logger.warning(f"tarology promo render: {e}")
                embed = disnake.Embed(
                    title="Подробности о акции",
                    description=(
                        "> Купи расклад в Early Tarology и получи бонус в Diamond после подтверждения.\n\n"
                        "> Условия: покупка расклада от 50Р, получить расклад, оставить отзыв в Early Tarology и в Diamond.\n"
                        "> Бонус: **500 DC**."
                    ),
                    color=6776679
                )
                embed.set_image(url=IMG_STRIPE)
                await inter.followup.send(embed=embed, ephemeral=True)
            pass

class TarologyView(disnake.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(TarologySelect())


async def send_tarology_panel():
    from core.bot import bot
    await bot.wait_until_ready()
    channel = bot.get_channel(TAROLOGY_CHANNEL_ID)
    if not channel:
        try:
            channel = await bot.fetch_channel(TAROLOGY_CHANNEL_ID)
        except Exception:
            channel = None
    if not channel:
        logger.warning("Tarology channel not found")
        return

    async for msg in channel.history(limit=50):
        if msg.author == bot.user and msg.components:
            try:
                await msg.delete()
            except Exception:
                pass
            break

    embed1 = disnake.Embed(color=6776679)
    embed1.set_image(url="https://cdn.discordapp.com/attachments/1527006158282555412/1556735385063919657/image.png?backend=b2&ex=6ac53e4e&is=6ac3ecce&hm=98e9e0fc9866798b813c2c6c69f933805a7ac857167224c7e4de467ef31e0908&")

    embed2 = disnake.Embed(
        title="Early Tarology × Diamond",
        description=(
            "> Таро о чувствах, решениях и пути.\n"
            "> Мягко, честно и по делу — выбери нужный пункт ниже."
        ),
        color=6776679
    )
    embed2.set_image(url=IMG_STRIPE)
    await channel.send(embeds=[embed1, embed2], view=TarologyView())
    await log_discord(title="🔮 Панель Early Tarology отправлена",
                      description=f"> Панель отправлена в {channel.mention}", color=0x00ff00)


# ============================================================
# Тикет-панель
# ============================================================
async def send_ticket_panel():
    from core.bot import bot
    from modules.commands_tickets import TicketPanelView
    await bot.wait_until_ready()
    channel = bot.get_channel(TICKET_PANEL_CHANNEL_ID)
    if not channel:
        try:
            channel = await bot.fetch_channel(TICKET_PANEL_CHANNEL_ID)
        except Exception:
            channel = None
    if not channel:
        logger.warning("Ticket panel channel not found")
        return

    async for msg in channel.history(limit=50):
        if msg.author == bot.user and msg.components:
            try:
                await msg.delete()
            except Exception:
                pass
            break

    embed_path = os.path.join(CATALOG_DIR, "menu_embed.json")
    embeds_list = []
    if os.path.exists(embed_path):
        try:
            with open(embed_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            embeds_list = [disnake.Embed.from_dict(clean_embed_for_discohook(e)) for e in data.get("embeds", [])]
        except Exception as e:
            logger.error(f"menu_embed.json err: {e}")

    if not embeds_list:
        e = disnake.Embed(
            title="🛒 Панель покупок",
            description="> Нажмите **Купить**, чтобы создать тикет для заказа.",
            color=6776679
        )
        e.set_image(url=IMG_STRIPE)
        embeds_list = [e]

    await channel.send(embeds=embeds_list, view=TicketPanelView())
    await log_discord(
        title="🛒 Панель тикетов отправлена",
        description=f"> Сообщение отправлено в {channel.mention}",
        color=0x00ff00,
        channel_id=CONFIG["LOG_TICKET_CHANNEL_ID"]
    )


# ============================================================
# СЛУЖЕБНЫЕ ПАНЕЛИ
# ============================================================
async def send_staff_panels():
    from core.bot import bot
    await bot.wait_until_ready()

    channel = bot.get_channel(STAFF_PANEL_CHANNEL_ID)
    if not channel:
        try:
            channel = await bot.fetch_channel(STAFF_PANEL_CHANNEL_ID)
        except Exception as e:
            logger.warning(f"Staff panel channel not found: {e}")
            return
    if not channel:
        logger.warning("Staff panel channel not found")
        return

    async for msg in channel.history(limit=100):
        if msg.author == bot.user:
            try:
                await msg.delete()
            except Exception:
                pass

    from modules.econ_panel import build_econ_embed
    await channel.send(embed=build_econ_embed(), view=make_econ_panel_view())

    service_embed = disnake.Embed(
        title="Сервисные действия",
        description="> Быстрые админ-действия: акция дня, подарки, тесты.",
        color=6776679
    )
    service_embed.set_image(url=IMG_STRIPE)
    await channel.send(embed=service_embed, view=make_service_actions_view())

    admin_embed = disnake.Embed(
        title="Панель управления сервером",
        description=(
            "> Центральная панель: очистка сообщений, выгрузка JSON, пересчёт ролей, каталог Автозаказа.\n"
            "> Требует прав администратора, используй с умом."
        ),
        color=6776679
    )
    admin_embed.set_image(url=IMG_STRIPE)
    await channel.send(embed=admin_embed, view=AdminView())

    try:
        from clan.panels import send_clan_admin_panel
        await send_clan_admin_panel(bot)
    except Exception as e:
        logger.warning(f"clan admin panel err: {e}")

    await log_discord(
        title="🛠️ Служебные панели обновлены",
        description=f"> Панели (Экономика DC / Админ / Клан-лига) отправлены в {channel.mention}",
        color=0x00ff00
    )


# ============================================================
# СЛЭШ-КОМАНДЫ
# ============================================================
@commands.slash_command(name="say", description="Отправить сообщение от бота (админ)")
async def say(
    ctx,
    канал: disnake.TextChannel,
    тип_сообщения: str = commands.Param(choices=["text", "embed"]),
    текст: Optional[str] = None,
    файл: Optional[disnake.Attachment] = None,
):
    if not has_admin_command_roles(ctx.author):
        return await ctx.send("⛔ У вас нет прав.", ephemeral=True)

    await ctx.response.defer(ephemeral=True)

    if тип_сообщения == "text":
        if not текст:
            return await ctx.edit_original_response(content="Введите текст.")
        await канал.send(текст)
        await ctx.edit_original_response(content="✅ Отправлено")
        await log_discord(
            title="📨 Say: текст",
            description=f"> **Админ:** {ctx.author.mention}\n> **Канал:** {канал.mention}",
            color=0x00ff00
        )
        return

    if тип_сообщения == "embed":
        if not текст and not файл:
            return await ctx.edit_original_response(content="Укажите JSON или файл.")
        if текст and файл:
            return await ctx.edit_original_response(content="Только один источник.")
        try:
            if файл:
                raw = await файл.read()
                data = json.loads(raw.decode("utf-8"))
            else:
                data = json.loads(текст)
            if "embeds" not in data:
                return await ctx.edit_original_response(content="Нет поля 'embeds'.")
            embeds = [disnake.Embed.from_dict(clean_embed_for_discohook(e)) for e in data["embeds"]]
            content = data.get("content", " ")
            await канал.send(content=content, embeds=embeds)
            await ctx.edit_original_response(content="✅ Embed отправлен")
            await log_discord(
                title="📨 Say: embed",
                description=f"> **Админ:** {ctx.author.mention}\n> **Канал:** {канал.mention}",
                color=0x00ff00
            )
        except Exception as e:
            logger.exception("say embed err: %s", e)
            await ctx.edit_original_response(content="❌ Ошибка.")


@commands.slash_command(name="dc_file", description="Начислить DC всем ID из текстового файла (админ)")
async def dc_file(
    ctx,
    amount: int = commands.Param(description="Количество DC для каждого получателя"),
    file: disnake.Attachment = commands.Param(description="Текстовый файл с ID (по одному на строку)"),
):
    if not has_admin_command_roles(ctx.author):
        return await ctx.send("⛔ У вас нет прав.", ephemeral=True)

    await ctx.response.defer(ephemeral=True)

    if amount <= 0:
        return await ctx.edit_original_response(content="❌ Количество DC должно быть больше 0.")

    if not file.filename.endswith('.txt'):
        return await ctx.edit_original_response(content="❌ Файл должен быть .txt")

    try:
        raw = await file.read()
        text = raw.decode('utf-8')
        lines = text.strip().splitlines()
        user_ids = []
        skipped = 0
        for line in lines:
            line = line.strip()
            if line.isdigit():
                user_ids.append(int(line))
            elif line:
                skipped += 1

        if not user_ids:
            return await ctx.edit_original_response(content="❌ Не найдено ни одного корректного ID.")

        success_count = 0
        fail_count = 0
        now = int(time.time())
        reason = f"Начисление из файла ({amount} DC)"

        for uid in user_ids:
            try:
                data = get_dc_cache(uid)
                data["balance"] += amount
                data["history"].append({"date": now, "amount": amount, "reason": reason})
                if len(data["history"]) > 50:
                    data["history"] = data["history"][-50:]
                save_dc_cache(uid, data)
                success_count += 1
            except Exception as e:
                logger.error(f"dc_file: {uid}: {e}")
                fail_count += 1

        try:
            sync_dc_to_json()
        except Exception as e:
            logger.warning(f"dc_file sync err: {e}")

        await ctx.edit_original_response(content=(
            f"✅ **Начисление завершено!**\n"
            f"👥 Всего получателей: **{len(user_ids)}**\n"
            f"✅ Успешно: **{success_count}**\n"
            f"❌ Ошибок: **{fail_count}**\n"
            f"⚠️ Пропущено строк: **{skipped}**\n"
            f"💎 Всего выдано: **{success_count * amount} DC**"
        ))

        await log_discord(
            title="💎 Начисление DC из файла",
            description=(
                f"> **Админ:** {ctx.author.mention}\n"
                f"> **Количество:** {amount} DC на человека\n"
                f"> **Получателей:** {len(user_ids)}\n"
                f"> **Всего выдано:** {success_count * amount} DC\n"
                f"> **Ошибок:** {fail_count}"
            ),
            color=0xffaa00,
            channel_id=CONFIG["LOG_TICKET_CHANNEL_ID"]
        )
    except Exception as e:
        logger.exception(f"dc_file err: {e}")
        try:
            await ctx.edit_original_response(content=f"❌ Ошибка: {e}")
        except Exception:
            pass


@commands.slash_command(name="dc_club_remove", description="Снять DC у всех клубных участников (админ)")
async def dc_club_remove(
    ctx,
    amount: int = commands.Param(description="Сколько DC снять у каждого клубного участника"),
    reason: str = commands.Param(default="Ошибочное начисление", description="Причина списания"),
):
    if not has_admin_command_roles(ctx.author):
        return await ctx.send("⛔ У вас нет прав.", ephemeral=True)

    await ctx.response.defer(ephemeral=True)

    if amount <= 0:
        return await ctx.edit_original_response(content="❌ Количество DC должно быть больше 0.")

    try:
        from clan.core import CLUB_ROLE_ID
        guild = ctx.guild or ctx.bot.get_guild(CONFIG["GUILD_ID"])
        if not guild:
            return await ctx.edit_original_response(content="❌ Сервер не найден.")

        role = guild.get_role(CLUB_ROLE_ID)
        if not role:
            return await ctx.edit_original_response(content=f"❌ Клубная роль не найдена ({CLUB_ROLE_ID}).")

        members = list(role.members)
        if not members:
            return await ctx.edit_original_response(content="❌ У клубной роли нет участников.")

        success = 0
        failed = 0
        total_removed = 0
        now = int(time.time())

        for member in members:
            try:
                data = get_dc_cache(member.id)
                balance = int(data.get("balance", 0) or 0)
                take = min(amount, balance)  # не уходим в минус
                if take <= 0:
                    continue
                data["balance"] = balance - take
                data.setdefault("history", []).append({"date": now, "amount": -take, "reason": reason})
                if len(data["history"]) > 50:
                    data["history"] = data["history"][-50:]
                save_dc_cache(member.id, data)
                success += 1
                total_removed += take
            except Exception as e:
                logger.error(f"dc_club_remove: {member.id}: {e}")
                failed += 1

        try:
            sync_dc_to_json()
        except Exception as e:
            logger.warning(f"dc_club_remove sync err: {e}")

        await ctx.edit_original_response(content=(
            f"✅ **Списание у клубных завершено**\n"
            f"> Клубная роль: <@&{CLUB_ROLE_ID}>\n"
            f"> Участников в роли: **{len(members)}**\n"
            f"> Списано (пользователей): **{success}**\n"
            f"> Всего снято: **{total_removed} DC**\n"
            f"> Ошибок: **{failed}**\n"
            f"> Причина: **{reason}**"
        ))

        await log_discord(
            title="💸 Массовое списание DC у клубных",
            description=(
                f"> **Админ:** {ctx.author.mention}\n"
                f"> **Роль:** <@&{CLUB_ROLE_ID}>\n"
                f"> **Запрошено снять:** {amount} DC\n"
                f"> **Пользователей списано:** {success}\n"
                f"> **Всего снято:** {total_removed} DC\n"
                f"> **Ошибок:** {failed}\n"
                f"> **Причина:** {reason}"
            ),
            color=0xff5555,
            channel_id=CONFIG["LOG_TICKET_CHANNEL_ID"]
        )
    except Exception as e:
        logger.exception(f"dc_club_remove err: {e}")
        try:
            await ctx.edit_original_response(content=f"❌ Ошибка: {e}")
        except Exception:
            pass


# ============================================================
# РЕГИСТРАЦИЯ
# ============================================================
def setup_commands_staff(bot):
    bot.add_slash_command(say)
    bot.add_slash_command(dc_file)
    bot.add_slash_command(dc_club_remove)


setup_commands_admin = setup_commands_staff

