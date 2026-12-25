
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict

from backend.account_email import EMAIL_PATTERN


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8, max_length=128)
    # Нужна только для восстановления пароля
    email: Optional[str] = Field(
        default=None, max_length=254, pattern=EMAIL_PATTERN
    )


class UserResponse(BaseModel):
    id: int
    username: str

    model_config = ConfigDict(from_attributes=True)

class UserLogin(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
