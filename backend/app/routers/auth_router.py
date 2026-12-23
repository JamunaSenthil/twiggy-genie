import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import (
    create_eval_user,
    generate_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.database import get_db
from app.models import User
from app.schemas import (
    AuthResponse,
    EvalTokenRequest,
    EvalTokenResponse,
    LoginRequest,
    ProfileUpdateRequest,
    SignupRequest,
    UserProfile,
)

router = APIRouter(prefix="/api", tags=["auth"])


def _to_profile(user: User) -> UserProfile:
    return UserProfile(
        id=user.id,
        email=user.email,
        name=user.name,
        diet=user.diet,
        allergens=user.allergens or [],
        city=user.city,
        address=user.address,
        budget=user.budget,
    )


@router.post("/auth/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        id=str(uuid.uuid4()),
        email=payload.email.lower().strip(),
        password_hash=hash_password(payload.password),
        name=payload.name.strip() or "Foodie",
        diet=payload.diet,
        allergens=[a.lower().strip() for a in payload.allergens],
        city=payload.city.strip(),
        address=payload.address.strip() if payload.address and payload.address.strip() else None,
        budget=payload.budget,
        api_token=generate_token(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return AuthResponse(token=user.api_token, user=_to_profile(user))


@router.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if not user or not user.password_hash or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return AuthResponse(token=user.api_token, user=_to_profile(user))


@router.get("/auth/me", response_model=UserProfile)
def get_me(current_user: User = Depends(get_current_user)):
    return _to_profile(current_user)


@router.put("/auth/profile", response_model=UserProfile)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.name is not None:
        current_user.name = payload.name.strip() or current_user.name
    if payload.diet is not None:
        current_user.diet = payload.diet
    if payload.allergens is not None:
        current_user.allergens = [a.lower().strip() for a in payload.allergens]
    if payload.city is not None:
        current_user.city = payload.city.strip()
    if payload.address is not None:
        current_user.address = payload.address.strip() or None
    if payload.budget is not None:
        current_user.budget = payload.budget
    db.commit()
    db.refresh(current_user)
    return _to_profile(current_user)


@router.post("/eval/token", response_model=EvalTokenResponse)
def eval_token(payload: EvalTokenRequest, db: Session = Depends(get_db)):
    """Mandatory M1 endpoint: creates a fresh isolated user and returns a Bearer token."""
    user = create_eval_user(
        db=db,
        diet=payload.diet,
        allergens=payload.allergens,
        city=payload.city,
        budget=payload.budget,
    )
    return EvalTokenResponse(token=user.api_token)
