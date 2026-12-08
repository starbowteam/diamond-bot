# -*- coding: utf-8 -*-
"""Формат уведомлений в Telegram: тикет, покупатель, канал, время, ссылка."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from modules.tg_bot import format_ticket_notification  # noqa: E402


class TicketNotificationTest(unittest.TestCase):
    def test_real_ticket_has_all_fields(self):
        text = format_ticket_notification(
            "real",
            user_name="v1ktorsh0pa",
            user_id=123456789,
            channel_name="v1ktorsh0pa",
            channel_id=111,
            guild_id=222,
            about="Оформление заказа за реальные деньги",
            details="Категория: Тикеты",
        )
        self.assertIn("Новый тикет · Реальные деньги", text)
        self.assertIn("v1ktorsh0pa", text)
        self.assertIn("123456789", text)
        self.assertIn("#v1ktorsh0pa", text)
        self.assertIn("https://discord.com/channels/222/111", text)
        self.assertIn("Время:", text)

    def test_buyall_includes_order_and_details(self):
        text = format_ticket_notification(
            "buyall",
            user_name="Клиент",
            user_id=42,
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
            user_id=7,
            channel_name="nitro-1-month",
            channel_id=3,
            guild_id=4,
            about="Discord Nitro 1 Month",
        )
        self.assertIn("Diamond Coins", text)
        self.assertIn("Discord Nitro 1 Month", text)

    def test_html_is_escaped(self):
        text = format_ticket_notification(
            "real",
            user_name="<b>hack</b>",
            user_id=1,
            channel_name="test",
        )
        self.assertIn("&lt;b&gt;hack&lt;/b&gt;", text)
        self.assertNotIn("<b>hack</b>", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
