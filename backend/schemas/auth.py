from typing import Optional

from pydantic import BaseModel, EmailStr, Field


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