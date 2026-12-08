# -*- coding: utf-8 -*-
"""Telegram-бот уведомлений о тикетах.

Оставлено только то, что нужно для уведомлений:
  · новые тикеты за реальные деньги;
  · заказы BuyAll (товар вне каталога);
  · тикеты за Diamond Coins.

Никаких панелей, экономики, кланов, отчётов и рассылок.
"""
import os
import time
import asyncio
from datetime import datetime

import aiohttp

from core.utils import logger, db, cur

TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN")
TG_PROXY_URL = os.getenv("TG_PROXY_URL")
TG_CHAT_ID = (os.getenv("TG_CHAT_ID") or "").strip()
ACCESS_CODE = os.getenv("TG_ACCESS_CODE", "stopapupa")


# ============================================================
# ПОДПИСЧИКИ УВЕДОМЛЕНИЙ
# ============================================================
def init_tg_tables():
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS tg_admins (
        chat_id INTEGER PRIMARY KEY,
        username TEXT,
        added_at INTEGER
    );
    """)
    db.commit()


init_tg_tables()


def is_tg_admin(chat_id: int) -> bool:
    row = cur.execute("SELECT 1 FROM tg_admins WHERE chat_id=?", (chat_id,)).fetchone()
    return bool(row)


def add_tg_admin(chat_id: int, username: str):
    cur.execute(
        "INSERT OR REPLACE INTO tg_admins (chat_id, username, added_at) VALUES (?, ?, ?)",
        (chat_id, username, int(time.time())),
    )
    db.commit()


def remove_tg_admin(chat_id: int):
    cur.execute("DELETE FROM tg_admins WHERE chat_id=?", (chat_id,))
    db.commit()


def get_all_admins():
    return cur.execute("SELECT chat_id FROM tg_admins").fetchall()


# ============================================================
# ОТПРАВКА
# ============================================================
def esc(text: str) -> str:
    if not text:
        return ""
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


async def tg_api(method: str, payload: dict = None) -> dict:
    if not TG_BOT_TOKEN:
        return {}
    url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/{method}"

    connector = None
    if TG_PROXY_URL:
        try:
            from aiohttp_socks import ProxyConnector
            connector = ProxyConnector.from_url(TG_PROXY_URL)
        except Exception:
            pass

    try:
        async with aiohttp.ClientSession(connector=connector) as session:
            async with session.post(url, json=payload, timeout=20) as resp:
                return await resp.json()
    except Exception as e:
        logger.error(f"TG API error {method}: {e}")
        return {}


async def send_tg_message(chat_id, text: str, reply_markup: dict = None):
    payload = {
        "chat_id": chat_id,
        "text": text[:4000],
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup

    resp = await tg_api("sendMessage", payload)
    if not resp.get("ok"):
        payload.pop("parse_mode", None)
        resp = await tg_api("sendMessage", payload)
    return resp


async def send_tg_notification(text: str):
    """Отправляет уведомление всем подписанным чатам (или TG_CHAT_ID)."""
    targets = [r["chat_id"] for r in get_all_admins()]
    if not targets and TG_CHAT_ID:
        targets = [TG_CHAT_ID]
    for chat_id in targets:
        await send_tg_message(chat_id, text)


# ============================================================
# КРАСИВОЕ УВЕДОМЛЕНИЕ О ТИКЕТЕ
# ============================================================
_TICKET_KINDS = {
    "real": ("🎫", "Новый тикет", "Реальные деньги"),
    "buyall": ("🛒", "BuyAll", "Заказ вне каталога"),
    "coins": ("🪙", "Новый тикет", "Diamond Coins"),
    "paid": ("💰", "Оплата получена", "Реальные деньги · можно выполнять"),
}


def format_ticket_notification(
    kind: str,
    user_name: str,
    channel_name: str,
    channel_id: int = 0,
    guild_id: int = 0,
    about: str = "",
    details: str = "",
    amount: int = 0,
    order_id: str = "",
) -> str:
    """Единый формат для всех трёх типов тикетов."""
    icon, title, subtitle = _TICKET_KINDS.get(kind, ("🎫", "Новый тикет", kind))
    lines = [
        f"{icon} <b>{title}</b>",
        f"<i>{subtitle}</i>",
        "",
        f"👤 Клиент: <b>{esc(user_name)}</b>",
    ]
    if about:
        lines.append(f"📦 О чём: {esc(about)}")
    if details:
        lines.append(f"📝 Детали: {esc(details)}")
    if amount:
        lines.append(f"💵 Сумма: <b>{amount} ₽</b>")
    if order_id:
        lines.append(f"🧾 Заказ: {esc(order_id)}")
    lines.append(f"📁 Канал: #{esc(channel_name)}")
    lines.append(f"🕒 {datetime.now().strftime('%d.%m.%Y %H:%M')}")
    if guild_id and channel_id:
        url = f"https://discord.com/channels/{guild_id}/{channel_id}"
        lines.extend(["", f"🔗 <a href=\"{url}\">Открыть чат в Discord</a>"])
    return "\n".join(lines)


def format_new_ticket_notification(
    user_name: str,
    channel_id: int = 0,
    guild_id: int = 0,
) -> str:
    """Короткий пинг при создании тикета за реальные деньги."""
    lines = [
        "🎫 <b>Новый тикет!</b>",
        "",
        f"👤 Клиент: <b>{esc(user_name)}</b>",
        f"🕒 {datetime.now().strftime('%d.%m.%Y %H:%M')}",
    ]
    if guild_id and channel_id:
        url = f"https://discord.com/channels/{guild_id}/{channel_id}"
        lines.extend(["", f"🔗 <a href=\"{url}\">Открыть чат в Discord</a>"])
    return "\n".join(lines)


# ============================================================
# МИНИМАЛЬНЫЙ ПРИЁМ СООБЩЕНИЙ (только подписка на уведомления)
# ============================================================
async def process_message(chat_id: int, text: str, username: str = ""):
    if text == "/start":
        if is_tg_admin(chat_id):
            await send_tg_message(chat_id, "🔔 <b>Уведомления включены.</b>\n\nСюда будут приходить новые тикеты.")
        else:
            await send_tg_message(chat_id, "🔔 Это бот уведомлений о тикетах.\n\nВведи кодовое слово для доступа:")
        return

    if text == ACCESS_CODE:
        if not is_tg_admin(chat_id):
            add_tg_admin(chat_id, username or "admin")
            logger.info(f"TG: подписан на уведомления {chat_id} ({username})")
        await send_tg_message(chat_id, "✅ <b>Готово.</b> Уведомления о тикетах будут приходить сюда.")
        return

    if text == "/stop":
        remove_tg_admin(chat_id)
        await send_tg_message(chat_id, "🔕 Уведомления отключены. Вернуть: /start")
        return

    if not is_tg_admin(chat_id):
        await send_tg_message(chat_id, "⛔ Доступ запрещён. Введи кодовое слово.")
        return

    await send_tg_message(chat_id, "🔔 Это бот уведомлений. Команд нет: /start, /stop.")


async def tg_polling_task():
    if not TG_BOT_TOKEN:
        return
    await tg_api("deleteWebhook", {"drop_pending_updates": True})
    logger.info("🤖 TG-бот уведомлений запущен.")

    offset = 0
    while True:
        try:
            url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/getUpdates?offset={offset}&timeout=30"

            connector = None
            if TG_PROXY_URL:
                from aiohttp_socks import ProxyConnector
                connector = ProxyConnector.from_url(TG_PROXY_URL)

            async with aiohttp.ClientSession(connector=connector) as session:
                async with session.get(url, timeout=35) as resp:
                    if resp.status != 200:
                        await asyncio.sleep(5)
                        continue
                    data = await resp.json()
                    if not data.get("ok"):
                        await asyncio.sleep(5)
                        continue

                    for update in data.get("result", []):
                        offset = update["update_id"] + 1
                        msg = update.get("message")
                        if not msg:
                            continue
                        chat_id = msg["chat"]["id"]
                        text = (msg.get("text") or "").strip()
                        username = msg["from"].get("username", "") or msg["from"].get("first_name", "")
                        if text:
                            await process_message(chat_id, text, username)

        except asyncio.TimeoutError:
            pass
        except Exception as e:
            logger.error(f"TG polling error: {e}")
            await asyncio.sleep(3)


def start_tg_bot():
    if TG_BOT_TOKEN:
        asyncio.create_task(tg_polling_task())
