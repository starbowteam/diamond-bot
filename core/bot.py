# -*- coding: utf-8 -*-
import os
import asyncio
import time
from datetime import datetime, timezone, timedelta
from typing import List
import disnake
from disnake.ext import commands, tasks
from disnake import PartialEmoji, ButtonStyle

from core.salary import (
    SALARY_ROLES,
    SALARY_ROLE_ORDER,
    SALARY_ADVANCE_DAY,
    SALARY_PAYDAY,
)
from core.schedule import (
    MSK_OFFSET_HOURS,
    DEAL_RESET_HOUR, DEAL_RESET_MINUTE,
    GIFT_RESET_HOUR, GIFT_RESET_MINUTE,
    ACTIVITY_PAYOUT_HOUR, ACTIVITY_PAYOUT_MINUTE,
    UNUSED_REMINDER_HOUR, UNUSED_REMINDER_MINUTE,
    DAILY_BONUS_HOUR, DAILY_BONUS_MINUTE,
)
from core.utils import (
    CONFIG, FILES, logger, db, cur,
    load_json, save_json, now_ts,
    update_user_roles, sync_invites,
    has_admin_command_roles,
    log_discord,
    BASE_DIR, ADD_DIR, DATA_DIR, CATALOG_DIR, ACTIONS_DIR,
    get_dc_cache, save_dc_cache, sync_dc_to_json,
)

from modules.systems import refresh_daily_deal
from modules.dc import (
    add_dc, get_user_balance, load_shop_catalog,
    get_user_dc_data, save_user_dc_data,
    daily_bonus, check_unused_purchases, daily_activity_payout,
    CLAN_SHARE,
)
from modules.tg_bot import start_tg_bot

intents = disnake.Intents.default()
intents.members = True
intents.messages = True
intents.guilds = True
intents.message_content = True
intents.moderation = True
intents.invites = True
intents.reactions = True
intents.voice_states = True

bot = commands.Bot(command_prefix='/', intents=intents)

_REVIEW_COOLDOWN = {}
REVIEW_COOLDOWN_SECONDS = 120
REVIEW_MIN_LENGTH = 3

REVIEW_REWARDS = {
    "bronze":    20,
    "silver":    35,
    "gold":      55,
    "diamond":   75,
    "crystalis": 85,
    "pka":       100,
}
REVIEW_REWARD_DEFAULT = 15

def get_review_reward(count: int) -> int:
    if count >= 26: return REVIEW_REWARDS["pka"]
    if count >= 21: return REVIEW_REWARDS["crystalis"]
    if count >= 16: return REVIEW_REWARDS["diamond"]
    if count >= 11: return REVIEW_REWARDS["gold"]
    if count >= 6:  return REVIEW_REWARDS["silver"]
    if count >= 1:  return REVIEW_REWARDS["bronze"]
    return REVIEW_REWARD_DEFAULT

WELCOME_BONUS_DC = 50
MSK = timezone(timedelta(hours=MSK_OFFSET_HOURS))

IMG_STRIPE = "https://cdn.discordapp.com/attachments/1527006158282555412/1537851307757539390/image.png?ex=6abdd8e3&is=6abc8763&hm=103c4a69ce7a0e770b41ad99b7b1fcfab93163979bbe3f15b435645bcbb7e098&"
IMG_ORDER_PAID = "https://cdn.discordapp.com/attachments/1527006158282555412/1568108629658439761/image.png?ex=6aee9e77&is=6aed4cf7&hm=e0c0b2dceadc5edcac43fe753290a362b4834110b7435333245ace3532a15cce&"
IMG_UNUSED = "https://cdn.discordapp.com/attachments/1527006158282555412/1568106139848015882/image.png?ex=6aee9c25&is=6aed4aa5&hm=87e34b069b3a8d8d8fb1d1a27327d730514eac53e1d887930af63129a805875e&"
IMG_WELCOME = "https://cdn.discordapp.com/attachments/1527006158282555412/1568106061511262391/image.png?ex=6aee9c13&is=6aed4a93&hm=df11eacac56b15d45b13a10be7f2b6a6cd6f6e4e44ec856538a67c71fe3f8163&"

SALARY_STATE_FILE = os.path.join(DATA_DIR, "salary_state.json")

_LAST_PAYOUT_DATE = None
_LAST_REMINDER_DATE = None
_LAST_BONUS_DATE = None

ADVERTISER_PANEL_CHANNEL_ID = 1557405478890373210

def load_salary_state() -> dict:
    return load_json(SALARY_STATE_FILE, {"advance": "", "salary": ""})

def save_salary_state(state: dict):
    save_json(SALARY_STATE_FILE, state)

async def process_salary(mode: str):
    guild = bot.get_guild(int(CONFIG["GUILD_ID"]))
    if not guild:
        logger.warning(f"process_salary({mode}): guild not found")
        return

    total = 0
    awarded = 0
    errors = 0
    stats = {role_id: 0 for role_id in SALARY_ROLE_ORDER}

    for member in guild.members:
        if member.bot:
            continue
        top_role_id = None
        for role_id in SALARY_ROLE_ORDER:
            if member.get_role(role_id):
                top_role_id = role_id
                break
        if not top_role_id:
            continue
        amount = SALARY_ROLES[top_role_id][mode]
        if amount <= 0:
            continue
        role = guild.get_role(top_role_id)
        role_name = role.name if role else str(top_role_id)
        try:
            await add_dc(
                member.id, amount,
                f"{'Зарплата' if mode == 'salary' else 'Аванс'} · {role_name} (авто)",
                notify=True, log=False
            )
            stats[top_role_id] += 1
            awarded += 1
            total += amount

            try:
                from clan.achievements import check_and_unlock
                await check_and_unlock(member.id, "staff_salary", value=1, bot=bot)
            except Exception as e:
                logger.warning(f"staff_salary ach: {e}")

            await asyncio.sleep(0.4)
        except Exception as e:
            logger.error(f"Ошибка авто-начисления {mode} {member.id}: {e}")
            errors += 1

    try:
        sync_dc_to_json()
    except Exception:
        pass

    result_lines = []
    for role_id in SALARY_ROLE_ORDER:
        if stats[role_id] > 0:
            role = guild.get_role(role_id)
            role_name = role.name if role else str(role_id)
            result_lines.append(f"**{role_name}** – {stats[role_id]} чел.")
    result_text = "\n".join(result_lines) if result_lines else "Никто не получил."
    pay_type = (
        f"Зарплата ({SALARY_PAYDAY} число)"
        if mode == "salary"
        else f"Аванс ({SALARY_ADVANCE_DAY} число)"
    )

    logger.info(f"Авто-выдача {mode}: {awarded} чел., {total} DC, ошибок: {errors}")
    await log_discord(
        title=f"💰 Авто-выдача {'зарплаты' if mode == 'salary' else 'аванса'}",
        description=(
            f"> **Тип:** {pay_type}\n"
            f"> **Сотрудников:** {awarded}\n"
            f"> **Всего выдано:** {total} DC\n"
            f"> **Ошибок:** {errors}\n"
            f"> **Распределение:**\n{result_text}"
        ),
        color=0x00ff00
    )

async def try_pay_advance() -> bool:
    state = load_salary_state()
    now = datetime.now(MSK)
    month_key = now.strftime("%Y-%m")

    if state.get("advance") == month_key:
        return False

    if now.day < SALARY_ADVANCE_DAY or now.day >= SALARY_PAYDAY:
        return False

    logger.info(f"💰 Авто-выдача аванса (month={month_key}, day={now.day})")
    await process_salary("advance")

    state["advance"] = month_key
    save_salary_state(state)
    return True

async def try_pay_salary() -> bool:
    state = load_salary_state()
    now = datetime.now(MSK)

    if now.day >= SALARY_PAYDAY:
        month_key = now.strftime("%Y-%m")
    elif now.day <= 3:
        prev = now.replace(day=1) - timedelta(days=1)
        month_key = prev.strftime("%Y-%m")
    else:
        return False

    if state.get("salary") == month_key:
        return False

    logger.info(f"💰 Авто-выдача зарплаты (month={month_key}, day={now.day})")
    await process_salary("salary")

    state["salary"] = month_key
    save_salary_state(state)
    return True

_banner_gen = 0

# Опорный холст, в котором сняты координаты banner_tool.html.
# Любой исходный GIF (1280x720, 1920x1080 и т.д.) масштабируется от него.
BANNER_SOURCE_SIZE = (1280, 720)
BANNER_STATE_PATH = os.path.join(DATA_DIR, "banner_state.json")
_banner_lock = asyncio.Lock()
BANNER_TEXT_LAYOUT = {
    "x": 391.8,
    "y": 350.0,
    "size": 250,
    "angle": -16.1,          # как в HTML-инструменте: минус = против часовой
    "stroke_offset": (4.0, 4.0),
    "color": (255, 255, 255, 255),
    "stroke": (0, 0, 0, 153),  # rgba(0,0,0,0.6)
}

