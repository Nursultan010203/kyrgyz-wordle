from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from backend.auth import get_current_user, get_db
from backend.models import Game, User

router = APIRouter(
    prefix="/api/profile",
    tags=["Profile"]
)

MAX_ATTEMPTS = 6
RECENT_LIMIT = 10


@router.get("")
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Считаем только завершённые партии этого пользователя
    games = (
        db.query(Game)
        .options(joinedload(Game.target_word))
        .filter(
            Game.user_id == current_user.id,
            Game.status.in_(["won", "lost"]),
        )
        .order_by(Game.finished_at.asc(), Game.started_at.asc())
        .all()
    )

    played = len(games)
    won = sum(1 for g in games if g.status == "won")

    # Серии побед
    streak = 0
    max_streak = 0
    for g in games:
        if g.status == "won":
            streak += 1
            max_streak = max(max_streak, streak)
        else:
            streak = 0
    current_streak = streak

    # Распределение побед по числу попыток
    distribution = {str(i): 0 for i in range(1, MAX_ATTEMPTS + 1)}
    for g in games:
        if g.status == "won" and 1 <= g.attempts <= MAX_ATTEMPTS:
            distribution[str(g.attempts)] += 1

    recent = [
        {
            "status": g.status,
            "attempts": g.attempts,
            "word": g.target_word.word if g.target_word else "",
            "date": g.finished_at.date().isoformat() if g.finished_at else None,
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
        "played": played,
        "won": won,
        "win_rate": round(won * 100 / played) if played else 0,
        "current_streak": current_streak,
        "max_streak": max_streak,
        "distribution": distribution,
        "recent": recent,
    }
