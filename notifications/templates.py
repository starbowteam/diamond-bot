# -*- coding: utf-8 -*-
from typing import Dict, Any
from notifications.models import NotifyMessage, NotifyAction, EVENT_BOT


def _v(value: Any) -> str:
    return "—" if value is None or value == "" else str(value)


def build_message(event_type: str, p: Dict[str, Any]) -> NotifyMessage:
    bot = EVENT_BOT.get(event_type)
    if not bot:
        raise ValueError(f"Unknown event_type: {event_type}")

    # ACHIEVEMENTS
    if event_type == "buyer_role_up":
        return NotifyMessage(bot, event_type, "🏆 Новая роль покупателя",
            f"Поздравляем! Ты получил новую роль покупателя.\n\n**Роль:** {_v(p.get('new_role'))}\n**Было → стало:** {_v(p.get('old_role','—'))} → {_v(p.get('new_role','—'))}\n**Что даёт:** {_v(p.get('benefit','—'))}",
            [], 0xf1c40f)

    if event_type == "clan_quest_done":
        return NotifyMessage(bot, event_type, "✅ Квест выполнен!",
            f"**Квест:** {_v(p.get('quest_name'))}\n**Награда:** `{_v(p.get('reward','—'))}` в копилку клана {_v(p.get('clan_name','—'))}\n\nПродолжай выполнять квесты, чтобы поднять свой вклад!",
            [], 0x2ecc71)

    if event_type == "achievement_unlocked":
        return NotifyMessage(bot, event_type, "🏆 Достижение разблокировано!",
            f"Поздравляем! Получено новое достижение.\n\n**{_v(p.get('name'))}**\n{_v(p.get('desc','—'))}\n**Категория:** {_v(p.get('category','—'))}\n**Награда:** {_v(p.get('reward','—'))}\n\nНаграда за порог выдаётся один раз при достижении.",
            [], 0xf1c40f)

    if event_type == "achievement_bonus":
        return NotifyMessage(bot, event_type, "🎁 Награда получена",
            f"Тебе начислен бонус.\n\n**Бонус:** {_v(p.get('bonus_name'))}\n**Размер:** {_v(p.get('amount'))}\n**Причина:** {_v(p.get('reason','—'))}",
            [], 0x9b59b6)

    if event_type == "daily_activity_counted":
        return NotifyMessage(bot, event_type, "🔥 Активность засчитана",
            f"День активности засчитан.\n\n**День:** {_v(p.get('date'))}\n**Серия:** {_v(p.get('streak',0))} дней подряд\n**Награда сегодня:** {_v(p.get('reward_today','нет'))}",
            [], 0xe67e22)

    if event_type == "daily_activity_reward":
        return NotifyMessage(bot, event_type, "🔥 Награда за активность",
            f"Ты получил награду за серию активности.\n\n**Серия:** {_v(p.get('streak',0))} дней\n**Награда:** {_v(p.get('reward'))}\n**Следующая цель:** {_v(p.get('next_goal','—'))}",
            [], 0xe67e22)

    if event_type == "daily_activity_streak_lost":
        return NotifyMessage(bot, event_type, "⚠️ Серия активности сброшена",
            f"Серия прервалась.\n\n**Была серия:** {_v(p.get('old_streak',0))} дней\n**Новая серия:** 0",
            [], 0x95a5a6)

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

    # CLAN
    if event_type == "clan_season_payout":
        return NotifyMessage(bot, event_type, "⚔️ Итоги сезона клана",
            f"Сезон завершён, расчёт готов.\n\n**Сезон:** {_v(p.get('season'))}\n**Клан:** {_v(p.get('clan_name'))}\n**Место клана:** {_v(p.get('place'))}\n**Твой вклад:** {_v(p.get('contribution'))}\n**Твоя выплата:** {_v(p.get('payout'))}\n**Как считалось:** {_v(p.get('formula','—'))}",
            [], 0xb47ee5)

    if event_type == "clan_bonus":
        return NotifyMessage(bot, event_type, "💠 Клановый бонус",
            f"Начислен клановый бонус.\n\n**Клан:** {_v(p.get('clan_name'))}\n**Бонус:** {_v(p.get('bonus'))}\n**Причина:** {_v(p.get('reason'))}\n**Сезон:** {_v(p.get('season','—'))}",
            [], 0x9b59b6)

    if event_type == "clan_season_status":
        return NotifyMessage(bot, event_type, "⚔️ Статус сезона",
            f"Обновление сезона клана.\n\n**Событие:** {_v(p.get('status'))}\n**Сезон:** {_v(p.get('season'))}\n**Что значит:** {_v(p.get('meaning','—'))}",
            [], 0x8799ae)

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

    if event_type == "upsell_offer":
        return NotifyMessage(bot, event_type, "💡 Дополнение к заказу",
            f"Есть подходящее дополнение к твоему заказу.\n\n**Предложение:** {_v(p.get('offer_name'))}\n**Выгода:** {_v(p.get('benefit','—'))}\n**Цена:** {_v(p.get('price','—'))}",
            [], 0x3498db)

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
