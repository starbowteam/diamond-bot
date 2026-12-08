# -*- coding: utf-8 -*-
"""Формат уведомлений в Telegram: тикет, покупатель, канал, время, ссылка."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from modules.tg_bot import format_ticket_notification  # noqa: E402


from modules.tg_bot import format_new_ticket_notification, format_ticket_notification  # noqa: E402


class TicketNotificationTest(unittest.TestCase):
    def test_new_ticket_is_short(self):
        text = format_new_ticket_notification("v1ktorsh0pa", 111, 222)
        self.assertIn("Новый тикет!", text)
        self.assertIn("v1ktorsh0pa", text)
        self.assertIn("https://discord.com/channels/222/111", text)
        self.assertNotIn("О чём", text)
        self.assertNotIn("Заказ", text)

    def test_real_ticket_has_all_fields(self):
        text = format_ticket_notification(
            "real",
            user_name="v1ktorsh0pa",
            channel_name="v1ktorsh0pa",
            channel_id=111,
            guild_id=222,
            about="Оформление заказа за реальные деньги",
            details="Категория: Тикеты",
        )
        self.assertIn("Новый тикет", text)
        self.assertIn("Реальные деньги", text)
        self.assertIn("v1ktorsh0pa", text)
        self.assertIn("#v1ktorsh0pa", text)
        self.assertIn("https://discord.com/channels/222/111", text)
        self.assertNotIn("<code>", text)

    def test_buyall_includes_order_and_details(self):
        text = format_ticket_notification(
            "buyall",
            user_name="Клиент",
            channel_name="vbucks-1000-fortnite",
            channel_id=1,
            guild_id=2,
            about="V-Bucks",
            details="1000 · PC · Турция",
            order_id="ORD-777",
        )
        self.assertIn("BuyAll", text)
        self.assertIn("V-Bucks", text)
        self.assertIn("ORD-777", text)

    def test_coins_ticket(self):
        text = format_ticket_notification(
            "coins",
            user_name="Клиент",
            channel_name="nitro-1-month",
            channel_id=3,
            guild_id=4,
            about="Discord Nitro 1 Month",
        )
        self.assertIn("Diamond Coins", text)
        self.assertIn("Discord Nitro 1 Month", text)

    def test_paid_receipt(self):
        text = format_ticket_notification(
            "paid",
            user_name="Клиент",
            channel_name="nitro-1-month",
            about="Discord Nitro 1 Month",
            details="чаевые: +50 ₽",
            amount=500,
            order_id="ORD-1",
        )
        self.assertIn("Оплата получена", text)
        self.assertIn("можно выполнять", text)
        self.assertIn("500 ₽", text)

    def test_html_is_escaped(self):
        text = format_ticket_notification(
            "real",
            user_name="<b>hack</b>",
            channel_name="test",
        )
        self.assertIn("&lt;b&gt;hack&lt;/b&gt;", text)
        self.assertNotIn("<b>hack</b>", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
