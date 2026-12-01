"""Small SQLite store for sentiment trend history across app sessions."""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

DB_PATH = Path(__file__).parent / "data" / "finpulse_history.sqlite3"
IST = ZoneInfo("Asia/Kolkata")


def _display_time_ist(timestamp):
    """Keep timestamps stored in UTC and format chart labels in Indian Standard Time."""
    parsed = datetime.fromisoformat(timestamp)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(IST).strftime("%d %b %H:%M:%S IST")


def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.execute("""CREATE TABLE IF NOT EXISTS sentiment_snapshots (
        id INTEGER PRIMARY KEY,
        ticker TEXT NOT NULL,
        source TEXT NOT NULL,
        timestamp TEXT NOT NULL,
        polarity REAL NOT NULL
    )""")
    connection.execute("CREATE INDEX IF NOT EXISTS idx_snapshots_lookup ON sentiment_snapshots(ticker, source, id)")
    return connection


def save_snapshot(ticker, source, polarity):
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _connect() as db:
        db.execute("INSERT INTO sentiment_snapshots(ticker, source, timestamp, polarity) VALUES (?, ?, ?, ?)", (ticker, source, timestamp, polarity))
        db.execute("""DELETE FROM sentiment_snapshots WHERE ticker=? AND source=? AND id NOT IN
                    (SELECT id FROM sentiment_snapshots WHERE ticker=? AND source=? ORDER BY id DESC LIMIT 120)""",
                   (ticker, source, ticker, source))
    return timestamp


def load_history(ticker, source, limit=120):
    with _connect() as db:
        rows = db.execute("SELECT timestamp, polarity FROM sentiment_snapshots WHERE ticker=? AND source=? ORDER BY id DESC LIMIT ?", (ticker, source, limit)).fetchall()
    return [{"time": _display_time_ist(timestamp), "polarity": polarity} for timestamp, polarity in reversed(rows)]
