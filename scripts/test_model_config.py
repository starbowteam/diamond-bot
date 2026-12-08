# -*- coding: utf-8 -*-
"""Офлайн-тесты конфигурации моделей (без API-ключа).

Проверяют:
  · провайдер token-shop: диалог — deepseek-v4-flash, чеки — gemini-3.8-flash;
  · OCR-пул существует, отделён от диалогового и используется при проверке чеков;
  · call_llm() перебирает DIALOG_MODELS, а не одну зашитую модель;
  · старой константы LAST_RESORT_MODEL больше нет.

Запуск из корня проекта:
    python scripts/test_model_config.py
    python -m unittest scripts.test_model_config -v
"""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.models import (  # noqa: E402
    ALL_MODELS,
    DIALOG_MODELS,
    OCR_MODELS,
    VISION_MODELS,
    pool,
)

# Модели, которые должны быть в каталоге провайдера token-shop.online.
PROVIDER_MODELS = {
    "deepseek-v4-flash",
    "gemini-3.8-flash",
}


class ModelPoolsTest(unittest.TestCase):
    def setUp(self):
        self.source = (ROOT / "modules" / "consultant.py").read_text(encoding="utf-8")

    def test_catalog_contains_all_provider_models(self):
        self.assertEqual(PROVIDER_MODELS, set(ALL_MODELS))

    @unittest.skipIf(os.getenv("DIALOG_MODELS"), "DIALOG_MODELS переопределён через env")
    def test_dialog_pool_uses_deepseek(self):
        self.assertEqual(DIALOG_MODELS, ["deepseek-v4-flash"])

    @unittest.skipIf(os.getenv("OCR_MODELS"), "OCR_MODELS переопределён через env")
    def test_ocr_pool_uses_gemini(self):
        self.assertEqual(OCR_MODELS, ["gemini-3.8-flash"])

    def test_ocr_pool_is_configured_and_separate(self):
        self.assertTrue(OCR_MODELS)
        self.assertEqual(OCR_MODELS, VISION_MODELS)
        self.assertEqual(OCR_MODELS, pool("ocr"))
        self.assertEqual(OCR_MODELS, pool("vision"))
        self.assertNotEqual(DIALOG_MODELS, OCR_MODELS)

    def test_receipt_reading_uses_ocr_pool(self):
        read_receipt = self.source.split("async def read_receipt", 1)[1].split(
            "def check_receipt_amount", 1
        )[0]
        self.assertIn("active_models(OCR_MODELS)", read_receipt)
        self.assertNotIn("active_models(DIALOG_MODELS)", read_receipt)

    def test_dialog_uses_dialog_pool(self):
        call_llm = self.source.split("async def call_llm", 1)[1].split(
            "async def escalate", 1
        )[0]
        self.assertIn("active_models(DIALOG_MODELS)", call_llm)

    def test_diamond_api_key_is_supported(self):
        self.assertIn('os.getenv("DIAMOND_API")', self.source)
        self.assertIn("https://token-shop.online/v1", self.source)

    def test_dead_models_are_quarantined(self):
        self.assertIn("def mark_model_failed", self.source)
        self.assertIn("def active_models", self.source)
        self.assertIn("COOLDOWN_MODEL_MISSING", self.source)

    def test_last_resort_constant_removed(self):
        self.assertNotIn("LAST_RESORT_MODEL", self.source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
