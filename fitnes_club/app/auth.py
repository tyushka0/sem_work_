from typing import Optional
import bcrypt
from fastapi import Depends, HTTPException, Request, status
from itsdangerous import BadSignature, URLSafeSerializer
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.models import User

SESSION_COOKIE_NAME = "fitness_session"
serializer = URLSafeSerializer(settings.SECRET_KEY, salt="fitness-club-session")


def hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), password_hash.encode("utf-8")
        )
    except ValueError:
        return False


def create_session_token(user_id: int) -> str:
    return serializer.dumps({"user_id": user_id})


def decode_session_token(token: Optional[str]) -> Optional[int]:
    if not token:
        return None
    try:
        data = serializer.loads(token)
        user_id = data.get("user_id")
        return int(user_id) if user_id is not None else None
    except (BadSignature, TypeError, ValueError):
        return None


def get_current_user_optional(
    request: Request, db: Session = Depends(get_db)
) -> Optional[User]:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    user_id = decode_session_token(token)
    if user_id is None:
        return None
    return (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.id == user_id)
        .first()
    )


def get_current_user(
    current_user: Optional[User] = Depends(get_current_user_optional),
) -> User:
    if current_user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Требуется вход в аккаунт",
        )
    return current_user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    role_name = current_user.role.name if current_user.role else ""
    if role_name != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Доступ разрешён только администратору",
        )
    return current_user