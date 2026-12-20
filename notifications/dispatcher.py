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
    if ndb.event_exists(event_id):
        log.info(f"notify dedupe skip type={event_type} user={user_id} event_id={event_id}")
        return False
    try:
        ok = ndb.record_event(event_id, bot_key, int(user_id), event_type, payload)
        if ok:
            log.info(f"notify queued type={event_type} bot={bot_key} user={user_id} event_id={event_id}")
        else:
            log.info(f"notify dedupe db skip type={event_type} user={user_id} event_id={event_id}")
        return ok
    except Exception as e:
        log.warning(f"notify emit failed {event_type} user={user_id}: {e}")
        return False
