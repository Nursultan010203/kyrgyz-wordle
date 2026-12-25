"""Загружает data/words/*.txt в таблицу words. Можно запускать повторно.

    python -m backend.init_db        (один раз, обновляет таблицы)
    python -m backend.import_words

answers.txt — слова, которые загадываются; guesses.txt — слова, которые
принимаются как попытка. Слова из базы не удаляются: на них ссылаются партии.
Удалённое из answers.txt слово просто перестаёт загадываться.
"""
import re
from pathlib import Path

from backend.database import SessionLocal
from backend.game_logic import RETIRED_WORDS
from backend.models import Word

WORDS_DIR = Path(__file__).resolve().parent.parent / "data" / "words"
# Только буквы, которые есть на клавиатуре игры
VALID = re.compile("[АБВГДЕЖЗИЙКЛМНҢОӨПРСТУҮФХЦЧШЩЫЬЭЮЯ]{5}")


def read_words(name: str) -> set[str]:
    lines = (WORDS_DIR / name).read_text(encoding="utf-8-sig").splitlines()
    words = {line.strip().upper() for line in lines if line.strip()}
    wrong = sorted(w for w in words if not VALID.fullmatch(w))
    if wrong:
        raise SystemExit(f"{name}: not 5 keyboard letters: {', '.join(wrong)}")
    return words - RETIRED_WORDS


def import_words(answers: set[str], guesses: set[str]) -> dict:
    if not answers:
        raise SystemExit("answers.txt is empty")
    with SessionLocal() as db:
        existing = {w.word.upper().strip(): w for w in db.query(Word)}
        changed = 0
        for text, word in existing.items():
            if word.is_answer != (text in answers):
                word.is_answer = text in answers
                changed += 1
        new = sorted((answers | guesses) - existing.keys())
        db.add_all([Word(word=w, is_answer=w in answers) for w in new])
        db.commit()
        return {
            "added": len(new),
            "answer flag changed": changed,
            "answers": db.query(Word).filter(Word.is_answer).count(),
            "total": db.query(Word).count(),
        }


if __name__ == "__main__":
    print(import_words(read_words("answers.txt"), read_words("guesses.txt")))
