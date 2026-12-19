# -*- coding: utf-8 -*-
import os
from dataclasses import dataclass

@dataclass(frozen=True)
class NotifyBotConfig:
    key: str
    token_env: str
    enabled_env: str
    name: str

BOTS = [
    NotifyBotConfig("achievements", "NOTIFY_ACHIEVEMENTS_TOKEN", "NOTIFY_ACHIEVEMENTS_ENABLED", "Достижения"),
    NotifyBotConfig("giveaways", "NOTIFY_GIVEAWAYS_TOKEN", "NOTIFY_GIVEAWAYS_ENABLED", "Розыгрыши"),
    NotifyBotConfig("clan", "NOTIFY_CLAN_TOKEN", "NOTIFY_CLAN_ENABLED", "Клановая"),
    NotifyBotConfig("economy", "NOTIFY_ECONOMY_TOKEN", "NOTIFY_ECONOMY_ENABLED", "Экономика"),
]

BOT_BY_KEY = {b.key: b for b in BOTS}


def _env_bool(name: str, default: bool = True) -> bool:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def token_for(key: str) -> str:
    bot = BOT_BY_KEY[key]
    return (os.getenv(bot.token_env) or "").strip()


def enabled_for(key: str) -> bool:
    bot = BOT_BY_KEY[key]
    if not _env_bool(bot.enabled_env, True):
        return False
    return bool(token_for(key))


def log_channel_id() -> int:
    raw = (os.getenv("NOTIFY_LOG_CHANNEL_ID") or "").strip()
    try:
        return int(raw) if raw else 0
    except ValueError:
        return 0


def timezone_name() -> str:
    return (os.getenv("NOTIFY_TIMEZONE") or os.getenv("TZ") or "Europe/Moscow").strip() or "Europe/Moscow"


def db_path() -> str:
    # default next to main db
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(base, "data")
    os.makedirs(data_dir, exist_ok=True)
    return (os.getenv("NOTIFY_DB_PATH") or "").strip() or os.path.join(data_dir, "notifications.db")
