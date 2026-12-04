# -*- coding: utf-8 -*-
"""
Системные (глобальные) скидки сервера.

Админ ставит одну цифру — и ВСЕ тикеты (и ручные, и ИИ-менеджера)
сразу выставляются с этой скидкой. Значение хранится в SQLite-таблице
settings под ключом `system_discount_percent` (0..100).

Скидка видна в графе «Скидка на товар» и применяется ИИ-менеджером
при выставлении счёта (см. modules.ai_manager).
"""
import disnake
from disnake import SelectOption

from core.utils import (
    db, cur, logger, has_admin_command_roles, log_discord,
)

SYSTEM_DISCOUNT_KEY = "system_discount_percent"
SYSTEM_DISCOUNT_LABEL = "системная"

IMG_STRIPE = "https://cdn.discordapp.com/attachments/1527006158282555412/1537851307757539390/image.png"

COLOR = 6776679

# ============================================================
# ХРАНИЛИЩЕ
# ============================================================
def get_system_discount_percent() -> int:
    """Текущая глобальная скидка 0..100."""
    try:
        row = cur.execute("SELECT value FROM settings WHERE key=?", (SYSTEM_DISCOUNT_KEY,)).fetchone()
        if not row:
            return 0
        raw = row["value"] if not isinstance(row, dict) else row.get("value")
        return max(0, min(100, int(float(str(raw).strip() or "0"))))
    except Exception as e:
        logger.warning(f"system_discount read: {e}")
        return 0


def set_system_discount_percent(percent) -> int:
    """Ставит глобальную скидку 0..100, возвращает нормализованное значение."""
    try:
        p = int(float(str(percent).strip().replace(",", ".").rstrip("%").strip() or "0"))
    except Exception:
        raise ValueError("Скидка должна быть числом 0-100.")
    p = max(0, min(100, p))
    cur.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (SYSTEM_DISCOUNT_KEY, str(p)),
    )
    db.commit()
    return p


def system_discount_field_value() -> str:
    """Текст для графы «Скидка на товар»."""
    p = get_system_discount_percent()
    if p <= 0:
        return "Не активирована"
    return f"{p}% ({SYSTEM_DISCOUNT_LABEL})"


# ============================================================
# ПАНЕЛЬ
# ============================================================
def build_system_discounts_embed() -> disnake.Embed:
    p = get_system_discount_percent()
    if p > 0:
        status = f"🟢 **Включена** — `{p}%` на все тикеты сервера."
    else:
        status = "⚪ **Выключена** — скидок сейчас нет."
    e = disnake.Embed(
        title="🎟️ Системные скидки сервера",
        description=(
            "> Поставь одну цифру — и **все тикеты сервера** сразу выставляются с этой скидкой.\n"
            "> Она сразу видна в графе **«Скидка на товар»**, и **ИИ-менеджер** применяет её в счетах.\n\n"
            f"> **Сейчас:** {status}\n\n"
            "**Как работает:** например, поставишь `5` — на всё будет `5%`. "
            "`0` — скидки нет. Это минимум для всех; если в тикете уже стоит больше (промокод/купленная скидка) — оставляем больше."
        ),
        color=COLOR,
    )
    e.add_field(name="> 🏷️ Текущая скидка", value=f"```{p}%```", inline=True)
    e.add_field(name="> 🧾 В счёте", value="```" + ("скидка " + str(p) + "%" if p > 0 else "без скидки") + "```", inline=True)
    e.set_footer(text="Меняй выбор в меню ниже. Применяется ко всем тикетам сервера моментально.")
    try:
        e.set_image(url=IMG_STRIPE)
    except Exception:
        pass
    return e


class SetSystemDiscountModal(disnake.ui.Modal):
    def __init__(self):
        current = get_system_discount_percent()
        components = [
            disnake.ui.TextInput(
                label="Скидка на всё, % (0-100)",
                placeholder="Например: 5",
                custom_id="percent",
                value=str(current),
                min_length=1,
                max_length=3,
            )
        ]
        super().__init__(title="🎟️ Системная скидка сервера", components=components, custom_id="system_discount_modal")

    async def callback(self, inter: disnake.ModalInteraction):
        raw = inter.text_values.get("percent", "").strip()
        try:
            p = set_system_discount_percent(raw)
        except ValueError as e:
            return await inter.response.send_message(f"❌ {e}", ephemeral=True)
        await _apply_and_refresh(inter, p, note=f"custom:{raw}")


class SystemDiscountsSelect(disnake.ui.StringSelect):
    def __init__(self):
        current = get_system_discount_percent()
        options = [
            SelectOption(label="Установить свою скидку…", description="Ввести любое число 0-100", emoji="✏️", value="custom"),
            SelectOption(label="5% на всё", description="Поставить глобальную скидку 5%", emoji="🏷️", value="5", default=current == 5),
            SelectOption(label="10% на всё", description="Поставить глобальную скидку 10%", emoji="🎁", value="10", default=current == 10),
            SelectOption(label="15% на всё", description="Поставить глобальную скидку 15%", emoji="🔥", value="15", default=current == 15),
            SelectOption(label="20% на всё", description="Поставить глобальную скидку 20%", emoji="💥", value="20", default=current == 20),
            SelectOption(label="25% на всё", description="Поставить глобальную скидку 25%", emoji="🚀", value="25", default=current == 25),
            SelectOption(label="50% на всё", description="Поставить глобальную скидку 50%", emoji="🤑", value="50", default=current == 50),
            SelectOption(label="Выключить скидку (0%)", description="Убрать глобальную скидку", emoji="🔁", value="0", default=current == 0),
        ]
        super().__init__(
            placeholder="Выберите действие…",
            min_values=1, max_values=1, options=options, custom_id="system_discounts_select",
        )

    async def callback(self, inter: disnake.MessageInteraction):
        if not has_admin_command_roles(inter.author):
            return await inter.response.send_message("⛔ Только для администрации.", ephemeral=True)
        value = (inter.data.values[0] if inter.data.values else "").strip()
        if value == "custom":
            return await inter.response.send_modal(SetSystemDiscountModal())
        try:
            p = set_system_discount_percent(value)
        except ValueError as e:
            return await inter.response.send_message(f"❌ {e}", ephemeral=True)
        await _apply_and_refresh(inter, p, note=f"preset:{value}")


class SystemDiscountsView(disnake.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(SystemDiscountsSelect())


async def _apply_and_refresh(inter, percent: int, note: str = ""):
    embed = build_system_discounts_embed()
    view = SystemDiscountsView()
    # Отвечаем и перерисовываем панель.
    try:
        await inter.response.edit_message(embed=embed, view=view)
    except Exception:
        # Модалка из select'а: пробуем отредактировать исходное сообщение.
        try:
            await inter.response.send_message(f"✅ Системная скидка: **{percent}%**", ephemeral=True)
        except Exception:
            pass
        msg = getattr(inter, "message", None)
        if msg is not None:
            try:
                await msg.edit(embed=embed, view=view)
            except Exception:
                pass
    try:
        await log_discord(
            title="🎟️ Системная скидка изменена",
            description=(
                f"> **Кто:** {inter.author.mention}\n"
                f"> **Новая скидка:** `{percent}%` на все тикеты сервера\n"
                f"> **Источник:** `{note or 'panel'}`"
            ),
            color=0x00aaff,
        )
    except Exception as e:
        logger.warning(f"log_discord system discount: {e}")


async def send_system_discounts_panel(channel) -> None:
    """Отправляет отдельную панель системных скидок в канал."""
    await channel.send(embed=build_system_discounts_embed(), view=SystemDiscountsView())
