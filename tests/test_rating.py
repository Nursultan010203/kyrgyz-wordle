"""python -m unittest  (из папки проекта; MySQL не нужен)"""
import os
import tempfile
import unittest
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough")

from sqlalchemy import event  # noqa: E402

from backend import daily_word, game_sessions  # noqa: E402
from backend.database import Base, SessionLocal, engine  # noqa: E402
from backend.import_words import import_words, read_words  # noqa: E402
from backend.leaderboard import (  # noqa: E402
    get_daily_leaderboard,
    get_global_leaderboard,
)
from backend.models import Game, User, Word  # noqa: E402
from backend.rating import assign_ranks, compute_stats  # noqa: E402

engine.echo = False


@event.listens_for(engine, "connect")
def _add_rand(conn, _):
    conn.create_function("rand", 0, lambda: 0)


TODAY = date(2026, 12, 25)  # пятница
_counter = iter(range(10**6))


def game(status="won", attempts=3, daily=None, day=TODAY, minute=0):
    n = next(_counter)
    return SimpleNamespace(
        game_id=str(n),
        status=status,
        attempts=attempts,
        daily_date=daily,
        finished_at=None
        if status == "in_progress"
        else datetime(day.year, day.month, day.day, 6, minute),
    )


def ago(n):
    return TODAY - timedelta(days=n)


class RatingRules(unittest.TestCase):
    def test_streak_bonus_grows_and_is_capped(self):
        games = [game(daily=ago(n), day=ago(n)) for n in range(8)]
        stats = compute_stats(games, TODAY)
        self.assertEqual(stats.current_streak, 8)
        self.assertEqual(stats.score, 8 * 60 + 0 + 5 + 10 + 15 + 20 + 25 * 3)

    def test_missed_day_breaks_streak(self):
        stats = compute_stats([game(daily=ago(n)) for n in (0, 2, 3, 4)], TODAY)
        self.assertEqual((stats.current_streak, stats.max_streak), (1, 3))

    def test_streak_alive_until_today_is_played(self):
        yesterday = [game(daily=ago(1)), game(daily=ago(2))]
        self.assertEqual(compute_stats(yesterday, TODAY).current_streak, 2)
        lost = yesterday + [game("lost", 6, daily=TODAY)]
        self.assertEqual(compute_stats(lost, TODAY).current_streak, 0)

    def test_random_games_cannot_be_farmed(self):
        stats = compute_stats([game(attempts=1, minute=i) for i in range(50)], TODAY)
        self.assertEqual(stats.score, 3 * 20)
        self.assertEqual(stats.max_streak, 0)

    def test_random_losses_use_the_daily_quota(self):
        games = [game("lost", 6, minute=i) for i in range(3)] + [game(minute=9)]
        self.assertEqual(compute_stats(games, TODAY).score, 0)

    def test_abandoned_daily_is_a_loss_only_after_its_day(self):
        self.assertEqual(
            compute_stats([game("in_progress", 2, daily=ago(1))], TODAY).played, 1
        )
        for g in (
            game("in_progress", 2, daily=TODAY),
            game("in_progress", 0, daily=ago(1)),
        ):
            self.assertEqual(compute_stats([g], TODAY).played, 0)

    def test_loss_counts_as_seven_attempts(self):
        stats = compute_stats([game(attempts=3), game("lost", 6)], TODAY)
        self.assertEqual((stats.avg_attempts, stats.win_rate), (5.0, 50))

    def test_week_starts_on_monday(self):
        games = [game(daily=ago(4)), game(daily=ago(6))]  # понедельник и суббота
        stats = compute_stats(games, TODAY)
        self.assertEqual((stats.week_score, stats.score), (60, 120))

    def test_ties_share_a_rank(self):
        items = [{"s": 9}, {"s": 9}, {"s": 5}]
        assign_ranks(items, lambda x: x["s"])
        self.assertEqual([x["rank"] for x in items], [1, 1, 3])


