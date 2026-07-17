# otp_manager.py
import random, sqlite3, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB_PATH = Path("study.db")

def _conn(): return sqlite3.connect(DB_PATH, timeout=5)

def init_otp_db():
    with _conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS otp(
            code TEXT PRIMARY KEY,
            created_utc TEXT NOT NULL,
            expires_utc TEXT NOT NULL,
            used INTEGER NOT NULL DEFAULT 0
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS fact_events(
            event_id TEXT PRIMARY KEY,
            ts_utc TEXT NOT NULL,
            event_type TEXT NOT NULL,
            note TEXT
        )""")

def log_event(event_type, note=None):
    with _conn() as c:
        c.execute("INSERT INTO fact_events VALUES (?,?,?,?)",
                  (str(uuid.uuid4()),
                   datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   event_type, note))

def generate_otp(ttl_minutes=10):
    init_otp_db()
    code = f"{random.randint(100000, 999999):06d}"
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=ttl_minutes)
    with _conn() as c:
        c.execute("INSERT INTO otp(code,created_utc,expires_utc,used) VALUES(?,?,?,0)",
                  (code, now.isoformat(timespec="seconds"), exp.isoformat(timespec="seconds")))
    log_event("otp_generated", f"expires_at={exp.isoformat(timespec='seconds')}")
    return code, exp

def verify_otp(code):
    init_otp_db()
    with _conn() as c:
        row = c.execute("SELECT expires_utc, used FROM otp WHERE code=?", (code,)).fetchone()
        if not row: return False, "Invalid OTP."
        expires_utc, used = row
        if used: return False, "OTP already used."
        if datetime.now(timezone.utc) > datetime.fromisoformat(expires_utc):
            return False, "OTP expired."
        c.execute("UPDATE otp SET used=1 WHERE code=?", (code,))
    log_event("otp_verified", f"code={code}")
    return True, "OTP verified."

 
