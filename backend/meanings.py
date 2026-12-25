"""Значения загадываемых слов из data/words/meanings.txt.

Строка файла: слово | перевод | пример. Файл читается при каждом обращении
(он маленький), поэтому правки видны сразу, без перезапуска сервера.
"""
from pathlib import Path

MEANINGS_FILE = (
    Path(__file__).resolve().parent.parent / "data" / "words" / "meanings.txt"
)


def read_meanings() -> dict[str, dict]:
    try:
        lines = MEANINGS_FILE.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError):
        # Без значений игра работает как обычно
        return {}
    meanings = {}
    for line in lines:
        word, _, rest = line.partition("|")
        meaning, _, example = rest.partition("|")
        if word.strip() and meaning.strip():
            meanings[word.strip().upper()] = {
                "meaning": meaning.strip(),
                "example": example.strip(),
            }
    return meanings
