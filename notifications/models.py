# -*- coding: utf-8 -*-
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List

@dataclass
class NotifyAction:
    kind: str  # "buy_promo" | "claim_gift"
    label: str
    payload: Dict[str, Any] = field(default_factory=dict)

@dataclass
class NotifyMessage:
    bot_key: str
    event_type: str
    title: str
    body: str
    fields: List[tuple]  # (name, value)
    color: int = 0x6776679
    action: Optional[NotifyAction] = None

# Event type -> bot key
EVENT_BOT = {
    # achievements
    "buyer_role_up": "achievements",
    "clan_quest_done": "achievements",
    "achievement_unlocked": "achievements",
    "achievement_bonus": "achievements",
    "daily_activity_counted": "achievements",
    "daily_activity_reward": "achievements",
    "daily_activity_streak_lost": "achievements",
    # giveaways
    "giveaway_joined": "giveaways",
    "giveaway_updated": "giveaways",
    "giveaway_won": "giveaways",
    "giveaway_lost": "giveaways",
    "giveaway_ending_soon": "giveaways",
    # clan
    "clan_season_payout": "clan",
    "clan_bonus": "clan",
    "clan_season_status": "clan",
    # economy
    "daily_gift_available": "economy",
    "daily_gift_claimed": "economy",
    "promo_started": "economy",
    "promo_ending_soon": "economy",
    "promo_purchased": "economy",
    "cart_abandoned": "economy",
    "upsell_offer": "economy",
    "dc_credit": "economy",
    "dc_debit": "economy",
    "dc_transfer_sent": "economy",
    "dc_transfer_received": "economy",
    "order_paid": "economy",
    "refund": "economy",
}
