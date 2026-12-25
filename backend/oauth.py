"""Вход через Google и Apple (OpenID Connect, authorization code).

Браузер уходит к провайдеру и возвращается на /callback. Токен игры не
попадает в адрес страницы: callback кладёт подписанный результат в
httpOnly-cookie, и сайт обменивает его через /finish.
"""
import base64
import hashlib
import importlib.util
import json
import logging
import os
import secrets
import time
import urllib.error
import urllib.request
from typing import Literal, Optional
from urllib.parse import urlencode

import jwt
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.account_email import normalize_email, utc_now
from backend.auth import get_db, get_optional_user, issue_access_token
from backend.mailer import public_url
from backend.models import NO_PASSWORD, OAuthIdentity, User, UserEmail
from backend.security import SECRET_KEY

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth/oauth", tags=["Google and Apple"])

Provider = Literal["google", "apple"]

STATE_COOKIE = "kw_oauth_state"
RESULT_COOKIE = "kw_oauth_result"
COOKIE_PATH = "/api/auth/oauth"
LIFETIME = 10 * 60

SETTINGS = {
    "google": ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"),
    "apple": (
        "APPLE_CLIENT_ID",
        "APPLE_TEAM_ID",
        "APPLE_KEY_ID",
        "APPLE_PRIVATE_KEY_FILE",
    ),
}
ISSUERS = {
    "google": ("https://accounts.google.com", "accounts.google.com"),
    "apple": ("https://appleid.apple.com",),
}
AUTHORIZE_URL = {
    "google": "https://accounts.google.com/o/oauth2/v2/auth",
    "apple": "https://appleid.apple.com/auth/authorize",
}
TOKEN_URL = {
    "google": "https://oauth2.googleapis.com/token",
    "apple": "https://appleid.apple.com/auth/token",
}


class OAuthError(Exception):
    pass


def is_configured(provider: str) -> bool:
    if not all(os.getenv(name) for name in SETTINGS[provider]):
        return False
    if provider == "apple":
        # Apple не принимает http и требует подпись ES256
        return public_url().startswith("https://") and bool(
            importlib.util.find_spec("cryptography")
        )
    return True


def _callback_url(provider):
    return f"{public_url()}{COOKIE_PATH}/{provider}/callback"


def _seal(kind: str, data: dict) -> str:
    return jwt.encode(
        {**data, "kind": kind, "exp": int(time.time()) + LIFETIME},
        SECRET_KEY,
        algorithm="HS256",
    )


def _open(kind: str, value: Optional[str]) -> Optional[dict]:
    try:
        data = jwt.decode(value or "", SECRET_KEY, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        return None
    return data if data.get("kind") == kind else None


def _set_cookie(response, name, value):
    response.set_cookie(
        name,
        value,
        max_age=LIFETIME,
        path=COOKIE_PATH,
        httponly=True,
        samesite="lax",
        secure=public_url().startswith("https://"),
    )


def _client_secret(provider):
    if provider == "google":
        return os.environ["GOOGLE_CLIENT_SECRET"]
    with open(os.environ["APPLE_PRIVATE_KEY_FILE"], encoding="utf-8") as file:
        key = file.read()
    now = int(time.time())
    return jwt.encode(
        {
            "iss": os.environ["APPLE_TEAM_ID"],
            "iat": now,
            "exp": now + 5 * 60,
            "aud": "https://appleid.apple.com",
            "sub": os.environ["APPLE_CLIENT_ID"],
        },
        key,
        algorithm="ES256",
        headers={"kid": os.environ["APPLE_KEY_ID"]},
    )


def _post_form(url: str, data: dict) -> dict:
    request = urllib.request.Request(url, data=urlencode(data).encode())
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.load(response)
    except urllib.error.HTTPError as err:
        # Тело ошибки: {"error": "invalid_client"} — без него причину не найти
        raise OAuthError(f"token endpoint {err.code}: {err.read(500)!r}") from err
    except (OSError, ValueError) as err:
        raise OAuthError(f"token endpoint: {err}") from err


def fetch_claims(provider: str, code: str, state: dict) -> dict:
    """Меняет код на данные пользователя и проверяет, что они для нас."""
    client_id = os.environ[SETTINGS[provider][0]]
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "client_id": client_id,
        "client_secret": _client_secret(provider),
        "redirect_uri": _callback_url(provider),
    }
    if provider == "google":
        data["code_verifier"] = state["verifier"]
    answer = _post_form(TOKEN_URL[provider], data)
    try:
        # Подпись не проверяем: токен получен прямо от провайдера по HTTPS
        # (OpenID Connect Core, 3.1.3.7, п. 6)
        claims = jwt.decode(
            answer.get("id_token") or "", options={"verify_signature": False}
        )
    except jwt.InvalidTokenError as err:
        raise OAuthError(f"bad id_token: {err}") from err
    if (
        claims.get("iss") not in ISSUERS[provider]
        or claims.get("aud") != client_id
        or not isinstance(claims.get("exp"), (int, float))
        or claims["exp"] < time.time()
        or claims.get("nonce") != state["nonce"]
        or not claims.get("sub")
    ):
        raise OAuthError("id_token claims do not match")
    return claims


def _verified_email(claims) -> Optional[str]:
    if claims.get("email") and claims.get("email_verified") in (True, "true"):
        email = normalize_email(claims["email"])
        return email if email.isascii() and len(email) <= 254 else None
    return None


def _google_owns_email(claims) -> bool:
    """Только для Gmail и доменов Workspace Google ручается за владельца."""
    email = _verified_email(claims)
    return bool(email) and (email.endswith("@gmail.com") or bool(claims.get("hd")))


