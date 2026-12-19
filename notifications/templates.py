# -*- coding: utf-8 -*-
from typing import Dict, Any
from notifications.models import NotifyMessage, NotifyAction, EVENT_BOT


def _f(name: str, value: Any) -> tuple:
    v = "-" if value is None or value == "" else str(value)
    return (name, v)


def build_message(event_type: str, p: Dict[str, Any]) -> NotifyMessage:
    bot = EVENT_BOT.get(event_type)
    if not bot:
        raise ValueError(f"Unknown event_type: {event_type}")

    # ACHIEVEMENTS
    if event_type == "buyer_role_up":
        return NotifyMessage(bot, event_type, "🏆 Новая роль покупателя",
            "Ты получил новую роль покупателя.",
            [_f("Роль", p.get("new_role")), _f("Было → стало", f"{p.get('old_role','—')} → {p.get('new_role','—')}"), _f("Что даёт", p.get("benefit", "—"))],
            0xf1c40f)
    if event_type == "clan_quest_done":
        return NotifyMessage(bot, event_type, "✅ Квест клана выполнен",
            "Квест засчитан.",
            [_f("Квест", p.get("quest_name")), _f("Прогресс", p.get("progress", "выполнено")), _f("Награда", p.get("reward", "—")), _f("Клан", p.get("clan_name", "—"))],
            0x2ecc71)
    if event_type == "achievement_unlocked":
        return NotifyMessage(bot, event_type, "🏆 Достижение разблокировано",
            "Получено новое достижение.",
            [_f("Достижение", p.get("name")), _f("Описание", p.get("desc", "—")), _f("Категория", p.get("category", "—")), _f("Награда", p.get("reward", "—"))],
            0xf1c40f)
    if event_type == "achievement_bonus":
        return NotifyMessage(bot, event_type, "🎁 Бонус получен",
            "Тебе начислен бонус.",
            [_f("Бонус", p.get("bonus_name")), _f("Размер", p.get("amount")), _f("Причина", p.get("reason", "—"))],
            0x9b59b6)
    if event_type == "daily_activity_counted":
        return NotifyMessage(bot, event_type, "🔥 Активность засчитана",
            "День активности засчитан.",
            [_f("День", p.get("date")), _f("Серия", f"{p.get('streak', 0)} дней подряд"), _f("Награда сегодня", p.get("reward_today", "нет"))],
            0xe67e22)
    if event_type == "daily_activity_reward":
        return NotifyMessage(bot, event_type, "🔥 Награда за активность",
            "Ты получил награду за серию активности.",
            [_f("Серия", f"{p.get('streak', 0)} дней"), _f("Награда", p.get("reward")), _f("Следующая цель", p.get("next_goal", "—"))],
            0xe67e22)
    if event_type == "daily_activity_streak_lost":
        return NotifyMessage(bot, event_type, "⚠️ Серия активности сброшена",
            "Серия прервалась.",
            [_f("Была серия", f"{p.get('old_streak', 0)} дней"), _f("Новая серия", "0")],
            0x95a5a6)

    # GIVEAWAYS
    if event_type == "giveaway_joined":
        return NotifyMessage(bot, event_type, "🎉 Участие засчитано",
            "Ты участвуешь в розыгрыше.",
            [_f("Розыгрыш", p.get("giveaway_name")), _f("Приз", p.get("prize", "—")), _f("Твой статус", "Участник"), _f("Номер/место в списке", p.get("entry_no", "учтён")), _f("Окончание", p.get("ends_at", "—"))],
            0x3498db)
    if event_type == "giveaway_updated":
        return NotifyMessage(bot, event_type, "📈 Данные в розыгрыше обновлены",
            "Твои данные в розыгрыше изменились.",
            [_f("Розыгрыш", p.get("giveaway_name")), _f("Что изменилось", p.get("change")), _f("Текущий статус", p.get("status", "—"))],
            0x3498db)
    if event_type == "giveaway_won":
        return NotifyMessage(bot, event_type, "🏆 Ты выиграл в розыгрыше",
            "Поздравляем! Ты победил в розыгрыше.",
            [_f("Розыгрыш", p.get("giveaway_name")), _f("Приз", p.get("prize", "—")), _f("Результат", "Победа"), _f("Что дальше", p.get("next_step", "Ожидай выдачу приза."))],
            0xf1c40f)
    if event_type == "giveaway_lost":
        return NotifyMessage(bot, event_type, "🎉 Розыгрыш завершён",
            "Розыгрыш завершился.",
            [_f("Розыгрыш", p.get("giveaway_name")), _f("Результат", "Не в этот раз"), _f("Победитель", p.get("winner", "—"))],
            0x95a5a6)

    # CLAN
    if event_type == "clan_season_payout":
        return NotifyMessage(bot, event_type, "⚔️ Итоги сезона клана",
            "Сезон завершён, расчёт готов.",
            [_f("Сезон", p.get("season")), _f("Клан", p.get("clan_name")), _f("Место клана", p.get("place")), _f("Твой вклад", p.get("contribution")), _f("Твоя выплата", p.get("payout")), _f("Как считалось", p.get("formula", "—"))],
            0xb47ee5)
    if event_type == "clan_bonus":
        return NotifyMessage(bot, event_type, "💠 Клановый бонус",
            "Начислен клановый бонус.",
            [_f("Клан", p.get("clan_name")), _f("Бонус", p.get("bonus")), _f("Причина", p.get("reason")), _f("Сезон", p.get("season", "—"))],
            0x9b59b6)
    if event_type == "clan_season_status":
        return NotifyMessage(bot, event_type, "⚔️ Статус сезона",
            "Обновление сезона клана.",
            [_f("Событие", p.get("status")), _f("Сезон", p.get("season")), _f("Что значит", p.get("meaning", "—"))],
            0x8799ae)

    # ECONOMY
    if event_type == "daily_gift_available":
        action = NotifyAction("claim_gift", "Забрать подарок", {"gift_id": p.get("gift_id")}) if p.get("claimable") else None
        return NotifyMessage(bot, event_type, "💎 Ежедневный подарок",
            "Подарок можно забрать.",
            [_f("Подарок", p.get("gift_name", "Случайная награда")), _f("Доступно до", p.get("available_until", "следующего сброса"))],
            0x2ecc71, action)
    if event_type == "daily_gift_claimed":
        return NotifyMessage(bot, event_type, "✅ Подарок получен",
            "Подарок успешно получен.",
            [_f("Награда", p.get("reward")), _f("Следующий подарок", p.get("next_at", "—"))],
            0x2ecc71)
    if event_type == "promo_started":
        action = NotifyAction("buy_promo", "Купить акцию", {"promo_id": p.get("promo_id")}) if p.get("buyable") else None
        return NotifyMessage(bot, event_type, "🔥 Акция",
            "Доступна новая акция.",
            [_f("Акция", p.get("promo_name")), _f("Выгода", p.get("benefit")), _f("Условия", p.get("conditions", "—")), _f("Действует до", p.get("ends_at", "—"))],
            0xe74c3c, action)
    if event_type == "promo_ending_soon":
        action = NotifyAction("buy_promo", "Купить акцию", {"promo_id": p.get("promo_id")}) if p.get("buyable") else None
        return NotifyMessage(bot, event_type, "⏳ Акция скоро закончится",
            "Акция скоро завершится.",
            [_f("Акция", p.get("promo_name")), _f("Осталось", p.get("left")), _f("Выгода", p.get("benefit", "—"))],
            0xf39c12, action)
    if event_type == "promo_purchased":
        return NotifyMessage(bot, event_type, "✅ Акция куплена",
            "Покупка акции подтверждена.",
            [_f("Акция", p.get("promo_name")), _f("Списано/цена", p.get("price")), _f("Что получено", p.get("received", "—"))],
            0x2ecc71)
    if event_type == "cart_abandoned":
        return NotifyMessage(bot, event_type, "🛒 Корзина не оплачена",
            "Ты начал оформление, но не завершил оплату.",
            [_f("Товар/услуга", p.get("item_name", "Заказ")), _f("Сумма", p.get("amount", "—")), _f("Что сделать", "Вернись к заказу и заверши оплату, если актуально.")],
            0xf39c12)
    if event_type == "upsell_offer":
        return NotifyMessage(bot, event_type, "💡 Дополнение к заказу",
            "Есть подходящее дополнение к твоему заказу.",
            [_f("Предложение", p.get("offer_name")), _f("Выгода", p.get("benefit", "—")), _f("Цена", p.get("price", "—"))],
            0x3498db)
    if event_type == "dc_credit":
        return NotifyMessage(bot, event_type, "💰 Начисление DC",
            "На баланс начислены Diamond Coins.",
            [_f("Сумма", f"+{p.get('amount', 0)} DC"), _f("Причина", p.get("reason", "—")), _f("Баланс", p.get("balance", "—"))],
            0x2ecc71)
    if event_type == "dc_debit":
        return NotifyMessage(bot, event_type, "💸 Списание DC",
            "С баланса списаны Diamond Coins.",
            [_f("Сумма", f"-{p.get('amount', 0)} DC"), _f("Причина", p.get("reason", "—")), _f("Баланс", p.get("balance", "—"))],
            0xe74c3c)
    if event_type == "dc_transfer_sent":
        return NotifyMessage(bot, event_type, "📤 Перевод отправлен",
            "Перевод DC отправлен.",
            [_f("Сумма", f"{p.get('amount', 0)} DC"), _f("Кому", p.get("to_user", "—")), _f("Баланс", p.get("balance", "—"))],
            0x3498db)
    if event_type == "dc_transfer_received":
        return NotifyMessage(bot, event_type, "📥 Перевод получен",
            "Тебе поступил перевод DC.",
            [_f("Сумма", f"+{p.get('amount', 0)} DC"), _f("От кого", p.get("from_user", "—")), _f("Баланс", p.get("balance", "—"))],
            0x2ecc71)
    if event_type == "order_paid":
        return NotifyMessage(bot, event_type, "✅ Оплата подтверждена",
            "Оплата прошла успешно.",
            [_f("Заказ", p.get("order_name", "—")), _f("Сумма", p.get("amount", "—")), _f("Что дальше", p.get("next_step", "Заказ передан в работу."))],
            0x2ecc71)
    if event_type == "refund":
        return NotifyMessage(bot, event_type, "↩️ Возврат/корректировка",
            "По заказу выполнен возврат или корректировка.",
            [_f("Сумма", p.get("amount", "—")), _f("Причина", p.get("reason", "—")), _f("Баланс", p.get("balance", "—"))],
            0xf39c12)

    raise ValueError(f"Unhandled event_type: {event_type}")
