# -*- coding: utf-8 -*-
"""Бонус-панель: акция дня."""
from bonus.core import (
    init_bonus_tables,
    announce_deal_change,
    BONUS_CHANNEL_ID,
)


def init_bonus(bot):
    init_bonus_tables()
