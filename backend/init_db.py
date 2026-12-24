"""Создаёт таблицы и обновляет старую базу. Можно запускать повторно.

    python -m backend.init_db
"""
from sqlalchemy import inspect, text

from backend.database import Base, SessionLocal, engine
from backend.models import Game, Word
from backend.rating import to_local_date


def _mark_old_daily_games(db) -> int:
    """Раньше режим партии не сохранялся. Словом дня считаем первую завершённую
    партию игрока за день, в которой загадано слово этого дня."""
    word_ids = [row.id for row in db.query(Word.id).order_by(Word.id)]
    seen = set()
    games = (
        db.query(Game)
        .filter(Game.user_id.isnot(None), Game.finished_at.isnot(None))
        .order_by(Game.finished_at)
    )
    for game in games.all():
        day = to_local_date(game.finished_at)
        if (game.user_id, day) in seen:
            continue
        if game.target_word_id == word_ids[day.toordinal() % len(word_ids)]:
            game.daily_date = day
            seen.add((game.user_id, day))
    db.commit()
    return len(seen)


def upgrade():
    Base.metadata.create_all(bind=engine)

    columns = {c["name"] for c in inspect(engine).get_columns("games")}
    if "daily_date" not in columns:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE games ADD COLUMN daily_date DATE NULL"))
        with SessionLocal() as db:
            print(f"Old daily games marked: {_mark_old_daily_games(db)}")

    indexes = {i["name"] for i in inspect(engine).get_indexes("games")}
    indexes |= {u["name"] for u in inspect(engine).get_unique_constraints("games")}
    if "uq_games_user_daily" not in indexes:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "CREATE UNIQUE INDEX uq_games_user_daily "
                    "ON games (user_id, daily_date)"
                )
            )


if __name__ == "__main__":
    upgrade()
    print("Database is up to date!")
