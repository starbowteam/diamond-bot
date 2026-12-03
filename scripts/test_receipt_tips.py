# -*- coding: utf-8 -*-
"""Офлайн-тесты чаевых по чекам — без API-ключа и без сети.

Проверяют:
  · оплата ровно по счёту — обычное подтверждение;
  · оплата больше счёта — это чаевые, бот считает разницу;
  · оплата меньше счёта — по-прежнему отказ;
  · сумма чаевых попадает в подтверждение оплаты и в БД;
  · перевод без счёта (чистые чаевые) благодарит клиента суммой.

Запуск из корня проекта:
    python scripts/test_receipt_tips.py
    python -m unittest scripts.test_receipt_tips -v
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import modules.ai_manager as ai  # noqa: E402


class FakeAuthor:
    id = 42
    display_name = "Клиент"


class FakeMe:
    id = 1


class FakeGuild:
    me = FakeMe()


class FakeChannel:
    id = 777
    guild = FakeGuild()

    def __init__(self):
        self.sent = []

    async def send(self, text=None, **kwargs):
        self.sent.append(text or kwargs.get("embed"))


class FakeAttachment:
    content_type = "image/png"
    filename = "receipt.png"
    size = 1024

    async def read(self):
        return b"fake-image"


class FakeMessage:
    author = FakeAuthor()
    attachments = [FakeAttachment()]

    def __init__(self):
        self.replies = []
        self.reactions = []

    async def add_reaction(self, emoji):
        self.reactions.append(emoji)

    async def remove_reaction(self, emoji, member):
        pass

    async def reply(self, text, mention_author=False):
        self.replies.append(text)


class TipMathTest(unittest.TestCase):
    def test_exact_payment_has_no_tip(self):
        self.assertEqual(ai.receipt_tip(2500, 2500), 0)

    def test_rounding_within_tolerance_is_not_tip(self):
        self.assertEqual(ai.receipt_tip(2500.4, 2500), 0)
        self.assertEqual(ai.receipt_tip("2501", 2500), 0)

    def test_overpayment_is_tip(self):
        self.assertEqual(ai.receipt_tip(2550, 2500), 50)
        self.assertEqual(ai.receipt_tip("2 550 ₽", 2500), 50)

    def test_underpayment_is_not_tip(self):
        self.assertEqual(ai.receipt_tip(2400, 2500), 0)

    def test_unknown_amount_is_not_tip(self):
        self.assertEqual(ai.receipt_tip(None, 2500), 0)
        self.assertEqual(ai.receipt_tip("—", 2500), 0)

    def test_thanks_line_contains_amount(self):
        line = ai.tip_thanks_line(150)
        self.assertIn("150 ₽", line)
        self.assertIn("Чаевые", line)

    def test_no_thanks_line_without_tip(self):
        self.assertEqual(ai.tip_thanks_line(0), "")


class ReceiptVerdictTest(unittest.TestCase):
    def _data(self, amount, doc_type="payment_confirmation"):
        return {"doc_type": doc_type, "amount": amount, "currency": "RUB"}

    def test_exact_amount_ok(self):
        self.assertEqual(ai.check_receipt_amount(self._data(2500), 2500), "ok")

    def test_greater_amount_is_ok_tip(self):
        self.assertEqual(ai.check_receipt_amount(self._data(2550), 2500), "ok_tip")

    def test_smaller_amount_is_mismatch(self):
        self.assertEqual(ai.check_receipt_amount(self._data(2400), 2500), "amount_mismatch")

    def test_invoice_is_rejected(self):
        self.assertEqual(ai.check_receipt_amount(self._data(2500, "invoice"), 2500), "invoice")

    def test_other_document_is_rejected(self):
        self.assertEqual(ai.check_receipt_amount(self._data(2500, "other"), 2500), "not_receipt")

    def test_missing_amount(self):
        self.assertEqual(ai.check_receipt_amount(self._data(None), 2500), "no_amount")

    def test_error(self):
        self.assertEqual(ai.check_receipt_amount({"error": "HTTP 500"}, 2500), "error")


class ReceiptFlowTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.logged = []
        self.captured = {}
        self.updated = {}

        async def fake_log(title, description="", color=0, channel_id=None):
            self.logged.append((title, description))

        def fake_update(channel_id, **kwargs):
            self.updated.update(kwargs)

        async def fake_confirm(channel, message, sess, receipt_att=None, tip=0):
            self.captured["tip"] = tip

        async def fake_reject(channel, message, text, reason, escalate_now=False):
            self.captured["reject"] = (text, reason)

        ai.log_discord = fake_log
        ai.update_session = fake_update
        ai._auto_confirm_receipt = fake_confirm
        ai._receipt_reject = fake_reject

    async def test_overpayment_confirms_with_tip(self):
        async def fake_receipt(att):
            return {"doc_type": "payment_confirmation", "amount": 2650, "model": "test"}

        ai.read_receipt = fake_receipt
        sess = {"invoice_amount": 2500, "user_id": 42, "tip_amount": 0}

        await ai._process_receipt(FakeChannel(), FakeMessage(), sess)

        self.assertEqual(self.captured.get("tip"), 150)
        self.assertIn("+150 ₽", self.logged[0][1])

    async def test_underpayment_is_rejected(self):
        async def fake_receipt(att):
            return {"doc_type": "payment_confirmation", "amount": 2000, "model": "test"}

        ai.read_receipt = fake_receipt
        sess = {"invoice_amount": 2500, "user_id": 42, "tip_amount": 0}

        await ai._process_receipt(FakeChannel(), FakeMessage(), sess)

        self.assertNotIn("tip", self.captured)
        self.assertIn("Сумма в чеке не совпадает", self.captured["reject"][1])

    async def test_standalone_tip_thanks_with_amount(self):
        async def fake_receipt(att):
            return {"doc_type": "payment_confirmation", "amount": 300, "model": "test"}

        ai.read_receipt = fake_receipt
        message = FakeMessage()
        sess = {"escalated": 1, "invoice_amount": 0, "receipt_url": "",
                "tip_amount": 0, "user_id": 42}

        await ai._handle_tip_only(FakeChannel(), message, sess)

        self.assertTrue(message.replies)
        self.assertIn("300 ₽", message.replies[0])
        self.assertEqual(self.updated.get("tip_amount"), 300)
        self.assertEqual(self.logged[0][0], "🎁 Чаевые")

    async def test_random_screenshot_is_ignored(self):
        async def fake_receipt(att):
            return {"doc_type": "other", "amount": None, "model": "test"}

        ai.read_receipt = fake_receipt
        message = FakeMessage()
        sess = {"escalated": 1, "invoice_amount": 0, "receipt_url": "",
                "tip_amount": 0, "user_id": 42}

        await ai._handle_tip_only(FakeChannel(), message, sess)

        self.assertFalse(message.replies)
        self.assertEqual(self.updated, {})


class ReceiptSourceTest(unittest.TestCase):
    def setUp(self):
        self.source = (ROOT / "modules" / "ai_manager.py").read_text(encoding="utf-8")

    def test_tip_column_exists(self):
        self.assertIn('"tip_amount"', self.source)
        self.assertIn("tip_amount INTEGER DEFAULT 0", self.source)

    def test_confirm_thanks_for_tip(self):
        confirm = self.source.split("async def _auto_confirm_receipt", 1)[1].split(
            "async def", 1
        )[0]
        self.assertIn("tip_thanks_line(tip)", confirm)

    def test_tip_only_handler_connected(self):
        on_message = self.source.split("async def on_message", 1)[1].split(
            "def get_user_ai_pref", 1
        )[0]
        self.assertIn("_handle_tip_only", on_message)


if __name__ == "__main__":
    unittest.main(verbosity=2)
