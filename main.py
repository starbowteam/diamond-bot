#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Единая точка входа. Запускает три бота в одном процессе:
  · Основной (BOT_TOKEN)
  · Consultant (AI_MANAGER_TOKEN)
  · HR / Рабочее (HOKEN)
"""
import os
import sys
import asyncio
import logging

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

# Отключаем спам от disnake в консоли
logging.getLogger("disnake").setLevel(logging.WARNING)

async def start_all():
    # ─── Автозамена ссылок страйпа ───
    try:
        from modules.systems import run_fix
        _stripe_stats = run_fix(verbose=False)
        if _stripe_stats["changed"] > 0:
            print(f"🔧 fix_stripe: обновлено {_stripe_stats['total_replacements']} ссылок в {_stripe_stats['changed']} файлах")
    except Exception as e:
        print(f"⚠️ fix_stripe: {e}")

    # Импортируем ВСЁ внутри корутины, чтобы Bots создались в правильном running loop
    from core.bot import bot as main_bot, CONFIG
    from core.utils import logger
    from modules.commands_staff import setup_commands_staff

    setup_commands_staff(main_bot)

    if not CONFIG["BOT_TOKEN"]:
        logger.error("BOT_TOKEN не установлен")
        print("❌ Ошибка: не установлен BOT_TOKEN")
        sys.exit(1)

    # ─── Автоинициализация каталога ───
    try:
        from core.catalog import auto_init
        _catalog_count = auto_init()
        print(f"📦 Каталог Автозаказа: {_catalog_count} товаров")
    except Exception as e:
        logger.warning(f"auto_init catalog: {e}")

    tasks = []

    # 1. Основной бот
    tasks.append(main_bot.start(CONFIG["BOT_TOKEN"]))
    print("⏳ Запуск основного бота...")

    # 2. Consultant (тикеты)
    try:
        from modules.consultant import bot as ai_manager_bot, AI_MANAGER_TOKEN, AI_MANAGER_API_KEY
        if ai_manager_bot and AI_MANAGER_TOKEN and AI_MANAGER_API_KEY:
            tasks.append(ai_manager_bot.start(AI_MANAGER_TOKEN))
            print("⏳ Запуск Consultant...")
        else:
            print("⚠️ AI_MANAGER_TOKEN или DIAMOND_API не установлен — Consultant не запущен")
    except ImportError as e:
        logger.error(f"Ошибка импорта Consultant: {e}")

        # 3. HR-бот «Рабочее» (заявки на работников)
    try:
        from modules.hr_bot import hr_bot, HOKEN
        hr_token = (HOKEN or os.getenv("HR_TOKEN", "").strip() or os.getenv("DISCORD_HR_TOKEN", "").strip())
        if hr_bot and hr_token:
            tasks.append(hr_bot.start(hr_token))
            logger.info("▶ Запуск HR-бота (HOKEN найден)...")
            print("▶ Запуск HR-бота...")
        else:
            logger.warning("⚠️ HR токен не найден (HOKEN/HR_TOKEN/DISCORD_HR_TOKEN) — HR-бот не запущен")
            print("⚠️ HOKEN не установлен — HR-бот не запущен")
    except Exception as e:
        logger.error(f"Ошибка запуска HR-бота: {e}")
        print(f"⚠️ Ошибка запуска HR-бота: {e}")

    if not tasks:
        print("❌ Нет активных ботов для запуска.")
        return

    print("✅ Все боты отправлены на подключение. Ожидание событий...\n")

    # Запускаем параллельно
    # 4. DM Notification bots (Достижения / Розыгрыши / Клановая / Экономика)
    try:
        from notifications.config import BOTS, token_for, enabled_for
        for b in BOTS:
            tok = token_for(b.key)
            if enabled_for(b.key) and tok:
                from notifications.bots import run_bot
                tasks.append(run_bot(b.key))
                msg = f"Стартую notify-бот: {b.name} ({b.key})"
                logger.info(msg)
                print(f"✅ {msg}")
            else:
                msg = f"Notify-бот {b.name} пропущен (нет токена {b.token_env} или disabled)"
                logger.warning(msg)
                print(f"⚠️ {msg}")
    except Exception as e:
        logger.error(f"Ошибка запуска notify-ботов: {e}")
        print(f"⚠️ Ошибка запуска notify-ботов: {e}")

    results = await asyncio.gather(*tasks, return_exceptions=True)

    for i, res in enumerate(results):
        if isinstance(res, Exception):
            logger.error(f"Один из ботов упал с ошибкой: {res}")

if __name__ == "__main__":
    try:
        # asyncio.run создает цикл, запускает корутину и корректно его закрывает
        asyncio.run(start_all())
    except KeyboardInterrupt:
        print("\n🛑 Остановлено пользователем (Ctrl+C)")
    except Exception as e:
        print(f"Критическая ошибка при запуске: {e}")