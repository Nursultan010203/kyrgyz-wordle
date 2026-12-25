from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from backend import mailer
from backend.account_email import normalize_email, send_verification
from backend.database import SessionLocal
from backend.login_limit import (
    client_ip,
    limit_mail,
    login_limiter,
    reject_if,
)
from backend.models import User
from backend.schemas import TokenResponse, UserCreate, UserResponse
from backend.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    password_version,
    verify_password,
)

router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def issue_access_token(user: User) -> dict:
    return {
        "access_token": create_access_token(
            {"sub": str(user.id), "pv": password_version(user.password_hash)}
        ),
        "token_type": "bearer",
    }


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def register_user(
    user_data: UserCreate,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db)
):
    existing_user = db.query(User).filter(
        User.username == user_data.username
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already exists"
        )

    new_user = User(
        username=user_data.username,
        password_hash=hash_password(user_data.password)
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    if user_data.email and mailer.is_configured():
        email = normalize_email(user_data.email)
        try:
            limit_mail(request, email)
        except HTTPException:
            pass  # аккаунт создан; почту можно добавить в профиле
        else:
            background.add_task(send_verification, new_user.id, email)

    return new_user


@router.post("/login", response_model=TokenResponse)
def login_user(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.username == form_data.username
    ).first()

    # MySQL не различает регистр и диакритику в имени, поэтому считаем по id
    account = user.id if user else form_data.username.strip().casefold()
    ip = client_ip(request)
    reject_if(login_limiter.start(account, ip))

    if not user or not verify_password(
        form_data.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )

    login_limiter.success(account, ip)

    return issue_access_token(user)


oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/auth/login"
)

# Вариант без ошибки 401: если токена нет, вернёт None (для гостей)
oauth2_scheme_optional = OAuth2PasswordBearer(
    tokenUrl="/api/auth/login",
    auto_error=False
)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    payload = decode_access_token(token)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user_id = payload.get("sub")

    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )

    user = db.query(User).filter(
        User.id == int(user_id)
    ).first()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )

    # В токенах, выданных до появления метки, её нет
    if payload.get("pv", password_version(user.password_hash)) != (
        password_version(user.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    return user


def get_optional_user(
    token: Optional[str] = Depends(oauth2_scheme_optional),
    db: Session = Depends(get_db)
):
    """Текущий пользователь или None, если это гость.

    Просроченный токен — это 401, а не гость: иначе партия молча
    создавалась бы без игрока и не попадала в рейтинг.
    """
    if not token:
        return None

    return get_current_user(token=token, db=db)


@router.get("/me", response_model=UserResponse)
def read_current_user(
    current_user: User = Depends(get_current_user)
):
    return current_user
