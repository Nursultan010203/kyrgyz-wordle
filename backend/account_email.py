"""Почта аккаунта и одноразовые ссылки из писем.

В базе лежит только SHA-256 от токена: утечка базы не даёт рабочих ссылок.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from backend.database import SessionLocal
from backend.mailer import public_url, send_mail_quietly
from backend.models import EmailToken, User, UserEmail

# Только ASCII: MySQL считает похожие буквы (a и á) одинаковыми, и письмо
# для сброса могло бы уйти на чужой, похожий адрес
EMAIL_PATTERN = r"^\s*[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)+\s*$"

LIFETIME = {"verify": timedelta(hours=24), "reset": timedelta(minutes=30)}


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_token(db, user_id: int, email: str, purpose: str) -> str:
    now = utc_now()
    db.query(EmailToken).filter(
        (EmailToken.expires_at < now)
        | ((EmailToken.user_id == user_id) & (EmailToken.purpose == purpose))
    ).delete(synchronize_session=False)
    token = secrets.token_urlsafe(32)
    db.add(
        EmailToken(
            token_hash=_hash(token),
            user_id=user_id,
            email=email,
            purpose=purpose,
            expires_at=now + LIFETIME[purpose],
        )
    )
    db.commit()
    return token


def find_token(db, token: str, purpose: str):
    return (
        db.query(EmailToken)
        .filter(
            EmailToken.token_hash == _hash(token),
            EmailToken.purpose == purpose,
            EmailToken.expires_at >= utc_now(),
        )
        .with_for_update()
        .first()
    )


def send_verification(user_id: int, email: str) -> None:
    """Фоновая задача: письмо с подтверждением адреса."""
    with SessionLocal() as db:
        user = db.get(User, user_id)
        owner = db.query(UserEmail).filter(UserEmail.email == email).first()
        if user is None:
            return
        if owner is not None:
            # Игроку на сайте не говорим, что адрес занят; знает только владелец
            send_mail_quietly(
                email,
                "Кыргыз Wordle: бул дарек мурунтан байланган",
                "Саламатсызбы!\n\n"
                f"Бул email «{owner.user.username}» аккаунтуна мурунтан байланган.\n"
                "Эгер сиз эч нерсе сурабасаңыз, бул катка көңүл бурбаңыз.\n",
            )
            return
        username = user.username
        token = issue_token(db, user_id, email, "verify")
    send_mail_quietly(
        email,
        "Кыргыз Wordle: email дарегиңизди ырастаңыз",
        f"Саламатсызбы, {username}!\n\n"
        "Дарегиңизди ырастоо үчүн шилтемени ачыңыз (24 саат жарактуу):\n"
        f"{public_url()}/#verify={token}\n\n"
        "Эгер бул сиз эмес болсоңуз, катка көңүл бурбаңыз.\n",
    )


def send_reset(email: str) -> None:
    """Фоновая задача: письмо для сброса, если адрес подтверждён."""
    with SessionLocal() as db:
        owner = db.query(UserEmail).filter(UserEmail.email == email).first()
        if owner is None:
            return
        username, address = owner.user.username, owner.email
        token = issue_token(db, owner.user_id, address, "reset")
    send_mail_quietly(
        address,
        "Кыргыз Wordle: сырсөздү калыбына келтирүү",
        f"Саламатсызбы, {username}!\n\n"
        "Жаңы сырсөз коюу үчүн шилтемени ачыңыз (30 мүнөт жарактуу):\n"
        f"{public_url()}/#reset={token}\n\n"
        "Эгер сиз сурабасаңыз, катка көңүл бурбаңыз: сырсөз өзгөрбөйт.\n",
    )
