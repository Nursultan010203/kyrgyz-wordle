from backend.database import SessionLocal
from backend.models import Word

# Не слова: не принимаются как попытка и не попадают в загадываемые
# (см. import_words). Из таблицы words их не удаляем: на них ссылаются партии.
RETIRED_WORDS = {"ТООЛО"}


def check_word(secret_word, guessed_word):
    secret_word = secret_word.upper()
    guessed_word = guessed_word.upper()

    if len(secret_word) != 5 or len(guessed_word) != 5:
        raise ValueError("Words must contain exactly 5 letters")

    result = ["absent"] * 5
    remaining_letters = {}

    for i in range(5):
        if guessed_word[i] == secret_word[i]:
            result[i] = "correct"
        else:
            letter = secret_word[i]
            remaining_letters[letter] = remaining_letters.get(letter, 0) + 1

    for i in range(5):
        if result[i] == "correct":
            continue

        letter = guessed_word[i]

        if remaining_letters.get(letter, 0) > 0:
            result[i] = "present"
            remaining_letters[letter] -= 1

    return result


def validate_word(word) -> bool:
    word = word.upper().strip()

    if len(word) != 5 or word in RETIRED_WORDS:
        return False

    db = SessionLocal()
    try:
        exists = db.query(Word.id).filter(Word.word == word).first()
        return exists is not None
    finally:
        db.close()