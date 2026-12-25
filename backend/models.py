
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    Integer,
    String,
    DateTime,
    ForeignKey,
    JSON,
    UniqueConstraint,
    func,
    true
)
from sqlalchemy.orm import relationship

from backend.database import Base


# Вместо хеша у аккаунтов, созданных через Google или Apple
NO_PASSWORD = "!"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    games = relationship("Game", back_populates="user")

    @property
    def has_password(self) -> bool:
        return self.password_hash != NO_PASSWORD


class OAuthIdentity(Base):
    """Аккаунт Google или Apple, привязанный к игроку"""
    __tablename__ = "oauth_identities"
    __table_args__ = (
        UniqueConstraint("user_id", "provider", name="uq_oauth_user_provider"),
    )

    provider = Column(String(10), primary_key=True)
    # Постоянный id у провайдера; email для этого не годится, он меняется.
    # Google различает регистр, а обычное сравнение MySQL — нет
    subject = Column(
        String(255).with_variant(String(255, collation="utf8mb4_bin"), "mysql"),
        primary_key=True,
    )
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, server_default=func.now())


class UserEmail(Base):
    """Подтверждённая почта игрока; неподтверждённые сюда не попадают"""
    __tablename__ = "user_emails"

    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    email = Column(String(254), unique=True, nullable=False)
    verified_at = Column(DateTime, nullable=False)

    user = relationship("User")


class EmailToken(Base):
    """Одноразовые ссылки из писем"""
    __tablename__ = "email_tokens"

    token_hash = Column(String(64), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    email = Column(String(254), nullable=False)
    purpose = Column(String(10), nullable=False)
    expires_at = Column(DateTime, nullable=False)


class Word(Base):
    __tablename__ = "words"

    id = Column(Integer, primary_key=True, index=True)
    word = Column(String(10), unique=True, nullable=False)
    difficulty = Column(String(20))
    category = Column(String(50))
    # True — слово загадывается, False — только принимается как попытка
    is_answer = Column(
        Boolean, nullable=False, default=True, server_default=true()
    )

    games = relationship("Game", back_populates="target_word")


class DailyWord(Base):
    """Календарь слов дня"""
    __tablename__ = "daily_words"

    date = Column(Date, primary_key=True)
    word_id = Column(Integer, ForeignKey("words.id"), nullable=False)

    word = relationship("Word")


class Game(Base):
    __tablename__ = "games"
    # Слово дня — одна партия в день на игрока (у гостей user_id = NULL)
    __table_args__ = (
        UniqueConstraint("user_id", "daily_date", name="uq_games_user_daily"),
    )

    game_id = Column(String(36), primary_key=True)

    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    target_word_id = Column(Integer, ForeignKey("words.id"), nullable=False)

    attempts = Column(Integer, default=0, nullable=False)
    status = Column(String(20), default="in_progress", nullable=False)

    # Дата слова дня; NULL — чексиз режим
    daily_date = Column(Date, nullable=True)

    # Время первого хода и конца партии, UTC
    started_at = Column(DateTime, server_default=func.now())
    finished_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="games")
    target_word = relationship("Word", back_populates="games")
    guesses = relationship(
        "Guess",
        back_populates="game",
        cascade="all, delete-orphan"
    )


class Guess(Base):
    __tablename__ = "guesses"

    id = Column(Integer, primary_key=True, index=True)

    game_id = Column(
        String(36),
        ForeignKey("games.game_id"),
        nullable=False
    )

    guessed_word = Column(String(10), nullable=False)
    attempt_number = Column(Integer, nullable=False)
    result = Column(JSON, nullable=False)

    created_at = Column(DateTime, server_default=func.now())

    game = relationship("Game", back_populates="guesses")
