# -*- coding: utf-8 -*-
import os
import asyncio
import logging
import json
from typing import Optional

import disnake
from disnake.ext import commands, tasks

from notifications.config import BOTS, token_for, enabled_for, log_channel_id
from notifications import db as ndb
from notifications.templates import build_message
from notifications.models import NotifyAction

log = logging.getLogger("dmshop.notify")


class EconomyActionView(disnake.ui.View):
    def __init__(self, action: NotifyAction):
        super().__init__(timeout=None)
        self.action = action
        if action.kind == "buy_promo":
            self.add_item(self._promo_button(action))
        elif action.kind == "claim_gift":
            self.add_item(self._gift_button(action))

    @staticmethod
    def _promo_button(action: NotifyAction) -> disnake.ui.Button:
        promo_id = str(action.payload.get("promo_id") or "")
        guild_id = (os.getenv("GUILD_ID") or "1127428607606796288").strip()
        # Акция дня покупается в канале акций (основной бот), ссылка надёжна всегда.
        if promo_id.startswith("deal_day_slot_"):
            channel_id = (os.getenv("ACTIONS_CHANNEL_ID") or "1469698608390606898").strip()
        else:
            channel_id = (os.getenv("PANEL_CHANNEL_ID") or "1462136361711829053").strip()
        url = f"https://discord.com/channels/{guild_id}/{channel_id}"
        return disnake.ui.Button(label=action.label or "Купить акцию", style=disnake.ButtonStyle.link, url=url)

    @staticmethod
    def _gift_button(action: NotifyAction) -> disnake.ui.Button:
        # fallback (не используется для реального клейма) - ссылка на панель
        guild_id = (os.getenv("GUILD_ID") or "1127428607606796288").strip()
        channel_id = (os.getenv("PANEL_CHANNEL_ID") or "1462136361711829053").strip()
        url = f"https://discord.com/channels/{guild_id}/{channel_id}"
        return disnake.ui.Button(label=action.label or "Забрать подарок", style=disnake.ButtonStyle.link, url=url)


class EconomyPersistentView(disnake.ui.View):
    """Постоянные кнопки для Economy-бота (живут после рестарта)."""
    def __init__(self):
        super().__init__(timeout=None)

    @disnake.ui.button(label="Забрать подарок", style=disnake.ButtonStyle.green, custom_id="notify:economy:claim_gift")
    async def claim_gift(self, _button: disnake.ui.Button, inter: disnake.MessageInteraction):
        try:
            await inter.response.defer(ephemeral=True)
        except Exception:
            pass
        try:
            from modules.dc import claim_daily_gift, get_daily_gift_status
            status = get_daily_gift_status(inter.author.id)
            if not status.get("ready"):
                next_ts = int(status.get("next_ts") or 0)
                if next_ts > 0:
                    return await inter.followup.send(f"Подарок уже забран. Следующий: <t:{next_ts}:R>.", ephemeral=True)
                return await inter.followup.send("Подарок уже забран. Попробуй позже.", ephemeral=True)
            res = await claim_daily_gift(inter.author.id)
            if not res.get("ok"):
                next_ts = int(res.get("next_ts") or 0)
                if next_ts > 0:
                    return await inter.followup.send(f"Подарок уже забран. Следующий: <t:{next_ts}:R>.", ephemeral=True)
                return await inter.followup.send("Не удалось забрать подарок. Попробуй позже.", ephemeral=True)

            reward = res.get("reward_display") or res.get("reward_name") or f"+{res.get('amount',0)} DC"
            next_ts = int(res.get("next_ts") or 0)
            msg = f"Подарок получен: **{reward}**."
            if next_ts > 0:
                msg += f"\nСледующий подарок: <t:{next_ts}:R>."
            await inter.followup.send(msg, ephemeral=True)
        except Exception as e:
            log.warning(f"[notify:economy] claim_gift failed: {e}")
            try:
                await inter.followup.send("Ошибка при получении подарка. Попробуй позже.", ephemeral=True)
            except Exception:
                pass


STRIPE_URL = "https://cdn.discordapp.com/attachments/1527006158282555412/1537851307757539390/image.png?ex=6aeaabe3&is=6ae95a63&hm=9f64fd7deb75b088ad88aec985099620a358aa0dde41e94db426b5a0d8b4fa36&"