async def schedule_banner_update():
    global _banner_gen
    _banner_gen += 1
    gen = _banner_gen
    await asyncio.sleep(5)
    if gen != _banner_gen:
        return
    try:
        await update_review_counter(silent=True)
    except Exception as e:
        logger.exception(f"schedule_banner_update error: {e}")

async def update_review_counter(silent: bool = False):
    try:
        text_ch = bot.get_channel(CONFIG["REVIEW_COUNT_CHANNEL"])
        if not text_ch:
            text_ch = await bot.fetch_channel(CONFIG["REVIEW_COUNT_CHANNEL"])
        if not text_ch:
            logger.warning("update_review_counter: review channel not found")
            return
        count = 1459
        async for m in text_ch.history(limit=None):
            count += 1
        logger.info("Review count: %s", count)
        await update_server_banner(count, silent)
    except Exception as e:
        logger.exception("update_review_counter error: %s", e)
        if not silent:
            await log_discord(
                title="❌ Ошибка обновления счётчика отзывов",
                description=f"> **Ошибка:** `{str(e)}`",
                color=0xff0000
            )

def _render_banner_text(font_path: str, text: str, sx: float, sy: float):
    """Готовит повёрнутый текст счётчика для наложения на кадр.

    sx/sy — масштаб от опорного холста 1280x720 (banner_tool.html),
    поэтому позиция не зависит от исходного размера GIF.
    """
    from PIL import Image, ImageDraw, ImageFont

    layout = BANNER_TEXT_LAYOUT
    font_size = max(1, int(round(layout["size"] * sy)))
    font = ImageFont.truetype(font_path, font_size)
    pad = int(font_size * 0.8) + 2
    bbox = font.getbbox(text)
    tw = max(1, bbox[2] - bbox[0])
    th = max(1, bbox[3] - bbox[1])

    layer = Image.new("RGBA", (tw + pad * 2, th + pad * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cx, cy = layer.width / 2, layer.height / 2
    # Центрируем именно глифы (bbox), а не метрики шрифта — так центр
    # совпадает с координатой из banner_tool.html.
    ox = cx - (bbox[0] + bbox[2]) / 2
    oy = cy - (bbox[1] + bbox[3]) / 2
    dx, dy = layout["stroke_offset"]
    draw.text(
        (ox + dx * sx, oy + dy * sy),
        text, font=font, fill=layout["stroke"], anchor="la",
    )
    draw.text((ox, oy), text, font=font, fill=layout["color"], anchor="la")
    # PIL при положительном угле поворачивает против часовой — как HTML при минусе.
    rotated = layer.rotate(-layout["angle"], resample=Image.BICUBIC, expand=True)
    # Обрезаем прозрачные поля: центр картинки = центр текста = (x, y).
    bb = rotated.getbbox()
    return rotated.crop(bb) if bb else rotated


def _source_sha256(path: str) -> str:
    """Хеш исходного файла — чтобы заметить замену new_banner.gif."""
    import hashlib

    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _process_banner_gif(gif_path: str, font_path: str, review_count: int):
    from PIL import Image, ImageSequence
    import io

    with Image.open(gif_path) as src:
        src_w, src_h = src.size
        duration = int(src.info.get("duration", 100) or 100)
        loop = int(src.info.get("loop", 0) or 0)

    # Discord отдаёт серверный баннер в 960x540, поэтому начинаем ровно с
    # этого размера и с полной частотой кадров. Дальше жертвуем качеством
    # ради лимита в 10 МБ.
    ladder = [
        (960, 64, 1),
        (960, 128, 1),
        (960, 64, 2),
        (800, 64, 2),
        (640, 64, 2),
        (640, 32, 3),
        (480, 32, 3),
    ]

    ref_w, ref_h = BANNER_SOURCE_SIZE
    budget_mb = 9.0  # запас до лимита Discord в 10 МБ

    for out_w, colors, step in ladder:
        out_w = min(out_w, src_w)
        out_h = max(2, int(round(out_w * src_h / float(src_w))))
        sx = out_w / float(ref_w)
        sy = out_h / float(ref_h)

        overlay = _render_banner_text(font_path, str(review_count), sx, sy)
        ox = int(round(BANNER_TEXT_LAYOUT["x"] * sx - overlay.width / 2))
        oy = int(round(BANNER_TEXT_LAYOUT["y"] * sy - overlay.height / 2))

        frames = []
        # Кадры читаем по одному: 1920x1080x150 в RGBA — это больше гигабайта.
        with Image.open(gif_path) as img:
            for i, frame in enumerate(ImageSequence.Iterator(img)):
                if i % step != 0:
                    continue
                f = frame.convert("RGBA").resize((out_w, out_h), Image.LANCZOS)
                if ox >= 0 and oy >= 0:
                    f.alpha_composite(overlay, (ox, oy))
                else:
                    f.paste(overlay, (ox, oy), overlay)
                frames.append(f.convert("P", palette=Image.ADAPTIVE, colors=colors))

        if not frames:
            continue

        buf = io.BytesIO()
        frames[0].save(
            buf, format="GIF", save_all=True, append_images=frames[1:],
            loop=loop, duration=max(20, duration * step),
            optimize=True, disposal=1
        )
        gif_bytes = buf.getvalue()
        size_mb = len(gif_bytes) / (1024 * 1024)

        logger.info(
            f"GIF {out_w}x{out_h}, {colors} цв., шаг {step}: {size_mb:.2f} MB"
        )

        if size_mb <= budget_mb:
            return gif_bytes, {"w": out_w, "h": out_h, "colors": colors, "step": step}

    return None, None

def _render_static_banner(gif_path: str, font_path: str, review_count: int, out_w: int = 960) -> bytes:
    """Первый кадр + счётчик -> PNG. Запасной вариант, если GIF не проходит."""
    from PIL import Image
    import io

    with Image.open(gif_path) as src:
        src_w, src_h = src.size
        frame = src.convert("RGBA")

    out_h = max(2, int(round(out_w * src_h / float(src_w))))
    frame = frame.resize((out_w, out_h), Image.LANCZOS)

    sx = out_w / float(BANNER_SOURCE_SIZE[0])
    sy = out_h / float(BANNER_SOURCE_SIZE[1])
    overlay = _render_banner_text(font_path, str(review_count), sx, sy)
    ox = int(round(BANNER_TEXT_LAYOUT["x"] * sx - overlay.width / 2))
    oy = int(round(BANNER_TEXT_LAYOUT["y"] * sy - overlay.height / 2))
    frame.alpha_composite(overlay, (ox, oy))

    buf = io.BytesIO()
    frame.convert("RGB").save(buf, format="PNG", optimize=True)
    return buf.getvalue()


async def _apply_banner(guild, payload: bytes, kind: str) -> bool:
    size_mb = len(payload) / (1024 * 1024)
    try:
        updated = await guild.edit(banner=payload)
    except disnake.HTTPException as e:
        logger.error(
            f"❌ Discord отклонил {kind} ({size_mb:.2f} MB): "
            f"{getattr(e, 'text', e)}"
        )
        return False
    except Exception as e:
        logger.exception(f"_apply_banner ({kind}): {e}")
        return False

    applied = getattr(updated, "banner", None) is not None
    logger.info(
        f"Ответ Discord на {kind} ({size_mb:.2f} MB): "
        f"banner={'есть' if applied else 'НЕТ'}"
    )
    if not applied:
        return False

    # Discord обрабатывает ассет асинхронно. Если обработка не удалась,
    # баннер молча обнуляется — именно это выглядит как «баннер сбросился».
    await asyncio.sleep(6)
    try:
        fresh = await bot.fetch_guild(guild.id)
        applied = fresh.banner is not None
    except Exception as e:
        logger.warning(f"Проверка баннера после {kind}: {e}")
        return True
    if not applied:
        logger.warning(f"⚠️ Discord сбросил баннер после загрузки {kind} ({size_mb:.2f} MB)")
    return applied


async def _verify_banner_later(guild_id: int, digest: str, count: int, source: str):
    """Проверяет баннер через минуту после загрузки GIF.

    Discord обрабатывает анимированный ассет асинхронно и при неудаче молча
    обнуляет баннер. В этом случае переключаемся на статичный PNG и больше
    не пытаемся ставить GIF для этого файла.
    """
    await asyncio.sleep(60)
    try:
        fresh = await bot.fetch_guild(guild_id)
    except Exception as e:
        logger.warning(f"_verify_banner_later: не удалось проверить баннер: {e}")
        return

    if fresh.banner is not None:
        return

    state = load_json(BANNER_STATE_PATH, {})
    if state.get("digest") != digest:
        return  # баннер уже перезалили другим апдейтом

    logger.warning(
        "Баннер исчез после обработки GIF — запоминаю и ставлю статичный PNG"
    )
    state["gif_broken_source"] = source
    save_json(BANNER_STATE_PATH, state)
    await update_server_banner(count, silent=True, force=True)


async def update_server_banner(review_count: int, silent: bool = False, force: bool = False):
    async with _banner_lock:
        try:
            gif_path = os.path.join(ADD_DIR, "new_banner.gif")
            font_path = os.path.join(ADD_DIR, "Fredoka_One.ttf")

            if not os.path.exists(gif_path) or not os.path.exists(font_path):
                logger.warning("update_server_banner: new_banner.gif или шрифт не найдены")
                return

            cached = bot.get_guild(int(CONFIG["GUILD_ID"]))
            if not cached:
                return

            # Кэш гильдии может отставать, а нам важно знать, есть ли баннер
            # на самом деле: от этого зависит, нужно ли обновление.
            try:
                guild = await bot.fetch_guild(cached.id)
            except Exception as e:
                logger.warning(f"update_server_banner: не удалось получить гильдию: {e}")
                guild = cached

            features = set(guild.features or [])
            state = load_json(BANNER_STATE_PATH, {})
            currently_set = guild.banner is not None

            logger.info(
                f"Баннер: tier={guild.premium_tier}, "
                f"BANNER={'BANNER' in features}, "
                f"ANIMATED_BANNER={'ANIMATED_BANNER' in features}, "
                f"сейчас={'есть' if currently_set else 'НЕТ'}"
            )

            # Без 2 уровня буста серверной баннер не существует.
            if "BANNER" not in features:
                logger.warning(
                    "update_server_banner: баннер недоступен — серверу нужен 2 уровень буста"
                )
                return

            source = _source_sha256(gif_path)
            gif_broken = state.get("gif_broken_source") == source
            want_gif = ("ANIMATED_BANNER" in features) and not gif_broken
            expected_kind = "gif" if want_gif else "png"

            # Быстрая проверка до тяжёлой сборки GIF: если счётчик, файл и
            # формат те же, а баннер на месте — делать нечего.
            if (
                not force
                and currently_set
                and state.get("count") == int(review_count)
                and state.get("source") == source
                and state.get("kind") == expected_kind
            ):
                logger.info("Баннер без изменений — обновление не требуется")
                return

            payload = None
            used_config = None
            kind = "gif"

            if want_gif:
                payload, used_config = await asyncio.to_thread(
                    _process_banner_gif, gif_path, font_path, review_count
                )
            elif "ANIMATED_BANNER" in features:
                logger.info(
                    "Анимированный баннер сбрасывался на этом файле — "
                    "ставлю статичный кадр"
                )
            else:
                logger.info(
                    "Анимированный баннер недоступен (нужен 3 уровень буста) — "
                    "ставлю статичный кадр"
                )

            if not payload:
                if want_gif:
                    logger.info("GIF не собрался под лимит — ставлю статичный кадр")
                payload = await asyncio.to_thread(
                    _render_static_banner, gif_path, font_path, review_count
                )
                used_config = {"w": 960, "h": 540, "colors": 0, "step": 1}
                kind = "png"

            import hashlib

            digest = hashlib.sha256(payload).hexdigest()

            if (
                not force
                and currently_set
                and state.get("digest") == digest
                and state.get("kind") == kind
            ):
                logger.info("Баннер без изменений — обновление не требуется")
                return

            if not currently_set:
                logger.warning("Баннер сервера сейчас пуст — восстанавливаю")

            applied = await _apply_banner(guild, payload, kind)

            if not applied and kind == "gif":
                logger.warning("GIF не удержался — перехожу на статичный PNG")
                payload = await asyncio.to_thread(
                    _render_static_banner, gif_path, font_path, review_count
                )
                used_config = {"w": 960, "h": 540, "colors": 0, "step": 1}
                kind = "png"
                digest = hashlib.sha256(payload).hexdigest()
                applied = await _apply_banner(guild, payload, kind)

            if not applied:
                logger.error(
                    "update_server_banner: Discord не сохранил ни GIF, ни PNG. "
                    f"tier={guild.premium_tier}, features={sorted(features)}"
                )
                return

            new_state = {
                "digest": digest,
                "kind": kind,
                "count": int(review_count),
                "w": used_config["w"],
                "h": used_config["h"],
                "colors": used_config["colors"],
                "step": used_config["step"],
                "source": source,
                "updated_at": int(time.time()),
            }
            if (want_gif and kind != "gif") or gif_broken:
                # Запоминаем, что на этом файле GIF не выжил. Пока файл не
                # заменят, не трогаем баннер анимацией (иначе он будет
                # пропадать после каждой загрузки).
                new_state["gif_broken_source"] = source

            save_json(BANNER_STATE_PATH, new_state)
            size_mb = len(payload) / (1024 * 1024)
            logger.info(
                f"✅ Баннер обновлён ({kind}, "
                f"{used_config['w']}x{used_config['h']}, {size_mb:.2f} MB)"
            )

            if kind == "gif":
                # Discord может выбросить ассет уже после ответа API.
                asyncio.create_task(
                    _verify_banner_later(guild.id, digest, int(review_count), source)
                )

            if not silent:
                await log_discord(
                    title="🖼️ Баннер обновлён",
                    description=(
                        f"> **Файл:** `{os.path.basename(gif_path)}`\n"
                        f"> **Количество отзывов:** `{review_count}`\n"
                        f"> **Формат:** {kind.upper()}, "
                        f"{used_config['w']}x{used_config['h']} ({size_mb:.2f} MB)"
                    ),
                    color=0x00aaff
                )

        except disnake.HTTPException as e:
            logger.error(f"❌ Discord отклонил баннер: {e.text if hasattr(e, 'text') else e}")
        except Exception as e:
            logger.exception(f"update_server_banner: ошибка: {e}")


@tasks.loop(minutes=10)
async def banner_watchdog_task():
    # Страховка: если Discord или ручное действие очистили баннер — возвращаем
    # его, не дожидаясь нового отзыва.
    await bot.wait_until_ready()
    try:
        guild = bot.get_guild(int(CONFIG["GUILD_ID"]))
        if not guild:
            return
        fresh = await bot.fetch_guild(guild.id)
        if fresh.banner is not None:
            return
        logger.warning("Баннер сервера пуст — восстанавливаю")
        state = load_json(BANNER_STATE_PATH, {})
        # Пустой баннер сразу после GIF-загрузки = Discord не принял анимацию.
        # Больше не пытаемся: ставим статичный кадр, пока файл не заменят.
        if state.get("kind") == "gif" and state.get("source"):
            state["gif_broken_source"] = state["source"]
            save_json(BANNER_STATE_PATH, state)
            logger.warning("Последняя загрузка была GIF — переключаюсь на PNG")
        count = state.get("count")
        if count:
            await update_server_banner(int(count), silent=True, force=True)
        else:
            await update_review_counter(silent=True)
    except Exception as e:
        logger.warning(f"banner_watchdog_task: {e}")


@tasks.loop(hours=24)
async def review_counter_task():
    await bot.wait_until_ready()
    await update_review_counter(silent=False)

_LAST_GIFT_RESET_DATE = None

@tasks.loop(minutes=1)
async def daily_gift_reset_task():
    # Ежедневный подарок сбрасывается в 00:00 МСК.
    # Отдельную рассылку не шлём: упоминание подарка уже есть в ЛС об акции дня.
    global _LAST_GIFT_RESET_DATE
    await bot.wait_until_ready()
    try:
        now_msk = datetime.now(MSK)
        if now_msk.hour != GIFT_RESET_HOUR or now_msk.minute != GIFT_RESET_MINUTE:
            return
        today = now_msk.date()
        if _LAST_GIFT_RESET_DATE == today:
            return
        _LAST_GIFT_RESET_DATE = today

        from core.utils import db, cur

        cur.execute(
            "DELETE FROM user_items WHERE item_key='daily_gift' AND expires_at<=?",
            (int(time.time()),),
        )
        cur.execute("DELETE FROM user_items WHERE item_key='daily_gift_reminder'")
        db.commit()
        logger.info("daily_gift_reset 00:00 MSK: cooldowns cleared")
    except Exception as e:
        logger.exception(f"daily_gift_reset_task: {e}")


@tasks.loop(minutes=1)
async def daily_bonus_task():
    global _LAST_BONUS_DATE
    await bot.wait_until_ready()
    try:
        now_msk = datetime.now(MSK)
        if now_msk.hour != DAILY_BONUS_HOUR or now_msk.minute != DAILY_BONUS_MINUTE:
            return
        today = now_msk.date()
        if _LAST_BONUS_DATE == today:
            return
        _LAST_BONUS_DATE = today
        logger.info("Запуск ежедневного клубного бонуса (23:59 МСК)")
        await daily_bonus()
    except Exception as e:
        logger.exception(f"daily_bonus_task: {e}")

@tasks.loop(hours=6)
async def daily_gift_reminder_task():
    await bot.wait_until_ready()
    try:
        from core.utils import CONFIG, get_item, give_item, GUILD_ID
        from modules.dc import get_daily_gift_status
        from notifications import emit as notify_emit
        guild = bot.get_guild(int(CONFIG.get("GUILD_ID") or GUILD_ID))
        if not guild:
            return
        club_role = guild.get_role(CONFIG["ROLE_IDS"].get("club"))
        members = [m for m in (club_role.members if club_role else guild.members) if not m.bot]
        sent = 0
        for m in members:
            try:
                status = get_daily_gift_status(m.id)
                if not status.get("ready"):
                    continue
                # anti-spam: once per 20 hours
                if get_item(m.id, "daily_gift_reminder") is not None:
                    continue
                give_item(m.id, "daily_gift_reminder", hours=20)
                ok = notify_emit(
                    "daily_gift_available",
                    m.id,
                    {
                        "gift_name": "Ежедневный подарок",
                        "available_until": "до 00:00 МСК",
                        "claimable": True,
                        "gift_id": "daily",
                    },
                    event_id=f"daily_gift_available:{m.id}:{datetime.now(MSK).strftime('%Y-%m-%d')}:reminder",
                )
                if ok:
                    sent += 1
                await asyncio.sleep(0.1)
            except Exception:
                pass
        if sent:
            logger.info(f"daily_gift_reminder queued={sent}")
    except Exception as e:
        logger.exception(f"daily_gift_reminder_task: {e}")


_LAST_DEAL_DATE = None

@tasks.loop(minutes=1)
async def daily_deal_task():
    global _LAST_DEAL_DATE
    await bot.wait_until_ready()
    try:
        now_msk = datetime.now(MSK)
        # Строго 00:00 МСК — никаких анонсов при запуске/рестарте.
        if now_msk.hour != DEAL_RESET_HOUR or now_msk.minute != DEAL_RESET_MINUTE:
            return
        today = now_msk.date()
        if _LAST_DEAL_DATE == today:
            return
        _LAST_DEAL_DATE = today

        deal = refresh_daily_deal()
        if deal:
            logger.info(f"Товар дня: {deal['item_data']['name']}")
            try:
                from bonus.core import announce_deal_change
                await announce_deal_change(bot, deal)
            except Exception as e:
                logger.warning(f"deal announce: {e}")
        else:
            logger.info("Товар дня: акция не настроена")
    except Exception as e:
        logger.exception(f"daily_deal_task error: {e}")

@tasks.loop(minutes=1)
async def salary_advance_task():
    await bot.wait_until_ready()
    try:
        await try_pay_advance()
    except Exception as e:
        logger.exception(f"salary_advance_task: {e}")

@tasks.loop(minutes=1)
async def salary_main_task():
    await bot.wait_until_ready()
    try:
        await try_pay_salary()
    except Exception as e:
        logger.exception(f"salary_main_task: {e}")

@tasks.loop(minutes=5)
async def giveaway_ending_soon_task():
    await bot.wait_until_ready()
    try:
        from core.utils import cur
        from notifications import emit as notify_emit
        import json as _json
        now = int(time.time())
        soon = now + 3600
        rows = cur.execute(
            "SELECT giveaway_id, prize, end_time, participants FROM giveaways WHERE status='active' AND end_time > ? AND end_time <= ?",
            (now, soon),
        ).fetchall()
        for row in rows:
            try:
                gid = row["giveaway_id"]
                prize = row["prize"] or "Приз"
                ends_at = datetime.fromtimestamp(row["end_time"], MSK).strftime("%d.%m.%Y %H:%M МСК")
                left_min = max(1, int((row["end_time"] - now) // 60))
                left = f"{left_min} мин."
                participants = []
                try:
                    participants = _json.loads(row["participants"] or "[]")
                except Exception:
                    participants = []
                for uid in participants:
                    try:
                        uid = int(uid)
                    except Exception:
                        continue
                    notify_emit(
                        "giveaway_ending_soon",
                        uid,
                        {
                            "giveaway_name": f"#{gid}",
                            "prize": prize,
                            "left": left,
                            "ends_at": ends_at,
                            "dedupe_key": f"giveaway_ending_soon:{gid}:{uid}",
                        },
                        event_id=f"giveaway_ending_soon:{gid}:{uid}",
                    )
            except Exception as e:
                logger.warning(f"giveaway_ending_soon row err: {e}")
    except Exception as e:
        logger.exception(f"giveaway_ending_soon_task: {e}")


@tasks.loop(minutes=1)
async def unused_purchase_reminder_task():
    global _LAST_REMINDER_DATE
    await bot.wait_until_ready()
    try:
        now_msk = datetime.now(MSK)
        if now_msk.hour != UNUSED_REMINDER_HOUR or now_msk.minute != UNUSED_REMINDER_MINUTE:
            return
        today = now_msk.date()
        if _LAST_REMINDER_DATE == today:
            return
        _LAST_REMINDER_DATE = today
        await check_unused_purchases(bot)
    except Exception as e:
        logger.exception(f"unused_purchase_reminder_task: {e}")

@tasks.loop(minutes=1)
async def daily_activity_payout_task():
    global _LAST_PAYOUT_DATE
    await bot.wait_until_ready()
    try:
        now_msk = datetime.now(MSK)
        if now_msk.hour != ACTIVITY_PAYOUT_HOUR or now_msk.minute != ACTIVITY_PAYOUT_MINUTE:
            return
        today = now_msk.date()
        if _LAST_PAYOUT_DATE == today:
            return
        _LAST_PAYOUT_DATE = today
        logger.info("Запуск выплаты за активность (00:00 МСК)")
        await daily_activity_payout()
    except Exception as e:
        logger.exception(f"daily_activity_payout_task: {e}")

# 👇 ИСПРАВЛЕННЫЙ ТАСК (ДОБАВЛЕН bot)
@tasks.loop(seconds=2)
async def process_ticket_updates_task(bot):
    await bot.wait_until_ready()
    try:
        rows = cur.execute("SELECT id, channel_id, discount_text FROM pending_ticket_updates").fetchall()
        if not rows:
            return
        for r in rows:
            channel = bot.get_channel(r["channel_id"])
            if channel:
                async for msg in channel.history(limit=50):
                    if msg.author == bot.user and msg.embeds and len(msg.embeds) >= 2:
                        embed_dict = msg.embeds[1].to_dict()
                        updated = False
                        for field in embed_dict.get("fields", []):
                            if "скидка" in field.get("name", "").lower():
                                field["value"] = f"```{r['discount_text']}```"
                                updated = True
                                break
                        if updated:
                            embeds = list(msg.embeds)
                            embeds[1] = disnake.Embed.from_dict(embed_dict)
                            try:
                                await msg.edit(embeds=embeds)
                                logger.info(f"✅ Основной бот обновил скидку в эмбеде: {channel.id} -> {r['discount_text']}")
                            except Exception as e:
                                logger.warning(f"Не удалось обновить эмбед: {e}")
                            break
            cur.execute("DELETE FROM pending_ticket_updates WHERE id=?", (r["id"],))
        db.commit()
    except Exception as e:
        logger.error(f"process_ticket_updates_task: {e}")

# 👇 НОВЫЙ ТАСК ДЛЯ СПАСЕНИЯ БРОШЕННЫХ КОРЗИН
@tasks.loop(minutes=10)
async def abandoned_carts_task(bot):
    await bot.wait_until_ready()
    try:
        now = int(time.time())
        # Ищем сессии, где счет был отправлен более 2 часов назад и клиент не оплатил
        rows = cur.execute(
            "SELECT channel_id, user_id FROM ai_manager_sessions "
            "WHERE invoice_sent=1 AND escalated=0 AND (last_client_msg_ts < ?)",
            (now - 7200,)
        ).fetchall()
        
        for r in rows:
            channel = bot.get_channel(r["channel_id"])
            if channel:
                try:
                    from notifications import emit as notify_emit
                    notify_emit(
                        "cart_abandoned",
                        int(r["user_id"]),
                        {
                            "item_name": "Заказ в магазине",
                            "amount": "—",
                            "dedupe_key": f"cart:{r['channel_id']}",
                        },
                        event_id=f"cart_abandoned:channel:{r['channel_id']}:user:{r['user_id']}",
                    )
                    logger.info(f"Поставлено напоминание о брошенной корзине {r['user_id']}")
                except Exception as e:
                    logger.warning(f"abandoned_cart notify {r['user_id']}: {e}")
                
                # Ставим escalated=1, чтобы не спамить
                cur.execute("UPDATE ai_manager_sessions SET escalated=1 WHERE channel_id=?", (r["channel_id"],))
                db.commit()
    except Exception as e:
        logger.exception(f"abandoned_carts_task: {e}")


@bot.event
async def on_ready():
    logger.info(f"{bot.user} is ready")
    # Очистка каналов с панелями при перезапуске (новый токен/перезалив)
    try:
        import asyncio, os as _os2
        panel_cleanup = (_os2.getenv('PANEL_CLEANUP_ON_START', '1').strip().lower() in ('1', 'true', 'yes', 'on'))
        if panel_cleanup:
            ids = []
            for key in [
                'PANEL_CHANNEL_ID', 'CLAN_POOL_CHANNEL_ID', 'CLAN_SEASON_CHANNEL_ID', 'CLAN_GAMES_CHANNEL_ID',
                'ACTIONS_CHANNEL_ID', 'TICKET_PANEL_CHANNEL_ID',
            ]:
                try:
                    v = int(CONFIG.get(key) or 0)
                except Exception:
                    v = 0
                if v:
                    ids.append(v)
            # известные каналы панелей (hardcoded в проекте)
            for v in (1551276116679860314, 1462136361711829053):
                if v not in ids:
                    ids.append(v)
            seen = set()
            ids = [x for x in ids if not (x in seen or seen.add(x))]
            for cid in ids:
                try:
                    ch = bot.get_channel(cid) or await bot.fetch_channel(cid)
                    if not ch:
                        continue
                    deleted = 0
                    try:
                        deleted_msgs = await ch.purge(limit=None, check=lambda m: True)
                        deleted = len(deleted_msgs) if deleted_msgs else 0
                    except Exception:
                        # fallback: удаляем по одному (в т.ч. старые сообщения)
                        async for msg in ch.history(limit=None):
                            try:
                                await msg.delete()
                                deleted += 1
                                await asyncio.sleep(0.25)
                            except Exception:
                                pass
                    logger.info(f'panel cleanup: channel={cid} deleted={deleted}')
                except Exception as e:
                    logger.warning(f'panel cleanup failed channel={cid}: {e}')
    except Exception as e:
        logger.warning(f'panel cleanup startup: {e}')
    # Очистка ЛС основного бота по флагу из сервисного меню
    try:
        import json, asyncio, os as _os
        from core.utils import DATA_DIR, CONFIG, db, cur
        _flag = _os.path.join(DATA_DIR, "main_dm_cleanup.flag")
        if _os.path.exists(_flag):
            async def _cleanup_main_dms():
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
                    if _os.path.exists(_flag):
                        _os.remove(_flag)
                except Exception:
                    pass
                logger.info(f"main DM cleanup (startup) done: users={users_done} deleted={deleted}")
            asyncio.create_task(_cleanup_main_dms())
    except Exception as e:
        logger.warning(f"main DM cleanup startup: {e}")
    try:
        await bot.change_presence(activity=disnake.Game(name="Слежу за магазином и экономикой"))

        try:
            from modules.systems import setup_giveaways
            setup_giveaways(bot)
            logger.info("🎁 Модуль розыгрышей подключён")
        except Exception as e:
            logger.exception(f"giveaways init err: {e}")

        from modules.commands_tickets import (
            TicketPanelView, TicketPaidView, TicketView, CoinsTicketButtons,
            CatalogTypeView, CatalogView,
            QuestionTicketView,
            sync_ticket_slowmode,
        )
        from modules.tickets import ReceiptView
        from modules.commands_profile import (
            send_profile_panel, ProfilePanelView, ProfileCardView,
        )
        from modules.commands_staff import (
            send_tarology_panel, send_ticket_panel,
            send_staff_panels,
            TarologyView,
            DCView, AdminView,
        )
        from bonus.views import DealDMView

        bot.add_view(TicketPanelView())
        bot.add_view(TicketPaidView())
        bot.add_view(TicketView())
        bot.add_view(CoinsTicketButtons())
        bot.add_view(CatalogTypeView())
        bot.add_view(CatalogView())
        bot.add_view(ReceiptView())
        bot.add_view(TarologyView())
        bot.add_view(ProfilePanelView())
        bot.add_view(ProfileCardView())
        bot.add_view(QuestionTicketView())
        bot.add_view(DCView())
        bot.add_view(AdminView())
        bot.add_view(DealDMView())
        try:
            from modules.hr_bot import WorkPanelView as HRWorkPanelView, DecisionView as HRDecisionView, post_work_panel as send_hr_work_panel
            bot.add_view(HRWorkPanelView())
            bot.add_view(HRDecisionView())
            bot.loop.create_task(send_hr_work_panel(bot))
        except Exception as e:
            logger.warning(f"HR panel init: {e}")

        bot.loop.create_task(send_tarology_panel())
        bot.loop.create_task(send_ticket_panel())
        bot.loop.create_task(send_profile_panel())
        bot.loop.create_task(send_staff_panels())

        global _auto_role_repair_done
        if not globals().get("_auto_role_repair_done"):
            globals()["_auto_role_repair_done"] = True
            async def _run_auto_role_repair():
                try:
                    from modules.shop.handlers import repair_auto_roles_from_inventory
                    stats = await repair_auto_roles_from_inventory(bot)
                    logger.info("Auto-role repair startup: %s", stats)
                except Exception as e:
                    logger.warning("Auto-role repair startup error: %s", e)
            bot.loop.create_task(_run_auto_role_repair())

        guild = bot.get_guild(int(CONFIG["GUILD_ID"]))
        counts = {}
        if guild:
            bot.loop.create_task(sync_ticket_slowmode(guild))
            for member in guild.members:
                if member.bot:
                    continue
                get_user_dc_data(member.id)
            sync_dc_to_json()
            logger.info("DC data initialized and synced to SQLite")

            counts = load_json(FILES["review_counts"], {})
            if counts:
                for uid_str, count in counts.items():
                    uid = int(uid_str)
                    member = guild.get_member(uid)
                    if member:
                        await update_user_roles(member, count, keep_pka=True)
                logger.info(f"Роли обновлены для {len(counts)} пользователей")

        bot.loop.create_task(update_review_counter(silent=False))

        try:
            paid_advance = await try_pay_advance()
            if paid_advance:
                logger.info("Catch-up: аванс выдан")
        except Exception as e:
            logger.exception(f"catch-up advance err: {e}")

        try:
            paid_salary = await try_pay_salary()
            if paid_salary:
                logger.info("Catch-up: зарплата выдана")
        except Exception as e:
            logger.exception(f"catch-up salary err: {e}")

        try:
            from clan import init_clan_league
            from clan.panels import (
                send_clan_pool_panel, send_clan_season_panel,
                send_clan_games_panel, send_clan_admin_panel
            )
            init_clan_league(bot)
            bot.loop.create_task(send_clan_pool_panel(bot))
            bot.loop.create_task(send_clan_season_panel(bot))
            # bot.loop.create_task(send_clan_games_panel(bot))  # disabled: arcade moved to season panel
            logger.info("Клан-лига инициализирована (с кейсами)")

            try:
                from clan.core import (
                    distribute_all_club_members, prune_ineligible_clan_members
                )
                guild_for_clan = bot.get_guild(int(CONFIG["GUILD_ID"]))
                if guild_for_clan:
                    pruned = await prune_ineligible_clan_members(guild_for_clan)
                    logger.info(
                        f"Чистка кланов: removed={pruned['removed']}, "
                        f"seeded={pruned['seeded']}, checked={pruned['checked']}"
                    )
                    result = distribute_all_club_members(guild_for_clan)
                    logger.info(f"Распределение кланов: assigned={result['assigned']}, skipped={result['skipped']}")
            except Exception as e:
                logger.exception(f"auto-distribute clan err: {e}")

            try:
                from clan.achievements import unlock_achievement, CREATOR_USER_ID
                await unlock_achievement(CREATOR_USER_ID, "creator", bot=bot, notify=False)
                logger.info("👑 Достижение Создателя проверено")
            except Exception as e:
                logger.warning(f"creator ach: {e}")

        except Exception as e:
            logger.exception(f"clan league init err: {e}")

        try:
            from bonus import init_bonus
            from core.referrals import init_referral_tables, start_referral_tasks

            init_bonus(bot)
            init_referral_tables()
            start_referral_tasks(bot)
            logger.info("🎁 Бонусы: акция дня + рефералы в «Рабочем»")
        except Exception as e:
            logger.exception(f"init bonus/referrals: {e}")

        try:
            from modules.dc import align_daily_gift_timers
            _aligned = align_daily_gift_timers()
            if _aligned:
                logger.info(f"daily_gift timers aligned to 00:00 MSK: {_aligned}")
        except Exception as e:
            logger.warning(f"align daily gift timers: {e}")

        try:
            # Тихо приводим акцию к текущим суткам (без ЛС-рассылки):
            # восстановление после рестарта, когда 00:00 МСК было пропущено.
            _deal = refresh_daily_deal()
            if _deal:
                logger.info(f"Акция дня на текущие сутки: {_deal['item_data']['name']}")
        except Exception as e:
            logger.warning(f"refresh deal on ready: {e}")

        if not review_counter_task.is_running():
            review_counter_task.start()
        if not daily_bonus_task.is_running():
            daily_bonus_task.start()
        if not daily_deal_task.is_running():
            daily_deal_task.start()
        if not daily_gift_reset_task.is_running():
            daily_gift_reset_task.start()
        if not salary_advance_task.is_running():
            salary_advance_task.start()
        if not salary_main_task.is_running():
            salary_main_task.start()
        if not unused_purchase_reminder_task.is_running():
            unused_purchase_reminder_task.start()
        if not giveaway_ending_soon_task.is_running():
            giveaway_ending_soon_task.start()
        if not daily_activity_payout_task.is_running():
            daily_activity_payout_task.start()
        if not banner_watchdog_task.is_running():
            banner_watchdog_task.start()
            
        if not process_ticket_updates_task.is_running():
            process_ticket_updates_task.start(bot)
            
        if not abandoned_carts_task.is_running():
            abandoned_carts_task.start(bot)

        start_tg_bot()

        logger.info("%s is ready", bot.user)
        await log_discord(
            title="✅ Бот запустился",
            description=f"> **{bot.user}** готов и онлайн.\n> Роли обновлены для {len(counts) if counts else 0} пользователей.",
            color=0x00ff00
        )
    except Exception as e:
        logger.exception("on_ready error: %s", e)
        await log_discord(title="❌ Ошибка при запуске",
                          description=f"> **Ошибка:** `{str(e)}`", color=0xff0000)

@bot.event
async def on_member_join(member: disnake.Member):
    await log_discord(
        title="👤 Участник зашёл",
        description=f"> **{member.mention}** (`{member}`) присоединился.\n> ID: `{member.id}`",
        color=0x00ff00
    )

    role = member.guild.get_role(1127428607606796290)
    if role:
        try:
            await member.add_roles(role)
        except Exception as e:
            logger.error(f"Не удалось выдать роль: {e}")

    try:
        from clan.achievements import unlock_achievement
        await unlock_achievement(member.id, "newbie", bot=bot)
    except Exception as e:
        logger.warning(f"newbie ach: {e}")

    try:
        data = get_dc_cache(member.id)
        already_received = any(
            "Приветственный бонус" in (h.get("reason", "") or "")
            for h in data.get("history", [])
        )
        if not already_received:
            await add_dc(member.id, WELCOME_BONUS_DC,
                         "Приветственный бонус за регистрацию",
                         notify=False, log=False)
            try:
                embed1 = disnake.Embed(color=6776679)
                embed1.set_image(url=IMG_WELCOME)
                embed2 = disnake.Embed(
                    title="Добро пожаловать в Diamond Shop!",
                    description=(
                        f"> Привет, **{member.display_name}**! Рады видеть тебя на сервере.\n\n"
                        f"На старт мы начислили тебе **{WELCOME_BONUS_DC} DC** — приветственный бонус, "
                        f"чтобы ты сразу мог познакомиться с системой.\n\n"
                        f"**💎 Diamond Coin (DC)** — внутренняя валюта Diamond Shop. "
                        f"Зарабатывай её активностью и обменивай на приятные бонусы.\n\n"
                        f"**Как получить DC:**\n"
                        f"> • **Общение** — 1 DC за каждые 10 сообщений\n"
                        f"> • **Голосовой чат** — 3 DC за час\n"
                        f"> • **Отзывы** — от 20 до 100 DC (зависит от роли покупателя)\n"
                        f"> • **Ежедневный бонус** — +10 DC с ролью «Клуб» при активности за день\n"
                        f"> • **Ежедневный подарок** — 40–100 DC раз в 24 часа в панели профиля\n"
                        f"> • **Казино и активности** — рулетка, блэкджек, монетка, испытания и достижения\n\n"
                        f"**🛒 Где потратить DC:**\n"
                        f"> Загляни в <#1462136361711829053>, открой **Каталог** и выбери валюту **Diamond Coin**.\n\n"
                        f"**🎁 Не забудь забрать подарок:**\n"
                        f"> Открой профиль в <#1540018373503483934> и нажми **«Ежедневный подарок»** "
                        f"— награду можно забирать каждые 24 часа.\n\n"
                        f"> Удачной игры и приятных покупок в Diamond Shop!"
                    ),
                    color=6776679
                )
                embed2.set_image(url=IMG_STRIPE)
                await member.send(embeds=[embed1, embed2])
            except Exception as e:
                logger.warning(f"Не удалось отправить приветственное ЛС {member.id}: {e}")

            await log_discord(
                title="🎁 Приветственный бонус",
                description=f"> **Пользователь:** {member.mention}\n> **Начислено:** `+{WELCOME_BONUS_DC} DC`",
                color=0xffaa00
            )
    except Exception as e:
        logger.exception(f"welcome bonus err: {e}")

    guild = member.guild
    snapshot_before = {
        row["invite_code"]: row
        for row in db.execute(
            "SELECT * FROM invites_snapshot WHERE guild_id=?", (guild.id,)
        ).fetchall()
    }
    try:
        invites_now = await guild.invites()
    except Exception:
        return
    used_invite = None
    for inv in invites_now:
        old = snapshot_before.get(inv.code)
        if old and inv.uses > old["uses"]:
            used_invite = inv
            break
    for inv in invites_now:
        db.execute(
            "REPLACE INTO invites_snapshot (invite_code, guild_id, uses, inviter_id) "
            "VALUES (?, ?, ?, ?)",
            (inv.code, guild.id, inv.uses, inv.inviter.id if inv.inviter else None)
        )
    if not used_invite or not used_invite.inviter:
        db.commit()
        return
    inviter_id = used_invite.inviter.id
    is_bot = 1 if member.bot else 0
    joined_at = now_ts()

    ref_user_id = None
    try:
        from core.referrals import get_user_by_ref_code
        ref_user_id = get_user_by_ref_code(used_invite.code)
    except Exception as e:
        logger.warning(f"get_user_by_ref_code on join: {e}")

    db.execute(
        "INSERT INTO invites "
        "(guild_id, inviter_id, member_id, joined_at, is_bot, invite_code, ref_user_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (guild.id, inviter_id, member.id, joined_at, is_bot,
         used_invite.code, ref_user_id)
    )
    db.commit()

    await log_discord(
        title="📨 Использован инвайт",
        description=(
            f"> **Пользователь:** {member.mention}\n"
            f"> **Пригласил:** <@{inviter_id}>\n"
            f"> **Код:** `{used_invite.code}`"
            + (f"\n> **Реферал:** <@{ref_user_id}>" if ref_user_id else "")
        ),
        color=0x00aaff
    )

@bot.event
async def on_member_remove(member: disnake.Member):
    guild = member.guild
    await log_discord(
        title="🚪 Участник вышел",
        description=f"> **{member.mention}** (`{member}`) покинул сервер.\n> ID: `{member.id}`",
        color=0xff0000
    )
    db.execute(
        "UPDATE invites SET left_at=? WHERE guild_id=? AND member_id=? AND left_at IS NULL",
        (now_ts(), guild.id, member.id)
    )
    row = db.execute(
        "SELECT joined_at FROM invites WHERE guild_id=? AND member_id=? "
        "ORDER BY joined_at DESC LIMIT 1",
        (guild.id, member.id)
    ).fetchone()
    if row and (now_ts() - row["joined_at"]) < 600:
        db.execute(
            "UPDATE invites SET is_fake=1 WHERE guild_id=? AND member_id=? AND is_fake=0",
            (guild.id, member.id)
        )
        await log_discord(
            title="⚠️ Фейковый вход",
            description=f"> **Пользователь:** {member.mention}\n> Ушёл менее чем через **10 минут** после входа.",
            color=0xff6600
        )
    db.commit()

@bot.event
async def on_member_update(before: disnake.Member, after: disnake.Member):
    if before.display_name != after.display_name:
        await log_discord(
            title="✏️ Изменён никнейм",
            description=f"> **Пользователь:** {before.mention}\n> **Было:** `{before.display_name}`\n> **Стало:** `{after.display_name}`",
            color=0xffff00
        )

    if before.roles != after.roles:
        added = [r for r in after.roles if r not in before.roles]
        removed = [r for r in before.roles if r not in after.roles]

        if added:
            await log_discord(
                title="➕ Выдана роль",
                description=f"> **Пользователь:** {after.mention}\n> **Роль:** {', '.join(r.mention for r in added)}",
                color=0x00ff00
            )
            try:
                from clan.core import CLUB_ROLE_ID, assign_user_to_clan, get_user_clan
                added_ids = {r.id for r in added}
                if CLUB_ROLE_ID in added_ids and not get_user_clan(after.id):
                    assign_user_to_clan(after.id, after.guild)
            except Exception as e:
                logger.warning(f"clan auto-assign on role: {e}")

            try:
                from clan.achievements import check_and_unlock, ensure_buyer_milestone_rewards
                role_ids = CONFIG["ROLE_IDS"]
                role_map = {
                    role_ids["bronze"]: "bronze",
                    role_ids["silver"]: "silver",
                    role_ids["gold"]: "gold",
                    role_ids["diamond"]: "diamond",
                    role_ids["crystalis"]: "crystalis",
                    role_ids["pka"]: "pka",
                }
                for r in added:
                    if r.id in role_map:
                        await check_and_unlock(after.id, "role", role_key=role_map[r.id], bot=bot)
                # self-heal: если ачивка роли уже была, но бонусы порога не выданы — выдадим (без дублей)
                await ensure_buyer_milestone_rewards(after.id, bot=bot, notify_dm=True)
            except Exception as e:
                logger.warning(f"role ach: {e}")

        if removed:
            await log_discord(
                title="➖ Снята роль",
                description=f"> **Пользователь:** {after.mention}\n> **Роль:** {', '.join(r.mention for r in removed)}",
                color=0xff0000
            )

    if before.display_avatar.url != after.display_avatar.url:
        await log_discord(
            title="🖼️ Изменён аватар",
            description=f"> **Пользователь:** {after.mention}\n> [Новый аватар]({after.display_avatar.url})",
            color=0xffff00
        )

@bot.event
async def on_raw_message_delete(payload: disnake.RawMessageDeleteEvent):
    if payload.channel_id == CONFIG["REVIEW_COUNT_CHANNEL"]:
        asyncio.create_task(schedule_banner_update())

@bot.event
async def on_message_delete(message: disnake.Message):
    if message.author.bot:
        return
    if message.channel.id == CONFIG["REVIEW_COUNT_CHANNEL"]:
        return
    content = message.content or "[Нет текста]"
    if len(content) > 1024:
        content = content[:1021] + "..."
    await log_discord(
        title="🗑️ Удалено сообщение",
        description=f"> **Автор:** {message.author.mention}\n> **Канал:** {message.channel.mention}\n> **Содержание:**\n```\n{content}\n```",
        color=0xff6600
    )

@bot.event
async def on_bulk_message_delete(messages: List[disnake.Message]):
    if not messages:
        return
    channel = messages[0].channel
    if channel.id == CONFIG["REVIEW_COUNT_CHANNEL"]:
        asyncio.create_task(schedule_banner_update())
        return
    await log_discord(
        title="🗑️ Массовое удаление",
        description=f"> **Канал:** {channel.mention}\n> **Количество:** `{len(messages)}`",
        color=0xff6600
    )

@bot.event
async def on_message_edit(before: disnake.Message, after: disnake.Message):
    if before.author.bot or before.content == after.content:
        return
    if before.channel.id == CONFIG["REVIEW_COUNT_CHANNEL"]:
        return
    b = (before.content or "[Нет]")[:500]
    a = (after.content or "[Нет]")[:500]
    await log_discord(
        title="✏️ Изменено сообщение",
        description=f"> **Автор:** {before.author.mention}\n> **Канал:** {before.channel.mention}\n> **Было:**\n```\n{b}\n```\n> **Стало:**\n```\n{a}\n```",
        color=0xffff00
    )

@bot.event
async def on_guild_channel_create(channel: disnake.abc.GuildChannel):
    await log_discord(title="➕ Создан канал",
                      description=f"> **{channel.mention}** (`{channel.name}`)\n> **ID:** `{channel.id}`",
                      color=0x00ff00)

@bot.event
async def on_guild_channel_delete(channel: disnake.abc.GuildChannel):
    await log_discord(title="➖ Удалён канал",
                      description=f"> **{channel.name}**\n> **ID:** `{channel.id}`",
                      color=0xff0000)

@bot.event
async def on_guild_channel_update(before, after):
    if before.name != after.name:
        await log_discord(title="✏️ Изменён канал",
                          description=f"> **{after.mention}**\n> **Было:** `{before.name}`\n> **Стало:** `{after.name}`",
                          color=0xffff00)

@bot.event
async def on_guild_role_create(role: disnake.Role):
    await log_discord(title="➕ Создана роль",
                      description=f"> **{role.mention}** (`{role.name}`)\n> **ID:** `{role.id}`",
                      color=0x00ff00)

@bot.event
async def on_guild_role_delete(role: disnake.Role):
    await log_discord(title="➖ Удалена роль",
                      description=f"> **{role.name}**\n> **ID:** `{role.id}`",
                      color=0xff0000)

@bot.event
async def on_guild_role_update(before: disnake.Role, after: disnake.Role):
    if before.name != after.name:
        await log_discord(title="✏️ Изменена роль",
                          description=f"> **{after.mention}**\n> **Было:** `{before.name}`\n> **Стало:** `{after.name}`",
                          color=0xffff00)

@bot.event
async def on_invite_create(invite: disnake.Invite):
    db.execute("REPLACE INTO invites_snapshot VALUES (?, ?, ?, ?)",
               (invite.code, invite.guild.id, invite.uses,
                invite.inviter.id if invite.inviter else None))
    db.commit()
    await log_discord(title="📨 Создан инвайт",
                      description=f"> **Код:** `{invite.code}`\n> **Создатель:** {invite.inviter.mention if invite.inviter else '?'}",
                      color=0x00aaff)

@bot.event
async def on_invite_delete(invite: disnake.Invite):
    db.execute("DELETE FROM invites_snapshot WHERE invite_code=?", (invite.code,))
    db.commit()
    await log_discord(title="🗑️ Удалён инвайт",
                      description=f"> **Код:** `{invite.code}`",
                      color=0xff6600)

@bot.event
async def on_raw_reaction_add(payload: disnake.RawReactionActionEvent):
    if payload.member is None or payload.member.bot:
        return
    guild = bot.get_guild(payload.guild_id)
    if not guild:
        return
    row = db.execute(
        "SELECT role_id FROM reaction_roles WHERE guild_id=? AND channel_id=? AND message_id=? AND emoji=?",
        (payload.guild_id, payload.channel_id, payload.message_id, str(payload.emoji))
    ).fetchone()
    if row:
        role = guild.get_role(row["role_id"])
        if role:
            try:
                await payload.member.add_roles(role)
            except Exception as e:
                logger.error(f"reaction role: {e}")

@bot.event
async def on_raw_reaction_remove(payload: disnake.RawReactionActionEvent):
    if payload.user_id == bot.user.id:
        return
    guild = bot.get_guild(payload.guild_id)
    if not guild:
        return
    row = db.execute(
        "SELECT role_id FROM reaction_roles WHERE guild_id=? AND channel_id=? AND message_id=? AND emoji=?",
        (payload.guild_id, payload.channel_id, payload.message_id, str(payload.emoji))
    ).fetchone()
    if row:
        role = guild.get_role(row["role_id"])
        if role:
            member = guild.get_member(payload.user_id)
            if member:
                try:
                    await member.remove_roles(role)
                except Exception as e:
                    logger.error(f"reaction remove: {e}")

@bot.event
async def on_interaction(inter: disnake.MessageInteraction):
    try:
        from clan.panels import handle_clan_interaction
        await handle_clan_interaction(inter)
    except Exception as e:
        logger.warning(f"clan interaction err: {e}")

@bot.event
async def on_message(message: disnake.Message):
    if message.author.bot:
        return

    is_guild_text = isinstance(message.channel, disnake.TextChannel)

    if is_guild_text:
        from modules.dc import add_message_dc
        if len(message.content.strip()) >= CONFIG["MIN_MESSAGE_LENGTH"]:
            if message.channel.id != CONFIG["REVIEW_COUNT_CHANNEL"]:
                total_msgs = await add_message_dc(message.author.id)
                try:
                    from clan.achievements import check_and_unlock
                    await check_and_unlock(message.author.id, "messages_total", value=int(total_msgs or 0), bot=bot)
                except Exception:
                    pass

    if is_guild_text and message.channel.id == CONFIG["REVIEW_COUNT_CHANNEL"]:
        user_id = message.author.id
        now = time.time()
        text = (message.content or "").strip()

        last = _REVIEW_COOLDOWN.get(user_id, 0)
        bypass_cd = (user_id == 796293832751972352)
        if (not bypass_cd) and now - last < REVIEW_COOLDOWN_SECONDS:
            left = int(REVIEW_COOLDOWN_SECONDS - (now - last))
            try:
                await message.delete()
            except Exception:
                pass
            try:
                await message.author.send(
                    f"⏳ **Слишком часто.**\n"
                    f"> Ты уже оставил отзыв недавно.\n"
                    f"> Подожди ещё **{left} сек** перед следующим."
                )
            except Exception:
                pass
            return

        if message.attachments or message.stickers or message.embeds:
            try:
                await message.delete()
            except Exception:
                pass
            return

        if len(text) < REVIEW_MIN_LENGTH:
            try:
                await message.delete()
            except Exception:
                pass
            return

        _REVIEW_COOLDOWN[user_id] = now
        try:
            await message.add_reaction("💎")
        except Exception:
            pass

        counts = load_json(FILES["review_counts"], {})
        counts[str(user_id)] = counts.get(str(user_id), 0) + 1
        save_json(FILES["review_counts"], counts)

        new_count = counts[str(user_id)]

        if isinstance(message.author, disnake.Member):
            try:
                await update_user_roles(message.author, new_count, keep_pka=True)
            except Exception as e:
                logger.exception(f"update roles: {e}")

        reward = get_review_reward(new_count)

        try:
            await add_dc(user_id, reward, "Отзыв о покупке",
                         notify=False, log=False, to_clan_pool=True)
        except Exception as e:
            logger.exception(f"DC за отзыв: {e}")

        try:
            from clan.achievements import check_and_unlock
            await check_and_unlock(user_id, "reviews", value=new_count, bot=bot)
            await check_and_unlock(user_id, "buyer_count", value=new_count, bot=bot)
        except Exception as e:
            logger.warning(f"reviews ach: {e}")

        try:
            from clan.quests import on_review_quest_hook
            await on_review_quest_hook(user_id)
        except Exception as e:
            logger.warning(f"clan review hook: {e}")

        try:
            from modules.systems import process_pending_payouts
            paid = await process_pending_payouts(bot, user_id)
            if paid > 0:
                logger.info(f"💰 Призы за розыгрыши выплачены: {user_id} → {paid} DC")
            else:
                logger.debug(f"giveaway payout: no pending for {user_id}")
        except Exception as e:
            logger.exception(f"giveaway payout after review: {e}")

        try:
            reward_line = f"> **Начислено:** `+{reward} DC`"

            dm_embed = disnake.Embed(
                title="✅ Отзыв принят!",
                description=(
                    f"> Спасибо за отзыв!\n\n"
                    f"> **Всего отзывов:** `{new_count}`\n"
                    f"{reward_line}\n"
                    f"> **Следующий отзыв:** можно оставить через 2 минуты"
                ),
                color=0x2ecc71,
                timestamp=datetime.now(timezone.utc)
            )
            dm_embed.set_image(url=IMG_STRIPE)
            await message.author.send(embed=dm_embed)
        except Exception:
            pass

        log_desc = (
            f"> **Пользователь:** {message.author.mention}\n"
            f"> **Всего отзывов:** `{new_count}`\n"
            f"> **Начислено:** `+{reward} DC`\n"
            f"> **Текст:** {text[:200]}\n"
            f"> **Ссылка:** [перейти]({message.jump_url})"
        )

        await log_discord(
            title="📝 Отзыв принят",
            description=log_desc,
            color=0x00ff00
        )
        await update_review_counter(silent=False)
        return

    if is_guild_text:
        try:
            from clan.quests import on_message_quest_hook
            await on_message_quest_hook(message)
        except Exception as e:
            logger.warning(f"clan quest hook msg: {e}")

    await bot.process_commands(message)

voice_track = {}

@bot.event
async def on_voice_state_update(member: disnake.Member, before: disnake.VoiceState, after: disnake.VoiceState):
    if member.bot:
        return
    user_id = member.id
    if after.channel and (before.channel is None or before.channel != after.channel):
        voice_track[user_id] = (after.channel.id, int(time.time()))
        try:
            from modules.dc import touch_activity
            touch_activity(user_id)
        except Exception as e:
            logger.warning(f"touch_activity voice: {e}")
        try:
            from clan.achievements import unlock_achievement
            await unlock_achievement(user_id, "first_voice", bot=bot, notify=False)
        except Exception:
            pass
    elif before.channel and (after.channel is None or after.channel != before.channel):
        if user_id in voice_track:
            channel_id, join_time = voice_track.pop(user_id)
            duration = int(time.time()) - join_time
            if duration > 60:
                from modules.dc import add_voice_dc
                total_voice = await add_voice_dc(user_id, duration)
                try:
                    from clan.achievements import check_and_unlock
                    await check_and_unlock(user_id, "voice_total_seconds", value=int(total_voice or 0), bot=bot)
                except Exception:
                    pass
                try:
                    from clan.quests import on_voice_quest_hook
                    await on_voice_quest_hook(user_id, duration)
                except Exception as e:
                    logger.warning(f"clan voice hook: {e}")


async def restart_all_tasks():
    tasks_to_restart = [
        review_counter_task, daily_bonus_task, daily_deal_task,
        salary_advance_task, salary_main_task, unused_purchase_reminder_task,
        daily_activity_payout_task, process_ticket_updates_task
    ]
    for task in tasks_to_restart:
        if task.is_running():
            task.stop()
    
    await asyncio.sleep(1)
    
    for task in tasks_to_restart:
        if not task.is_running():
            try:
                task.start(bot)
            except Exception as e:
                logger.warning(f"restart task {task}: {e}")
    return len(tasks_to_restart)


@bot.listen("on_button_click")
async def _handle_ach_free_case(inter: disnake.MessageInteraction):
    cid = (inter.component.custom_id or "") if inter.component else ""
    if not cid.startswith("ach_free_case:"):
        return
    try:
        _, case_num_s, user_id_s = cid.split(":", 2)
        case_num = int(case_num_s)
        owner_id = int(user_id_s)
    except Exception:
        return
    if inter.author.id != owner_id:
        return await inter.response.send_message("❌ Эта награда не твоя.", ephemeral=True)
    await inter.response.defer()
    try:
        from clan.cases import open_case_free
        from modules.dc import get_dc_cache, save_dc_cache, sync_dc_to_json
        data = get_dc_cache(inter.author.id)
        purchases = data.get("purchases", [])
        token_idx = None
        for i, p in enumerate(purchases):
            if (not p.get("used")) and p.get("type") == "case_tokens" and f"(#{case_num})" in str(p.get("value", "")):
                token_idx = i
                break
        if token_idx is None:
            try:
                await inter.message.edit(view=None)
            except Exception:
                pass
            return await inter.followup.send("Этот бесплатный кейс уже открыт/не найден в инвентаре.", ephemeral=True)

        result = await open_case_free(inter.bot, inter.author.id, case_num, reason="Награда за достижение (free case)")
        if not result.get("ok"):
            return await inter.followup.send(f"❌ {result.get('error','Ошибка')}", ephemeral=True)

        purchases[token_idx]["used"] = True
        purchases[token_idx]["used_at"] = int(time.time())
        data["purchases"] = purchases
        save_dc_cache(inter.author.id, data)
        sync_dc_to_json()

        try:
            await inter.message.edit(view=None)
        except Exception:
            pass

        case = result.get("case", {})
        desc = result.get("desc", "Приз")
        embed = disnake.Embed(
            title="🎁 Кейс открыт",
            description=(
                f"Поздравляем! Ты открыл бесплатный кейс.\n\n"
                f"> **Кейс:** {case.get('name', f'#{case_num}')}\n"
                f"> **Приз:** {desc}\n"
                f"> **Статус:** награда начислена автоматически\n\n"
                f"Приз уже зачислен/выдан на аккаунт."
            ),
            color=disnake.Color.light_grey(),
        )
        await inter.followup.send(embed=embed)
    except Exception as e:
        logger.exception(f"_handle_ach_free_case: {e}")
        try:
            await inter.followup.send(f"❌ Ошибка: {str(e)[:180]}", ephemeral=True)
        except Exception:
            pass
