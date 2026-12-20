import os
import sqlite3

DB = os.getenv("NOTIFY_DB_PATH") or os.path.join("data", "notify_bot.db")
if not os.path.exists(DB):
    print(f"no db: {DB}")
    raise SystemExit(0)

c = sqlite3.connect(DB)
row = c.execute("SELECT COUNT(*) FROM notify_deliveries WHERE status='pending'").fetchone()
pending = int(row[0] if row else 0)
c.execute("UPDATE notify_deliveries SET status='skipped', error='manual_clear_script' WHERE status='pending'")
c.commit()
print(f"cleared_pending={pending} db={DB}")
