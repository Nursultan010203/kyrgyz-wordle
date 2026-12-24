from collections import defaultdict
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.auth import get_db, get_optional_user
from backend.daily_word import get_today_date
from backend.models import Game, User
from backend.rating import (
    MIN_GAMES_FOR_AVERAGES,
    assign_ranks,
    compute_stats,
)

router = APIRouter(
    prefix="/api/leaderboard",
    tags=["Leaderboard"],
)

SORT_KEYS = {
    "score": lambda x: (-x["score"], -x["won"]),
    "week": lambda x: (-x["week_score"], -x["score"]),
    "wins": lambda x: (-x["won"], -x["score"]),
    "win_rate": lambda x: (-x["win_rate"], -x["played"]),
    "max_streak": lambda x: (-x["max_streak"], -x["current_streak"]),
    "avg_attempts": lambda x: (x["avg_attempts"], -x["played"]),
}

# Кто попадает на вкладку
ELIGIBLE = {
    "score": lambda x: x["score"] > 0,
    "week": lambda x: x["week_score"] > 0,
    "wins": lambda x: x["won"] > 0,
    "win_rate": lambda x: x["played"] >= MIN_GAMES_FOR_AVERAGES,
    "max_streak": lambda x: x["max_streak"] > 0,
    "avg_attempts": lambda x: x["played"] >= MIN_GAMES_FOR_AVERAGES,
}


def _page(items: list[dict], limit: int, user: Optional[User]) -> dict:
    """Верх таблицы + строка самого игрока, даже если он ниже лимита."""
    me = None
    if user is not None:
        me = next((x for x in items if x["username"] == user.username), None)
    return {"leaderboard": items[:limit], "me": me}


@router.get("")
def get_global_leaderboard(
    sort_by: Literal[
        "score", "week", "wins", "win_rate", "max_streak", "avg_attempts"
    ] = "score",
    limit: int = Query(default=20, ge=1, le=100),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(
            User.username,
            Game.game_id,
            Game.status,
            Game.attempts,
            Game.daily_date,
            Game.finished_at,
        )
        .join(Game, Game.user_id == User.id)
        .all()
    )

    games_by_user = defaultdict(list)
    for row in rows:
        games_by_user[row.username].append(row)

    today = get_today_date()
    items = []
    for username, games in games_by_user.items():
        stats = compute_stats(games, today)
        items.append(
            {
                "username": username,
                "score": stats.score,
                "week_score": stats.week_score,
                "played": stats.played,
                "won": stats.won,
                "win_rate": stats.win_rate,
                "current_streak": stats.current_streak,
                "max_streak": stats.max_streak,
                "avg_attempts": stats.avg_attempts,
            }
        )

    key = SORT_KEYS[sort_by]
    items = [x for x in items if ELIGIBLE[sort_by](x)]
    items.sort(key=lambda x: (key(x), x["username"].lower()))
    assign_ranks(items, key)

    return {
        "sort_by": sort_by,
        "min_games": MIN_GAMES_FOR_AVERAGES,
        "total_players": len(items),
        **_page(items, limit, user),
    }


@router.get("/daily")
def get_daily_leaderboard(
    limit: int = Query(default=20, ge=1, le=100),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Кто сегодня угадал слово дня: сначала попытки, потом время."""
    today = get_today_date()
    winners = (
        db.query(User.id, User.username, Game.attempts, Game.started_at, Game.finished_at)
        .join(Game, Game.user_id == User.id)
        .filter(Game.daily_date == today, Game.status == "won")
        .all()
    )

    # Очки зависят от серии, поэтому нужны и прошлые партии победителей
    history = defaultdict(list)
    if winners:
        for game in db.query(Game).filter(
            Game.user_id.in_([w.id for w in winners]),
            Game.daily_date.isnot(None),
        ):
            history[game.user_id].append(game)

    items = []
    for w in winners:
        stats = compute_stats(history[w.id], today)
        today_game = next(g for g in history[w.id] if g.daily_date == today)
        items.append(
            {
                "username": w.username,
                "attempts": w.attempts,
                "score": stats.points[today_game.game_id],
                "duration_seconds": max(
                    0, int((w.finished_at - w.started_at).total_seconds())
                ),
            }
        )

    def key(x):
        return (x["attempts"], x["duration_seconds"])

    items.sort(key=lambda x: (key(x), x["username"].lower()))
    assign_ranks(items, key)

    return {
        "date": today.isoformat(),
        "total_winners": len(items),
        **_page(items, limit, user),
    }
