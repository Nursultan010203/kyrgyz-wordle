import secrets
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from backend.database import SessionLocal
from backend.models import DailyWord, Word

TIMEZONE = ZoneInfo("Asia/Bishkek")


def get_today_date():
    return datetime.now(TIMEZONE).date()


def _choose_word_id(db) -> int:
    """Случайное слово, которого ещё не было; когда прошли все — самое давнее."""
    unused = (
        db.query(Word.id)
        .filter(Word.is_answer, Word.id.notin_(db.query(DailyWord.word_id)))
        .all()
    )
    if unused:
        return secrets.choice(unused).id

    oldest = (
        db.query(Word.id)
        .join(DailyWord, DailyWord.word_id == Word.id)
        .filter(Word.is_answer)
        .group_by(Word.id)
        .order_by(func.max(DailyWord.date))
        .first()
    )
    if oldest is None:
        raise ValueError("No answer words: run python -m backend.import_words")
    return oldest.id


def get_daily_word(day=None) -> str:
    """Слово дня. Выбирается один раз и записывается в daily_words, поэтому
    изменения словаря не меняют уже начавшийся день."""
    day = day or get_today_date()
    db = SessionLocal()
    try:
        entry = db.get(DailyWord, day)
        if entry is None:
            db.add(DailyWord(date=day, word_id=_choose_word_id(db)))
            try:
                db.commit()
            except IntegrityError:
                # Параллельный запрос выбрал слово первым
                db.rollback()
            entry = db.get(DailyWord, day)
        return entry.word.word.upper().strip()
    finally:
        db.close()
