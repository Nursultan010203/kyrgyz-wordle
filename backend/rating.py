"""Правила рейтинга. Чистые функции без БД: их используют рейтинг, профиль и игра.

* Күндүн сөзү — основной источник очков: одна партия в день на игрока,
  очки за число попыток + бонус за серию дней подряд.
* Чексиз режим — тренировка: в 5 раз меньше очков и только за первые
  3 завершённые партии в день, поэтому рейтинг нельзя «нафармить».
"""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from backend.daily_word import TIMEZONE

MAX_ATTEMPTS = 6
SCORE_BY_ATTEMPTS = {1: 100, 2: 80, 3: 60, 4: 40, 5: 25, 6: 15}

STREAK_BONUS_PER_DAY = 5
STREAK_BONUS_MAX = 25

RANDOM_DIVISOR = 5
RANDOM_GAMES_PER_DAY = 3

# Проигрыш в среднем числе попыток считается как 7
LOSS_ATTEMPTS = MAX_ATTEMPTS + 1
# Минимум партий для вкладок «жеңиш %» и «аракет»
MIN_GAMES_FOR_AVERAGES = 5


@dataclass
class PlayerStats:
    played: int = 0
    won: int = 0
    score: int = 0
    week_score: int = 0
    win_rate: int = 0
    avg_attempts: float | None = None
    current_streak: int = 0
    max_streak: int = 0
    points: dict[str, int] = field(default_factory=dict)  # game_id -> очки


def to_local_date(utc_naive: datetime | None) -> date | None:
    """Наивное UTC-время из БД -> дата в Бишкеке."""
    if utc_naive is None:
        return None
    return utc_naive.replace(tzinfo=timezone.utc).astimezone(TIMEZONE).date()


def effective_status(game, today: date) -> str:
    """Начатая, но брошенная игра прошлого дня считается проигрышем."""
    if (
        game.status == "in_progress"
        and game.daily_date is not None
        and game.daily_date < today
        and game.attempts > 0
    ):
        return "lost"
    return game.status


def daily_points(attempts: int, streak: int) -> int:
    bonus = min(max(streak - 1, 0) * STREAK_BONUS_PER_DAY, STREAK_BONUS_MAX)
    return SCORE_BY_ATTEMPTS.get(attempts, 0) + bonus


def random_points(attempts: int) -> int:
    return SCORE_BY_ATTEMPTS.get(attempts, 0) // RANDOM_DIVISOR


def compute_stats(games, today: date) -> PlayerStats:
    """Статистика одного игрока по всем его партиям (в любом порядке)."""
    stats = PlayerStats()
    finished = [
        (game, status)
        for game in games
        if (status := effective_status(game, today)) in ("won", "lost")
    ]

    # Серия — календарные дни подряд с угаданным словом дня
    streak_on = {}
    for day in sorted(
        g.daily_date for g, s in finished if g.daily_date and s == "won"
    ):
        streak_on[day] = streak_on.get(day - timedelta(days=1), 0) + 1
    stats.max_streak = max(streak_on.values(), default=0)

    lost_today = any(g.daily_date == today and s == "lost" for g, s in finished)
    if not lost_today:
        # сегодня ещё можно сыграть, поэтому вчерашняя серия пока жива
        stats.current_streak = streak_on.get(
            today, streak_on.get(today - timedelta(days=1), 0)
        )

    week_start = today - timedelta(days=today.weekday())
    random_count = defaultdict(int)
    attempts_sum = 0

    finished.sort(key=lambda item: item[0].finished_at or datetime.min)
    for game, status in finished:
        won = status == "won"
        stats.played += 1
        stats.won += won
        attempts_sum += game.attempts if won else LOSS_ATTEMPTS

        points = 0
        if game.daily_date is not None:
            day = game.daily_date
            if won:
                points = daily_points(game.attempts, streak_on[day])
        else:
            day = to_local_date(game.finished_at)
            random_count[day] += 1
            if won and random_count[day] <= RANDOM_GAMES_PER_DAY:
                points = random_points(game.attempts)

        stats.points[game.game_id] = points
        stats.score += points
        if day is not None and day >= week_start:
            stats.week_score += points

    if stats.played:
        stats.win_rate = round(stats.won * 100 / stats.played)
        stats.avg_attempts = round(attempts_sum / stats.played, 2)
    return stats


def assign_ranks(items: list, key) -> None:
    """Места с учётом ничьих: 1, 1, 3. Список уже отсортирован по key."""
    previous = None
    for index, item in enumerate(items, start=1):
        current = key(item)
        item["rank"] = (
            items[index - 2]["rank"] if index > 1 and current == previous else index
        )
        previous = current
