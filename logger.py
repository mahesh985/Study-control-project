# logger.py
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
import uuid
import pandas as pd

from otp_manager import generate_otp  # returns (otp, exp)

DB_PATH = Path("study.db")
THRESHOLD_SECONDS = int(os.getenv("STUDY_THRESHOLD_SEC", "60"))  # set 10800 for 3h goal

def _conn():
    return sqlite3.connect(DB_PATH, timeout=5)

def _init_db():
    with _conn() as c:
        c.execute("""
        CREATE TABLE IF NOT EXISTS fact_sessions(
          session_id TEXT PRIMARY KEY,
          day DATE NOT NULL,
          start_ts TEXT NOT NULL,
          end_ts TEXT NOT NULL,
          total_seconds INTEGER NOT NULL,
          active_seconds INTEGER NOT NULL,
          warnings INTEGER NOT NULL,
          completed_flag TEXT NOT NULL,
          otp_code TEXT,
          cumulative_seconds INTEGER NOT NULL,
          status TEXT NOT NULL
        )""")
        c.execute("""
        CREATE TABLE IF NOT EXISTS fact_events(
          event_id TEXT PRIMARY KEY,
          ts_utc TEXT NOT NULL,
          event_type TEXT NOT NULL,
          note TEXT
        )""")
        c.execute("CREATE INDEX IF NOT EXISTS ix_sessions_day ON fact_sessions(day)")

def log_event(event_type: str, note: str | None = None):
    _init_db()
    with _conn() as c:
        c.execute("INSERT INTO fact_events VALUES (?,?,?,?)", (
            str(uuid.uuid4()),
            datetime.now(timezone.utc).isoformat(timespec="seconds"),
            event_type,
            note
        ))

def log_study_session(start_time: datetime,
                      end_time: datetime,
                      total_seconds: int,
                      active_seconds: int,
                      warnings: int,
                      filepath: str | None = "data/Study_Log.xlsx"):
    _init_db()
    day = start_time.date()
    status = "Completed" if active_seconds > 0 else "Unproductive"

    with _conn() as c:
        prev_active = c.execute(
            "SELECT COALESCE(SUM(active_seconds),0) FROM fact_sessions WHERE day=?",
            (day.isoformat(),)
        ).fetchone()[0]
        cumulative_seconds = int(prev_active) + int(active_seconds)

        # Issue at most ONE OTP this session if we crossed a new threshold block
        prev_blocks = int(prev_active) // THRESHOLD_SECONDS
        new_blocks  = int(cumulative_seconds) // THRESHOLD_SECONDS
        blocks_crossed_now = max(0, new_blocks - prev_blocks)

        otp_code = ""
        completed_flag = "No"
        if blocks_crossed_now > 0:
            otp_code, _exp = generate_otp(ttl_minutes=10)
            completed_flag = "Yes"
            log_event("otp_generated", note=f"day={day.isoformat()} blocks_crossed={blocks_crossed_now}")

        # write session row
        c.execute("""INSERT INTO fact_sessions
            (session_id, day, start_ts, end_ts, total_seconds, active_seconds, warnings,
             completed_flag, otp_code, cumulative_seconds, status)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (str(uuid.uuid4()),
             day.isoformat(),
             start_time.isoformat(timespec="seconds"),
             end_time.isoformat(timespec="seconds"),
             int(total_seconds),
             int(active_seconds),
             int(warnings),
             completed_flag,
             otp_code,
             cumulative_seconds,
             status)
        )

    # Optional Excel export (keeps your old sheet flow working)
    if filepath:
        try:
            out = Path(filepath); out.parent.mkdir(parents=True, exist_ok=True)
            with _conn() as c:
                df = pd.read_sql_query("""
                    SELECT
                      day AS "Date",
                      start_ts AS "Start_Time",
                      end_ts AS "End_Time",
                      total_seconds AS "Total_Duration_sec",
                      active_seconds AS "Tracked_Active_Seconds",
                      warnings AS "Warnings_Issued",
                      completed_flag AS "Completed_Flag",
                      otp_code AS "OTP_Generated",
                      cumulative_seconds AS "Cumulative_Seconds",
                      status AS "Status"
                    FROM fact_sessions
                    ORDER BY start_ts ASC
                """, c)
            df.to_excel(out, index=False)
        except PermissionError:
            print(f"Please close the Excel file before saving: {filepath}")

    return otp_code, completed_flag


