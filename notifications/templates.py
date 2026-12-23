# -*- coding: utf-8 -*-
from typing import Dict, Any
from notifications.models import NotifyMessage, NotifyAction, EVENT_BOT


def _v(value: Any) -> str:
    return "—" if value is None or value == "" else str(value)


def build_message(event_type: str, p: Dict[str, Any]) -> NotifyMessage:
    bot = EVENT_BOT.get(event_type)
    if not bot:
        raise ValueError(f"Unknown event_type: {event_type}")

    # GIVEAWAYS
    if event_type == "giveaway_joined":
        return NotifyMessage(bot, event_type, "🎉 Участие засчитано!",
            "Ты участвуешь в розыгрыше.",
            [], 0x3498db)

    if event_type == "giveaway_updated":
        return NotifyMessage(bot, event_type, "📈 Данные в розыгрыше обновлены",
            f"Твои данные в розыгрыше изменились.\n\n**Розыгрыш:** {_v(p.get('giveaway_name'))}\n**Что изменилось:** {_v(p.get('change'))}\n**Текущий статус:** {_v(p.get('status','—'))}",
            [], 0x3498db)

    if event_type == "giveaway_won":
        return NotifyMessage(bot, event_type, "🏆 Ты выиграл в розыгрыше!",
            "Поздравляем! Ты победил в розыгрыше.\n\n**Что дальше:** Оставь отзыв, если это шаблонный розыгрыш - приз поступит на твой аккаунт после принятия отзыва, если ручной - отпиши <@796293832751972352>!",
            [], 0xf1c40f)

    if event_type == "giveaway_lost":
        return NotifyMessage(bot, event_type, "🎉 Розыгрыш завершён!",
            "Увы, в этот раз без приза, желаем удачи позже!",
            [], 0x95a5a6)

    if event_type == "giveaway_ending_soon":
        return NotifyMessage(bot, event_type, "⏳ Розыгрыш скоро завершится!",
            f"Розыгрыш скоро закончится.\n\n**Розыгрыш:** {_v(p.get('giveaway_name'))}\n**Приз:** {_v(p.get('prize','—'))}\n**Осталось:** {_v(p.get('left','меньше часа'))}\n**Окончание:** {_v(p.get('ends_at','—'))}",
            [], 0xf39c12)

    # ECONOMY
    if event_type == "daily_gift_available":
        action = NotifyAction("claim_gift", "Забрать подарок", {"gift_id": p.get("gift_id")}) if p.get("claimable") else None
        return NotifyMessage(bot, event_type, "💎 Ежедневный подарок",
            f"Подарок можно забрать.\n\n**Подарок:** {_v(p.get('gift_name','Ежедневный подарок'))}\n**Доступно до:** {_v(p.get('available_until','следующего сброса'))}",
            [], 0x2ecc71, action)

    if event_type == "daily_gift_claimed":
        return NotifyMessage(bot, event_type, "✅ Подарок получен",
            f"Подарок успешно получен.\n\n**Награда:** {_v(p.get('reward'))}\n**Следующий подарок:** {_v(p.get('next_at','—'))}",
            [], 0x2ecc71)

    if event_type == "promo_started":
        action = NotifyAction("buy_promo", "Купить акцию", {"promo_id": p.get("promo_id")}) if p.get("buyable") else None
        promo = _v(p.get('promo_name'))
        benefit = _v(p.get('benefit'))
        conditions = _v(p.get('conditions', '—'))
        ends = _v(p.get('ends_at', 'до 00:00 МСК'))
        return NotifyMessage(
            bot, event_type, "Акция дня и ежедневный подарок",
            f"🔥 **Акция дня:** скидка на товар — {promo}.\n{benefit}\nУсловия: {conditions}\nДействует до: {ends}\n\n🎁 Ежедневный подарок уже ждёт тебя.\nЗабери его кнопкой ниже.",
            [], 0x2b2d31, action
        )

    if event_type == "promo_ending_soon":
        action = NotifyAction("buy_promo", "Купить акцию", {"promo_id": p.get("promo_id")}) if p.get("buyable") else None
        return NotifyMessage(bot, event_type, "⏳ Акция скоро закончится",
            f"Акция скоро завершится.\n\n**Акция:** {_v(p.get('promo_name'))}\n**Осталось:** {_v(p.get('left'))}\n**Выгода:** {_v(p.get('benefit','—'))}",
            [], 0xf39c12, action)

    if event_type == "promo_purchased":
        return NotifyMessage(bot, event_type, "✅ Акция куплена",
            f"Покупка акции подтверждена.\n\n**Акция:** {_v(p.get('promo_name'))}\n**Списано/цена:** {_v(p.get('price'))}\n**Что получено:** {_v(p.get('received','—'))}",
            [], 0x2ecc71)

    if event_type == "cart_abandoned":
        return NotifyMessage(bot, event_type, "🛒 Корзина не оплачена",
            f"Ты начал оформление, но не завершил оплату.\n\n**Товар/услуга:** {_v(p.get('item_name','Заказ'))}\n**Сумма:** {_v(p.get('amount','—'))}\n\nЕсли есть вопросы по оплате — напиши в тикет, мы поможем.",
            [], 0xf39c12)

    if event_type == "dc_credit":
        amount = p.get('amount', 0)
        return NotifyMessage(bot, event_type, f"💎 Вам начислено {amount} DC",
            f"**Причина:** {_v(p.get('reason','—'))}\n**Новый баланс:** `{_v(p.get('balance','—'))}`",
            [], 0x2ecc71)

    if event_type == "dc_debit":
        amount = p.get('amount', 0)
        return NotifyMessage(bot, event_type, f"💎 У вас списано {amount} DC",
            f"**Причина:** {_v(p.get('reason','—'))}\n**Новый баланс:** `{_v(p.get('balance','—'))}`",
            [], 0xff6600)

    if event_type == "dc_transfer_sent":
        return NotifyMessage(bot, event_type, "📤 Перевод отправлен",
            f"Перевод DC отправлен.\n\n**Сумма:** { _v(p.get('amount',0)) } DC\n**Кому:** {_v(p.get('to_user','—'))}\n**Баланс:** {_v(p.get('balance','—'))}",
            [], 0x3498db)

    if event_type == "dc_transfer_received":
        return NotifyMessage(bot, event_type, "📥 Перевод получен",
            f"Тебе поступил перевод DC.\n\n**Сумма:** +{_v(p.get('amount',0))} DC\n**От кого:** {_v(p.get('from_user','—'))}\n**Баланс:** {_v(p.get('balance','—'))}",
            [], 0x2ecc71)

    if event_type == "order_paid":
        return NotifyMessage(bot, event_type, "✅ Оплата подтверждена",
            f"Оплата прошла успешно.\n\n**Заказ:** {_v(p.get('order_name','—'))}\n**Сумма:** {_v(p.get('amount','—'))}\n**Что дальше:** {_v(p.get('next_step','Заказ передан в работу.'))}",
            [], 0x2ecc71)

    if event_type == "refund":
        return NotifyMessage(bot, event_type, "↩️ Возврат/корректировка",
            f"По заказу выполнен возврат или корректировка.\n\n**Сумма:** {_v(p.get('amount','—'))}\n**Причина:** {_v(p.get('reason','—'))}\n**Баланс:** {_v(p.get('balance','—'))}",
            [], 0xf39c12)

    raise ValueError(f"Unhandled event_type: {event_type}")