def _build_embed(msg):
    lines = []
    if msg.body:
        for line in str(msg.body).split("\n"):
            line = line.rstrip()
            if not line:
                lines.append("")
            elif line.startswith(">"):
                lines.append(line)
            else:
                lines.append(f"> {line}")
        if msg.fields:
            lines.append("")
    for name, value in msg.fields:
        lines.append(f"**{name}**")
        lines.append(f"> {value}")
    desc = "\n".join(lines).strip() if lines else None
    e = disnake.Embed(title=msg.title, description=desc, color=msg.color)
    e.set_image(url=STRIPE_URL)
    return e


class NotificationBot(commands.InteractionBot):
    def __init__(self, bot_key: str, name: str):
        super().__init__(intents=disnake.Intents.default())
        self.bot_key = bot_key
        self.notify_name = name
        self._log_channel_id = log_channel_id()
        self._register_commands()

    def _register_commands(self):
        bot_key = self.bot_key
        name = self.notify_name

        @self.slash_command(name="start", description="Включить уведомления")
        async def start_cmd(inter: disnake.AppCmdInter):
            ndb.set_subscription(inter.author.id, bot_key, True)
            await inter.response.send_message(f"✅ Уведомления «{name}» включены.", ephemeral=True)

        @self.slash_command(name="stop", description="Выключить уведомления")
        async def stop_cmd(inter: disnake.AppCmdInter):
            ndb.set_subscription(inter.author.id, bot_key, False)
            await inter.response.send_message(f"🔕 Уведомления «{name}» выключены.", ephemeral=True)

        @self.slash_command(name="status", description="Статус уведомлений")
        async def status_cmd(inter: disnake.AppCmdInter):
            on = ndb.is_subscribed(inter.author.id, bot_key)
            await inter.response.send_message(
                f"Статус «{name}»: {'включены ✅' if on else 'выключены 🔕'}",
                ephemeral=True,
            )

    async def on_ready(self):
        log.info(f"[notify:{self.bot_key}] ready as {self.user} ({self.user.id})")
        try:
            presences = {
                "achievements": "Слежу за вашими достижениями",
                "giveaways": "Слежу за розыгрышами",
                "clan": "Слежу за клановым сезоном",
                "economy": "Слежу за экономикой и акциями",
            }
            text = presences.get(self.bot_key, "Слежу за уведомлениями")
            await self.change_presence(activity=disnake.Game(name=text), status=disnake.Status.online)
        except Exception as e:
            log.warning(f"[notify:{self.bot_key}] presence failed: {e}")
        if self.bot_key == "giveaways":
            try:
                from modules.systems import GiveawayView
                self.add_view(GiveawayView())
            except Exception as e:
                log.warning(f"[notify:giveaways] failed to add GiveawayView: {e}")
        if self.bot_key == "economy":
            try:
                self.add_view(EconomyPersistentView())
            except Exception as e:
                log.warning(f"[notify:economy] failed to add persistent view: {e}")
        if not self.delivery_loop.is_running():
            self.delivery_loop.start()

    async def _log(self, text: str):
        if not self._log_channel_id:
            return
        ch = self.get_channel(self._log_channel_id)
        if ch is None:
            try:
                ch = await self.fetch_channel(self._log_channel_id)
            except Exception:
                return
        try:
            await ch.send(text[:1900])
        except Exception:
            pass

    @tasks.loop(seconds=20)
    async def delivery_loop(self):
        # Safety limits: small batches + delay to avoid spam/anti-spam flags.
        limit = max(1, int(os.getenv("NOTIFY_DELIVERY_BATCH", "1") or "1"))
        delay = max(3, int(os.getenv("NOTIFY_DELIVERY_DELAY_SEC", "6") or "6"))
        rows = ndb.fetch_pending(self.bot_key, limit=limit)
        for row in rows:
            event = ndb.get_event(row["event_id"])
            if not event:
                ndb.mark_delivery(row["event_id"], row["user_id"], "failed", "event missing")
                continue
            user_id = int(row["user_id"])
            event_type = str(event["event_type"])
            if not ndb.is_subscribed(user_id, self.bot_key):
                ndb.mark_delivery(row["event_id"], user_id, "skipped", "unsubscribed")
                continue
            try:
                payload = json.loads(event["payload_json"])
            except Exception:
                payload = {}
            try:
                msg = build_message(event_type, payload)
            except Exception as e:
                ndb.mark_delivery(row["event_id"], user_id, "failed", f"template:{e}")
                continue

            try:
                user = self.get_user(user_id) or await self.fetch_user(user_id)
            except Exception as e:
                ndb.mark_delivery(row["event_id"], user_id, "failed", f"fetch_user:{e}")
                await asyncio.sleep(1)
                continue

            try:
                embed = _build_embed(msg)
                view = disnake.utils.MISSING
                # Спец-кейс: акция дня — красивый старый вид + реальная кнопка покупки.
                if self.bot_key == "economy" and event_type == "promo_started":
                    try:
                        from bonus.core import build_deal_dm_embed
                        from bonus.views import DealView
                        from modules.systems import refresh_daily_deal
                        deal = payload.get("deal")
                        if not isinstance(deal, dict):
                            deal = refresh_daily_deal()
                        if deal:
                            embed = build_deal_dm_embed(deal)
                            class _PromoView(disnake.ui.View):
                                def __init__(self, deal_obj):
                                    super().__init__(timeout=None)
                                    self.deal = deal_obj
                                    try:
                                        buy = DealView(deal_obj).children[0]
                                        self.add_item(buy)
                                    except Exception:
                                        pass
                                    # кнопка подарка (реальный claim)
                                    self.add_item(disnake.ui.Button(label="Забрать подарок", style=disnake.ButtonStyle.green, custom_id="notify:economy:claim_gift"))
                            view = _PromoView(deal)
                    except Exception as e:
                        log.warning(f"[notify:economy] promo embed fallback: {e}")
                elif self.bot_key == "economy" and msg.action:
                    if msg.action.kind == "claim_gift":
                        view = EconomyPersistentView()
                    elif msg.action.kind == "buy_promo":
                        view = EconomyActionView(msg.action)
                await user.send(embed=embed, view=view)
                ndb.mark_delivery(row["event_id"], user_id, "sent", "")
                log.info(f"[notify:{self.bot_key}] sent type={event_type} user={user_id} event={row['event_id']}")
                await asyncio.sleep(delay)
            except disnake.Forbidden as e:
                # 20026 = quarantined/anti-spam. Stop this cycle to avoid worsening it.
                text = str(e)
                ndb.mark_delivery(row["event_id"], user_id, "failed", f"forbidden:{text[:200]}")
                if "20026" in text or "anti-spam" in text.lower():
                    log.error(f"[notify:{self.bot_key}] quarantined/blocked by Discord anti-spam; pausing deliveries: {e}")
                    await self._log(f"[notify:{self.bot_key}] PAUSED (anti-spam/quarantine): {text[:300]}")
                    self.delivery_loop.change_interval(seconds=300)
                    return
            except disnake.HTTPException as e:
                status = getattr(e, "status", None)
                ndb.mark_delivery(row["event_id"], user_id, "failed", f"http:{status}:{str(e)[:200]}")
                if status == 429:
                    log.warning(f"[notify:{self.bot_key}] rate limited; backing off")
                    self.delivery_loop.change_interval(seconds=120)
                    return
                await asyncio.sleep(2)
            except Exception as e:
                ndb.mark_delivery(row["event_id"], user_id, "failed", str(e)[:300])
                await self._log(f"[notify:{self.bot_key}] delivery error user={user_id} event={row['event_id']}: {e}")
                await asyncio.sleep(2)

    @delivery_loop.before_loop
    async def before_delivery(self):
        await self.wait_until_ready()


async def run_bot(bot_key: str):
    cfg = next((b for b in BOTS if b.key == bot_key), None)
    if not cfg:
        raise SystemExit(f"Unknown bot key: {bot_key}")
    token = token_for(bot_key)
    if not token:
        raise SystemExit(f"Missing token env {cfg.token_env}")
    bot = NotificationBot(bot_key, cfg.name)
    await bot.start(token)


def run_bot_sync(bot_key: str):
    asyncio.run(run_bot(bot_key))
