"""Почта аккаунта и восстановление пароля."""
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend import mailer, oauth
from backend.account_email import (
    EMAIL_PATTERN,
    find_token,
    normalize_email,
    send_reset,
    send_verification,
    utc_now,
)
from backend.auth import get_current_user, get_db, issue_access_token
from backend.login_limit import client_ip, limit_mail, login_limiter, reject_if
from backend.models import EmailToken, OAuthIdentity, User, UserEmail
from backend.schemas import TokenResponse
from backend.security import hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Account"])


class EmailRequest(BaseModel):
    email: str = Field(max_length=254, pattern=EMAIL_PATTERN)


class SetEmailRequest(EmailRequest):
    password: Optional[str] = Field(default=None, max_length=128)


class TokenRequest(BaseModel):
    token: str = Field(max_length=100)


class ResetRequest(TokenRequest):
    password: str = Field(min_length=8, max_length=128)


def _need_mail():
    if not mailer.is_configured():
        raise HTTPException(status_code=503, detail="Email is not configured")


def _link_expired():
    return HTTPException(status_code=400, detail="Link expired")


@router.get("/options")
def auth_options():
    """Что настроено на сервере: от этого зависят кнопки на сайте."""
    return {
        "google": oauth.is_configured("google"),
        "apple": oauth.is_configured("apple"),
        "email": mailer.is_configured(),
    }


@router.get("/account")
def read_account(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    email = db.get(UserEmail, user.id)
    identities = db.query(OAuthIdentity).filter(OAuthIdentity.user_id == user.id)
    return {
        "email": email.email if email else None,
        "has_password": user.has_password,
        "providers": [i.provider for i in identities],
    }


@router.post("/email", status_code=202)
def set_email(
    data: SetEmailRequest,
    request: Request,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
):
    """Письмо с подтверждением. Адрес привязывается только по ссылке из него."""
    _need_mail()
    if user.has_password:
        # Иначе по чужой открытой сессии можно было бы захватить аккаунт
        ip = client_ip(request)
        reject_if(login_limiter.start(user.id, ip))
        if not verify_password(data.password or "", user.password_hash):
            raise HTTPException(status_code=403, detail="Wrong password")
        login_limiter.success(user.id, ip)
    email = normalize_email(data.email)
    limit_mail(request, email)
    background.add_task(send_verification, user.id, email)
    return {"sent": True}


@router.post("/email/confirm")
def confirm_email(data: TokenRequest, db: Session = Depends(get_db)):
    token = find_token(db, data.token, "verify")
    if token is None:
        raise _link_expired()
    email, user_id = token.email, token.user_id
    current = db.get(UserEmail, user_id)
    if current is None:
        db.add(UserEmail(user_id=user_id, email=email, verified_at=utc_now()))
    else:
        current.email, current.verified_at = email, utc_now()
    # Ссылки, отправленные на прежний адрес, больше не действуют
    db.query(EmailToken).filter(EmailToken.user_id == user_id).delete()
    try:
        db.commit()
    except IntegrityError:
        # Адрес тем временем подтвердил другой игрок
        db.rollback()
        raise _link_expired()
    return {"email": email}


@router.post("/password/forgot", status_code=202)
def forgot_password(
    data: EmailRequest, request: Request, background: BackgroundTasks
):
    """Ответ всегда одинаковый, чтобы нельзя было узнать, чей адрес в базе."""
    _need_mail()
    email = normalize_email(data.email)
    limit_mail(request, email)
    background.add_task(send_reset, email)
    return {"sent": True}


@router.post("/password/reset", response_model=TokenResponse)
def reset_password(data: ResetRequest, db: Session = Depends(get_db)):
    token = find_token(db, data.token, "reset")
    if token is None:
        raise _link_expired()
    user = db.get(User, token.user_id)
    # Вместе с паролем перестают действовать все прежние сессии
    user.password_hash = hash_password(data.password)
    db.query(EmailToken).filter(EmailToken.user_id == user.id).delete()
    db.commit()
    return issue_access_token(user)