class GameFlow(unittest.TestCase):
    def setUp(self):
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        with SessionLocal() as db:
            db.add_all([Word(word=w) for w in ("КИТЕП", "МЕКТЕ", "БАЛАЛ")])
            db.add_all([User(username=u, password_hash="x") for u in ("a", "b")])
            db.commit()
        patcher = patch.object(game_sessions, "get_daily_word", return_value="КИТЕП")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_daily_cannot_be_replayed(self):
        first = game_sessions.start_game(user_id=1)
        won = game_sessions.submit_guess(first["game_id"], "китеп")
        self.assertEqual((won["status"], won["points"]), ("won", 100))
        again = game_sessions.start_game(user_id=1, force_new=True)
        self.assertEqual(again["game_id"], first["game_id"])
        self.assertEqual(again["status"], "won")

    def test_concurrent_daily_start_returns_same_game(self):
        first = game_sessions.start_game(user_id=1)
        real, calls = game_sessions._find_daily, []

        def racing(*args):
            calls.append(1)
            return None if len(calls) == 1 else real(*args)

        with patch.object(game_sessions, "_find_daily", racing):
            second = game_sessions.start_game(user_id=1)
        self.assertEqual(second["game_id"], first["game_id"])

    def test_guests_do_not_share_a_daily_game(self):
        ids = {game_sessions.start_game()["game_id"] for _ in range(2)}
        self.assertEqual(len(ids), 2)

    def test_random_resumes_and_giving_up_is_a_loss(self):
        first = game_sessions.start_game("random", user_id=1)
        game_sessions.submit_guess(first["game_id"], "БАЛАЛ")
        resumed = game_sessions.start_game("random", user_id=1)
        self.assertEqual(resumed["game_id"], first["game_id"])
        fresh = game_sessions.start_game("random", user_id=1, force_new=True)
        self.assertNotEqual(fresh["game_id"], first["game_id"])
        self.assertEqual(
            game_sessions.get_game_state(first["game_id"])["status"], "lost"
        )

    def _add_guess_only_words(self):
        with SessionLocal() as db:
            db.add_all([Word(word=w, is_answer=False) for w in ("КИРЕТ", "ТООЛО")])
            db.commit()

    def test_guess_only_words_are_accepted_but_never_chosen(self):
        self._add_guess_only_words()
        chosen = [daily_word.get_daily_word(ago(-n)) for n in range(6)]
        # Сначала все слова по разу, затем в том же порядке снова
        self.assertEqual(set(chosen[:3]), {"КИТЕП", "МЕКТЕ", "БАЛАЛ"})
        self.assertEqual(chosen[3:], chosen[:3])

        game_id = game_sessions.start_game()["game_id"]
        self.assertEqual(
            game_sessions.submit_guess(game_id, "кирет")["attempts_used"], 1
        )
        self.assertIn("error", game_sessions.submit_guess(game_id, "тооло"))

        with SessionLocal() as db:
            db.query(Word).filter(Word.is_answer).update({"is_answer": False})
            db.commit()
        self.assertIn("error", game_sessions.start_game("random"))

    def test_daily_word_survives_dictionary_changes(self):
        before = daily_word.get_daily_word(TODAY)
        import_words({"СУЛУУ"}, {"СУЛУУ", "КИРЕТ"})
        self.assertEqual(daily_word.get_daily_word(TODAY), before)
        self.assertEqual(daily_word.get_daily_word(ago(-1)), "СУЛУУ")

    def test_import_is_repeatable(self):
        answers, guesses = read_words("answers.txt"), read_words("guesses.txt")
        self.assertLessEqual(answers, guesses)
        first = import_words(answers, guesses)
        self.assertEqual(first["answers"], len(answers))
        again = import_words(answers, guesses)
        self.assertEqual((again["added"], again["answer flag changed"]), (0, 0))

    def test_finishing_a_game_on_a_retired_word(self):
        self._add_guess_only_words()
        with SessionLocal() as db:
            word = db.query(Word).filter(Word.word == "ТООЛО").one()
            db.add(Game(game_id="old", target_word_id=word.id, attempts=0))
            db.commit()
        self.assertEqual(game_sessions.submit_guess("old", "ТООЛО")["status"], "won")

    def test_boards(self):
        a = game_sessions.start_game(user_id=1)["game_id"]
        game_sessions.submit_guess(a, "БАЛАЛ")
        game_sessions.submit_guess(a, "КИТЕП")
        b = game_sessions.start_game(user_id=2)["game_id"]
        game_sessions.submit_guess(b, "КИТЕП")
        # Победа в чексиз режиме не должна попасть в сегодняшнюю таблицу
        r = game_sessions.start_game("random", user_id=1)["game_id"]
        game_sessions.submit_guess(r, "КИТЕП")
        with SessionLocal() as db:
            started = db.get(Game, a)
            started.started_at -= timedelta(seconds=90)
            db.commit()
            user = db.get(User, 1)
            daily = get_daily_leaderboard(limit=1, user=user, db=db)
            total = get_global_leaderboard("score", limit=20, user=user, db=db)
        self.assertEqual(daily["total_winners"], 2)
        self.assertEqual(daily["leaderboard"][0]["username"], "b")
        self.assertEqual(daily["me"]["rank"], 2)
        self.assertGreaterEqual(daily["me"]["duration_seconds"], 90)
        self.assertEqual([x["score"] for x in total["leaderboard"]], [100, 100])


if __name__ == "__main__":
    unittest.main()
