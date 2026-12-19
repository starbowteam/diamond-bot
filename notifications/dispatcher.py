# -*- coding: utf-8 -*-
import logging
from typing import Dict, Any, Optional

from notifications.models import EVENT_BOT
from notifications import db as ndb

log = logging.getLogger("dmshop.notify")


def emit(event_type: str, user_id: int, payload: Dict[str, Any], event_id: Optional[str] = None) -> bool:
    """Queue a notification event. Returns True if enqueued (not duplicate)."""
    bot_key = EVENT_BOT.get(event_type)
    if not bot_key:
        raise ValueError(f"Unknown event_type: {event_type}")
    if not user_id:
        return False
    if not event_id:
        # deterministic-ish fallback: caller should pass stable id
        event_id = f"{event_type}:{user_id}:{payload.get('dedupe_key','')}"
    if not payload.get("dedupe_key"):
        pass
    if ndb.event_exists(event_id):
        return False
    try:
        return ndb.record_event(event_id, bot_key, int(user_id), event_type, payload)
    except Exception as e:
        log.warning(f"notify emit failed {event_type} user={user_id}: {e}")
        return False
