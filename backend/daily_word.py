from datetime import datetime
from zoneinfo import ZoneInfo

from backend.database import SessionLocal
from backend.game_logic import RETIRED_WORDS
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
        # Убранное слово заменяем следующим, чтобы не сдвигать остальные дни
        for offset in range(len(words)):
            word = words[(word_index + offset) % len(words)][0].upper().strip()
            if word not in RETIRED_WORDS:
                return word
        raise ValueError("Table 'words' has no playable words")
    finally:
        db.close()