def _back(outcome: str) -> RedirectResponse:
    response = RedirectResponse(f"{public_url()}/#auth={outcome}", status_code=303)
    response.delete_cookie(STATE_COOKIE, path=COOKIE_PATH)
    return response


@router.post("/{provider}/start")
def start(
    provider: Provider,
    response: Response,
    user: Optional[User] = Depends(get_optional_user),
):
    """Адрес страницы входа. С токеном игрока — привязка к его аккаунту."""
    if not is_configured(provider):
        raise HTTPException(status_code=503, detail="Provider is not configured")
    state = {
        "provider": provider,
        "state": secrets.token_urlsafe(24),
        "nonce": secrets.token_urlsafe(24),
        "verifier": secrets.token_urlsafe(48),
        "link": user.id if user else None,
    }
    params = {
        "client_id": os.environ[SETTINGS[provider][0]],
        "redirect_uri": _callback_url(provider),
        "response_type": "code",
        "state": state["state"],
        "nonce": state["nonce"],
    }
    if provider == "google":
        challenge = hashlib.sha256(state["verifier"].encode()).digest()
        params |= {
            "scope": "openid email",
            "code_challenge": base64.urlsafe_b64encode(challenge)
            .rstrip(b"=")
            .decode(),
            "code_challenge_method": "S256",
            "prompt": "select_account",
        }
    else:
        # Без scope Apple возвращает обычным GET. С ним был бы POST с чужого
        # сайта, и cookie с state не пришла бы
        params["response_mode"] = "query"
    _set_cookie(response, STATE_COOKIE, _seal("state", state))
    return {"url": f"{AUTHORIZE_URL[provider]}?{urlencode(params)}"}


@router.get("/{provider}/callback")
def callback(
    provider: Provider,
    code: Optional[str] = None,
    state: str = "",
    error: Optional[str] = None,
    saved_state: Optional[str] = Cookie(default=None, alias=STATE_COOKIE),
    db: Session = Depends(get_db),
):
    saved = _open("state", saved_state)
    if (
        saved is None
        or saved["provider"] != provider
        or not secrets.compare_digest(saved["state"].encode(), state.encode())
    ):
        return _back("error")
    if error or not code:
        cancelled = error in ("access_denied", "user_cancelled_authorize")
        return _back("cancelled" if cancelled else "error")
    try:
        claims = fetch_claims(provider, code, saved)
    except (OAuthError, OSError, ValueError, jwt.PyJWTError) as err:
        logger.warning("%s sign-in failed: %s", provider, err)
        return _back("error")

    subject = str(claims["sub"])
    identity = db.get(OAuthIdentity, (provider, subject))

    if saved["link"] is not None:
        if identity is not None:
            return _back("linked" if identity.user_id == saved["link"] else "taken")
        db.add(
            OAuthIdentity(provider=provider, subject=subject, user_id=saved["link"])
        )
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            return _back("taken")
        return _back("linked")

    if identity is None and provider == "google" and _google_owns_email(claims):
        owner = (
            db.query(UserEmail)
            .filter(UserEmail.email == _verified_email(claims))
            .first()
        )
        if owner is not None:
            identity = OAuthIdentity(
                provider=provider, subject=subject, user_id=owner.user_id
            )
            db.add(identity)
            try:
                db.commit()
            except IntegrityError:
                # К аккаунту уже привязан другой Google
                db.rollback()
                return _back("taken")

    if identity is not None:
        result = {"user_id": identity.user_id}
    else:
        result = {
            "provider": provider,
            "subject": subject,
            "email": _verified_email(claims),
        }
    response = _back("done")
    _set_cookie(response, RESULT_COOKIE, _seal("result", result))
    return response


def _need_result(value):
    result = _open("result", value)
    if result is None:
        raise HTTPException(status_code=400, detail="Sign-in expired")
    return result


@router.post("/finish")
def finish(
    response: Response,
    saved: Optional[str] = Cookie(default=None, alias=RESULT_COOKIE),
    db: Session = Depends(get_db),
):
    """Токен игры или просьба выбрать имя, если игрок новый."""
    result = _need_result(saved)
    if "user_id" not in result:
        return {"needs_username": True}
    user = db.get(User, result["user_id"])
    if user is None:
        raise HTTPException(status_code=400, detail="Sign-in expired")
    response.delete_cookie(RESULT_COOKIE, path=COOKIE_PATH)
    return issue_access_token(user)


class NewPlayer(BaseModel):
    username: str = Field(min_length=3, max_length=50)


@router.post("/register", status_code=201)
def register(
    data: NewPlayer,
    response: Response,
    saved: Optional[str] = Cookie(default=None, alias=RESULT_COOKIE),
    db: Session = Depends(get_db),
):
    result = _need_result(saved)
    if "user_id" in result or db.get(
        OAuthIdentity, (result["provider"], result["subject"])
    ):
        raise HTTPException(status_code=400, detail="Sign-in expired")
    if db.query(User.id).filter(User.username == data.username).first():
        raise HTTPException(status_code=400, detail="Username already exists")

    user = User(username=data.username, password_hash=NO_PASSWORD)
    db.add(user)
    try:
        db.flush()
        db.add(
            OAuthIdentity(
                provider=result["provider"],
                subject=result["subject"],
                user_id=user.id,
            )
        )
        email = result["email"]
        if email and not (
            db.query(UserEmail).filter(UserEmail.email == email).first()
        ):
            db.add(UserEmail(user_id=user.id, email=email, verified_at=utc_now()))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Username already exists")
    response.delete_cookie(RESULT_COOKIE, path=COOKIE_PATH)
    return issue_access_token(user)
