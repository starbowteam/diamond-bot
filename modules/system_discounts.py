# -*- coding: utf-8 -*-
"""
Системные (глобальные) скидки сервера.

Админ ставит одну цифру — и ВСЕ тикеты (и ручные, и Consultant)
сразу выставляются с этой скидкой. Значение хранится в SQLite-таблице
settings под ключом `system_discount_percent` (0..100).

Скидка видна в графе «Скидка на товар» и применяется Consultant
при выставлении счёта (см. modules.consultant).
"""
import disnake

from core.utils import (
    db, cur, logger, has_admin_command_roles, log_discord,
)

SYSTEM_DISCOUNT_KEY = "system_discount_percent"
SYSTEM_DISCOUNT_MARK = "АКЦИЯ!"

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
    """Текст для графы «Скидка на товар»: ровно `X% - АКЦИЯ!`."""
    p = get_system_discount_percent()
    if p <= 0:
        return "Не активирована"
    return f"{p}% - {SYSTEM_DISCOUNT_MARK}"


# ============================================================
# ПАНЕЛЬ
# ============================================================
def build_system_discounts_embed() -> disnake.Embed:
    from modules.econ_panel import build_econ_embed
    return build_econ_embed()


class SetSystemDiscountModal(disnake.ui.Modal):
    def __init__(self):
        current = get_system_discount_percent()
        components = [
            disnake.ui.TextInput(
                label="Скидка на всё (0-100)",
                placeholder="Например: 5",
                custom_id="percent",
                value=str(current),
                min_length=1,
                max_length=3,
            )
        ]
        super().__init__(title="Системная скидка сервера", components=components, custom_id="system_discount_modal")

    async def callback(self, inter: disnake.ModalInteraction):
        raw = inter.text_values.get("percent", "").strip()
        try:
            await _apply_and_refresh(inter, raw, note=f"custom:{raw}")
        except ValueError as e:
            if not inter.response.is_done():
                return await inter.response.send_message(f"{e}", ephemeral=True)
            logger.warning(f"system discount modal: {e}")


async def _apply_and_refresh(inter, percent, note: str = ""):
    from modules.econ_panel import build_econ_embed, EconPanelView

    if not has_admin_command_roles(inter.author):
        if not inter.response.is_done():
            await inter.response.send_message("Только для администрации.", ephemeral=True)
        return

    p = set_system_discount_percent(percent)
    percent = p
    embed = build_econ_embed()
    try:
        from modules.commands_staff import make_econ_panel_view
        view = make_econ_panel_view()
    except Exception:
        view = EconPanelView()
    msg = getattr(inter, "message", None)
    # Отвечаем и перерисовываем ЕДИНУЮ экономическую панель; лишних эпемерных ответов нет.
    if not inter.response.is_done():
        try:
            await inter.response.edit_message(embed=embed, view=view)
        except Exception:
            if msg is not None:
                await msg.edit(embed=embed, view=view)
    elif msg is not None:
        await msg.edit(embed=embed, view=view)

    try:
        await log_discord(
            title="Системная скидка изменена",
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
    """Отправляет ЕДИНУЮ экономическую панель (системные скидки внутри)."""
    from modules.econ_panel import build_econ_embed
    from modules.commands_staff import make_econ_panel_view
    await channel.send(embed=build_econ_embed(), view=make_econ_panel_view())
