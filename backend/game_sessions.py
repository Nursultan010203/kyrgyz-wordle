from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.sql.expression import func

from backend.daily_word import get_daily_word
from backend.database import SessionLocal
from backend.game_logic import check_word, validate_word
from backend.models import Game, Guess, Word


def start_game(mode="daily", category=None, difficulty=None, user_id=None):
    db = SessionLocal()
    try:
        if mode == "random":
            query = db.query(Word)
            if category:
                query = query.filter(Word.category == category)
            if difficulty:
                query = query.filter(Word.difficulty == difficulty)
            word = query.order_by(func.rand()).first()
            if word is None:
                return {"error": "No matching words found"}
        else:
            secret_word = get_daily_word().upper().strip()
            word = db.query(Word).filter(Word.word == secret_word).first()
            if word is None:
                word = Word(word=secret_word)
                db.add(word)
                db.flush()

        game_id = str(uuid4())
        game = Game(
            game_id=game_id,
            user_id=user_id,
            target_word_id=word.id,
            attempts=0,
            status="in_progress",
        )
        db.add(game)
        db.commit()

        return {
            "game_id": game_id,
            "attempts_left": 6,
            "status": "in_progress",
            "mode": mode,
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_game_state(game_id):
    db = SessionLocal()
    try:
        game = db.query(Game).filter(Game.game_id == game_id).first()
        if game is None:
            return {"error": "Game not found"}

        guesses = (
            db.query(Guess)
            .filter(Guess.game_id == game_id)
            .order_by(Guess.attempt_number)
            .all()
        )

        response = {
            "game_id": game.game_id,
            "status": game.status,
            "attempts_used": game.attempts,
            "attempts_left": 6 - game.attempts,
            "guesses": [
                {
                    "word": g.guessed_word,
                    "result": g.result,
                    "attempt_number": g.attempt_number,
                }
                for g in guesses
            ],
        }

        if game.status != "in_progress":
            response["secret_word"] = game.target_word.word

        return response
    finally:
        db.close()


def submit_guess(game_id, word):
    db = SessionLocal()
    try:
        game = db.query(Game).filter(Game.game_id == game_id).first()
        if game is None:
            return {"error": "Game not found"}

        if game.status != "in_progress":
            return {"error": "Game is already finished"}

        word = word.upper().strip()
        if not validate_word(word):
            return {"error": "Сөз сөздүктө жок"}

        already_tried = (
            db.query(Guess.id)
            .filter(Guess.game_id == game_id, Guess.guessed_word == word)
            .first()
        )
        if already_tried is not None:
            return {"error": "Бул сөз мурун жазылган"}

        secret_word = game.target_word.word.upper().strip()
        result = check_word(secret_word, word)

        game.attempts += 1
        guess = Guess(
            game_id=game_id,
            guessed_word=word,
            attempt_number=game.attempts,
            result=result,
        )
        db.add(guess)

        if word == secret_word:
            game.status = "won"
        elif game.attempts >= 6:
            game.status = "lost"

        if game.status != "in_progress":
            game.finished_at = datetime.now(timezone.utc)

        db.commit()

        response = {
            "word": word,
            "result": result,
            "attempts_used": game.attempts,
            "attempts_left": 6 - game.attempts,
            "status": game.status,
        }
        if game.status != "in_progress":
            response["secret_word"] = secret_word

        return response
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
