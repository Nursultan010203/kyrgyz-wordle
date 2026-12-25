from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.sql.expression import func

from backend.daily_word import get_daily_word, get_today_date
from backend.database import SessionLocal
from backend.game_logic import check_word, validate_word
from backend.meanings import read_meanings
from backend.models import Game, Guess, Word
from backend.rating import MAX_ATTEMPTS, compute_stats


def _utc_now():
    """Всё время в БД — наивное UTC."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _game_state(db, game):
    guesses = (
        db.query(Guess)
        .filter(Guess.game_id == game.game_id)
        .order_by(Guess.attempt_number)
        .all()
    )
    response = {
        "game_id": game.game_id,
        "mode": "daily" if game.daily_date else "random",
        "daily_date": game.daily_date.isoformat() if game.daily_date else None,
        "status": game.status,
        "attempts_used": game.attempts,
        "attempts_left": MAX_ATTEMPTS - game.attempts,
        "guesses": [
            {
                "word": g.guessed_word,
                "result": g.result,
                "attempt_number": g.attempt_number,
            }
            for g in guesses
        ],
    }
    response.update(_finished_info(db, game))
    return response


def _finished_info(db, game):
    """Слово, его значение и очки — только для завершённой партии."""
    if game.status == "in_progress":
        return {}
    info = {"secret_word": game.target_word.word.upper().strip()}
    info.update(read_meanings().get(info["secret_word"], {}))
    if game.user_id is not None:
        games = db.query(Game).filter(Game.user_id == game.user_id).all()
        stats = compute_stats(games, get_today_date())
        info["points"] = stats.points.get(game.game_id, 0)
        info["total_score"] = stats.score
        info["current_streak"] = stats.current_streak
    return info


def _find_daily(db, user_id, day):
    return (
        db.query(Game)
        .filter(Game.user_id == user_id, Game.daily_date == day)
        .first()
    )


def _claim_guest_daily(db, game_id, user_id, day):
    """Записывает на игрока сегодняшнюю партию, сыгранную им как гость.

    Иначе слово дня можно было бы узнать гостем, а потом войти и угадать
    его с первой попытки.
    """
    game = (
        db.query(Game)
        .filter(
            Game.game_id == game_id,
            Game.user_id.is_(None),
            Game.daily_date == day,
        )
        .with_for_update()
        .first()
    )
    if game is None:
        return None
    game.user_id = user_id
    try:
        db.commit()
    except IntegrityError:
        # У игрока уже появилась партия за сегодня
        db.rollback()
        return _find_daily(db, user_id, day)
    return game


def start_game(
    mode="daily",
    category=None,
    difficulty=None,
    user_id=None,
    force_new=False,
    guest_game_id=None,
):
    """Начать партию или вернуть уже существующую партию игрока.

    Слово дня у зарегистрированного игрока одно на день. В чексиз режиме
    force_new сдаёт текущую партию: если в ней были ходы, это проигрыш.
    guest_game_id — партия до входа; для слова дня она переходит игроку.
    """
    db = SessionLocal()
    try:
        daily_date = None
        if mode == "random":
            if user_id is not None:
                unfinished = (
                    db.query(Game)
                    .filter(
                        Game.user_id == user_id,
                        Game.daily_date.is_(None),
                        Game.status == "in_progress",
                    )
                    .order_by(Game.attempts.desc())
                    .all()
                )
                if unfinished and not force_new:
                    return _game_state(db, unfinished[0])
                for old in unfinished:
                    if old.attempts > 0:
                        old.status = "lost"
                        old.finished_at = _utc_now()
                    else:
                        db.delete(old)

            query = db.query(Word).filter(Word.is_answer)
            if category:
                query = query.filter(Word.category == category)
            if difficulty:
                query = query.filter(Word.difficulty == difficulty)
            word = query.order_by(func.rand()).first()
            if word is None:
                return {"error": "No matching words found"}
        else:
            daily_date = get_today_date()
            if user_id is not None:
                existing = _find_daily(db, user_id, daily_date)
                if existing is None and guest_game_id:
                    existing = _claim_guest_daily(
                        db, guest_game_id, user_id, daily_date
                    )
                if existing is not None:
                    return _game_state(db, existing)

            secret_word = get_daily_word(daily_date).upper().strip()
            word = db.query(Word).filter(Word.word == secret_word).first()

        game = Game(
            game_id=str(uuid4()),
            user_id=user_id,
            target_word_id=word.id,
            attempts=0,
            status="in_progress",
            daily_date=daily_date,
            started_at=_utc_now(),
        )
        db.add(game)
        try:
            db.commit()
        except IntegrityError:
            # Параллельный запрос успел создать сегодняшнюю партию первым
            db.rollback()
            game = _find_daily(db, user_id, daily_date)
            if game is None:
                raise
        return _game_state(db, game)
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
        return _game_state(db, game)
    finally:
        db.close()


def submit_guess(game_id, word):
    db = SessionLocal()
    try:
        # Блокируем строку, чтобы двойной клик не записал две попытки сразу
        game = (
            db.query(Game)
            .filter(Game.game_id == game_id)
            .with_for_update()
            .first()
        )
        if game is None:
            return {"error": "Game not found"}

        if game.status != "in_progress":
            return {"error": "Оюн бүткөн"}

        word = word.upper().strip()
        secret_word = game.target_word.word.upper().strip()
        # Загаданное слово верно всегда, даже если его убрали посреди партии
        if word != secret_word and not validate_word(word):
            return {"error": "Сөз сөздүктө жок"}

        already_tried = (
            db.query(Guess.id)
            .filter(Guess.game_id == game_id, Guess.guessed_word == word)
            .first()
        )
        if already_tried is not None:
            return {"error": "Бул сөз мурун жазылган"}

        result = check_word(secret_word, word)

        now = _utc_now()
        if game.attempts == 0:
            # Время партии идёт от первого хода, а не от открытия страницы
            game.started_at = now
        game.attempts += 1
        db.add(
            Guess(
                game_id=game_id,
                guessed_word=word,
                attempt_number=game.attempts,
                result=result,
            )
        )

        if word == secret_word:
            game.status = "won"
        elif game.attempts >= MAX_ATTEMPTS:
            game.status = "lost"

        if game.status != "in_progress":
            game.finished_at = now

        db.commit()

        return {
            "word": word,
            "result": result,
            "attempts_used": game.attempts,
            "attempts_left": MAX_ATTEMPTS - game.attempts,
            "status": game.status,
            **_finished_info(db, game),
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
