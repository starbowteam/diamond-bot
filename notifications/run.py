# -*- coding: utf-8 -*-
import os
import sys
import logging

# allow running as script
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

from notifications.bots import run_bot_sync

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    key = (sys.argv[1] if len(sys.argv) > 1 else "").strip().lower()
    if key not in ("achievements", "giveaways", "clan", "economy"):
        raise SystemExit("Usage: python -m notifications.run <achievements|giveaways|clan|economy>")
    run_bot_sync(key)
