from datetime import datetime
from zoneinfo import ZoneInfo

from backend.database import SessionLocal
from backend.models import Word

TIMEZONE = ZoneInfo("Asia/Bishkek")


def get_today_date():
    return datetime.now(TIMEZONE).date()


def get_daily_word() -> str:
    db = SessionLocal()
    try:
        words = db.query(Word.word).order_by(Word.id).all()
        if not words:
            raise ValueError("Table 'words' in MySQL is empty")

        today = get_today_date()
        word_index = today.toordinal() % len(words)
        return words[word_index][0].upper().strip()
    finally:
        db.close()