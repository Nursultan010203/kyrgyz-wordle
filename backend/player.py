from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from backend.auth import get_current_user, get_db
from backend.daily_word import get_today_date
from backend.models import Game, User
from backend.rating import MAX_ATTEMPTS, compute_stats, to_local_date

router = APIRouter(
    prefix="/api/profile",
    tags=["Profile"]
)

RECENT_LIMIT = 10


@router.get("")
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    today = get_today_date()
    all_games = (
        db.query(Game)
        .options(joinedload(Game.target_word))
        .filter(Game.user_id == current_user.id)
        .all()
    )
    stats = compute_stats(all_games, today)
    games = [g for g in all_games if g.status in ("won", "lost")]
    games.sort(key=lambda g: g.finished_at)

    # Распределение побед по числу попыток
    distribution = {str(i): 0 for i in range(1, MAX_ATTEMPTS + 1)}
    for g in games:
        if g.status == "won" and 1 <= g.attempts <= MAX_ATTEMPTS:
            distribution[str(g.attempts)] += 1

    recent = [
        {
            "status": g.status,
            "mode": "daily" if g.daily_date else "random",
            "points": stats.points[g.game_id],
            "attempts": g.attempts,
            "word": g.target_word.word if g.target_word else "",
            "date": to_local_date(g.finished_at).isoformat(),
        }
        for g in reversed(games[-RECENT_LIMIT:])
    ]

    return {
        "username": current_user.username,
        "member_since": (
            current_user.created_at.date().isoformat()
            if current_user.created_at
            else None
        ),
        "score": stats.score,
        "week_score": stats.week_score,
        "played": stats.played,
        "won": stats.won,
        "win_rate": stats.win_rate,
        "current_streak": stats.current_streak,
        "max_streak": stats.max_streak,
        "distribution": distribution,
        "recent": recent,
    }
