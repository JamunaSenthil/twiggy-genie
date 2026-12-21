import secrets
import uuid
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    return pwd_context.verify(plain_password, password_hash)


def generate_token() -> str:
    return f"tg_{secrets.token_urlsafe(32)}"


def get_user_by_token(db: Session, token: str) -> Optional[User]:
    if not token:
        return None
    return db.query(User).filter(User.api_token == token).first()


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Bearer token",
        )
    user = get_user_by_token(db, credentials.credentials)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    return user


def create_eval_user(
    db: Session,
    diet: str = "veg",
    allergens: Optional[list[str]] = None,
    city: str = "Bengaluru",
    budget: Optional[int] = None,
) -> User:
    user = User(
        id=str(uuid.uuid4()),
        email=None,
        password_hash=None,
        name=f"Eval User ({city})",
        diet=diet.lower().strip(),
        allergens=[a.lower().strip() for a in (allergens or [])],
        city=city.strip(),
        budget=budget,
        api_token=generate_token(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
