import os
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Header, status
from pydantic import BaseModel, EmailStr, Field
from jose import jwt, JWTError
from passlib.context import CryptContext

from services.supabase import (
    get_user_by_login,
    get_user_by_email,
    get_user_by_id,
    create_user,
    update_user,
)

router = APIRouter(prefix="/auth", tags=["auth"])

JWT_SECRET = os.getenv("JWT_SECRET", "CHANGE_ME")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", str(60 * 24 * 14)))  # 14 days default

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class RegisterRequest(BaseModel):
    login: str = Field(..., min_length=3, max_length=64)
    email: EmailStr
    name: Optional[str] = Field(None, max_length=128)
    password: str = Field(..., min_length=6, max_length=256)


class LoginRequest(BaseModel):
    login: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=1, max_length=256)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserPublic(BaseModel):
    id: str
    login: str
    email: EmailStr
    name: Optional[str] = None


class UpdateMeRequest(BaseModel):
    name: Optional[str] = Field(None, max_length=128)
    email: Optional[EmailStr] = None
    current_password: Optional[str] = Field(None, min_length=1, max_length=256)
    new_password: Optional[str] = Field(None, min_length=6, max_length=256)


def _hash_password(password: str) -> str:
    return pwd_context.hash(password)


def _verify_password(password: str, password_hash: str) -> bool:
    try:
        return pwd_context.verify(password, password_hash)
    except Exception:
        return False


def _create_access_token(user_id: str) -> str:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=JWT_EXPIRE_MINUTES)
    payload = {"sub": user_id, "iat": int(now.timestamp()), "exp": int(exp.timestamp())}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def _user_to_public(u: dict) -> UserPublic:
    return UserPublic(
        id=u["id"],
        login=u["login"],
        email=u["email"],
        name=u.get("name"),
    )


async def get_current_user_optional(authorization: Optional[str] = Header(None)) -> Optional[dict]:
    if not authorization:
        return None

    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None

    token = parts[1].strip()
    if not token:
        return None

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            return None
    except JWTError:
        return None

    user = await get_user_by_id(user_id)
    return user


async def get_current_user_required(user: Optional[dict] = Depends(get_current_user_optional)) -> dict:
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return user


@router.post("/register", response_model=TokenResponse)
async def register(req: RegisterRequest):
    existing_login = await get_user_by_login(req.login)
    if existing_login:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Login already taken")

    existing_email = await get_user_by_email(str(req.email))
    if existing_email:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    password_hash = _hash_password(req.password)
    created = await create_user(req.login, str(req.email), req.name, password_hash)
    if not created:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create user")

    token = _create_access_token(created["id"])
    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
async def login(req: LoginRequest):
    user = await get_user_by_login(req.login)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    if not _verify_password(req.password, user.get("password_hash", "")):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token = _create_access_token(user["id"])
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserPublic)
async def me(user: dict = Depends(get_current_user_required)):
    return _user_to_public(user)


@router.patch("/me", response_model=UserPublic)
async def update_me(req: UpdateMeRequest, user: dict = Depends(get_current_user_required)):
    patch = {}

    if req.name is not None:
        patch["name"] = req.name

    if req.email is not None:
        existing = await get_user_by_email(str(req.email))
        if existing and existing["id"] != user["id"]:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
        patch["email"] = str(req.email)

    if req.new_password is not None:
        if not req.current_password:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="current_password is required")
        if not _verify_password(req.current_password, user.get("password_hash", "")):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid current_password")
        patch["password_hash"] = _hash_password(req.new_password)

    if not patch:
        return _user_to_public(user)

    ok = await update_user(user["id"], patch)
    if not ok:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to update user")

    updated = await get_user_by_id(user["id"])
    if not updated:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to load updated user")

    return _user_to_public(updated)
