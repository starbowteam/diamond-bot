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


if __name__ == "__main__":
    unittest.main(verbosity=2)
