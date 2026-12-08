# -*- coding: utf-8 -*-
"""Регрессии счёта: точные имена каталога и подтверждение без второго круга LLM."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from modules import consultant as ai  # noqa: E402


class CatalogDisplayNameTest(unittest.TestCase):
    def test_full_catalog_name_keeps_category(self):
        line = ai.resolve_invoice_line("Discord Nitro Gift 1 Year Full", 7100, 1)
        self.assertEqual(line["status"], "ok")
        self.assertEqual(line["catalog_name"], "Discord Nitro Gift 1 Year Full")

    def test_boosts_name_is_not_nitro(self):
        line = ai.resolve_invoice_line("Boosts 1 Month", 40, 1)
        self.assertEqual(line["status"], "ok")
        self.assertEqual(line["catalog_name"], "Boosts 1 Month")
        self.assertEqual(line["price"], 40)


class ConfirmationCartTest(unittest.TestCase):
    def test_inline_confirmation(self):
        items = ai._cart_from_confirmation_text(
            "Выставить счёт на Discord Nitro Gift 1 Year Full за 7100 ₽? Да / нет"
        )
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["item_name"], "Discord Nitro Gift 1 Year Full")
        self.assertEqual(items[0]["price"], 7100)

    def test_inline_confirmation_with_quantity(self):
        items = ai._cart_from_confirmation_text(
            "Выставить счёт на Boosts 1 Month × 2 за 80 ₽? Да / нет"
        )
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["item_name"], "Boosts 1 Month")
        self.assertEqual(items[0]["quantity"], 2)

    def test_two_items(self):
        items = ai._cart_from_confirmation_text(
            "Выставить счёт на Discord Nitro Gift 1 Year Full, Boosts 1 Month за 7140 ₽? Да / нет"
        )
        self.assertEqual(
            [i["item_name"] for i in items],
            ["Discord Nitro Gift 1 Year Full", "Boosts 1 Month"],
        )

    def test_non_confirmation_is_ignored(self):
        self.assertEqual(ai._cart_from_confirmation_text("Что именно хотите купить?"), [])

    def test_no_discount_confirmation_is_affirmative(self):
        self.assertTrue(ai._is_affirmative_confirmation("да, без скидки"))
        self.assertTrue(ai._is_affirmative_confirmation("да"))
        self.assertFalse(ai._is_affirmative_confirmation("да, только другой товар"))

    def test_single_item_discount_question_is_remembered(self):
        items = ai._cart_from_confirmation_text(
            "> **Discord Nitro 1 Month** — 450 ₽\n\nУ вас есть купленная скидка 20%. Применить её к заказу?"
        )
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["item_name"], "Discord Nitro 1 Month")

    def test_multi_item_listing_is_not_guessed(self):
        listing = (
            "> **1 Month** — 450 ₽\n> **12 Month** — 4410 ₽\n"
            "> **1 Month Basic** — 400 ₽\n\nКакой вариант интересует?"
        )
        self.assertEqual(ai._cart_from_confirmation_text(listing), [])


class TicketSlugTest(unittest.TestCase):
    def test_buyall_slug(self):
        self.assertEqual(
            ai._product_slug("Фортнайт V-Bucks 1000 ПК Турция"),
            "vbucks-1000-fortnite-pc-turkey",
        )

    def test_confirmation_words_are_dropped(self):
        self.assertEqual(ai._product_slug("• да, 100, пк и турция"), "100-pc-turkey")

    def test_catalog_name_order_is_kept(self):
        self.assertEqual(
            ai._product_slug("Discord Nitro Gift 1 Year Full"),
            "discord-nitro-gift-1-year-full",
        )
        self.assertEqual(ai._product_slug("Boosts 1 Month"), "boosts-1-month")

    def test_sanitize_and_enrich(self):
        self.assertEqual(ai._sanitize_product_text("• да, 100, пк"), "100, пк")
        enriched = ai._enrich_product_display("100, пк и турция", "хочу в баксы фортнайт")
        self.assertIn("V-Bucks", enriched)
        self.assertIn("Fortnite", enriched)


class HistoryCleanTest(unittest.TestCase):
    def test_greeting_and_duplicates_are_removed(self):
        greeting = ai.INITIAL_GREETING_TEXT
        history = [
            ("ai", greeting),
            ("user", "привет, нитро"),
            ("ai", greeting + " " + greeting + " Привет! По Nitro есть варианты."),
            ("ai", greeting + " Привет! По Nitro есть варианты."),
        ]
        cleaned = ai._clean_history(history)
        self.assertEqual(
            cleaned,
            [("user", "привет, нитро"), ("ai", "Привет! По Nitro есть варианты.")],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
